"""Quick capture: inline bar (Home, Inbox) and global popup (Ctrl+N / Ctrl+Shift+N)."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QFrame, QLineEdit, QWidget

from totem.core.context import AppContext
from totem.core.services import CaptureTarget
from totem.ui.components.basics import Divider, IconLabel, Segmented, hbox, kbd, label, repolish, wrap
from totem.ui.components.overlay import Overlay

TARGETS = (("inbox", "Inbox"), ("task", "Task"), ("note", "Note"))
PLACEHOLDERS = {
    "inbox": "Capture a thought, link or idea…",
    "task": "Add a task…   e.g.  Renew passport @fri !high #admin",
    "note": "New note title…",
}
CONFIRMATIONS = {"inbox": "Added to Inbox", "task": "Task added", "note": "Note created"}


class CaptureBar(QFrame):
    """Inline one-line capture with a target selector. Enter saves."""

    captured = Signal(str, object)  # target, created summary

    def __init__(self, ctx: AppContext, *, target: str = "inbox", show_targets: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("CaptureBar")
        self.input = QLineEdit()
        self.input.setProperty("variant", "bare")
        self.input.installEventFilter(self)
        self.input.returnPressed.connect(self.submit)
        self.targets = Segmented(TARGETS, target)
        self.targets.changed.connect(self._on_target)
        self.targets.setVisible(show_targets)
        self._icon = IconLabel("plus", 16, "text_tertiary")
        layout = hbox(self._icon, self.input, self.targets, spacing=10, margins=(12, 7, 7, 7))
        self.setLayout(layout)
        self.setFixedHeight(44)
        self._on_target(target)

    @property
    def target(self) -> str:
        return self.targets.current()

    def set_target(self, target: str) -> None:
        self.targets.set_current(target)
        self._on_target(target)

    def submit(self) -> None:
        text = self.input.text()
        created = self.ctx.capture.capture(text, CaptureTarget(self.target))
        if created is not None:
            self.input.clear()
            self.captured.emit(self.target, created)

    def _on_target(self, target: str) -> None:
        self.input.setPlaceholderText(PLACEHOLDERS[target])

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.input:
            if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
                self.setProperty("focused", event.type() == QEvent.Type.FocusIn)
                repolish(self)
            elif event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
                # Tab cycles the target while typing: fast keyboard-only capture.
                if event.key() == Qt.Key.Key_Tab and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
                    keys = self.targets.keys()
                    self.set_target(keys[(keys.index(self.target) + 1) % len(keys)])
                    return True
        return super().eventFilter(obj, event)


class CaptureOverlay(Overlay):
    PANEL_WIDTH = 580

    captured = Signal(str, object)

    def __init__(self, host: QWidget, ctx: AppContext) -> None:
        super().__init__(host)
        self.bar = CaptureBar(ctx)
        self.bar.setObjectName("")  # no extra border inside the panel
        self.bar.input.setProperty("variant", "large")
        self.bar.setFixedHeight(56)
        self.bar.captured.connect(self._done)
        hint = wrap(hbox(label("Syntax", "faint"), kbd("#tag"), kbd("!high"), kbd("@tomorrow"), None,
                         kbd("Ctrl Tab"), label("switch type", "faint"), kbd("↵"), label("save", "faint"),
                         spacing=6, margins=(16, 8, 16, 9)), "PaletteFooter")
        self.panel_layout.addWidget(self.bar)
        self.panel_layout.addWidget(Divider())
        self.panel_layout.addWidget(hint)

    def open_for(self, target: str = "inbox") -> None:
        self.bar.set_target(target)
        self.bar.input.clear()
        self.open()
        self.bar.input.setFocus()

    def _done(self, target: str, created: object) -> None:
        self.close_overlay()
        self.captured.emit(target, created)
