package app.totem.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import app.totem.data.Clock
import app.totem.data.Item
import app.totem.data.Snapshot
import app.totem.data.Workspace
import java.time.LocalDate
import java.time.format.TextStyle as JTextStyle
import java.util.Locale

@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(text.uppercase(), style = Type.tiny, color = LocalTokens.current.text3, modifier = modifier)
}

/** White (or charcoal) rounded card with a hairline border. */
@Composable
fun Panel(modifier: Modifier = Modifier, padding: PaddingValues = PaddingValues(16.dp), content: @Composable ColumnScope.() -> Unit) {
    val t = LocalTokens.current
    Column(
        modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(22.dp))
            .background(t.surface)
            .border(1.dp, t.border, RoundedCornerShape(22.dp))
            .padding(padding),
        content = content,
    )
}

@Composable
fun Chip(text: String, modifier: Modifier = Modifier, tone: String = "plain", onClick: () -> Unit = {}) {
    val t = LocalTokens.current
    val (bg, fg, edge) = when (tone) {
        "gold" -> Triple(t.goldMuted, t.text, t.gold)
        "danger" -> Triple(t.surface, t.danger, t.borderStrong)
        "ink" -> Triple(t.ink, t.onInk, t.ink)
        else -> Triple(t.surface, t.text2, t.borderStrong)
    }
    Text(
        text, style = Type.small.copy(fontWeight = FontWeight.Medium), color = fg,
        modifier = modifier
            .clip(CircleShape)
            .background(bg)
            .border(1.dp, edge, CircleShape)
            .clickable(onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 6.dp),
    )
}

@Composable
fun InkButton(text: String, modifier: Modifier = Modifier, icon: ImageVector? = null, onClick: () -> Unit) {
    val t = LocalTokens.current
    Row(
        modifier
            .clip(CircleShape)
            .background(t.ink)
            .clickable(onClick = onClick)
            .padding(horizontal = 20.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        icon?.let { Icon(it, null, tint = t.onInk, modifier = Modifier.size(18.dp)) }
        Text(text, color = t.onInk, style = Type.body.copy(fontWeight = FontWeight.SemiBold))
    }
}

@Composable
fun RoundIcon(icon: ImageVector, description: String, modifier: Modifier = Modifier, size: Dp = 40.dp,
              filled: Boolean = false, onClick: () -> Unit) {
    val t = LocalTokens.current
    Box(
        modifier
            .size(size)
            .clip(CircleShape)
            .background(if (filled) t.ink else Color.Transparent)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Icon(icon, description, tint = if (filled) t.onInk else t.text2, modifier = Modifier.size(size * 0.5f))
    }
}

/** Round completion toggle, ring colored by priority; springs when ticked. */
@Composable
fun CheckCircle(done: Boolean, priority: Int, onToggle: () -> Unit) {
    val t = LocalTokens.current
    val haptics = LocalHapticFeedback.current
    val fill by animateColorAsState(if (done) t.accent else Color.Transparent, label = "check")
    val pop by animateFloatAsState(if (done) 1f else 0.92f, spring(dampingRatio = 0.4f), label = "pop")
    val ring = PriorityColors[priority] ?: t.text3
    Canvas(
        Modifier
            .size(26.dp)
            .scale(pop)
            .clip(CircleShape)
            .clickable {
                haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                onToggle()
            }
            .padding(3.dp),
    ) {
        val r = size.minDimension / 2
        drawCircle(fill, r)
        if (!done) drawCircle(ring, r - 1.dp.toPx(), style = Stroke(1.6.dp.toPx()))
        else {
            val w = size.width
            drawLine(t.onInk.takeIf { !t.dark } ?: Color(0xFF0C1A12), Offset(w * .30f, w * .52f), Offset(w * .45f, w * .66f), 2.dp.toPx(), StrokeCap.Round)
            drawLine(t.onInk.takeIf { !t.dark } ?: Color(0xFF0C1A12), Offset(w * .45f, w * .66f), Offset(w * .72f, w * .36f), 2.dp.toPx(), StrokeCap.Round)
        }
    }
}

fun dueLabel(due: LocalDate?, today: LocalDate = Clock.today()): String {
    due ?: return ""
    val delta = java.time.temporal.ChronoUnit.DAYS.between(today, due)
    return when {
        delta < -1 -> "${-delta}d overdue"
        delta == -1L -> "Yesterday"
        delta == 0L -> "Today"
        delta == 1L -> "Tomorrow"
        delta < 7 -> due.dayOfWeek.getDisplayName(JTextStyle.FULL, Locale.getDefault())
        else -> "${due.month.getDisplayName(JTextStyle.SHORT, Locale.getDefault())} ${due.dayOfMonth}"
    }
}

/** One task: check circle, title, project, due label. Long-press for quick actions. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
fun TaskRow(item: Item, snapshot: Snapshot, workspace: Workspace, onFocus: (Item) -> Unit, showProject: Boolean = true) {
    val t = LocalTokens.current
    val task = item.task ?: return
    var menu by remember { mutableStateOf(false) }
    Box {
        Row(
            Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(14.dp))
                .combinedClickable(onClick = { menu = true }, onLongClick = { menu = true })
                .padding(horizontal = 6.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            CheckCircle(task.isDone, task.priority) { workspace.toggleDone(item) }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    item.displayTitle, style = Type.body, maxLines = 2, overflow = TextOverflow.Ellipsis,
                    color = if (task.isDone) t.text3 else t.text,
                    textDecoration = if (task.isDone) TextDecoration.LineThrough else null,
                )
                val project = if (showProject) snapshot.projectTitle(task.projectId) else null
                if (project != null || item.tags.isNotEmpty()) {
                    Text(listOfNotNull(project, item.tags.joinToString(" ") { "#$it" }.ifEmpty { null }).joinToString("  ·  "),
                        style = Type.small, color = t.text3, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
            if (!task.isDone) {
                val label = dueLabel(task.due)
                if (label.isNotEmpty()) {
                    val delta = task.due?.let { java.time.temporal.ChronoUnit.DAYS.between(Clock.today(), it) } ?: 1
                    Text(label, style = Type.small, color = when {
                        delta < 0 -> t.danger; delta == 0L -> t.warning; else -> t.text3
                    })
                }
            }
        }
        TaskMenu(menu, { menu = false }, item, workspace, onFocus)
    }
}

@Composable
fun TaskMenu(open: Boolean, onDismiss: () -> Unit, item: Item, workspace: Workspace, onFocus: (Item) -> Unit) {
    val task = item.task ?: return
    val today = Clock.today()
    DropdownMenu(open, onDismiss) {
        DropdownMenuItem({ Text(if (task.isDone) "Mark not done" else "Mark done") }, {
            workspace.toggleDone(item); onDismiss()
        })
        if (!task.isDone) DropdownMenuItem({ Text("Focus on this") }, { onFocus(item); onDismiss() })
        HorizontalDivider()
        listOf("Today" to today, "Tomorrow" to today.plusDays(1),
            "Next week" to today.plusDays((8 - today.dayOfWeek.value).toLong()), "No date" to null).forEach { (label, day) ->
            DropdownMenuItem({ Text("Due: $label") }, {
                workspace.save(item.copy(task = task.copy(dueDate = day?.toString()))); onDismiss()
            })
        }
        HorizontalDivider()
        listOf(4 to "Urgent", 3 to "High", 2 to "Medium", 1 to "Low", 0 to "No priority").forEach { (value, label) ->
            DropdownMenuItem({ Text(if (task.priority == value) "✓ $label" else label) }, {
                workspace.save(item.copy(task = task.copy(priority = value))); onDismiss()
            })
        }
        HorizontalDivider()
        DropdownMenuItem({ Text("Delete") }, { workspace.delete(item); onDismiss() })
    }
}

/** A borderless single-line input that submits on Enter. */
@Composable
fun QuickAdd(placeholder: String, modifier: Modifier = Modifier, onSubmit: (String) -> Boolean) {
    val t = LocalTokens.current
    var text by remember { mutableStateOf("") }
    Row(
        modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(18.dp))
            .background(t.surface)
            .border(1.5.dp, t.border, RoundedCornerShape(18.dp))
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(TIcons.Plus, null, tint = t.text3, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(10.dp))
        Box(Modifier.weight(1f)) {
            if (text.isEmpty()) Text(placeholder, style = Type.body, color = t.text3, maxLines = 1, overflow = TextOverflow.Ellipsis)
            BasicTextField(
                text, { text = it }, singleLine = true,
                textStyle = Type.body.copy(color = t.text), cursorBrush = SolidColor(t.text),
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { if (onSubmit(text)) text = "" }),
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

@Composable
fun Title(text: String, modifier: Modifier = Modifier, style: TextStyle = Type.display) {
    Text(text, style = style, color = LocalTokens.current.text, modifier = modifier)
}
