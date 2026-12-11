package app.totem.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.calculateEndPadding
import androidx.compose.foundation.layout.calculateStartPadding
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import app.totem.FocusTimer
import app.totem.data.Item
import app.totem.data.Workspace
import app.totem.sync.SyncManager
import app.totem.sync.SyncStatus
import kotlinx.coroutines.launch

private data class Tab(val key: String, val label: String, val icon: ImageVector)

private val TABS = listOf(
    Tab("today", "Today", TIcons.Home), Tab("tasks", "Tasks", TIcons.Tasks),
    Tab("notes", "Notes", TIcons.Note), Tab("focus", "Focus", TIcons.Clock),
)

@Composable
fun TotemApp(workspace: Workspace, sync: SyncManager, timer: FocusTimer, themeMode: String, onThemeMode: (String) -> Unit) {
    val snapshot by workspace.state.collectAsState()
    val syncStatus by sync.status.collectAsState()
    val focus by timer.state.collectAsState()
    var screen by rememberSaveable { mutableStateOf("today") }
    var editing by rememberSaveable { mutableStateOf<String?>(null) }
    var capture by remember { mutableStateOf(false) }
    var settings by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    TotemTheme(themeMode) {
        val t = LocalTokens.current
        val open: (Item) -> Unit = { item ->
            if (item.kind == "task") screen = "tasks" else editing = item.id
        }
        val focusOn: (Item?) -> Unit = { item ->
            item?.let { timer.setTask(it.id, it.displayTitle) }
            screen = "focus"
        }
        BackHandler(enabled = screen != "today" && editing == null) { screen = "today" }

        Box(Modifier.fillMaxSize().background(t.bg)) {
            val insets = WindowInsets.safeDrawing.asPaddingValues()
            val dir = LocalLayoutDirection.current
            val padding = PaddingValues(
                start = insets.calculateStartPadding(dir) + 20.dp, end = insets.calculateEndPadding(dir) + 20.dp,
                top = insets.calculateTopPadding() + 12.dp, bottom = insets.calculateBottomPadding() + 110.dp,
            )
            AnimatedContent(screen, transitionSpec = {
                (fadeIn() + slideInVertically { it / 24 }) togetherWith fadeOut()
            }, label = "screen") { current ->
                when (current) {
                    "tasks" -> TasksScreen(snapshot, workspace, { focusOn(it) }, padding)
                    "notes" -> NotesScreen(snapshot, workspace, open, padding)
                    "focus" -> FocusScreen(snapshot, timer, focus, padding)
                    "inbox" -> InboxScreen(snapshot, workspace, padding)
                    else -> TodayScreen(snapshot, workspace, syncStatus, focus, { screen = it }, open, focusOn,
                        { settings = true }, padding)
                }
            }
            NavBar(screen, Modifier.align(Alignment.BottomCenter), onSelect = { screen = it }, onAdd = { capture = true })

            editing?.let { id ->
                val item = snapshot.byId(id)
                if (item == null) editing = null else ItemEditor(item, workspace) { editing = null }
            }
        }
        if (capture) CaptureSheet(screen, workspace, onDone = { created ->
            capture = false
            if (created?.kind == "note") editing = created.id
        }) { capture = false }
        if (settings) SettingsSheet(snapshot.profile.name, syncStatus, themeMode, onThemeMode,
            onName = { workspace.updateProfile(it) },
            onSync = { scope.launch { sync.syncNow() } }) { settings = false }
    }
}

@Composable
private fun NavBar(current: String, modifier: Modifier, onSelect: (String) -> Unit, onAdd: () -> Unit) {
    val t = LocalTokens.current
    Row(
        modifier
            .navigationBarsPadding()
            .padding(bottom = 14.dp)
            .shadow(18.dp, CircleShape, clip = false)
            .clip(CircleShape)
            .background(t.ink)
            .padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        TABS.forEachIndexed { index, tab ->
            if (index == 2) {
                Box(Modifier.size(52.dp).clip(CircleShape).background(t.gold).clickable(onClick = onAdd),
                    contentAlignment = Alignment.Center) {
                    Icon(TIcons.Plus, "Add", tint = androidx.compose.ui.graphics.Color(0xFF171614), modifier = Modifier.size(24.dp))
                }
            }
            val on = tab.key == current
            Row(
                Modifier.clip(CircleShape).background(if (on) t.onInk else t.ink).clickable { onSelect(tab.key) }
                    .padding(horizontal = if (on) 14.dp else 12.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(tab.icon, tab.label, tint = if (on) t.ink else t.onInk.copy(alpha = .75f), modifier = Modifier.size(20.dp))
                if (on) {
                    Spacer(Modifier.width(6.dp))
                    Text(tab.label, style = Type.small, color = t.ink)
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CaptureSheet(screen: String, workspace: Workspace, onDone: (Item?) -> Unit, onDismiss: () -> Unit) {
    val t = LocalTokens.current
    var kind by remember { mutableStateOf(if (screen == "notes") "note" else if (screen == "inbox") "inbox" else "task") }
    var text by remember { mutableStateOf("") }
    val focus = remember { FocusRequester() }
    LaunchedEffect(Unit) { focus.requestFocus() }
    fun submit() {
        val created = when (kind) {
            "note" -> workspace.newNote(text)
            "inbox" -> workspace.capture(text)
            else -> workspace.newTask(text)
        }
        if (created != null || kind == "note") onDone(created)
    }
    ModalBottomSheet(onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = t.surface) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 22.dp).padding(bottom = 28.dp)) {
            Segments(listOf("task" to "Task", "note" to "Note", "inbox" to "Inbox"), kind) { kind = it }
            Spacer(Modifier.height(18.dp))
            Box {
                if (text.isEmpty()) Text(when (kind) {
                    "note" -> "Note title…"; "inbox" -> "Capture a thought…"; else -> "What needs doing?"
                }, style = Type.hero.copy(color = t.text3))
                BasicTextField(text, { text = it }, textStyle = Type.hero.copy(color = t.text), cursorBrush = SolidColor(t.text),
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { submit() }),
                    modifier = Modifier.fillMaxWidth().focusRequester(focus))
            }
            if (kind == "task") {
                Spacer(Modifier.height(12.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("@today", "@tomorrow", "!high", "#home").forEach { token ->
                        Chip(token) { text = (text.trimEnd() + " " + token + " ").trimStart() }
                    }
                }
            }
            Spacer(Modifier.height(20.dp))
            InkButton("Save", Modifier.align(Alignment.End), TIcons.Check) { submit() }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SettingsSheet(
    name: String, status: SyncStatus, themeMode: String, onThemeMode: (String) -> Unit,
    onName: (String) -> Unit, onSync: () -> Unit, onDismiss: () -> Unit,
) {
    val t = LocalTokens.current
    var draft by remember { mutableStateOf(name) }
    ModalBottomSheet({ if (draft != name) onName(draft); onDismiss() }, containerColor = t.surface) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 22.dp).padding(bottom = 30.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Tot(Mood.WAVE, 70.dp)
                Spacer(Modifier.width(14.dp))
                Column {
                    Text("TOTEM", style = Type.title, color = t.text)
                    Text("Your workspace, on your laptop and in your pocket.", style = Type.small, color = t.text2)
                }
            }
            SectionLabel("Your name")
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(t.hover).padding(14.dp)) {
                if (draft.isEmpty()) Text("What should Tot call you?", style = Type.body, color = t.text3)
                BasicTextField(draft, { draft = it.take(60) }, singleLine = true, textStyle = Type.body.copy(color = t.text),
                    cursorBrush = SolidColor(t.text), modifier = Modifier.fillMaxWidth())
            }
            SectionLabel("Theme")
            Segments(listOf("system" to "System", "light" to "Paper", "dark" to "Ink"), themeMode, onThemeMode)
            SectionLabel("Sync with your laptop")
            Text(when (status) {
                is SyncStatus.Synced -> "Synced with ${status.laptop.ifEmpty { "your laptop" }} at " +
                    java.text.DateFormat.getTimeInstance(java.text.DateFormat.SHORT).format(java.util.Date(status.at))
                SyncStatus.Syncing -> "Syncing…"
                is SyncStatus.Offline -> status.message
                SyncStatus.Idle -> "Not synced yet"
            }, style = Type.body, color = t.text2)
            if (status is SyncStatus.Offline && status.needsPenger) {
                Text("TOTEM syncs through Penger, privately over your own Wi-Fi. Install Penger, pair it with the laptop, " +
                    "and TOTEM on the laptop shows up here automatically.", style = Type.small, color = t.text3)
            }
            InkButton("Sync now", icon = TIcons.Sync, onClick = onSync)
        }
    }
}
