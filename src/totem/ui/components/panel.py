from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from totem.ui.components.basics import Button, IconLabel, badge, clear_layout, hbox, label, vbox, wrap


class Panel(QFrame):
    """Bordered section with a compact header and a vertical body.

    ``set_rows`` swaps the body content in one pass; an empty list shows the
    panel's empty hint, so sections never collapse into blank boxes.
    """

    def __init__(
        self,
        title: str,
        *,
        icon: str | None = None,
        action_text: str | None = None,
        on_action: Callable[[], None] | None = None,
        empty_text: str = "Nothing here yet.",
        empty_mood: str = "calm",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self._empty_text = empty_text
        self._empty_mood = empty_mood

        header_children: list = []
        if icon:
            header_children.append(IconLabel(icon, 14))
        self.title_label = label(title, "h3")
        header_children.append(self.title_label)
        self.count_badge = badge("0")
        self.count_badge.hide()
        header_children.append(self.count_badge)
        header_children.append(None)
        if action_text and on_action:
            header_children.append(Button(action_text, "link", on_click=on_action))
        self._header_layout = hbox(*header_children, spacing=8, margins=(14, 10, 10, 10))
        header = wrap(self._header_layout, "PanelHeader")

        self.body = QVBoxLayout()
        self.body.setContentsMargins(6, 6, 6, 6)
        self.body.setSpacing(0)
        outer = vbox(header, spacing=0)
        outer.addLayout(self.body)
        self.setLayout(outer)

    def add_header_action(self, widget: QWidget) -> QWidget:
        self._header_layout.addWidget(widget)
        return widget

    def set_rows(self, rows: list[QWidget], *, count: int | None = None) -> None:
        clear_layout(self.body)
        if rows:
            for row in rows:
                self.body.addWidget(row)
        else:
            self.body.addWidget(self._empty_widget())
        if count:
            self.count_badge.setText(str(count))
            self.count_badge.show()
        else:
            self.count_badge.hide()

    def _empty_widget(self) -> QWidget:
        from totem.ui.doodles.widgets import MascotWidget

        hint = label(self._empty_text, "caption", wrap=True)
        hint.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        tot = MascotWidget(self._empty_mood, 34, body=False)
        return wrap(hbox(tot, hint, spacing=12, margins=(10, 8, 10, 10)))


class EmptyState(QWidget):
    """Centered icon + headline + explanation for empty pages."""

    def __init__(self, icon: str, title: str, text: str, action: QWidget | None = None, parent: QWidget | None = None, *, mood: str = "wave") -> None:
        super().__init__(parent)
        from totem.ui.doodles.widgets import MascotWidget

        icon_label = MascotWidget(mood, 150)
        title_label = label(title, "h1")
        text_label = label(text, "muted", wrap=True)
        text_label.setMaximumWidth(420)
        for w in (title_label, text_label):
            w.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        col = vbox(None, icon_label, 6, title_label, text_label, spacing=6, margins=(24, 48, 24, 48))
        col.setAlignment(icon_label, Qt.AlignmentFlag.AlignHCenter)
        col.setAlignment(text_label, Qt.AlignmentFlag.AlignHCenter)
        if action:
            col.addSpacing(10)
            col.addWidget(action, 0, Qt.AlignmentFlag.AlignHCenter)
        col.addStretch(1)
        self.setLayout(col)
