"""Inbox: a frictionless landing zone, processed into tasks or notes later."""

from __future__ import annotations

from totem.core.dto import ItemSummary
from totem.core.models import ItemKind
from totem.ui.components.basics import Button
from totem.ui.components.capture import CaptureBar
from totem.ui.components.rows import ItemRow
from totem.ui.pages.item_list import ItemListPage


class InboxRow(ItemRow):
    def __init__(self, item: ItemSummary, page: "InboxPage") -> None:
        super().__init__(item, show_kind_icon=True)
        self._actions: list[Button] = []
        for text, icon, handler in (
            ("Task", "tasks", lambda: page.process(item, ItemKind.TASK)),
            ("Note", "note", lambda: page.process(item, ItemKind.NOTE)),
            ("Done", "check", lambda: page.dismiss(item)),
        ):
            btn = Button(text, "link", icon_name=icon, on_click=handler)
            btn.setToolTip({"Task": "Convert to task", "Note": "Convert to note", "Done": "Mark done"}[text])
            btn.setProperty("label", text)
            self.row.addWidget(btn)
            self._actions.append(btn)

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        compact = self.width() < 460
        for btn in self._actions:
            btn.setText("" if compact else btn.property("label"))


class InboxPage(ItemListPage):
    title = "Inbox"
    kind = "capture"
    icon = "inbox"
    subtitle = "Capture first, organize later. Process each item into a task or note."
    list_title = "Unprocessed"
    new_label = None
    empty_text = "Inbox zero. Anything you capture lands here."

    def build_extra(self) -> None:
        self.capture = CaptureBar(self.ctx, target="inbox", show_targets=False)
        self.body.addWidget(self.capture)

    def load(self) -> list[ItemSummary]:
        # Oldest first: process in the order things arrived.
        return list(reversed(self.ctx.workspace.list(ItemKind.CAPTURE)))

    def make_row(self, entry: ItemSummary) -> InboxRow:
        return InboxRow(entry, self)

    def process(self, item: ItemSummary, kind: ItemKind) -> None:
        self.ctx.workspace.convert(item.id, kind)
        self.shell.toast(f"Moved to {'Tasks' if kind is ItemKind.TASK else 'Notes'}")

    def dismiss(self, item: ItemSummary) -> None:
        self.ctx.workspace.delete(item.id)
        self.shell.toast("Marked done")

    def focus_primary(self) -> None:
        self.capture.input.setFocus()
