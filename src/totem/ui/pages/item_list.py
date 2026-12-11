"""Generic list page for an item kind.

Modules whose dedicated editors arrive in later milestones use this page so
their data is already browsable, creatable, pinnable, renamable and
deletable today. A module replaces it by registering its own page class.
"""

from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFrame, QMenu, QWidget

from totem.app.navigation import Route
from totem.core.dto import ItemSummary
from totem.ui.components.basics import Button, IconLabel, hbox, label
from totem.ui.components.page_header import PageHeader, scrolling_column
from totem.ui.components.panel import Panel
from totem.ui.components.rows import HoverRow, ItemRow
from totem.ui.dialogs.prompt import TextPromptDialog
from totem.ui.pages.base import Page


class Banner(QFrame):
    def __init__(self, text: str, icon: str = "info", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Banner")
        from totem.ui.doodles.widgets import MascotWidget

        tot = MascotWidget("curious", 30, body=False)
        self.setLayout(hbox(tot, label(text, "caption", wrap=True), spacing=12, margins=(12, 8, 14, 8)))


def item_context_menu(page: Page, item: ItemSummary, parent: QWidget) -> QMenu:
    ws = page.ctx.workspace
    menu = QMenu(parent)
    menu.addAction("Open", lambda: page.shell.open_item(item))
    menu.addSeparator()
    menu.addAction("Unpin" if item.is_pinned else "Pin to sidebar", lambda: ws.set_pinned(item.id, not item.is_pinned))
    fav = QAction("Favorite", menu, checkable=True)
    fav.setChecked(item.is_favorite)
    fav.toggled.connect(lambda on: ws.set_favorite(item.id, on))
    menu.addAction(fav)

    def rename() -> None:
        title = TextPromptDialog.ask(parent.window(), "Rename", "New name:", item.title, ok_text="Rename")
        if title:
            ws.rename(item.id, title)

    menu.addAction("Rename…", rename)
    menu.addSeparator()

    def delete() -> None:
        ws.delete(item.id)
        page.shell.toast(f"Moved “{item.display_title}” to trash")

    menu.addAction("Move to trash", delete)
    return menu


class ItemListPage(Page):
    kind: str = "note"
    icon: str = "note"
    subtitle: str = ""
    list_title: str = "All"
    new_label: str | None = "New"
    prompt_title: str = "New item"
    milestone_note: str = ""
    empty_text: str = "Nothing here yet."

    def __init__(self, ctx, shell, parent=None) -> None:  # noqa: ANN001
        super().__init__(ctx, shell, parent)
        if not self.watch_kinds:
            self.watch_kinds = (self.kind,)
        self.scroll, self.body = scrolling_column(self)
        self.header = PageHeader(self.title, self.subtitle, self.icon)
        if self.new_label:
            self.header.add_action(Button(self.new_label, "primary", icon_name="plus", on_click=self.create_new))
        self.body.addWidget(self.header)
        if self.milestone_note:
            self.body.addWidget(Banner(self.milestone_note))
        self.build_extra()
        self.list_panel = Panel(self.list_title, empty_text=self.empty_text)
        self.body.addWidget(self.list_panel)
        self.body.addStretch(1)
        self._rows: dict[str, HoverRow] = {}

    # -- hooks for subclasses ----------------------------------------------
    def build_extra(self) -> None:
        """Add widgets between the header and the list."""

    def load(self) -> list:
        return self.ctx.workspace.list(self.kind)

    def make_row(self, entry) -> HoverRow:  # noqa: ANN001
        return ItemRow(entry, show_kind_icon=True)

    def summary_of(self, entry) -> ItemSummary | None:  # noqa: ANN001
        return entry if isinstance(entry, ItemSummary) else self.ctx.workspace.get(entry.id)

    def create(self, title: str) -> ItemSummary | None:
        return self.ctx.workspace.create(self.kind, title)

    # -- behavior ------------------------------------------------------------
    def refresh(self) -> None:
        entries = self.load()
        self._rows = {}
        rows = []
        for entry in entries:
            row = self.make_row(entry)
            row.activated.connect(lambda e=entry: self._open(e))
            row.context_requested.connect(lambda pos, e=entry, r=row: self._context(e, r, pos))
            self._rows[entry.id] = row
            rows.append(row)
        self.list_panel.set_rows(rows, count=len(rows))
        if self.route:
            self.on_route(self.route)

    def on_route(self, route: Route) -> None:
        for item_id, row in self._rows.items():
            row.set_selected(item_id == route.item_id)
        if route.item_id and route.item_id in self._rows:
            self.scroll.ensureWidgetVisible(self._rows[route.item_id], 0, 80)

    def create_new(self) -> None:
        title = TextPromptDialog.ask(self.window(), self.prompt_title, "Give it a name:")
        if title:
            created = self.create(title)
            if created:
                self.shell.open_item(created)

    def _open(self, entry) -> None:  # noqa: ANN001
        summary = self.summary_of(entry)
        if summary:
            self.shell.open_item(summary)

    def _context(self, entry, row: QWidget, pos) -> None:  # noqa: ANN001
        summary = self.summary_of(entry)
        if summary:
            item_context_menu(self, summary, row).exec(pos)
