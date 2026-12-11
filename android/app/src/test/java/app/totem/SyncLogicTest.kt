package app.totem

import app.totem.data.Capture
import app.totem.data.Clock
import app.totem.data.FocusSession
import app.totem.data.Item
import app.totem.data.Local
import app.totem.data.Merge
import app.totem.data.Snapshot
import app.totem.data.TaskInfo
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class SyncLogicTest {
    private fun local(item: Item, dirty: Boolean, version: Long, base: String? = null) =
        Local(item.id, "item", item.toJson().toString(), dirty, base, version)

    @Test fun itemJsonRoundTripMatchesDesktopShape() {
        val item = Item("abc123", "task", "Ship", tags = listOf("work"), properties = """{"color":"sun","penger_id":"x"}""",
            task = TaskInfo(priority = 3, dueDate = "2026-12-24", projectId = "p1"))
        val json = item.toJson()
        assertEquals("item", json.getString("type"))
        assertEquals("2026-12-24", json.getJSONObject("task").getString("due_date"))
        assertTrue(json.isNull("deleted_at"))
        val back = Item.fromJson(JSONObject(json.toString()))!!
        assertEquals(item.copy(properties = back.properties), back)
        assertEquals("sun", back.color)
        assertEquals("x", JSONObject(back.properties).getString("penger_id"))  // unknown laptop fields survive
    }

    @Test fun laptopVersionReplacesCleanLocal() {
        val a = Item("a", "note", "old")
        val store = mutableMapOf("a" to local(a, dirty = false, version = 1))
        val remote = a.copy(title = "new", updatedAt = "2026-12-12T10:00:00.000000").toJson()
        Merge.applyResponse(store, emptyMap(), listOf(remote))
        assertEquals("new", Item.fromJson(JSONObject(store.getValue("a").json))!!.title)
        assertEquals("2026-12-12T10:00:00.000000", store.getValue("a").base)
        assertFalse(store.getValue("a").dirty)
    }

    @Test fun editDuringFlightIsKeptAndRebased() {
        val a = Item("a", "note", "mine v2")
        val store = mutableMapOf("a" to local(a, dirty = true, version = 3))
        val laptop = a.copy(title = "mine v1 as accepted", updatedAt = "2026-12-12T11:00:00.000000").toJson()
        Merge.applyResponse(store, mapOf("a" to 2L), listOf(laptop))  // we sent version 2, now at 3
        val kept = store.getValue("a")
        assertTrue(kept.dirty)
        assertEquals("mine v2", Item.fromJson(JSONObject(kept.json))!!.title)
        assertEquals("2026-12-12T11:00:00.000000", kept.base)
    }

    @Test fun acceptedSendsAreCleanedAndPhoneOnlyDeletesPurged() {
        val kept = Item("k", "note", "x")
        val gone = Item("g", "note", "y", deletedAt = Clock.nowIso())
        val store = mutableMapOf("k" to local(kept, true, 1, base = "b"), "g" to local(gone, true, 1))
        Merge.applyResponse(store, mapOf("k" to 1L, "g" to 1L), emptyList())
        assertFalse(store.getValue("k").dirty)
        assertNull(store["g"])
    }

    @Test fun outgoingCarriesBaseAndBatchesRespectLimit() {
        val l = local(Item("a", "note", "t"), true, 1, base = "2026-01-01T00:00:00.000000")
        assertEquals("2026-01-01T00:00:00.000000", Merge.outgoing(l).getString("base_updated_at"))
        val docs = (1..10).map { JSONObject().put("id", "$it").put("pad", "x".repeat(100)) }
        val batches = Merge.batches(docs, 350)
        assertTrue(batches.size > 1)
        assertEquals(10, batches.sumOf { it.size })
        assertTrue(batches.all { b -> b.sumOf { it.toString().length } <= 350 || b.size == 1 })
    }

    @Test fun captureSyntaxMatchesDesktop() {
        val monday = LocalDate.of(2026, 12, 7)
        val p = Capture.parse("Email Ana #work !high @fri", monday)
        assertEquals("Email Ana", p.title)
        assertEquals(listOf("work"), p.tags)
        assertEquals(3, p.priority)
        assertEquals(LocalDate.of(2026, 12, 11), p.dueDate)
        assertEquals(LocalDate.of(2026, 12, 8), Capture.parse("Pay rent tomorrow", monday).dueDate)
        assertEquals(LocalDate.of(2026, 12, 14), Capture.parse("@mon standup", monday).dueDate)
        assertNull(Capture.parse("Read about Monday", monday).dueDate)
    }

    @Test fun streakAndTodayViews() {
        val today = LocalDate.of(2026, 12, 12)
        val stamp = { d: LocalDate -> "${d}T12:00:00.000000" }
        val tasks = listOf(
            Item("t1", "task", "a", task = TaskInfo(status = "done", completedAt = stamp(today.minusDays(1)))),
            Item("t2", "task", "b", task = TaskInfo(status = "done", completedAt = stamp(today.minusDays(2)))),
            Item("t3", "task", "late", task = TaskInfo(dueDate = today.minusDays(3).toString())),
            Item("t4", "task", "soon", task = TaskInfo(dueDate = today.plusDays(2).toString())),
        )
        val s = Snapshot(items = tasks, focus = listOf(FocusSession("f", stamp(today), 600, 600, true, null)))
        assertEquals(3, s.streak(today))
        assertEquals(listOf("late"), s.todayTasks(today).map { it.title })
        assertEquals(listOf("soon"), s.upcomingTasks(today).map { it.title })
        assertEquals(10, s.focusMinutesToday(today))
    }
}
