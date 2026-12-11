from __future__ import annotations

from totem.ui.components.basics import Button
from totem.ui.pages.item_list import ItemListPage


class JournalPage(ItemListPage):
    title = "Journal"
    kind = "journal"
    icon = "journal"
    subtitle = "One entry per day."
    list_title = "Entries"
    new_label = None
    empty_text = "No entries yet. Start with today."

    def build_extra(self) -> None:
        self.header.add_action(Button("Today’s entry", "primary", icon_name="calendar", on_click=self.open_today))

    def open_today(self) -> None:
        entry = self.ctx.journal.entry_for()
        if entry:
            self.shell.open_item(entry)
