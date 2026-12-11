"""Colorful note cards and the responsive grid that holds them."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QTextLayout
from PySide6.QtWidgets import QGridLayout, QWidget

from totem.core.dto import NoteCard
from totem.core.timeutil import to_local
from totem.ui.theme import icons, manager, tokens
from totem.ui.theme.tokens import NOTE_INK, note_color

CARD_H = 210
CARD_MIN_W = 190
GAP = 18
RADIUS = 22


def _wrapped_lines(text: str, font: QFont, width: float, max_lines: int) -> list[str]:
    """Word-wrap ``text`` to at most ``max_lines`` lines, eliding the last."""
    layout = QTextLayout(text, font)
    layout.beginLayout()
    lines: list[str] = []
    consumed = 0
    while len(lines) < max_lines:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        consumed = line.textStart() + line.textLength()
        lines.append(text[line.textStart(): consumed].strip())
    layout.endLayout()
    if lines and text[consumed:].strip():  # more text than fits: mark the cut
        lines[-1] = QFontMetrics(font).elidedText(lines[-1] + " …", Qt.TextElideMode.ElideRight, int(width))
    return lines


class NoteCardWidget(QWidget):
    opened = Signal(object)  # ItemSummary
    context = Signal(object, object)  # ItemSummary, global pos

    def __init__(self, card: NoteCard, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.card = card
        self._hover = False
        self.setFixedHeight(CARD_H)
        self.setMinimumWidth(CARD_MIN_W)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip(card.item.display_title)
        manager().changed.connect(self.update)

    def event(self, e: QEvent) -> bool:
        if e.type() in (QEvent.Type.HoverEnter, QEvent.Type.HoverLeave):
            self._hover = e.type() == QEvent.Type.HoverEnter
            self.update()
        return super().event(e)

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.opened.emit(self.card.item)

    def keyPressEvent(self, e) -> None:  # noqa: ANN001
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.opened.emit(self.card.item)
            return
        super().keyPressEvent(e)

    def contextMenuEvent(self, e) -> None:  # noqa: ANN001
        self.context.emit(self.card.item, e.globalPos())

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        item = self.card.item
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        lift = 3 if self._hover else 0
        rect = QRectF(1, 1 + (3 - lift), self.width() - 2, self.height() - 5)
        if self._hover:  # soft drop "shadow" for a lifted feel
            shadow = QColor(0, 0, 0, 28)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(shadow)
            painter.drawRoundedRect(rect.translated(0, 4), RADIUS, RADIUS)
        painter.setPen(QPen(QColor(tokens().doodle_ink), 2) if self.hasFocus() else Qt.PenStyle.NoPen)
        painter.setBrush(QColor(note_color(item.color, item.id)))
        painter.drawRoundedRect(rect, RADIUS, RADIUS)

        ink = QColor(NOTE_INK)
        pad = 22
        text_w = rect.width() - pad * 2 - (34 if item.is_favorite else 0)
        title_font = QFont("Bricolage Grotesque")
        title_font.setPixelSize(19)
        title_font.setWeight(QFont.Weight.DemiBold)
        title_lines = _wrapped_lines(item.display_title, title_font, text_w, 3)
        painter.setFont(title_font)
        painter.setPen(ink)
        y = rect.top() + pad
        line_h = QFontMetrics(title_font).height() + 1
        for line in title_lines:
            painter.drawText(QRectF(rect.left() + pad, y, text_w, line_h), Qt.AlignmentFlag.AlignLeft, line)
            y += line_h

        if self.card.preview:
            body_font = QFont(self.font())
            body_font.setPixelSize(13)
            remaining = int((rect.bottom() - 64 - y) // (QFontMetrics(body_font).height() + 1))
            if remaining > 0:
                faded = QColor(ink)
                faded.setAlpha(165)
                painter.setFont(body_font)
                painter.setPen(faded)
                y += 6
                bh = QFontMetrics(body_font).height() + 1
                for line in _wrapped_lines(self.card.preview, body_font, rect.width() - pad * 2, remaining):
                    painter.drawText(QRectF(rect.left() + pad, y, rect.width() - pad * 2, bh), Qt.AlignmentFlag.AlignLeft, line)
                    y += bh

        date_font = QFont(self.font())
        date_font.setPixelSize(13)
        painter.setFont(date_font)
        faded = QColor(ink)
        faded.setAlpha(190)
        painter.setPen(faded)
        painter.drawText(QRectF(rect.left() + pad, rect.bottom() - 44, 160, 24), Qt.AlignmentFlag.AlignVCenter,
                         to_local(item.updated_at).strftime("%b %-d, %Y"))

        # Black circle with a pencil, bottom right (edit).
        c = QPointF(rect.right() - 36, rect.bottom() - 32)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(NOTE_INK))
        painter.drawEllipse(c, 19, 19)
        painter.drawPixmap(int(c.x() - 8), int(c.y() - 8), icons.pixmap("edit", "#FFFFFF", 16, stroke=2.2))

        if item.is_favorite:  # star badge, top right
            s = QPointF(rect.right() - 34, rect.top() + 32)
            painter.setBrush(QColor(NOTE_INK))
            painter.drawEllipse(s, 16, 16)
            painter.drawPixmap(int(s.x() - 8), int(s.y() - 8), icons.pixmap("star", tokens().gold, 16, stroke=2.4))


class NewNoteCard(QWidget):
    """Dashed "add" tile that starts a new note."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hover = False
        self.setFixedHeight(CARD_H)
        self.setMinimumWidth(CARD_MIN_W)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setToolTip("New note (Ctrl+N)")
        manager().changed.connect(self.update)

    def event(self, e: QEvent) -> bool:
        if e.type() in (QEvent.Type.HoverEnter, QEvent.Type.HoverLeave):
            self._hover = e.type() == QEvent.Type.HoverEnter
            self.update()
        return super().event(e)

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(2, 4, self.width() - 4, self.height() - 6)
        pen = QPen(QColor(p.text_tertiary if self._hover else p.border_strong), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(QColor(p.bg_hover) if self._hover else Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, RADIUS, RADIUS)
        c = rect.center()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(p.ink_fill))
        painter.drawEllipse(QPointF(c.x(), c.y() - 12), 24, 24)
        painter.setPen(QPen(QColor(p.on_ink), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(c.x() - 8, c.y() - 12), QPointF(c.x() + 8, c.y() - 12))
        painter.drawLine(QPointF(c.x(), c.y() - 20), QPointF(c.x(), c.y() - 4))
        painter.setPen(QColor(p.text_secondary))
        painter.drawText(QRectF(rect.left(), c.y() + 18, rect.width(), 22), Qt.AlignmentFlag.AlignCenter, "New note")


class CardGrid(QWidget):
    """Lays cards out in as many columns as fit (1 on portrait phones-width)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(GAP)
        self.grid.setVerticalSpacing(GAP)
        self.cards: list[QWidget] = []
        self._cols = 0

    def set_cards(self, cards: list[QWidget]) -> None:
        for old in self.cards:
            self.grid.removeWidget(old)
            old.hide()
            old.deleteLater()
        self.cards = cards
        self._cols = 0
        self._relayout()

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        self._relayout()

    def _relayout(self) -> None:
        cols = max(1, min(4, (self.width() + GAP) // (CARD_MIN_W + 40 + GAP)))
        if cols == self._cols and all(self.grid.indexOf(c) >= 0 for c in self.cards):
            return
        self._cols = cols
        for c in self.cards:
            self.grid.removeWidget(c)
        for col in range(4):
            self.grid.setColumnStretch(col, 1 if col < cols else 0)
        for i, card in enumerate(self.cards):
            self.grid.addWidget(card, i // cols, i % cols)
            card.show()
