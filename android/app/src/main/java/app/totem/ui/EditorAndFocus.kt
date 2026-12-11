package app.totem.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp
import app.totem.FocusState
import app.totem.FocusTimer
import app.totem.data.Item
import app.totem.data.Snapshot
import app.totem.data.Workspace
import kotlinx.coroutines.delay
import kotlin.math.cos
import kotlin.math.sin

/** Full-screen editor for a note, journal entry or anything with a body. Autosaves. */
@Composable
fun ItemEditor(item: Item, workspace: Workspace, onClose: () -> Unit) {
    val t = LocalTokens.current
    var title by remember(item.id) { mutableStateOf(item.title) }
    var body by remember(item.id) { mutableStateOf(item.content) }
    var color by remember(item.id) { mutableStateOf(item.color) }
    var favorite by remember(item.id) { mutableStateOf(item.favorite) }
    var dirty by remember { mutableStateOf(false) }
    val latest by rememberUpdatedState(item)

    fun persist() {
        if (!dirty) return
        workspace.save(latest.copy(title = title.trim(), content = body, favorite = favorite).withProperty("color", color))
        dirty = false
    }
    LaunchedEffect(title, body, color, favorite, dirty) { if (dirty) { delay(700); persist() } }
    DisposableEffect(item.id) { onDispose { persist() } }
    BackHandler { persist(); onClose() }

    val isNote = item.kind == "note"
    Column(Modifier.fillMaxSize().background(t.bg).statusBarsPadding().imePadding()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            RoundIcon(TIcons.Back, "Back") { persist(); onClose() }
            Spacer(Modifier.weight(1f))
            if (isNote) {
                NoteColors.forEach { (key, c) ->
                    val selected = noteColor(color, item.id) == c
                    Box(Modifier.size(30.dp).clip(CircleShape).clickable { color = key; dirty = true }.padding(5.dp)
                        .then(if (selected) Modifier.border(2.dp, t.doodleInk, CircleShape) else Modifier).padding(3.dp)
                        .clip(CircleShape).background(c))
                }
                RoundIcon(TIcons.Star, "Star", filled = favorite) { favorite = !favorite; dirty = true }
            }
            RoundIcon(TIcons.Trash, "Delete") { workspace.delete(latest); onClose() }
        }
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 22.dp)) {
            if (isNote) Box(Modifier.padding(top = 8.dp).size(56.dp, 8.dp).clip(CircleShape).background(noteColor(color, item.id)))
            Spacer(Modifier.height(12.dp))
            Box {
                if (title.isEmpty()) Text("Untitled", style = Type.hero, color = t.text3)
                BasicTextField(title, { title = it; dirty = true }, textStyle = Type.hero.copy(color = t.text),
                    cursorBrush = SolidColor(t.text), modifier = Modifier.fillMaxWidth())
            }
            Spacer(Modifier.height(16.dp))
            Box {
                if (body.isEmpty()) Text("Start writing…", style = Type.body, color = t.text3)
                BasicTextField(body, { body = it; dirty = true }, textStyle = Type.body.copy(color = t.text),
                    cursorBrush = SolidColor(t.text), modifier = Modifier.fillMaxWidth().padding(bottom = 200.dp))
            }
        }
    }
}

@Composable
fun FocusScreen(snapshot: Snapshot, timer: FocusTimer, focus: FocusState, contentPadding: PaddingValues) {
    val t = LocalTokens.current
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(focus.running) {
        while (focus.running) { now = System.currentTimeMillis(); timer.tick(); delay(250) }
        now = System.currentTimeMillis()
    }
    var picker by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().padding(contentPadding), horizontalAlignment = Alignment.CenterHorizontally) {
        Title("Focus", Modifier.fillMaxWidth())
        Text("${snapshot.focusMinutesToday()} min today  ·  ${snapshot.streak()}-day streak", style = Type.small,
            color = t.text3, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(28.dp))
        Box(contentAlignment = Alignment.Center) {
            val progress = focus.progress(now)
            Canvas(Modifier.size(270.dp)) {
                val stroke = 14.dp.toPx()
                val inset = stroke / 2 + 4.dp.toPx()
                val arcSize = Size(size.width - 2 * inset, size.height - 2 * inset)
                drawArc(t.active, 0f, 360f, false, Offset(inset, inset), arcSize, style = Stroke(stroke, cap = StrokeCap.Round))
                if (progress > 0f) {
                    drawArc(if (focus.running) t.accent else t.gold, -90f, progress * 360f, false, Offset(inset, inset), arcSize,
                        style = Stroke(stroke, cap = StrokeCap.Round))
                    val angle = Math.toRadians((progress * 360f - 90f).toDouble())
                    val r = arcSize.width / 2
                    val c = Offset(size.width / 2 + (r * cos(angle)).toFloat(), size.height / 2 + (r * sin(angle)).toFloat())
                    drawCircle(t.doodlePaper, 11.dp.toPx(), c)
                    drawCircle(t.doodleInk, 11.dp.toPx(), c, style = Stroke(2.5.dp.toPx()))
                }
            }
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                val left = focus.remaining(now)
                Text("%02d:%02d".format(left / 60, left % 60), style = Type.timer, color = t.text)
                SectionLabel(when { focus.running -> "focusing"; focus.paused -> "paused"; else -> "ready" })
            }
        }
        Spacer(Modifier.height(28.dp))
        if (focus.idle) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(15, 25, 50).forEach { m ->
                    Chip("${m}m", tone = if (focus.totalSec == m * 60) "ink" else "plain") { timer.setMinutes(m) }
                }
            }
            Spacer(Modifier.height(14.dp))
        }
        Box {
            Text(focus.taskTitle.ifEmpty { "What are you working on?" }, style = Type.body,
                color = if (focus.taskTitle.isEmpty()) t.text3 else t.text,
                modifier = Modifier.clip(RoundedCornerShape(16.dp)).border(1.dp, t.border, RoundedCornerShape(16.dp))
                    .clickable { picker = true }.padding(horizontal = 18.dp, vertical = 12.dp))
            DropdownMenu(picker, { picker = false }) {
                DropdownMenuItem({ Text("No task") }, { timer.setTask(null, ""); picker = false })
                snapshot.openTasks.take(25).forEach { task ->
                    DropdownMenuItem({ Text(task.displayTitle) }, { timer.setTask(task.id, task.displayTitle); picker = false })
                }
            }
        }
        Spacer(Modifier.height(22.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
            InkButton(when { focus.running -> "Pause"; focus.paused -> "Resume"; else -> "Start focus" },
                icon = if (focus.running) TIcons.Pause else TIcons.Play) { timer.toggle() }
            if (!focus.idle) Chip("Stop") { timer.stop() }
        }
    }
}

