package app.totem.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import app.totem.FocusState
import app.totem.data.Item
import app.totem.data.Snapshot
import app.totem.data.Workspace
import app.totem.sync.SyncStatus
import kotlinx.coroutines.delay
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

data class Nudge(val mood: Mood, val text: String, val target: String? = null)

private val TIPS = listOf(
    "Long-press a task to reschedule it.",
    "Type “Call mom @sun !high” to add with a date.",
    "Everything syncs to your laptop through Penger.",
    "A 25-minute focus beats an hour of maybe.",
    "The scratchpad saves as you type.",
)

/** Same priorities as the desktop's nudges.py: the most actionable thing first. */
fun nudgeFor(s: Snapshot, hour: Int, focusing: Boolean): Nudge {
    val overdue = s.openTasks.count { it.task?.due?.isBefore(app.totem.data.Clock.today()) == true }
    val dueToday = s.openTasks.count { it.task?.due == app.totem.data.Clock.today() }
    val inbox = s.ofKind("capture").size
    val done = s.doneToday()
    val streak = s.streak()
    return when {
        focusing -> Nudge(Mood.FOCUSED, "Deep work mode. I’ll keep quiet.")
        hour < 5 -> Nudge(Mood.SLEEPY, "It’s really late. Sleep is productive too.")
        overdue > 0 -> Nudge(Mood.CURIOUS, "$overdue overdue. Make one today’s win?", "tasks")
        inbox >= 5 -> Nudge(Mood.CURIOUS, "$inbox in your inbox. Two minutes to sort?", "inbox")
        done >= 3 -> Nudge(Mood.PROUD, "$done done today. You’re on a roll!")
        streak >= 3 -> Nudge(Mood.HAPPY, "$streak-day streak! Keep the sprout growing.")
        dueToday > 0 -> Nudge(Mood.CALM, "$dueToday due today. You’ve got this.", "tasks")
        s.openTasks.isEmpty() -> Nudge(Mood.WAVE, "A clean slate! What matters today?")
        hour < 12 -> Nudge(Mood.WAVE, "Morning! What’s the one thing today?")
        hour >= 21 -> Nudge(Mood.SLEEPY, "Winding down? Jot tomorrow’s first task.")
        else -> Nudge(Mood.CALM, "One small step at a time.")
    }
}

fun greeting(hour: Int) = when {
    hour < 5 -> "Still up"; hour < 12 -> "Good morning"; hour < 18 -> "Good afternoon"; else -> "Good evening"
}

@Composable
fun TodayScreen(
    snapshot: Snapshot, workspace: Workspace, sync: SyncStatus, focus: FocusState,
    onNavigate: (String) -> Unit, onOpen: (Item) -> Unit, onFocus: (Item?) -> Unit, onSettings: () -> Unit,
    contentPadding: PaddingValues,
) {
    val t = LocalTokens.current
    val now = LocalDateTime.now()
    val nudge = nudgeFor(snapshot, now.hour, focus.running)
    var tip by remember { mutableIntStateOf(-1) }
    LaunchedEffect(tip) { if (tip >= 0) { delay(8000); tip = -1 } }
    val today = snapshot.todayTasks()
    val next = snapshot.upcomingTasks().take(5) + snapshot.openTasks.filter { it.task?.due == null }.take(maxOf(0, 5 - snapshot.upcomingTasks().size))

    LazyColumn(contentPadding = contentPadding, verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(now.format(DateTimeFormatter.ofPattern("EEEE, MMMM d")), style = Type.small, color = t.text3,
                    modifier = Modifier.weight(1f))
                SyncPill(sync, onSettings)
            }
        }
        item {
            Row(verticalAlignment = Alignment.Bottom) {
                Column(Modifier.weight(1f)) {
                    val bubble = if (tip >= 0) "Tip: ${TIPS[tip % TIPS.size]}" else nudge.text
                    Text(bubble, style = Type.hand, color = t.text,
                        modifier = Modifier
                            .clip(RoundedCornerShape(18.dp))
                            .border(2.dp, t.doodleInk, RoundedCornerShape(18.dp))
                            .clickable { nudge.target?.takeIf { tip < 0 }?.let(onNavigate) ?: run { tip++ } }
                            .padding(horizontal = 14.dp, vertical = 6.dp))
                    Spacer(Modifier.height(10.dp))
                    val name = snapshot.profile.name
                    Text(if (name.isNotEmpty()) "${greeting(now.hour)},\n$name" else greeting(now.hour), style = Type.hero, color = t.text)
                }
                Tot(if (tip >= 0) Mood.CURIOUS else nudge.mood, 104.dp, onTap = { tip++ })
            }
        }
        item {
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                val overdue = today.count { it.task?.due?.isBefore(app.totem.data.Clock.today()) == true }
                if (overdue > 0) Chip("$overdue overdue", tone = "danger") { onNavigate("tasks") }
                val inbox = snapshot.ofKind("capture").size
                if (inbox > 0) Chip("$inbox in inbox") { onNavigate("inbox") }
                val done = snapshot.doneToday()
                if (done > 0) Chip("✓ $done done today")
                val streak = snapshot.streak()
                if (streak > 0) Chip("$streak-day streak", tone = "gold")
                Chip("Journal") { onOpen(workspace.journalToday()) }
            }
        }
        item { QuickAdd("Add a task…   @fri !high #home") { text -> workspace.newTask(text) != null } }
        item {
            Panel(padding = PaddingValues(horizontal = 10.dp, vertical = 12.dp)) {
                Row(Modifier.padding(horizontal = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("Today", style = Type.title, color = t.text, modifier = Modifier.weight(1f))
                    if (today.isNotEmpty()) Text("${today.size} to go", style = Type.small, color = t.text3)
                }
                Spacer(Modifier.height(4.dp))
                if (today.isEmpty()) {
                    Row(Modifier.padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Tot(Mood.HAPPY, 40.dp, body = false)
                        Spacer(Modifier.width(12.dp))
                        Text("Nothing due today. Pick something from Next up.", style = Type.small, color = t.text2)
                    }
                } else today.forEach { TaskRow(it, snapshot, workspace, { i -> onFocus(i) }) }
                if (next.isNotEmpty()) {
                    SectionLabel("Next up", Modifier.padding(start = 8.dp, top = 12.dp, bottom = 2.dp))
                    next.forEach { TaskRow(it, snapshot, workspace, { i -> onFocus(i) }) }
                }
            }
        }
        item { FocusMini(focus) { onNavigate("focus") } }
        item { Scratchpad(snapshot, workspace) }
    }
}

@Composable
fun SyncPill(status: SyncStatus, onClick: () -> Unit) {
    val t = LocalTokens.current
    val (dot, label) = when (status) {
        is SyncStatus.Synced -> t.accent to "Synced"
        SyncStatus.Syncing -> t.gold to "Syncing…"
        is SyncStatus.Offline -> t.text3 to if (status.needsPenger) "Set up sync" else "Offline"
        SyncStatus.Idle -> t.text3 to "Sync"
    }
    Row(
        Modifier.clip(CircleShape).background(t.surface).border(1.dp, t.border, CircleShape)
            .clickable(onClick = onClick).padding(horizontal = 12.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(8.dp).clip(CircleShape).background(dot))
        Spacer(Modifier.width(7.dp))
        Text(label, style = Type.small, color = t.text2)
    }
}

@Composable
private fun FocusMini(focus: FocusState, onOpen: () -> Unit) {
    val t = LocalTokens.current
    var nowMs by remember { mutableStateOf(System.currentTimeMillis()) }
    LaunchedEffect(focus.running) { while (focus.running) { nowMs = System.currentTimeMillis(); delay(500) } }
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(t.ink).clickable(onClick = onOpen)
            .padding(horizontal = 20.dp, vertical = 16.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(TIcons.Clock, null, tint = t.onInk, modifier = Modifier.size(22.dp))
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(if (focus.idle) "Focus" else if (focus.running) "Focusing" else "Paused", color = t.onInk,
                style = Type.title)
            Text(focus.taskTitle.ifEmpty { "Tap to start a session" }, color = t.onInk.copy(alpha = .7f), style = Type.small, maxLines = 1)
        }
        val left = focus.remaining(nowMs)
        Text("%02d:%02d".format(left / 60, left % 60), color = t.onInk, style = Type.title.copy(fontWeight = FontWeight.Bold))
    }
}

@Composable
private fun Scratchpad(snapshot: Snapshot, workspace: Workspace) {
    val t = LocalTokens.current
    val pad = snapshot.ofKind("scratch").firstOrNull()
    var text by remember(pad?.id) { mutableStateOf(pad?.content ?: "") }
    var dirty by remember { mutableStateOf(false) }
    LaunchedEffect(text, dirty) {
        if (!dirty) return@LaunchedEffect
        delay(700)
        val item = pad ?: workspace.scratchpad()
        workspace.save(item.copy(content = text))
        dirty = false
    }
    Panel {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(TIcons.Edit, null, tint = t.text2, modifier = Modifier.size(16.dp))
            Spacer(Modifier.width(8.dp))
            Text("Scratchpad", style = Type.title, color = t.text, modifier = Modifier.weight(1f))
            if (dirty) Text("Saving…", style = Type.small, color = t.text3)
        }
        Spacer(Modifier.height(8.dp))
        Box(Modifier.fillMaxWidth().heightIn(min = 90.dp)) {
            if (text.isEmpty()) Text("Phone numbers, half-thoughts, the thing you’ll forget…", style = Type.body, color = t.text3)
            BasicTextField(text, { text = it; dirty = true }, textStyle = Type.body.copy(color = t.text),
                cursorBrush = SolidColor(t.text), modifier = Modifier.fillMaxWidth())
        }
    }
}
