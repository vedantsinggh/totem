"""Make-your-avatar dialog: big preview, part tabs, option tiles, colors."""

from __future__ import annotations

import random

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QDialog, QGridLayout, QLineEdit, QPushButton, QStackedWidget, QWidget

from totem.ui.components.basics import Button, clear_layout, hbox, label, vbox, wrap
from totem.ui.doodles.avatar import (
    ACCENTS,
    BACKGROUNDS,
    CLOTH_COLORS,
    DEFAULT_AVATAR,
    PARTS,
    SKIN_TONES,
    avatar_svg,
    part_thumb_svg,
)
from totem.ui.doodles.render import svg_pixmap
from totem.ui.theme import manager, tokens

TABS = (("hair", "Head"), ("top", "Body"), ("item", "Item"), ("glasses", "Glasses"), ("colors", "Colors"))


class Preview(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config: dict = dict(DEFAULT_AVATAR)
        self.setFixedSize(300, 300)

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawPixmap(0, 0, svg_pixmap(avatar_svg(self.config), 300, 300))
        # Round the tile corners by painting over them with the dialog color.
        painter.setPen(QPen(QColor(tokens().bg_elevated), 24))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(-12, -12, 324, 324), 36, 36)


class OptionTile(QWidget):
    clicked = Signal()

    def __init__(self, svg: str, selected: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.svg, self.selected, self._hover = svg, selected, False
        self.setFixedSize(104, 104)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, e) -> None:  # noqa: ANN001
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:  # noqa: ANN001
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.5, 1.5, 101, 101)
        painter.setBrush(QColor(p.bg_hover if (self.selected or self._hover) else p.bg_surface))
        painter.setPen(QPen(QColor(p.doodle_ink if self.selected else p.border), 2.4 if self.selected else 1.2))
        painter.drawRoundedRect(rect, 18, 18)
        painter.drawPixmap(10, 8, svg_pixmap(self.svg, 84, 84))


class Swatch(QWidget):
    clicked = Signal()

    def __init__(self, color: str, selected: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.color, self.selected = color, selected
        self.setFixedSize(34, 34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.selected:
            painter.setPen(QPen(QColor(p.doodle_ink), 2.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QRectF(1.5, 1.5, 31, 31))
        painter.setPen(QPen(QColor(p.border_strong), 1))
        painter.setBrush(QColor(self.color))
        painter.drawEllipse(QRectF(6, 6, 22, 22))


class AvatarBuilderDialog(QDialog):
    def __init__(self, config: dict | None, name: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Your avatar")
        self.setModal(True)
        self.resize(860, 560)
        self.config = {**DEFAULT_AVATAR, **(config or {})}
        self._category = "hair"

        self.preview = Preview()
        self.preview.config = self.config
        self.name = QLineEdit(name)
        self.name.setPlaceholderText("What should Tot call you?")
        self.name.setMaxLength(60)
        dice = Button("Surprise me", "ghost", icon_name="sparkles", on_click=self._randomize)
        left = vbox(self.preview, 8, label("Your name", "faint"), self.name, hbox(dice, None), None, spacing=6)

        self.tab_group = QButtonGroup(self)
        tabs = hbox(spacing=4)
        for key, text in TABS:
            btn = QPushButton(text)
            btn.setProperty("variant", "segment")
            btn.setCheckable(True)
            btn.setChecked(key == self._category)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self._show(k))
            self.tab_group.addButton(btn)
            tabs.addWidget(btn)
        tabs.addStretch(1)

        self.grid = QGridLayout()
        self.grid.setSpacing(12)
        self.grid_host = wrap(self.grid)
        self.colors_host = QWidget()
        self.colors_layout = vbox(spacing=10)
        self.colors_host.setLayout(self.colors_layout)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.grid_host)
        self.stack.addWidget(self.colors_host)

        save = Button("Save avatar", "primary", on_click=self.accept)
        save.setDefault(True)
        cancel = Button("Cancel", "ghost", on_click=self.reject)
        right = vbox(label("Make your avatar", "h1"), label("Mix and match. You can change it anytime.", "muted"),
                     8, tabs, 6, self.stack, None, hbox(None, cancel, save, spacing=8), spacing=4)
        self.setLayout(hbox(left, right, spacing=28, margins=(26, 24, 26, 20)))
        self._show(self._category)
        manager().changed.connect(lambda: self._show(self._category))

    @classmethod
    def edit(cls, parent: QWidget, config: dict | None, name: str) -> tuple[dict, str] | None:
        dialog = cls(config, name, parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.config, dialog.name.text().strip()
        return None

    def _show(self, category: str) -> None:
        self._category = category
        if category == "colors":
            self._build_colors()
            self.stack.setCurrentWidget(self.colors_host)
            return
        clear_layout(self.grid)
        for i, part in enumerate(PARTS[category]):
            tile = OptionTile(part_thumb_svg(category, part.key, self.config), self.config[category] == part.key)
            tile.setToolTip(part.label)
            tile.clicked.connect(lambda k=part.key: self._choose(category, k))
            self.grid.addWidget(tile, i // 4, i % 4)
        self.stack.setCurrentWidget(self.grid_host)

    def _build_colors(self) -> None:
        clear_layout(self.colors_layout)
        for key, title, options in (
            ("skin", "Skin", SKIN_TONES),
            ("cloth", "Clothes", CLOTH_COLORS),
            ("accent", "Accessories", ACCENTS),
            ("background", "Background", BACKGROUNDS),
        ):
            row = hbox(spacing=2)
            for i, color in enumerate(options):
                sw = Swatch(color, int(self.config[key]) == i)
                sw.clicked.connect(lambda k=key, idx=i: self._choose(k, idx))
                row.addWidget(sw)
            row.addStretch(1)
            self.colors_layout.addWidget(label(title, "h3"))
            self.colors_layout.addLayout(row)
        self.colors_layout.addStretch(1)

    def _choose(self, key: str, value: object) -> None:
        self.config[key] = value
        self.preview.config = self.config
        self.preview.update()
        self._show(self._category)

    def _randomize(self) -> None:
        for cat, parts in PARTS.items():
            self.config[cat] = random.choice(parts).key
        self.config["skin"] = random.randrange(len(SKIN_TONES))
        self.config["cloth"] = random.randrange(len(CLOTH_COLORS))
        self.config["accent"] = random.randrange(len(ACCENTS))
        self.config["background"] = random.randrange(len(BACKGROUNDS))
        self._choose("hair", self.config["hair"])
