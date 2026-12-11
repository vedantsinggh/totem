package app.totem.data

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.json.JSONObject
import java.time.LocalDate

/** Everything the UI renders, rebuilt from the store after each change. */
data class Snapshot(
    val items: List<Item> = emptyList(),
    val focus: List<FocusSession> = emptyList(),
    val profile: Profile = Profile(),
    val dirtyCount: Int = 0,
) {
    val live by lazy { items.filter { !it.isDeleted } }
    fun byId(id: String?): Item? = id?.let { i -> live.firstOrNull { it.id == i } }
    fun ofKind(kind: String) = live.filter { it.kind == kind }
    val tasks get() = ofKind("task")
    val openTasks get() = tasks.filter { it.task?.isOpen == true }
        .sortedWith(compareBy<Item>({ it.task?.due == null }, { it.task?.due }, { -(it.task?.priority ?: 0) }, { it.createdAt }))
    val notes get() = ofKind("note").sortedWith(compareBy<Item>({ !it.favorite }).thenByDescending { it.updatedAt })
    fun projectTitle(id: String?) = byId(id)?.displayTitle

    fun todayTasks(today: LocalDate = Clock.today()) = openTasks.filter { it.task?.due?.let { d -> !d.isAfter(today) } == true }
    fun upcomingTasks(today: LocalDate = Clock.today()) = openTasks.filter { it.task?.due?.isAfter(today) == true }
    fun doneTasks() = tasks.filter { it.task?.isDone == true }.sortedByDescending { it.task?.completedAt ?: it.updatedAt }
    fun doneToday(today: LocalDate = Clock.today()) = tasks.count { Clock.localDay(it.task?.completedAt) == today }

    /** Days with something done (task, note, journal, capture or focus), like the desktop's streak. */
    fun streak(today: LocalDate = Clock.today()): Int {
        val days = buildSet {
            tasks.forEach { t -> Clock.localDay(t.task?.completedAt)?.let(::add) }
            live.filter { it.kind in setOf("note", "journal", "capture", "project") }.forEach { i -> Clock.localDay(i.createdAt)?.let(::add) }
            focus.forEach { f -> Clock.localDay(f.startedAt)?.let(::add) }
        }
        var day = if (today in days) today else today.minusDays(1)
        var n = 0
        while (day in days) { n++; day = day.minusDays(1) }
        return n
    }

    fun focusMinutesToday(today: LocalDate = Clock.today()) =
        focus.filter { Clock.localDay(it.startedAt) == today }.sumOf { it.seconds } / 60
}

/**
 * The phone's TOTEM workspace: a tiny SQLite table of JSON documents, mirrored
 * in memory and exposed as a [StateFlow]. Every edit marks its document dirty
 * so the next sync sends it to the laptop.
 */
class Workspace private constructor(context: Context) {
    private val db = Db(context.applicationContext)
    private val prefs = context.applicationContext.getSharedPreferences("totem", Context.MODE_PRIVATE)
    private val docs = LinkedHashMap<String, Local>()
    private val _state = MutableStateFlow(Snapshot())
    val state: StateFlow<Snapshot> = _state
    var onEdited: (() -> Unit)? = null  // the sync scheduler hooks in here

    init {
        docs.putAll(db.loadAll().associateBy { it.id })
        publish()
    }

    // -- sync bookkeeping ----------------------------------------------------------------------
    var cursor: String?
        get() = prefs.getString("cursor", null)
        set(value) = prefs.edit().putString("cursor", value).apply()

    var profile: Profile
        get() = Profile(prefs.getString("name", "") ?: "", prefs.getString("avatar", "{}") ?: "{}", prefs.getString("profile_at", null))
        set(p) = prefs.edit().putString("name", p.name).putString("avatar", p.avatar).putString("profile_at", p.updatedAt).apply()

    @Synchronized fun dirtySnapshot(): List<Local> = docs.values.filter { it.dirty }

    @Synchronized fun applyResponse(sent: Map<String, Long>, incoming: List<JSONObject>) {
        val touched = Merge.applyResponse(docs, sent, incoming)
        touched.forEach { id -> docs[id]?.let(db::put) ?: db.delete(id) }
        publish()
    }

    // -- edits ------------------------------------------------------------------------------------
    @Synchronized fun save(item: Item) {
        val stamped = item.copy(updatedAt = Clock.nowIso())
        val old = docs[item.id]
        val local = Local(item.id, "item", stamped.toJson().toString(), dirty = true, base = old?.base,
            version = (old?.version ?: 0) + 1)
        docs[item.id] = local
        db.put(local)
        publish()
        onEdited?.invoke()
    }

    fun delete(item: Item) = save(item.copy(deletedAt = Clock.nowIso(), pinned = false))

    @Synchronized fun addFocus(session: FocusSession) {
        val local = Local(session.id, "focus", session.toJson().toString(), dirty = true, base = null, version = 1)
        docs[session.id] = local
        db.put(local)
        publish()
        onEdited?.invoke()
    }

    fun newTask(text: String, dueToday: Boolean = false): Item? {
        val parsed = Capture.parse(text)
        val title = parsed.title.ifBlank { return null }
        val due = parsed.dueDate ?: if (dueToday) Clock.today() else null
        val item = Item(Clock.newId(), "task", title, tags = parsed.tags,
            task = TaskInfo(priority = parsed.priority, dueDate = due?.toString()))
        save(item)
        return item
    }

    fun newNote(title: String = "", body: String = ""): Item =
        Item(Clock.newId(), "note", title.trim(), body).also(::save)

    fun capture(text: String): Item? = text.trim().ifEmpty { null }?.let { Item(Clock.newId(), "capture", it).also(::save) }

    fun toggleDone(item: Item) {
        val task = item.task ?: TaskInfo()
        val done = !task.isDone
        save(item.copy(task = task.copy(status = if (done) "done" else "todo", completedAt = if (done) Clock.nowIso() else null)))
    }

    fun scratchpad(): Item = _state.value.ofKind("scratch").firstOrNull()
        ?: Item(Clock.newId(), "scratch", "Scratchpad").also(::save)

    fun journalToday(): Item {
        val today = Clock.today().toString()
        return _state.value.ofKind("journal").firstOrNull { it.journalDate == today }
            ?: Item(Clock.newId(), "journal", Clock.today().let { "${it.dayOfWeek.name.lowercase().replaceFirstChar(Char::uppercase)}, ${it.month.name.lowercase().replaceFirstChar(Char::uppercase)} ${it.dayOfMonth}" },
                journalDate = today).also(::save)
    }

    fun updateProfile(name: String) {
        profile = profile.copy(name = name.trim(), updatedAt = Clock.nowIso())
        publish()
        onEdited?.invoke()
    }

    fun adoptProfile(remote: JSONObject?) {
        remote ?: return
        val at = remote.str("updated_at")
        val mine = Clock.parse(profile.updatedAt)
        val theirs = Clock.parse(at)
        if (theirs != null && (mine == null || theirs.isAfter(mine))) {
            profile = Profile(remote.optString("name"), (remote.optJSONObject("avatar") ?: JSONObject()).toString(), at)
            publish()
        }
    }

    @Synchronized private fun publish() {
        val items = mutableListOf<Item>()
        val focus = mutableListOf<FocusSession>()
        for (local in docs.values) {
            val json = runCatching { JSONObject(local.json) }.getOrNull() ?: continue
            if (local.type == "focus") FocusSession.fromJson(json)?.let(focus::add) else Item.fromJson(json)?.let(items::add)
        }
        _state.value = Snapshot(items, focus, profile, docs.values.count { it.dirty })
    }

    companion object {
        @Volatile private var instance: Workspace? = null
        fun get(context: Context): Workspace = instance ?: synchronized(this) {
            instance ?: Workspace(context).also { instance = it }
        }
    }
}

private class Db(context: Context) : SQLiteOpenHelper(context, "totem.db", null, 1) {
    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("CREATE TABLE docs (id TEXT PRIMARY KEY, type TEXT NOT NULL, json TEXT NOT NULL, " +
            "dirty INTEGER NOT NULL, base TEXT, version INTEGER NOT NULL)")
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

    fun loadAll(): List<Local> = readableDatabase.rawQuery("SELECT id, type, json, dirty, base, version FROM docs", null).use { c ->
        buildList {
            while (c.moveToNext()) add(Local(c.getString(0), c.getString(1), c.getString(2), c.getInt(3) == 1,
                if (c.isNull(4)) null else c.getString(4), c.getLong(5)))
        }
    }

    fun put(local: Local) {
        writableDatabase.insertWithOnConflict("docs", null, ContentValues().apply {
            put("id", local.id); put("type", local.type); put("json", local.json)
            put("dirty", if (local.dirty) 1 else 0); put("base", local.base); put("version", local.version)
        }, SQLiteDatabase.CONFLICT_REPLACE)
    }

    fun delete(id: String) {
        writableDatabase.delete("docs", "id = ?", arrayOf(id))
    }
}
