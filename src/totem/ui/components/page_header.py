from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from totem.ui.components.basics import IconLabel, label, scroll_page


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", icon: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.title_label = label(title, "h1")
        self.title_label.setWordWrap(True)
        self.subtitle_label = label(subtitle, "muted", wrap=True)
        self.subtitle_label.setVisible(bool(subtitle))
        self.actions = QHBoxLayout()
        self.actions.setSpacing(6)

        self.top = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.top.setSpacing(10)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        if icon:
            title_row.addWidget(IconLabel(icon, 22, "text_secondary"), 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addWidget(self.title_label)
        title_row.addStretch(1)
        self.top.addLayout(title_row, 1)
        self.top.addLayout(self.actions)

        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        col.addLayout(self.top)
        col.addWidget(self.subtitle_label)

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        narrow = self.width() < 520
        direction = QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        if self.top.direction() != direction:
            self.top.setDirection(direction)

    def set_subtitle(self, text: str) -> None:
        self.subtitle_label.setText(text)
        self.subtitle_label.setVisible(bool(text))

    def add_action(self, widget: QWidget) -> QWidget:
        self.actions.addWidget(widget)
        return widget


class PageColumn(QWidget):
    """Centered, width-capped content column used by most pages.

    Capping the line length keeps lists readable on wide monitors while
    still using space efficiently on laptops.
    """

    MAX_WIDTH = 1120

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.inner = QWidget()
        self.inner.setMaximumWidth(self.MAX_WIDTH)
        self.inner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.body = QVBoxLayout(self.inner)
        self.body.setContentsMargins(40, 28, 40, 40)
        self.body.setSpacing(20)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        # Large stretch on the column: it takes all space up to MAX_WIDTH,
        # then the side spacers split the remainder (centering it).
        outer.addStretch(1)
        outer.addWidget(self.inner, 1000)
        outer.addStretch(1)

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        # Tighter gutters on narrow/portrait windows.
        if self.width() < 640:
            self.body.setContentsMargins(14, 14, 14, 24)
        elif self.width() < 900:
            self.body.setContentsMargins(24, 20, 24, 32)
        else:
            self.body.setContentsMargins(40, 28, 40, 40)


def scrolling_column(page: QWidget) -> tuple[QScrollArea, QVBoxLayout]:
    """Install a scrollable :class:`PageColumn` into ``page``; return its body."""
    column = PageColumn()
    area = scroll_page(column)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(area)
    return area, column.body  # type: ignore[return-value]
