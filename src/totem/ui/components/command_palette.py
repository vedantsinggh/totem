"""Command palette (Ctrl+K) and quick switcher (Ctrl+P)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QEvent, QModelIndex, QObject, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from totem.app.commands import CommandRegistry
from totem.core.context import AppContext
from totem.core.dto import ItemSummary
from totem.core.timeutil import relative_time
from totem.ui.components.basics import Divider, IconLabel, hbox, kbd, label, wrap
from totem.ui.components.overlay import Overlay
from totem.ui.theme import KIND_ICONS, icons, tokens

_ENTRY = Qt.ItemDataRole.UserRole
ROW_H = 38
HEADER_H = 28


@dataclass(frozen=True, slots=True)
class Entry:
    kind: str  # "header" | "command" | "item"
    title: str
    subtitle: str = ""
    icon: str = "hash"
    hint: str = ""
    payload: Any = None


class _Delegate(QStyledItemDelegate):
    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        entry: Entry = index.data(_ENTRY)
        return QSize(option.rect.width(), HEADER_H if entry and entry.kind == "header" else ROW_H)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        entry: Entry = index.data(_ENTRY)
        if entry is None:
            return
        p = tokens()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(option.rect).adjusted(6, 1, -6, -1)
        base = QFont(option.font)
        if entry.kind == "header":
            f = QFont(base)
            f.setPixelSize(11)
            f.setWeight(QFont.Weight.DemiBold)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6)
            painter.setFont(f)
            painter.setPen(QColor(p.text_tertiary))
            painter.drawText(r.adjusted(10, 6, 0, 0), Qt.AlignmentFlag.AlignVCenter, entry.title.upper())
            painter.restore()
            return

        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.bg_active))
            painter.drawRoundedRect(r, 6, 6)
        icon_color = p.accent_text if selected else p.text_tertiary
        painter.drawPixmap(int(r.left() + 10), int(r.center().y() - 8), icons.pixmap(entry.icon, icon_color, 16))

        hint_w = 0
        if entry.hint:
            f = QFont(base)
            f.setPixelSize(11)
            painter.setFont(f)
            hint_w = painter.fontMetrics().horizontalAdvance(entry.hint) + 12
            painter.setPen(QColor(p.text_tertiary))
            painter.drawText(r.adjusted(0, 0, -10, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, entry.hint)

        painter.setFont(base)
        fm = painter.fontMetrics()
        text_left = r.left() + 36
        avail = r.right() - text_left - hint_w - 16
        title = fm.elidedText(entry.title, Qt.TextElideMode.ElideRight, int(avail * (0.65 if entry.subtitle else 1)))
        painter.setPen(QColor(p.text))
        painter.drawText(QRectF(text_left, r.top(), avail, r.height()), Qt.AlignmentFlag.AlignVCenter, title)
        if entry.subtitle:
            tw = fm.horizontalAdvance(title) + 10
            sub = fm.elidedText(entry.subtitle, Qt.TextElideMode.ElideRight, int(avail - tw))
            painter.setPen(QColor(p.text_tertiary))
            painter.drawText(QRectF(text_left + tw, r.top(), avail - tw, r.height()), Qt.AlignmentFlag.AlignVCenter, sub)
        painter.restore()


class CommandPalette(Overlay):
    item_chosen = Signal(object)  # ItemSummary

    MAX_COMMANDS = 6
    MAX_ITEMS = 12

    def __init__(self, host: QWidget, ctx: AppContext, registry: CommandRegistry) -> None:
        super().__init__(host)
        self.ctx = ctx
        self.registry = registry
        self.mode = "all"

        self.input = QLineEdit()
        self.input.setObjectName("PaletteInput")
        self.input.installEventFilter(self)
        self.input.textChanged.connect(lambda _t: self._debounce.start())
        input_row = wrap(hbox(IconLabel("search", 18, "text_tertiary"), self.input, kbd("Esc"),
                              spacing=12, margins=(18, 14, 16, 14)))

        self.list = QListWidget()
        self.list.setItemDelegate(_Delegate(self.list))
        self.list.setUniformItemSizes(False)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFixedHeight(380)
        self.list.itemClicked.connect(lambda _i: self._execute())
        self.list.setContentsMargins(0, 0, 0, 0)

        footer = QHBoxLayout()
        footer.setContentsMargins(16, 8, 16, 8)
        footer.setSpacing(6)
        for key, text in (("↑↓", "navigate"), ("↵", "open"), ("Esc", "close")):
            footer.addWidget(kbd(key))
            footer.addWidget(label(text, "faint"))
            footer.addSpacing(8)
        footer.addStretch(1)
        self._mode_label = label("", "faint")
        footer.addWidget(self._mode_label)
        footer_w = wrap(footer, "PaletteFooter")

        self.panel_layout.addWidget(input_row)
        self.panel_layout.addWidget(Divider())
        list_wrap = wrap(hbox(self.list, margins=(0, 6, 0, 6)))
        self.panel_layout.addWidget(list_wrap)
        self.panel_layout.addWidget(footer_w)

        self._debounce = QTimer(self, singleShot=True, interval=70)
        self._debounce.timeout.connect(self._populate)

    # -- API ---------------------------------------------------------------
    def open_mode(self, mode: str = "all") -> None:
        self.mode = mode
        self.input.setPlaceholderText(
            "Search or run a command…" if mode == "all" else "Jump to a note, task, project…"
        )
        self._mode_label.setText("Commands & search" if mode == "all" else "Quick switcher")
        self.input.blockSignals(True)
        self.input.clear()
        self.input.blockSignals(False)
        self._populate()
        self.open()
        self.input.setFocus()

    # -- population --------------------------------------------------------
    def _populate(self) -> None:
        query = self.input.text().strip()
        entries: list[Entry] = []
        if self.mode == "all":
            commands = self.registry.search(query, self.MAX_COMMANDS if query else 8)
            if commands:
                entries.append(Entry("header", "Commands"))
                entries += [
                    Entry("command", c.title, c.section if query else "", c.icon or "command", c.shortcut or "", c.id)
                    for c in commands
                ]
        if query:
            results = self.ctx.search.search(query, limit=self.MAX_ITEMS)
            if results:
                entries.append(Entry("header", "Workspace"))
                entries += [self._item_entry(r.item, r.snippet) for r in results]
        else:
            recent = self.ctx.workspace.recently_opened(limit=8)
            if recent:
                entries.append(Entry("header", "Recent"))
                entries += [self._item_entry(i) for i in recent]
        if not entries:
            entries.append(Entry("header", "No results"))
        self._fill(entries)

    @staticmethod
    def _item_entry(item: ItemSummary, snippet: str = "") -> Entry:
        sub = snippet or f"{item.kind.capitalize()} · {relative_time(item.updated_at)}"
        return Entry("item", item.display_title, sub, KIND_ICONS.get(item.kind, "hash"), payload=item)

    def _fill(self, entries: list[Entry]) -> None:
        self.list.clear()
        for entry in entries:
            row = QListWidgetItem()
            row.setData(_ENTRY, entry)
            if entry.kind == "header":
                row.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list.addItem(row)
        self._move(0, start=-1)

    # -- keyboard ----------------------------------------------------------
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.input and event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            key = event.key()
            if key == Qt.Key.Key_Down:
                self._move(1)
                return True
            if key == Qt.Key.Key_Up:
                self._move(-1)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._execute()
                return True
            if key == Qt.Key.Key_Escape:
                self.close_overlay()
                return True
        return super().eventFilter(obj, event)

    def _move(self, step: int, start: int | None = None) -> None:
        count = self.list.count()
        if not count:
            return
        row = self.list.currentRow() if start is None else start
        for _ in range(count):
            row = (row + (step or 1)) % count
            if self.list.item(row).flags() & Qt.ItemFlag.ItemIsSelectable:
                self.list.setCurrentRow(row)
                self.list.scrollToItem(self.list.item(row))
                return

    def _execute(self) -> None:
        item = self.list.currentItem()
        if item is None:
            return
        entry: Entry = item.data(_ENTRY)
        if entry is None or entry.kind == "header":
            return
        self.close_overlay()
        if entry.kind == "command":
            self.registry.run(entry.payload)
        else:
            self.item_chosen.emit(entry.payload)
