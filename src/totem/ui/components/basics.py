"""Small, theme-aware building blocks used throughout the UI."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from totem.ui.theme import icons, manager, tokens


def repolish(widget: QWidget) -> None:
    """Re-evaluate stylesheet rules after a dynamic property change."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def label(text: str = "", role: str | None = None, *, wrap: bool = False, parent: QWidget | None = None) -> QLabel:
    lbl = QLabel(text, parent)
    if role:
        lbl.setProperty("role", role)
    if role == "section":
        font = lbl.font()
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6)
        lbl.setFont(font)
        lbl.setText(text.upper())
    lbl.setWordWrap(wrap)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
    return lbl


def hbox(*children: QWidget | QLayout | int | None, spacing: int = 8, margins: Sequence[int] = (0, 0, 0, 0)) -> QHBoxLayout:
    """Horizontal layout. ints add fixed spacing; ``None`` adds a stretch."""
    return _fill(QHBoxLayout(), children, spacing, margins)  # type: ignore[return-value]


def vbox(*children: QWidget | QLayout | int | None, spacing: int = 8, margins: Sequence[int] = (0, 0, 0, 0)) -> QVBoxLayout:
    return _fill(QVBoxLayout(), children, spacing, margins)  # type: ignore[return-value]


def _fill(layout, children, spacing, margins):  # noqa: ANN001, ANN202
    layout.setSpacing(spacing)
    layout.setContentsMargins(*margins)
    for child in children:
        if child is None:
            layout.addStretch(1)
        elif isinstance(child, int):
            layout.addSpacing(child)
        elif isinstance(child, QLayout):
            layout.addLayout(child)
        else:
            layout.addWidget(child)
    return layout


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if (w := item.widget()) is not None:
            w.hide()
            w.deleteLater()
        elif (sub := item.layout()) is not None:
            clear_layout(sub)


class Divider(QFrame):
    def __init__(self, vertical: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("VDivider" if vertical else "Divider")
        if vertical:
            self.setFixedWidth(1)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        else:
            self.setFixedHeight(1)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)


class IconLabel(QLabel):
    """A label showing a token-colored icon; recolors on theme change."""

    def __init__(self, name: str, size: int = 16, color_token: str = "text_tertiary", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._name, self._size, self._token = name, size, color_token
        self.setFixedSize(size, size)
        manager().changed.connect(self._render)
        self._render()

    def set_icon(self, name: str, color_token: str | None = None) -> None:
        self._name = name
        if color_token:
            self._token = color_token
        self._render()

    def _render(self) -> None:
        self.setPixmap(icons.pixmap(self._name, getattr(tokens(), self._token), self._size))


class IconButton(QToolButton):
    def __init__(
        self,
        name: str,
        tooltip: str = "",
        *,
        size: int = 28,
        icon_size: int = 16,
        color_token: str = "text_secondary",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._name, self._icon_size, self._token = name, icon_size, color_token
        self.setFixedSize(size, size)
        self.setIconSize(QSize(icon_size, icon_size))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if tooltip:
            self.setToolTip(tooltip)
        manager().changed.connect(self._render)
        self._render()

    def set_icon(self, name: str) -> None:
        self._name = name
        self._render()

    def _render(self) -> None:
        self.setIcon(icons.icon(self._name, getattr(tokens(), self._token), self._icon_size))


class Button(QPushButton):
    def __init__(
        self,
        text: str,
        variant: str | None = None,
        *,
        icon_name: str | None = None,
        on_click: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        if variant:
            self.setProperty("variant", variant)
        self._icon_name = icon_name
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if icon_name:
            self.setIconSize(QSize(14, 14))
            manager().changed.connect(self._render)
            self._render()
        if on_click:
            self.clicked.connect(lambda: on_click())

    def _render(self) -> None:
        p = tokens()
        color = {"primary": p.on_accent, "link": p.text_tertiary}.get(self.property("variant"), p.text_secondary)
        self.setIcon(icons.icon(self._icon_name, color, 14, stroke=2.0))  # type: ignore[arg-type]


class Segmented(QFrame):
    """Compact segmented control (exclusive choice)."""

    changed = Signal(str)

    def __init__(self, options: Sequence[tuple[str, str]], current: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Segmented")
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QPushButton] = {}
        layout = hbox(spacing=2, margins=(2, 2, 2, 2))
        self.setLayout(layout)
        for key, text in options:
            btn = QPushButton(text)
            btn.setProperty("variant", "segment")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            layout.addWidget(btn)
        self.set_current(current or options[0][0])

    def current(self) -> str:
        return next(k for k, b in self._buttons.items() if b.isChecked())

    def set_current(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)

    def keys(self) -> list[str]:
        return list(self._buttons)


def kbd(text: str) -> QLabel:
    return label(text, "kbd")


def badge(text: str, accent: bool = False) -> QLabel:
    lbl = label(text, "badge-accent" if accent else "badge")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setMinimumWidth(18)
    return lbl


def scroll_page(content: QWidget) -> QWidget:
    """Wrap ``content`` in a frameless vertical scroll area."""
    from PySide6.QtWidgets import QScrollArea

    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(content)
    return area


def wrap(layout: QLayout, object_name: str | None = None) -> QWidget:
    w = QWidget()
    if object_name:
        w.setObjectName(object_name)
    w.setLayout(layout)
    return w


def fill_vertical(widget: QWidget) -> QWidget:
    widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
    return widget


__all__ = [
    "Button",
    "Divider",
    "IconButton",
    "IconLabel",
    "Segmented",
    "badge",
    "clear_layout",
    "fill_vertical",
    "hbox",
    "kbd",
    "label",
    "repolish",
    "scroll_page",
    "vbox",
    "wrap",
]
