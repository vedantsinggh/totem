"""Theme-aware widgets that display doodles."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from totem.ui.doodles.avatar import avatar_svg
from totem.ui.doodles.mascot import DoodleColors, Mood, mascot_svg
from totem.ui.doodles.render import svg_pixmap
from totem.ui.theme import manager, tokens


def doodle_colors() -> DoodleColors:
    p = tokens()
    return DoodleColors(ink=p.doodle_ink, paper=p.doodle_paper, leaf=p.doodle_leaf, cheek=p.doodle_cheek, spark=p.gold)


class MascotWidget(QWidget):
    """Tot. Bobs gently once when its mood changes; click to poke it."""

    clicked = Signal()

    def __init__(self, mood: Mood = Mood.CALM, size: int = 96, *, body: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._mood = Mood(mood)
        self._body = body
        self._h = size
        self._w = int(size * (120 / 150)) if body else int(size * 82 / 96)
        self.setFixedSize(self._w, self._h + 6)
        self._offset = 0.0
        self._bob = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=520)
        self._bob.setEasingCurve(QEasingCurve.Type.OutQuad)
        self._bob.valueChanged.connect(self._on_bob)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        manager().changed.connect(self.update)

    @property
    def mood(self) -> Mood:
        return self._mood

    def set_mood(self, mood: Mood | str, *, animate: bool = True) -> None:
        mood = Mood(mood)
        if mood == self._mood:
            return
        self._mood = mood
        if animate:
            self.bob()
        self.update()

    def bob(self) -> None:
        self._bob.stop()
        self._bob.start()

    def _on_bob(self, t: float) -> None:
        # A small hop: up then down (sine-ish curve).
        self._offset = -6 * (4 * t * (1 - t))
        self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.bob()
            self.clicked.emit()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        painter = QPainter(self)
        pm = svg_pixmap(mascot_svg(self._mood, doodle_colors(), body=self._body), self._w, self._h)
        painter.drawPixmap(0, int(6 + self._offset), pm)


class AvatarWidget(QWidget):
    """The user's doodle avatar in a circle (or a placeholder Tot)."""

    clicked = Signal()

    def __init__(self, config: dict | None, size: int = 32, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config or {}
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        manager().changed.connect(self.update)

    def set_config(self, config: dict | None) -> None:
        self._config = config or {}
        self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = self.width()
        if self._config:
            painter.drawPixmap(0, 0, svg_pixmap(avatar_svg(self._config, round_tile=True), size, size))
        else:
            p = tokens()
            painter.setBrush(QColor(p.gold_muted))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(0, 0, size, size))
            inset = size * 0.14
            pm = svg_pixmap(mascot_svg(Mood.CALM, doodle_colors(), body=False), int(size - 2 * inset), int(size - 2 * inset))
            painter.drawPixmap(int(inset), int(inset), pm)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(tokens().doodle_ink), 1.6))
        painter.drawEllipse(QRectF(0.8, 0.8, size - 1.6, size - 1.6))


MOOD_FACES: tuple[tuple[int, Mood, str], ...] = (
    (1, Mood.SLEEPY, "Rough"),
    (2, Mood.CURIOUS, "Meh"),
    (3, Mood.CALM, "Okay"),
    (4, Mood.WAVE, "Good"),
    (5, Mood.HAPPY, "Great"),
)


class MoodFace(QWidget):
    """One selectable face in the mood check-in row."""

    chosen = Signal(int)

    def __init__(self, value: int, mood: Mood, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.value, self._mood, self._selected, self._hover = value, mood, False, False
        self.setFixedSize(54, 54)
        self.setToolTip(label)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        manager().changed.connect(self.update)

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self.update()

    def enterEvent(self, e) -> None:  # noqa: ANN001
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:  # noqa: ANN001
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.chosen.emit(self.value)

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(2, 2, 50, 50)
        if self._selected:
            painter.setBrush(QColor(p.gold_muted))
            painter.setPen(QPen(QColor(p.doodle_ink), 2))
            painter.drawRoundedRect(r, 15, 15)
        elif self._hover:
            painter.setBrush(QColor(p.bg_hover))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(r, 15, 15)
        painter.setOpacity(1.0 if (self._selected or self._hover) else 0.75)
        pm = svg_pixmap(mascot_svg(self._mood, doodle_colors(), body=False), 42, 40)
        painter.drawPixmap(QPointF(6, 7), pm)
