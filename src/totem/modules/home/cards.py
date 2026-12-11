"""Home cards: greeting, today's tasks, focus timer, scratchpad.

Deliberately few. Each card answers one question: what's going on, what do I
do now, how do I stay on it, where do I put this thought.
"""

from __future__ import annotations

import math
import random
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QBoxLayout, QComboBox, QFrame, QLineEdit, QPlainTextEdit, QSizePolicy, QVBoxLayout, QWidget

from totem.core.context import AppContext
from totem.core.dto import DashboardSnapshot, TaskSummary
from totem.core.timeutil import local_today
from totem.modules.home.nudges import TIPS, Nudge
from totem.ui.components.basics import Button, IconLabel, clear_layout, hbox, label, vbox, wrap
from totem.ui.components.flow import FlowLayout
from totem.ui.components.rows import TaskRow
from totem.ui.doodles.mascot import Mood
from totem.ui.doodles.widgets import MascotWidget
from totem.ui.focus import FocusController, FocusState
from totem.ui.theme import manager, tokens


def greeting(now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    if hour < 5:
        return "Still up"
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


class Card(QFrame):
    """Panel with a display-font title, an optional right-side widget and a body."""

    def __init__(self, title: str, icon: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.title = label(title, "h3")
        self.header = hbox(spacing=8, margins=(16, 14, 14, 4))
        if icon:
            self.header.addWidget(IconLabel(icon, 15, "text_secondary"))
        self.header.addWidget(self.title)
        self.header.addStretch(1)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(16, 6, 16, 14)
        self.body.setSpacing(6)
        root = vbox(spacing=0)
        root.addLayout(self.header)
        root.addLayout(self.body)
        self.setLayout(root)


# -- Hero ----------------------------------------------------------------------
class SpeechBubble(QFrame):
    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Bubble")
        self.text = label("", "hand")
        # Never let the sentence set a minimum width: it's elided to fit instead.
        self.text.setMinimumWidth(1)
        self._full = ""
        self.setLayout(hbox(self.text, margins=(14, 2, 16, 4)))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(60)

    def say(self, text: str, max_width: int) -> None:
        self._full = text
        self.setToolTip("")
        fm = self.text.fontMetrics()
        avail = max(120, max_width - 34)
        shown = fm.elidedText(text, Qt.TextElideMode.ElideRight, avail)
        self.text.setText(shown)
        if shown != text:
            self.setToolTip(text)

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class HeroCard(QFrame):
    """Tot + what it has to say, the greeting, and a few clickable status chips."""

    navigate = Signal(str)
    edit_profile = Signal()

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Hero")
        self._nudge: Nudge | None = None
        self._tip = random.randrange(len(TIPS))
        self._showing_tip = False
        self._message = ("", Mood.CALM)

        self.tot = MascotWidget(Mood.WAVE, 96)
        self.tot.clicked.connect(self._next_tip)
        self.tot.setToolTip("Poke me for a tip")
        self.bubble = SpeechBubble()
        self.bubble.clicked.connect(self._bubble_clicked)
        self.greeting = label("", "hero", wrap=True)  # wraps instead of forcing width
        self.date = label("", "muted")
        self.make_avatar = Button("Make your avatar →", "link", on_click=self.edit_profile.emit)
        self.chips_host = QWidget()
        self.chips = FlowLayout(self.chips_host, spacing=6)

        text_col = vbox(hbox(self.bubble, None), 4, self.greeting, hbox(self.date, self.make_avatar, None, spacing=8),
                        6, self.chips_host, spacing=2)
        self.layout_ = hbox(self.tot, text_col, spacing=18, margins=(20, 14, 20, 16))
        self.layout_.setAlignment(self.tot, Qt.AlignmentFlag.AlignBottom)
        self.layout_.setStretch(1, 1)
        self.setLayout(self.layout_)

    def update_from(self, snap: DashboardSnapshot, nudge: Nudge, streak: int) -> None:
        name = self.ctx.settings.current.profile.name.strip()
        self.greeting.setText(f"{greeting()}, {name}" if name else greeting())
        self.date.setText(datetime.now().strftime("%A, %B %-d"))
        self.make_avatar.setVisible(not self.ctx.settings.current.profile.avatar)
        self._nudge = nudge
        if not self._showing_tip:
            self._say(nudge.text, nudge.mood)

        while self.chips.count():
            item = self.chips.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        s = snap.stats
        chips: list[tuple[str, str, str]] = []
        if s.overdue:
            chips.append((f"{s.overdue} overdue", "tasks", "pill-danger"))
        if s.due_today:
            chips.append((f"{s.due_today} due today", "tasks", "pill"))
        if s.inbox_count:
            chips.append((f"{s.inbox_count} in inbox", "inbox", "pill"))
        if snap.done_today:
            chips.append((f"✓ {snap.done_today} done today", "tasks", "pill"))
        if streak:
            chips.append((f"{streak}-day streak", "tasks", "pill-gold"))
        for text, module, variant in chips:
            self.chips.addWidget(Button(text, variant, on_click=lambda m=module: self.navigate.emit(m)))
        self.chips_host.setVisible(bool(chips))

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        self.tot.setVisible(self.width() >= 520)  # portrait: give the text the room
        self._say(*self._message)

    def _say(self, text: str, mood: Mood) -> None:
        self._message = (text, mood)
        width = self.width() - (150 if self.tot.isVisible() else 40)
        self.bubble.say(text, width)
        self.tot.set_mood(mood)

    def _next_tip(self) -> None:
        self._showing_tip = True
        self._tip = (self._tip + 1) % len(TIPS)
        self._say("Tip: " + TIPS[self._tip], Mood.CURIOUS)
        QTimer.singleShot(9000, self._back_to_nudge)

    def _back_to_nudge(self) -> None:
        self._showing_tip = False
        if self._nudge:
            self._say(self._nudge.text, self._nudge.mood)

    def _bubble_clicked(self) -> None:
        if self._nudge and self._nudge.action and not self._showing_tip:
            self.navigate.emit(self._nudge.action)
        else:
            self._next_tip()


# -- Tasks: today + next up ----------------------------------------------------------
class TodayCard(Card):
    """What to do now: today's and overdue tasks, then the next few upcoming."""

    NEXT_LIMIT = 5

    def __init__(self, ctx: AppContext, shell, parent: QWidget | None = None) -> None:  # noqa: ANN001
        super().__init__("Today", "calendar", parent)
        self.ctx, self.shell = ctx, shell
        self.count = label("", "faint")
        self.header.addWidget(self.count)
        self.header.addWidget(Button("All tasks", "link", on_click=lambda: shell.navigate("tasks")))
        self.add = QLineEdit()
        self.add.setPlaceholderText("+ Add a task for today   (Enter)")
        self.add.setProperty("variant", "bare")
        self.add.returnPressed.connect(self._add)
        self.body.addWidget(wrap(hbox(self.add, margins=(10, 4, 10, 6))))
        self.rows = QVBoxLayout()
        self.rows.setSpacing(0)
        self.body.addLayout(self.rows)

    def refresh(self, today: list[TaskSummary], upcoming: list[TaskSummary]) -> None:
        clear_layout(self.rows)
        today_ids = {t.id for t in today}
        upcoming = [t for t in upcoming if t.id not in today_ids][: self.NEXT_LIMIT]
        self.count.setText(f"{len(today)} to go" if today else "")
        if today:
            for task in today:
                self.rows.addWidget(self._row(task))
        else:
            tot = MascotWidget(Mood.HAPPY, 36, body=False)
            self.rows.addWidget(wrap(hbox(tot, label("Nothing due today. Pick something from Next up.", "caption",
                                                     wrap=True), spacing=12, margins=(6, 4, 6, 6))))
        if upcoming:
            heading = label("Next up", "section")
            heading.setContentsMargins(10, 12, 0, 4)
            self.rows.addWidget(heading)
            for task in upcoming:
                self.rows.addWidget(self._row(task))

    def _row(self, task: TaskSummary) -> TaskRow:
        row = TaskRow(task)
        row.toggle_requested.connect(self._toggle)
        row.activated.connect(lambda t=task: self._open(t.id))
        row.context_requested.connect(lambda pos, t=task, r=row: self._menu(t, r, pos))
        return row

    def _menu(self, task: TaskSummary, row: QWidget, pos) -> None:  # noqa: ANN001
        from totem.modules.tasks.menu import task_menu

        task_menu(self.ctx, self.shell, task, row).exec(pos)

    def _add(self) -> None:
        title = self.add.text().strip()
        if title:
            from totem.core.services import parse_capture

            parsed = parse_capture(title)
            self.ctx.tasks.create(parsed.title or title, due_date=parsed.due_date or local_today(),
                                  priority=parsed.priority, tags=parsed.tags)
            self.add.clear()

    def _toggle(self, task_id: str) -> None:
        task = self.ctx.tasks.toggle_done(task_id)
        if task.is_done:
            self.shell.toast(f"Nice! “{task.display_title}” done")

    def _open(self, item_id: str) -> None:
        item = self.ctx.workspace.get(item_id)
        if item:
            self.shell.open_item(item)


# -- Focus -----------------------------------------------------------------------
class FocusRing(QWidget):
    def __init__(self, focus: FocusController, size: int = 112, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.focus = focus
        self.setFixedSize(size, size)
        focus.ticked.connect(self.update)
        focus.state_changed.connect(lambda _s: self.update())
        manager().changed.connect(self.update)

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = self.width()
        rect = QRectF(7, 7, size - 14, size - 14)
        radius = rect.width() / 2
        painter.setPen(QPen(QColor(p.bg_active), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(rect)
        progress = self.focus.progress
        if progress > 0:
            color = QColor(p.accent if self.focus.state is FocusState.RUNNING else p.gold)
            painter.setPen(QPen(color, 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(rect, 90 * 16, -int(progress * 360 * 16))
            # A little sprout riding the tip of the arc.
            angle = math.radians(90 - progress * 360)
            cx = rect.center().x() + radius * math.cos(angle)
            cy = rect.center().y() - radius * math.sin(angle)
            painter.setPen(QPen(QColor(p.doodle_ink), 2))
            painter.setBrush(QColor(p.doodle_paper))
            painter.drawEllipse(QPointF(cx, cy), 6, 6)
        font = QFont(painter.font())
        font.setFamily("Bricolage Grotesque")
        font.setPixelSize(int(size * 0.24))
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(p.text))
        painter.drawText(QRectF(0, size * 0.26, size, size * 0.34), Qt.AlignmentFlag.AlignCenter, self.focus.fmt(self.focus.remaining))
        small = QFont(painter.font())
        small.setFamily(QFont().family())
        small.setPixelSize(10)
        small.setWeight(QFont.Weight.Medium)
        painter.setFont(small)
        painter.setPen(QColor(p.text_tertiary))
        state = {FocusState.RUNNING: "focusing", FocusState.PAUSED: "paused"}.get(self.focus.state, "ready")
        painter.drawText(QRectF(0, size * 0.6, size, 14), Qt.AlignmentFlag.AlignCenter, state.upper())




class FocusCard(Card):
    PRESETS = (15, 25, 50)

    def __init__(self, ctx: AppContext, focus: FocusController, parent: QWidget | None = None) -> None:
        super().__init__("Focus", "clock", parent)
        self.ctx, self.focus = ctx, focus
        self.today_label = label("", "faint")
        self.header.addWidget(self.today_label)

        self.ring = FocusRing(focus, 112)
        self.presets = [Button(f"{m}m", "pill") for m in self.PRESETS]
        for btn, minutes in zip(self.presets, self.PRESETS):
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, m=minutes: self._preset(m))
        self.task_box = QComboBox()
        self.task_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.task_box.setMinimumContentsLength(8)
        self.task_box.currentIndexChanged.connect(self._task_chosen)
        self.start_btn = Button("Start", "primary", on_click=focus.toggle)
        self.stop_btn = Button("Stop", "ghost", on_click=focus.stop)

        controls = vbox(hbox(*self.presets, None, spacing=4), self.task_box,
                        hbox(self.start_btn, self.stop_btn, None, spacing=6), spacing=8)
        controls.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.split = hbox(self.ring, controls, spacing=14)
        self.body.addLayout(self.split)

        focus.state_changed.connect(lambda _s: self._sync())
        focus.ticked.connect(self._sync_presets)
        self._sync()

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        # Very narrow: ring on top, controls underneath.
        direction = QBoxLayout.Direction.TopToBottom if self.width() < 340 else QBoxLayout.Direction.LeftToRight
        if self.split.direction() != direction:
            self.split.setDirection(direction)

    def refresh(self, tasks: list[TaskSummary]) -> None:
        summary = self.ctx.focus.summary_for()
        self.today_label.setText(f"{summary.minutes} min today" if summary.sessions else "")
        self.task_box.blockSignals(True)
        self.task_box.clear()
        self.task_box.addItem("Pick a task…", None)
        for t in tasks[:30]:
            self.task_box.addItem(t.display_title, (t.id, t.display_title))
        index = next((i for i in range(self.task_box.count())
                      if (self.task_box.itemData(i) or (None,))[0] == self.focus.task_id), 0)
        self.task_box.setCurrentIndex(index)
        self.task_box.blockSignals(False)

    def _task_chosen(self, index: int) -> None:
        data = self.task_box.itemData(index)
        self.focus.set_task(*(data if data else (None, "")))

    def _preset(self, minutes: int) -> None:
        self.focus.set_minutes(minutes)
        self._sync_presets()

    def _sync_presets(self) -> None:
        for btn, minutes in zip(self.presets, self.PRESETS):
            btn.setChecked(self.focus.total == minutes * 60)

    def _sync(self) -> None:
        state = self.focus.state
        self.start_btn.setText({FocusState.RUNNING: "Pause", FocusState.PAUSED: "Resume"}.get(state, "Start focus"))
        self.stop_btn.setVisible(state is not FocusState.IDLE)
        for btn in self.presets:
            btn.setEnabled(state is FocusState.IDLE)
        self._sync_presets()


# -- Scratchpad ---------------------------------------------------------------------
class ScratchpadCard(Card):
    """Always-there plain text pad. Debounced autosave; searchable."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__("Scratchpad", "edit", parent)
        self.ctx = ctx
        self.status = label("", "faint")
        self.header.addWidget(self.status)
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("Scratch")
        self.editor.setPlaceholderText("Phone numbers, half-thoughts, the thing you’ll forget in 5 minutes…")
        self.editor.setMinimumHeight(120)
        self.editor.setTabChangesFocus(True)
        self.body.addWidget(self.editor)
        self._item_id: str | None = None
        self._save_timer = QTimer(self, singleShot=True, interval=700)
        self._save_timer.timeout.connect(self.save)
        self.editor.textChanged.connect(self._edited)
        self._loading = False

    def load(self) -> None:
        if self._item_id is not None:
            return
        item = self.ctx.workspace.scratchpad()
        self._item_id = item.id
        self._loading = True
        self.editor.setPlainText(self.ctx.workspace.content(item.id))
        self._loading = False
        self.status.setText("")

    def _edited(self) -> None:
        if self._loading:
            return
        self.status.setText("Editing…")
        self._save_timer.start()

    def save(self) -> None:
        if self._item_id is None or not self._save_timer.isActive() and self.status.text() != "Editing…":
            return
        self._save_timer.stop()
        self.ctx.workspace.set_content(self._item_id, self.editor.toPlainText())
        self.status.setText("Saved")
