"""List rows: compact, hover-highlighted, keyboard reachable."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QWidget

from totem.core.dto import ItemSummary, ProjectSummary, TaskSummary
from totem.core.timeutil import due_label, local_today, relative_time
from totem.ui.components.basics import IconLabel, label
from totem.ui.theme import KIND_ICONS, PRIORITY_COLORS, manager, tokens

ROW_HEIGHT = 34


class HoverRow(QWidget):
    """Base row: paints its own hover/selected background, emits ``activated``.

    Custom painting (rather than QSS ``:hover``) keeps hover reliable on
    plain QWidgets and lets rows show a focus ring for keyboard users.
    """

    activated = Signal()
    context_requested = Signal(object)  # QPoint (global)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hovered = False
        self._selected = False
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(ROW_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(10, 0, 10, 0)
        self.row.setSpacing(10)
        manager().changed.connect(self.update)

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self.update()

    def event(self, e: QEvent) -> bool:
        if e.type() == QEvent.Type.HoverEnter:
            self._hovered = True
            self.update()
        elif e.type() == QEvent.Type.HoverLeave:
            self._hovered = False
            self.update()
        return super().event(e)

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.activated.emit()
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, e) -> None:  # noqa: ANN001
        self.context_requested.emit(e.globalPos())

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit()
            return
        super().keyPressEvent(e)

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 1, -2, -1)
        if self._selected or self._hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.bg_active if self._selected else p.bg_hover))
            painter.drawRoundedRect(rect, 6, 6)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(p.accent), 1))
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)


class ElidedLabel(QLabel):
    """Single-line label that elides with … instead of growing the layout."""

    def __init__(self, text: str = "", role: str | None = None, *, natural: bool = False, parent: QWidget | None = None) -> None:
        """``natural``: ask for the full text width (still shrinkable), for
        secondary labels that should only elide when space runs out."""
        super().__init__(parent)
        if role:
            self.setProperty("role", role)
        self._full = text
        self._natural = natural
        policy = QSizePolicy.Policy.Preferred if natural else QSizePolicy.Policy.Ignored
        self.setSizePolicy(policy, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(20)
        self.setText(text)

    def sizeHint(self) -> QSize:  # noqa: N802
        hint = super().sizeHint()
        if self._natural:
            hint.setWidth(self.fontMetrics().horizontalAdvance(self._full) + 2)
        return hint

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(20, super().minimumSizeHint().height())

    def setText(self, text: str) -> None:  # noqa: N802
        self._full = text
        self.setToolTip("")
        self._elide()

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        self._elide()

    def _elide(self) -> None:
        elided = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, max(self.width(), 20))
        super().setText(elided)
        self.setToolTip(self._full if elided != self._full else "")


class TaskCheck(QWidget):
    """Round completion toggle, ring colored by priority."""

    toggled = Signal()

    def __init__(self, done: bool, priority: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._done, self._priority, self._hover = done, priority, False
        self.setFixedSize(18, 18)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setToolTip("Mark incomplete" if done else "Mark complete")

    def event(self, e: QEvent) -> bool:
        if e.type() in (QEvent.Type.HoverEnter, QEvent.Type.HoverLeave):
            self._hover = e.type() == QEvent.Type.HoverEnter
            self.update()
        return super().event(e)

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._done = not self._done
            self.update()
            self.toggled.emit()
        e.accept()

    def mousePressEvent(self, e: QMouseEvent) -> None:
        e.accept()  # don't let the row underneath treat this as a click

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(2.5, 2.5, 13, 13)
        ring = QColor(PRIORITY_COLORS.get(self._priority, p.text_tertiary))
        if self._done:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.accent))
            painter.drawEllipse(r)
            path = QPainterPath(QPointF(5.8, 9.2))
            path.lineTo(QPointF(8.0, 11.4))
            path.lineTo(QPointF(12.3, 6.9))
            painter.setPen(QPen(QColor(p.on_accent), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
            return
        if self._hover:
            ring = QColor(p.accent)
            fill = QColor(p.accent)
            fill.setAlpha(36)
            painter.setBrush(fill)
        painter.setPen(QPen(ring, 1.4))
        painter.drawEllipse(r)


def _meta(text: str, role: str = "faint") -> QLabel:
    lbl = label(text, role)
    lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
    return lbl


class ItemRow(HoverRow):
    def __init__(
        self,
        item: ItemSummary,
        *,
        meta: str | None = None,
        show_kind_icon: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.item = item
        if show_kind_icon:
            self.row.addWidget(IconLabel(item.icon or KIND_ICONS.get(item.kind, "hash"), 15))
        title = ElidedLabel(item.display_title)
        self.row.addWidget(title, 1)
        if item.is_pinned:
            self.row.addWidget(IconLabel("pin", 12, "text_tertiary"))
        meta = meta if meta is not None else relative_time(item.updated_at)
        if meta:
            self.row.addWidget(_meta(meta))


class TaskRow(HoverRow):
    toggle_requested = Signal(str)

    def __init__(self, task: TaskSummary, *, show_project: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.task = task
        check = TaskCheck(task.is_done, task.priority)
        check.toggled.connect(lambda: self.toggle_requested.emit(task.id))
        self.row.addWidget(check)
        title = ElidedLabel(task.display_title, "muted" if task.is_done else None)
        if task.is_done:
            font = title.font()
            font.setStrikeOut(True)
            title.setFont(font)
        self.row.addWidget(title, 1)
        self._project_widgets: list[QWidget] = []
        if show_project and task.project_title:
            project_icon = IconLabel("project", 12)
            project = ElidedLabel(task.project_title, "faint", natural=True)
            project.setMaximumWidth(150)
            self.row.addWidget(project_icon)
            self.row.addWidget(project)
            self._project_widgets = [project_icon, project]
        if task.due_date and not task.is_done:
            delta = (task.due_date - local_today()).days
            role = "badge-danger" if delta < 0 else "badge-warning" if delta == 0 else "faint"
            self.row.addWidget(_meta(due_label(task.due_date), role))


    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        # Narrow rows: the title matters more than the project name.
        for w in self._project_widgets:
            w.setVisible(self.width() >= 480)


class ProgressBar(QWidget):
    def __init__(self, value: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._value = max(0.0, min(1.0, value))
        self.setFixedSize(64, 4)
        manager().changed.connect(self.update)

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(p.bg_active))
        painter.drawRoundedRect(QRectF(self.rect()), 2, 2)
        if self._value > 0:
            painter.setBrush(QColor(p.accent))
            painter.drawRoundedRect(QRectF(0, 0, self.width() * self._value, self.height()), 2, 2)


class ProjectRow(HoverRow):
    def __init__(self, project: ProjectSummary, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self.row.addWidget(IconLabel("project", 15, "accent_text"))
        self.row.addWidget(ElidedLabel(project.display_title), 1)
        self._extras: list[QWidget] = []
        if project.due_date:
            due = _meta(due_label(project.due_date))
            self.row.addWidget(due)
            self._extras.append(due)
        bar = ProgressBar(project.progress)
        self.row.addWidget(bar)
        self._extras.append(bar)
        pct = f"{round(project.progress * 100)}%" if project.total_tasks else "—"
        pct_label = _meta(pct)
        pct_label.setFixedWidth(30)
        pct_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.row.addWidget(pct_label)

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        for w in self._extras:
            w.setVisible(self.width() >= 380)


def connect_row(row: HoverRow, on_activate: Callable[[], None]) -> HoverRow:
    row.activated.connect(on_activate)
    return row
