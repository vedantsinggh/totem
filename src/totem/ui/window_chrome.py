"""Custom (non-native) window chrome: title-bar dragging, edge resizing, caption buttons.

TOTEM draws its own title bar. Moving and resizing are delegated to the
compositor through ``QWindow.startSystemMove/startSystemResize``, which is
the only portable way to do it on Wayland (clients cannot set their own
position there) and also gives native snapping/tiling on KWin and X11.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QLabel, QWidget

from totem.ui.theme import manager, tokens

GRIP = 6  # px of invisible resize border


class CaptionButton(QAbstractButton):
    """Minimize / maximize / close, drawn as small doodle-ish glyphs in circles."""

    def __init__(self, kind: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        self._hover = False
        self.setFixedSize(30, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip({"min": "Minimize", "max": "Maximize", "close": "Close"}[kind])
        manager().changed.connect(self.update)

    def enterEvent(self, e) -> None:  # noqa: ANN001
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:  # noqa: ANN001
        self._hover = False
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        circle = QRectF(5, 5, 20, 20)
        if self._hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.danger if self.kind == "close" else p.bg_active))
            painter.drawEllipse(circle)
        color = QColor("#FFFFFF" if (self._hover and self.kind == "close") else p.text_secondary)
        painter.setPen(QPen(color, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        c = circle.center()
        if self.kind == "min":
            painter.drawLine(QPointF(c.x() - 4, c.y()), QPointF(c.x() + 4, c.y()))
        elif self.kind == "max":
            maximized = self.window().isMaximized()
            r = 3.2 if maximized else 4
            painter.drawRoundedRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 1.5, 1.5)
            if maximized:
                painter.drawLine(QPointF(c.x() - 1.5, c.y() - 5.5), QPointF(c.x() + 5.5, c.y() - 5.5))
                painter.drawLine(QPointF(c.x() + 5.5, c.y() - 5.5), QPointF(c.x() + 5.5, c.y() + 1.5))
        else:
            painter.drawLine(QPointF(c.x() - 3.6, c.y() - 3.6), QPointF(c.x() + 3.6, c.y() + 3.6))
            painter.drawLine(QPointF(c.x() + 3.6, c.y() - 3.6), QPointF(c.x() - 3.6, c.y() + 3.6))


def _is_bar_surface(bar: QWidget, pos) -> bool:  # noqa: ANN001
    """True when ``pos`` is on the bar itself or on a passive label, not a control."""
    child = bar.childAt(pos)
    return child is None or isinstance(child, QLabel) or bool(child.property("drag_through"))


class _DragFilter(QObject):
    def eventFilter(self, obj, event) -> bool:  # noqa: ANN001
        if not isinstance(obj, QWidget) or not isinstance(event, QMouseEvent):
            return False
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        pos = event.position().toPoint()
        if event.type() == QEvent.Type.MouseButtonPress and _is_bar_surface(obj, pos):
            handle = obj.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                return True
        elif event.type() == QEvent.Type.MouseButtonDblClick and _is_bar_surface(obj, pos):
            toggle_maximized(obj.window())
            return True
        return False


_drag_filter: _DragFilter | None = None


def make_draggable(widget: QWidget) -> None:
    """Let empty areas of ``widget`` move the window; double-click toggles maximize."""
    global _drag_filter
    if _drag_filter is None:
        _drag_filter = _DragFilter()
    widget.installEventFilter(_drag_filter)


def toggle_maximized(window: QWidget) -> None:
    window.showNormal() if window.isMaximized() else window.showMaximized()


class ResizeGrip(QWidget):
    """Invisible strip along a window edge/corner that starts a system resize."""

    CURSORS = {
        Qt.Edge.LeftEdge: Qt.CursorShape.SizeHorCursor,
        Qt.Edge.RightEdge: Qt.CursorShape.SizeHorCursor,
        Qt.Edge.TopEdge: Qt.CursorShape.SizeVerCursor,
        Qt.Edge.BottomEdge: Qt.CursorShape.SizeVerCursor,
    }

    def __init__(self, edges: Qt.Edge, parent: QWidget) -> None:
        super().__init__(parent)
        self.edges = edges
        if edges in self.CURSORS:
            self.setCursor(self.CURSORS[edges])
        elif edges in (Qt.Edge.TopEdge | Qt.Edge.LeftEdge, Qt.Edge.BottomEdge | Qt.Edge.RightEdge):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)

    def mousePressEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.window().windowHandle():
            self.window().windowHandle().startSystemResize(self.edges)


class ResizeFrame:
    """Eight grips kept glued to the window border; hidden while maximized."""

    def __init__(self, window: QWidget) -> None:
        self.window = window
        E = Qt.Edge
        self.grips = {
            "l": ResizeGrip(E.LeftEdge, window), "r": ResizeGrip(E.RightEdge, window),
            "t": ResizeGrip(E.TopEdge, window), "b": ResizeGrip(E.BottomEdge, window),
            "tl": ResizeGrip(E.TopEdge | E.LeftEdge, window), "tr": ResizeGrip(E.TopEdge | E.RightEdge, window),
            "bl": ResizeGrip(E.BottomEdge | E.LeftEdge, window), "br": ResizeGrip(E.BottomEdge | E.RightEdge, window),
        }  # fmt: skip

    def update_geometry(self) -> None:
        w, h, g, c = self.window.width(), self.window.height(), GRIP, GRIP * 2
        geo = {
            "l": (0, c, g, h - 2 * c), "r": (w - g, c, g, h - 2 * c),
            "t": (c, 0, w - 2 * c, g), "b": (c, h - g, w - 2 * c, g),
            "tl": (0, 0, c, c), "tr": (w - c, 0, c, c), "bl": (0, h - c, c, c), "br": (w - c, h - c, c, c),
        }  # fmt: skip
        visible = not (self.window.isMaximized() or self.window.isFullScreen())
        for key, grip in self.grips.items():
            grip.setGeometry(*geo[key])
            grip.setVisible(visible)
            grip.raise_()


class WindowControls(QWidget):
    minimize = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from totem.ui.components.basics import hbox

        self.min_btn = CaptionButton("min")
        self.max_btn = CaptionButton("max")
        self.close_btn = CaptionButton("close")
        self.min_btn.clicked.connect(lambda: self.window().showMinimized())
        self.max_btn.clicked.connect(lambda: toggle_maximized(self.window()))
        self.close_btn.clicked.connect(lambda: self.window().close())
        self.setLayout(hbox(self.min_btn, self.max_btn, self.close_btn, spacing=0))
