"""Notes: a colorful card wall, and a calm editor behind every card.

The editor is deliberately plain for now (title + text, autosaved); the
Markdown editor with backlinks arrives in Milestone 2 behind the same route.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QMenu, QPlainTextEdit, QStackedWidget, QVBoxLayout, QWidget

from totem.app.navigation import Route
from totem.core.dto import ItemSummary
from totem.core.models import ItemKind
from totem.ui.components.basics import Button, IconButton, hbox, label
from totem.ui.components.page_header import PageColumn, scrolling_column
from totem.modules.notes.cards import CardGrid, NewNoteCard, NoteCardWidget
from totem.ui.pages.base import Page
from totem.ui.theme import manager, tokens
from totem.ui.theme.tokens import NOTE_COLORS, note_color


class ColorDot(QWidget):
    clicked = Signal(str)

    def __init__(self, key: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self.selected = False
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(key.capitalize())
        manager().changed.connect(self.update)

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.key)

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.selected:
            painter.setPen(QPen(QColor(tokens().doodle_ink), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QRectF(1.5, 1.5, 23, 23))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(NOTE_COLORS[self.key]))
        painter.drawEllipse(QRectF(6, 6, 14, 14))


class NoteEditor(QWidget):
    """Title + body with debounced autosave. Flushes on leave."""

    back = Signal()

    def __init__(self, ctx, shell, parent: QWidget | None = None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.ctx, self.shell = ctx, shell
        self.item: ItemSummary | None = None
        self._loading = False
        self._dirty = False

        self.back_btn = Button("Notes", "ghost", icon_name="arrow-left", on_click=self._go_back)
        self.dots = [ColorDot(k) for k in NOTE_COLORS]
        for dot in self.dots:
            dot.clicked.connect(self._set_color)
        self.star = IconButton("star", "Favorite", size=30)
        self.star.setCheckable(True)
        self.star.clicked.connect(self._toggle_star)
        self.delete_btn = IconButton("trash", "Move to trash", size=30)
        self.delete_btn.clicked.connect(self._delete)
        self.status = label("", "faint")

        self.title = QLineEdit()
        self.title.setProperty("variant", "title")
        self.title.setPlaceholderText("Untitled")
        self.title.textEdited.connect(self._edited)
        self.title.returnPressed.connect(lambda: self.body.setFocus())
        self.body = QPlainTextEdit()
        self.body.setProperty("variant", "page")
        self.body.setPlaceholderText("Start writing…")
        self.body.textChanged.connect(self._edited)
        self.accent = QWidget()
        self.accent.setFixedSize(56, 8)

        toolbar = hbox(self.back_btn, None, *self.dots, 8, self.star, self.delete_btn, spacing=2)
        self.column = PageColumn()
        self.column.inner.setMaximumWidth(860)
        self.column.body.setSpacing(12)
        self.column.body.addLayout(toolbar)
        self.column.body.addSpacing(10)
        self.column.body.addWidget(self.accent)
        self.column.body.addWidget(self.title)
        self.column.body.addWidget(self.status)
        self.column.body.addWidget(self.body, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.column)

        self._save_timer = QTimer(self, singleShot=True, interval=600)
        self._save_timer.timeout.connect(self.save)

    def load(self, item: ItemSummary) -> None:
        self.save()
        self.item = item
        self._loading = True
        self.title.setText(item.title)
        self.body.setPlainText(self.ctx.workspace.content(item.id))
        self._loading = False
        self.status.setText("")
        self.star.setChecked(item.is_favorite)
        self._paint_color(item.color)
        if not item.title:
            self.title.setFocus()

    @property
    def dirty(self) -> bool:
        return self._dirty

    def save(self) -> None:
        if self.item is None or not self._dirty:
            return
        self._save_timer.stop()
        self._dirty = False
        ws = self.ctx.workspace
        title = self.title.text().strip()
        if title != self.item.title:
            ws.rename(self.item.id, title)
        ws.set_content(self.item.id, self.body.toPlainText())
        self.item = ws.get(self.item.id) or self.item
        self.status.setText("Saved")

    def _edited(self) -> None:
        if not self._loading and self.item is not None:
            self._dirty = True
            self.status.setText("Editing…")
            self._save_timer.start()

    def _paint_color(self, key: str | None) -> None:
        if self.item is None:
            return
        color = note_color(key, self.item.id)
        self.accent.setStyleSheet(f"background: {color}; border-radius: 4px;")
        for dot in self.dots:
            dot.selected = NOTE_COLORS[dot.key] == color
            dot.update()

    def _set_color(self, key: str) -> None:
        if self.item:
            self.ctx.workspace.set_color(self.item.id, key)
            self._paint_color(key)

    def _toggle_star(self) -> None:
        if self.item:
            self.ctx.workspace.set_favorite(self.item.id, self.star.isChecked())

    def _delete(self) -> None:
        if self.item:
            self._save_timer.stop()
            self._dirty = False
            self.ctx.workspace.delete(self.item.id)
            self.shell.toast("Note moved to trash")
            self.item = None
            self.back.emit()

    def _go_back(self) -> None:
        self.save()
        self.back.emit()


class NotesPage(Page):
    title = "Notes"
    watch_kinds = ("note",)

    def __init__(self, ctx, shell, parent=None) -> None:  # noqa: ANN001
        super().__init__(ctx, shell, parent)
        self.stack = QStackedWidget()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.stack)

        # Card wall
        wall = QWidget()
        _, body = scrolling_column(wall)
        body.setSpacing(18)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter notes…")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(280)
        self.search.textChanged.connect(lambda _t: self._filter_timer.start())
        body.addLayout(hbox(label("Notes", "display"), None, self.search, spacing=12))
        self.grid = CardGrid()
        body.addWidget(self.grid)
        body.addStretch(1)
        self.stack.addWidget(wall)

        self.editor = NoteEditor(ctx, shell)
        self.editor.back.connect(lambda: shell.navigate("notes"))
        self.stack.addWidget(self.editor)

        self._filter_timer = QTimer(self, singleShot=True, interval=150)
        self._filter_timer.timeout.connect(self.refresh)

    # -- page hooks ----------------------------------------------------------
    def refresh(self) -> None:
        if self.stack.currentWidget() is self.editor and self.editor.dirty:
            return  # don't rebuild the wall under an active edit
        widgets: list[QWidget] = []
        if not self.search.text().strip():
            new = NewNoteCard()
            new.clicked.connect(self.create_new)
            widgets.append(new)
        for card in self.ctx.workspace.note_cards(self.search.text()):
            w = NoteCardWidget(card)
            w.opened.connect(self.shell.open_item)
            w.context.connect(self._menu)
            widgets.append(w)
        self.grid.set_cards(widgets)

    def on_route(self, route: Route) -> None:
        item = self.ctx.workspace.get(route.item_id) if route.item_id else None
        if item and item.kind == ItemKind.NOTE.value:
            self.editor.load(item)
            self.stack.setCurrentWidget(self.editor)
        else:
            self.editor.save()
            self.stack.setCurrentWidget(self.stack.widget(0))
            self.refresh()

    def focus_primary(self) -> None:
        if self.stack.currentWidget() is self.editor:
            self.editor.body.setFocus()
        else:
            self.search.setFocus()

    def hideEvent(self, e) -> None:  # noqa: ANN001
        self.editor.save()  # leaving the page never loses typing
        super().hideEvent(e)

    # -- actions -------------------------------------------------------------
    def create_new(self) -> None:
        self.shell.open_item(self.ctx.workspace.create(ItemKind.NOTE, ""))

    def _menu(self, item: ItemSummary, pos) -> None:  # noqa: ANN001
        ws = self.ctx.workspace
        menu = QMenu(self)
        menu.addAction("Open", lambda: self.shell.open_item(item))
        menu.addAction("Remove star" if item.is_favorite else "Star",
                       lambda: ws.set_favorite(item.id, not item.is_favorite))
        menu.addAction("Unpin from sidebar" if item.is_pinned else "Pin to sidebar",
                       lambda: ws.set_pinned(item.id, not item.is_pinned))
        colors = menu.addMenu("Color")
        for key in NOTE_COLORS:
            action = QAction(key.capitalize(), colors, checkable=True)
            action.setChecked(item.color == key)
            action.triggered.connect(lambda _=False, k=key: ws.set_color(item.id, k))
            colors.addAction(action)
        menu.addSeparator()
        menu.addAction("Move to trash", lambda: (ws.delete(item.id), self.shell.toast("Note moved to trash")))
        menu.exec(pos)
