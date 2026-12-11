"""Home: what's going on, what to do now, and a place to think.

Kept intentionally small: greeting, capture, today's tasks, focus timer,
scratchpad and recent notes. Wide windows get two columns; narrow or
portrait windows stack everything in one.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from totem.core.dto import ItemSummary
from totem.core.events import ItemsChanged
from totem.core.services import FOCUS_KIND
from totem.modules.home.cards import FocusCard, HeroCard, ScratchpadCard, TodayCard, greeting
from totem.modules.home.nudges import Nudge, nudge_for
from totem.ui.doodles.mascot import Mood
from totem.ui.components.capture import CONFIRMATIONS, CaptureBar
from totem.ui.components.page_header import scrolling_column
from totem.ui.components.panel import Panel
from totem.ui.components.rows import ItemRow
from totem.ui.focus import FocusState
from totem.ui.pages.base import Page

__all__ = ["HomePage", "greeting"]

TWO_COLUMN_MIN_WIDTH = 820


class ResponsiveColumns(QWidget):
    """Two independent columns when wide; one stack (in ``narrow_order``) when narrow.

    Columns are separate vertical stacks so a tall card on one side never
    stretches its neighbour.
    """

    def __init__(self, main: list[QWidget], side: list[QWidget], narrow_order: list[QWidget],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.main, self.side, self.narrow_order = main, side, narrow_order
        self.left, self.right = QVBoxLayout(), QVBoxLayout()
        for col in (self.left, self.right):
            col.setSpacing(16)
            col.setContentsMargins(0, 0, 0, 0)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(16)
        self.row.addLayout(self.left, 3)
        self.row.addLayout(self.right, 2)
        self.wide: bool | None = None
        self._relayout(True)

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        self._relayout(self.width() >= TWO_COLUMN_MIN_WIDTH)

    def _relayout(self, wide: bool) -> None:
        if wide == self.wide:
            return
        self.wide = wide
        for col in (self.left, self.right):
            while col.count():
                col.takeAt(0)
        if wide:
            for w in self.main:
                self.left.addWidget(w)
            for w in self.side:
                self.right.addWidget(w)
            self.right.addStretch(1)
        else:
            for w in self.narrow_order:
                self.left.addWidget(w)
        self.left.addStretch(1)
        self.row.setStretch(1, 2 if wide else 0)


class HomePage(Page):
    title = "Home"
    watch_kinds = ("note", "task", "project", "journal", "capture", FOCUS_KIND)

    def __init__(self, ctx, shell, parent=None) -> None:  # noqa: ANN001
        super().__init__(ctx, shell, parent)
        _, body = scrolling_column(self)
        body.setSpacing(16)
        self.focus = shell.focus

        self.hero = HeroCard(ctx)
        self.hero.navigate.connect(shell.navigate)
        self.hero.edit_profile.connect(shell.edit_profile)
        body.addWidget(self.hero)

        self.capture = CaptureBar(ctx, target="task")
        self.capture.captured.connect(lambda t, _c: shell.toast(CONFIRMATIONS[t]))
        body.addWidget(self.capture)

        self.today_card = TodayCard(ctx, shell)
        self.focus_card = FocusCard(ctx, self.focus)
        self.scratch_card = ScratchpadCard(ctx)
        self.notes_panel = Panel("Recent notes", icon="note", action_text="All notes",
                                 on_action=lambda: shell.navigate("notes"),
                                 empty_text="Notes you write show up here. Ctrl+N starts one.",
                                 empty_mood="curious")
        self.columns = ResponsiveColumns(
            main=[self.today_card, self.notes_panel],
            side=[self.focus_card, self.scratch_card],
            narrow_order=[self.today_card, self.focus_card, self.scratch_card, self.notes_panel],
        )
        body.addWidget(self.columns)
        body.addStretch(1)

        shell.buddy.messages_changed.connect(self.schedule_refresh)
        ctx.settings.subscribe(lambda _s: self.schedule_refresh())
        self.focus.state_changed.connect(lambda _s: self.schedule_refresh())

    def refresh(self) -> None:
        snap = self.ctx.dashboard.snapshot()
        streak = self.ctx.activity.snapshot(weeks=8).streak
        nudge = nudge_for(
            snap.stats,
            hour=datetime.now().hour,
            streak=streak,
            done_today=snap.done_today,
            focusing=self.focus.state is FocusState.RUNNING,
        )
        buddy = self.shell.buddy
        if buddy.proactive and buddy.messages and self.focus.state is not FocusState.RUNNING:
            first = buddy.messages[0]
            nudge = Nudge(Mood(first.mood), first.text, first.action)
        self.hero.update_from(snap, nudge, streak)
        self.today_card.refresh(snap.today_tasks, snap.upcoming_tasks)
        self.focus_card.refresh(self.ctx.tasks.open_tasks(limit=30))
        self.scratch_card.load()
        self.notes_panel.set_rows([self._item_row(i) for i in snap.recent_notes[:5]])

    def focus_primary(self) -> None:
        self.capture.input.setFocus()

    def _on_items_changed(self, event: ItemsChanged) -> None:
        if event.kinds == frozenset({"scratch"}):
            return  # the scratchpad saving itself must not rebuild the page
        super()._on_items_changed(event)

    def _item_row(self, item: ItemSummary) -> ItemRow:
        row = ItemRow(item)
        row.activated.connect(lambda: self.shell.open_item(item))
        return row
