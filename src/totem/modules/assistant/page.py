"""Ask Tot: a conversation with your buddy (Gemini behind the scenes)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from totem.integrations.gemini.client import Message
from totem.ui.components.basics import Button, clear_layout, hbox, label, scroll_page, vbox
from totem.ui.components.flow import FlowLayout
from totem.ui.doodles.mascot import Mood
from totem.ui.doodles.widgets import MascotWidget
from totem.ui.pages.base import Page
from totem.ui.theme import manager, tokens

SUGGESTIONS = (
    "Plan my day",
    "What should I focus on right now?",
    "I'm procrastinating. Help.",
    "Give me one idea for this week",
    "How was my week?",
)


class Bubble(QFrame):
    def __init__(self, text: str, mine: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.mine = mine
        self.text = label(text, wrap=True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.text.setMaximumWidth(520)
        self.setLayout(hbox(self.text, margins=(14, 10, 14, 10)))
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        manager().changed.connect(self._style)
        self._style()

    def _style(self) -> None:
        p = tokens()
        bg, fg, border = (p.ink_fill, p.on_ink, p.ink_fill) if self.mine else (p.bg_surface, p.text, p.border)
        self.setStyleSheet(f"Bubble {{ background: {bg}; border: 1px solid {border}; border-radius: 16px; }}"
                           f" QLabel {{ color: {fg}; font-size: 14px; }}")


class AssistantPage(Page):
    title = "Ask Tot"

    def __init__(self, ctx, shell, parent=None) -> None:  # noqa: ANN001
        super().__init__(ctx, shell, parent)
        self.buddy = shell.buddy
        self.history: list[Message] = []

        self.tot = MascotWidget(Mood.WAVE, 88)
        self.status = label("", "muted", wrap=True)
        header = hbox(self.tot, vbox(label("Ask Tot", "h1"), self.status, spacing=2), None, spacing=16)

        self.thread = QVBoxLayout()
        self.thread.setSpacing(10)
        self.thread.addStretch(1)
        thread_host = QWidget()
        thread_host.setLayout(self.thread)
        self.scroll = scroll_page(thread_host)

        self.chips_host = QWidget()
        chips = FlowLayout(self.chips_host, spacing=6)
        for text in SUGGESTIONS:
            chips.addWidget(Button(text, "pill", on_click=lambda t=text: self.send(t)))

        self.input = QLineEdit()
        self.input.setPlaceholderText("Talk to Tot…")
        self.input.returnPressed.connect(lambda: self.send(self.input.text()))
        self.send_btn = Button("Send", "primary", on_click=lambda: self.send(self.input.text()))
        self.setup_btn = Button("Set up Tot in Settings", "primary", on_click=lambda: shell.navigate("settings"))

        column = QWidget()
        column.setMaximumWidth(860)
        col = vbox(header, 8, self.scroll, self.chips_host, hbox(self.input, self.send_btn, spacing=8), self.setup_btn,
                   spacing=12, margins=(24, 20, 24, 20))
        col.setStretch(2, 1)
        column.setLayout(col)
        outer = hbox(None, column, None, spacing=0)
        outer.setStretch(1, 1000)
        self.setLayout(outer)

        self.buddy.busy_changed.connect(self._busy)
        ctx.settings.subscribe(lambda _s: self.refresh())

    def refresh(self) -> None:
        ready = self.buddy.has_key
        for w in (self.input, self.send_btn, self.chips_host):
            w.setVisible(ready)
        self.setup_btn.setVisible(not ready)
        if not ready:
            self.status.setText("Tot needs a Gemini API key to chat. It stays in your system keyring.")
        elif self.ctx.settings.current.ai.buddy_enabled:
            self.status.setText("Tot can see a short summary of your workspace to help you better.")
        else:
            self.status.setText("Tot can't see your workspace. Allow it in Settings for personal help.")
        if not self.history and self.thread.count() <= 1:
            name = self.ctx.settings.current.profile.name.split(" ")[0]
            self._add(f"Hey{' ' + name if name else ''}! What's on your mind?", mine=False)

    def focus_primary(self) -> None:
        self.input.setFocus()

    def send(self, text: str) -> None:
        text = text.strip()
        if not text or self.buddy.busy or not self.buddy.has_key:
            return
        self.input.clear()
        self._add(text, mine=True)
        self.history.append(Message("user", text))
        self.tot.set_mood(Mood.FOCUSED)
        self.buddy.chat(list(self.history), self._reply)

    def _reply(self, result: object) -> None:
        if isinstance(result, Exception):
            self.history.pop()  # let the user retry the same message
            self._add(f"Hmm, I couldn't answer: {result}", mine=False)
            self.tot.set_mood(Mood.CURIOUS)
            return
        self.history.append(Message("model", str(result)))
        self._add(str(result), mine=False)
        self.tot.set_mood(Mood.HAPPY)

    def _add(self, text: str, mine: bool) -> None:
        bubble = Bubble(text, mine)
        row = hbox(spacing=8)
        if mine:
            row.addStretch(1)
            row.addWidget(bubble)
        else:
            row.addWidget(MascotWidget(Mood.CALM, 30, body=False), 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(bubble)
            row.addStretch(1)
        self.thread.addLayout(row)
        QTimer.singleShot(30, lambda: self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum()))

    def _busy(self, busy: bool) -> None:
        self.send_btn.setEnabled(not busy)
        self.send_btn.setText("Thinking…" if busy else "Send")

    def clear(self) -> None:
        self.history.clear()
        clear_layout(self.thread)
        self.thread.addStretch(1)
