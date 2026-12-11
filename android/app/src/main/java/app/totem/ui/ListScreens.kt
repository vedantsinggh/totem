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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import app.totem.data.Item
import app.totem.data.Snapshot
import app.totem.data.TaskInfo
import app.totem.data.Workspace

private val TASK_VIEWS = listOf("today" to "Today", "upcoming" to "Upcoming", "all" to "All", "done" to "Done")

@Composable
fun Segments(options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit) {
    val t = LocalTokens.current
    Row(
        Modifier.horizontalScroll(rememberScrollState()).clip(CircleShape).background(t.hover).padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        options.forEach { (key, label) ->
            val on = key == selected
            Text(label, style = Type.small.copy(fontWeight = FontWeight.SemiBold),
                color = if (on) t.onInk else t.text2,
                modifier = Modifier.clip(CircleShape).background(if (on) t.ink else t.hover)
                    .clickable { onSelect(key) }.padding(horizontal = 14.dp, vertical = 8.dp))
        }
    }
}

@Composable
fun EmptyHint(mood: Mood, text: String) {
    Column(Modifier.fillMaxWidth().padding(vertical = 36.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Tot(mood, 110.dp)
        Spacer(Modifier.height(12.dp))
        Text(text, style = Type.body, color = LocalTokens.current.text2)
    }
}

@Composable
fun TasksScreen(snapshot: Snapshot, workspace: Workspace, onFocus: (Item) -> Unit, contentPadding: PaddingValues) {
    var view by rememberSaveable { mutableStateOf("today") }
    val tasks = when (view) {
        "today" -> snapshot.todayTasks()
        "upcoming" -> snapshot.upcomingTasks()
        "done" -> snapshot.doneTasks().take(100)
        else -> snapshot.openTasks
    }
    LazyColumn(contentPadding = contentPadding, verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Title("Tasks") }
        item { Segments(TASK_VIEWS, view) { view = it } }
        item {
            QuickAdd("Add a task…   e.g. Pay rent @fri !high") { text -> workspace.newTask(text, dueToday = view == "today") != null }
        }
        if (tasks.isEmpty()) {
            item {
                EmptyHint(if (view == "done") Mood.CALM else Mood.HAPPY, when (view) {
                    "today" -> "Nothing due today."
                    "upcoming" -> "Nothing scheduled ahead."
                    "done" -> "Finished tasks collect here."
                    else -> "No open tasks. Enjoy the quiet."
                })
            }
        } else {
            item {
                Panel(padding = PaddingValues(horizontal = 10.dp, vertical = 8.dp)) {
                    tasks.forEach { TaskRow(it, snapshot, workspace, onFocus) }
                }
            }
        }
    }
}

@Composable
fun InboxScreen(snapshot: Snapshot, workspace: Workspace, contentPadding: PaddingValues) {
    val t = LocalTokens.current
    val items = snapshot.ofKind("capture").sortedBy { it.createdAt }
    LazyColumn(contentPadding = contentPadding, verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Title("Inbox") }
        item { Text("Capture first, sort later.", style = Type.body, color = t.text2) }
        item { QuickAdd("Capture a thought…") { workspace.capture(it) != null } }
        if (items.isEmpty()) item { EmptyHint(Mood.PROUD, "Inbox zero!") }
        items(items, key = { it.id }) { item ->
            Panel(padding = PaddingValues(16.dp)) {
                Text(item.displayTitle, style = Type.body, color = t.text)
                Spacer(Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Chip("→ Task", tone = "ink") { workspace.save(item.copy(kind = "task", task = TaskInfo())) }
                    Chip("→ Note") { workspace.save(item.copy(kind = "note")) }
                    Chip("Done") { workspace.delete(item) }
                }
            }
        }
    }
}

/** The Docket-style wall: two columns of colorful cards. */
@Composable
fun NotesScreen(snapshot: Snapshot, workspace: Workspace, onOpen: (Item) -> Unit, contentPadding: PaddingValues) {
    val notes = snapshot.notes
    LazyColumn(contentPadding = contentPadding, verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { Title("Notes") }
        if (notes.isEmpty()) item { EmptyHint(Mood.CURIOUS, "Your first note is one tap away.") }
        val rows = (listOf<Item?>(null) + notes).chunked(2)
        items(rows.size) { index ->
            Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                rows[index].forEach { note ->
                    Box(Modifier.weight(1f)) {
                        if (note == null) NewNoteCard { onOpen(workspace.newNote()) } else NoteCard(note) { onOpen(note) }
                    }
                }
                if (rows[index].size == 1) Spacer(Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun NoteCard(note: Item, onClick: () -> Unit) {
    val t = LocalTokens.current
    Box(
        Modifier.fillMaxWidth().height(196.dp).clip(RoundedCornerShape(24.dp))
            .background(noteColor(note.color, note.id)).clickable(onClick = onClick).padding(18.dp),
    ) {
        Column(Modifier.padding(end = if (note.favorite) 30.dp else 0.dp)) {
            Text(note.displayTitle, style = Type.card, color = NoteInk, maxLines = 3)
            if (note.content.isNotBlank()) {
                Spacer(Modifier.height(6.dp))
                Text(note.content.replace(Regex("\\s+"), " ").take(160), style = Type.small,
                    color = NoteInk.copy(alpha = .65f), maxLines = 3)
            }
        }
        if (note.favorite) {
            Box(Modifier.align(Alignment.TopEnd).size(30.dp).clip(CircleShape).background(NoteInk), contentAlignment = Alignment.Center) {
                androidx.compose.material3.Icon(TIcons.Star, null, tint = t.gold, modifier = Modifier.size(16.dp))
            }
        }
        Text(app.totem.data.Clock.localDay(note.updatedAt)?.let { "${it.month.name.take(3).lowercase().replaceFirstChar(Char::uppercase)} ${it.dayOfMonth}" } ?: "",
            style = Type.small, color = NoteInk.copy(alpha = .75f), modifier = Modifier.align(Alignment.BottomStart))
        Box(Modifier.align(Alignment.BottomEnd).size(38.dp).clip(CircleShape).background(NoteInk), contentAlignment = Alignment.Center) {
            androidx.compose.material3.Icon(TIcons.Edit, null, tint = androidx.compose.ui.graphics.Color.White, modifier = Modifier.size(17.dp))
        }
    }
}

@Composable
private fun NewNoteCard(onClick: () -> Unit) {
    val t = LocalTokens.current
    Column(
        Modifier.fillMaxWidth().height(196.dp).clip(RoundedCornerShape(24.dp))
            .border(2.dp, t.borderStrong, RoundedCornerShape(24.dp)).clickable(onClick = onClick),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
    ) {
        Box(Modifier.size(52.dp).clip(CircleShape).background(t.ink), contentAlignment = Alignment.Center) {
            androidx.compose.material3.Icon(TIcons.Plus, null, tint = t.onInk, modifier = Modifier.size(24.dp))
        }
        Spacer(Modifier.height(10.dp))
        Text("New note", style = Type.small, color = t.text2)
    }
}

