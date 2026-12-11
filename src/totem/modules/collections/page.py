from __future__ import annotations

from totem.app.navigation import Route
from totem.core.dto import ItemSummary
from totem.core.models import ItemKind
from totem.ui.components.basics import Button
from totem.ui.components.panel import Panel
from totem.ui.components.rows import ItemRow
from totem.ui.dialogs.prompt import TextPromptDialog
from totem.ui.pages.item_list import ItemListPage


class CollectionsPage(ItemListPage):
    """Collections and their entries.

    A collection is an item; its entries are child items whose user-defined
    fields live in ``Item.properties``. The property schema editor and table
    views arrive in Milestone 3; the data model is ready now.
    """

    title = "Collections"
    kind = "collection"
    icon = "collection"
    subtitle = "Structured lists: books, courses, papers, goals — anything."
    list_title = "All collections"
    new_label = "New collection"
    prompt_title = "New collection"
    watch_kinds = ("collection", "entry")
    milestone_note = "Custom fields and table/board views for collections arrive in Milestone 3."
    empty_text = "No collections yet. Try “Reading list” or “Courses”."

    def build_extra(self) -> None:
        self.entries_panel = Panel("Entries", icon="hash", empty_text="This collection is empty.")
        self.entries_panel.add_header_action(Button("Add entry", "link", icon_name="plus", on_click=self._add_entry))
        self.entries_panel.hide()
        self.body.addWidget(self.entries_panel)
        self._current: ItemSummary | None = None

    def on_route(self, route: Route) -> None:
        super().on_route(route)
        self._current = self.ctx.workspace.get(route.item_id) if route.item_id else None
        if self._current and self._current.kind == ItemKind.ENTRY.value and self._current.parent_id:
            self._current = self.ctx.workspace.get(self._current.parent_id)
        self._show_entries()

    def refresh(self) -> None:
        super().refresh()
        self._show_entries()

    def _show_entries(self) -> None:
        current = getattr(self, "_current", None)
        if not current:
            self.entries_panel.hide()
            return
        self.entries_panel.title_label.setText(current.display_title)
        rows = []
        for child in self.ctx.workspace.children(current.id):
            row = ItemRow(child)
            row.activated.connect(lambda c=child: self.ctx.workspace.mark_opened(c.id))
            rows.append(row)
        self.entries_panel.set_rows(rows, count=len(rows))
        self.entries_panel.show()

    def _add_entry(self) -> None:
        if not self._current:
            return
        title = TextPromptDialog.ask(self.window(), "New entry", f"Add to {self._current.display_title}:")
        if title:
            self.ctx.workspace.create(ItemKind.ENTRY, title, parent_id=self._current.id)
