"""Focus timer state machine, owned by the main window.

Lives outside any page so a session keeps running while you navigate; the
Home card and the sidebar indicator both observe it. Time is measured with
a monotonic clock, so timer drift or a busy UI thread never skews sessions.
"""

from __future__ import annotations

import time
from enum import StrEnum

from PySide6.QtCore import QObject, QTimer, Signal

from totem.core.context import AppContext


class FocusState(StrEnum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"


class FocusController(QObject):
    ticked = Signal()  # remaining time changed
    state_changed = Signal(str)
    finished = Signal(int)  # completed session length in minutes

    def __init__(self, ctx: AppContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.state = FocusState.IDLE
        self.total = ctx.settings.current.focus.minutes * 60
        self.task_id: str | None = None
        self.task_title: str = ""
        self._elapsed_before = 0.0  # seconds banked across pauses
        self._started: float | None = None
        self._timer = QTimer(self, interval=250)
        self._timer.timeout.connect(self._tick)

    # -- queries -------------------------------------------------------------
    @property
    def elapsed(self) -> float:
        running = time.monotonic() - self._started if self._started is not None else 0.0
        return self._elapsed_before + running

    @property
    def remaining(self) -> int:
        return max(0, round(self.total - self.elapsed))

    @property
    def progress(self) -> float:
        return min(1.0, self.elapsed / self.total) if self.total else 0.0

    @staticmethod
    def fmt(seconds: int) -> str:
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    # -- commands --------------------------------------------------------------
    def set_minutes(self, minutes: int) -> None:
        if self.state is not FocusState.IDLE:
            return
        self.total = minutes * 60
        with self.ctx.settings.edit() as s:
            s.focus.minutes = minutes
        self.ticked.emit()

    def set_task(self, task_id: str | None, title: str = "") -> None:
        self.task_id, self.task_title = task_id, title
        self.ticked.emit()

    def start(self) -> None:
        if self.state is FocusState.RUNNING:
            return
        self._started = time.monotonic()
        self._timer.start()
        self._set_state(FocusState.RUNNING)

    def pause(self) -> None:
        if self.state is not FocusState.RUNNING:
            return
        self._elapsed_before = self.elapsed
        self._started = None
        self._timer.stop()
        self._set_state(FocusState.PAUSED)

    def toggle(self) -> None:
        self.pause() if self.state is FocusState.RUNNING else self.start()

    def stop(self) -> None:
        """Stop early; time already spent still counts if it's over a minute."""
        if self.state is FocusState.IDLE:
            return
        self.ctx.focus.log(int(self.elapsed), planned_seconds=self.total, completed=False, task_id=self.task_id)
        self._reset()

    def _tick(self) -> None:
        if self.elapsed >= self.total:
            minutes = self.total // 60
            self.ctx.focus.log(self.total, planned_seconds=self.total, completed=True, task_id=self.task_id)
            self._reset()
            self.finished.emit(minutes)
            return
        self.ticked.emit()

    def _reset(self) -> None:
        self._timer.stop()
        self._elapsed_before = 0.0
        self._started = None
        self._set_state(FocusState.IDLE)
        self.ticked.emit()

    def _set_state(self, state: FocusState) -> None:
        self.state = state
        self.state_changed.emit(state.value)
