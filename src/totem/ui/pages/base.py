"""Base class for every page shown in the main content area."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget

from totem.app.commands import CommandRegistry
from totem.app.navigation import Route
from totem.core.context import AppContext
from totem.core.dto import ItemSummary
from totem.core.events import ItemsChanged

if TYPE_CHECKING:
    from totem.ui.buddy_controller import BuddyController
    from totem.ui.focus import FocusController


class Shell(Protocol):
    """What pages may ask of the main window. Keeps pages decoupled from it."""

    commands: CommandRegistry
    focus: "FocusController"
    buddy: "BuddyController"

    def edit_profile(self) -> None: ...

    def navigate(self, route: Route | str) -> None: ...
    def open_item(self, item: ItemSummary) -> None: ...
    def open_capture(self, target: str = "inbox") -> None: ...
    def open_palette(self, mode: str = "all") -> None: ...
    def toast(self, text: str) -> None: ...


class Page(QWidget):
    """A lazily-created page.

    Pages declare ``watch_kinds``; when items of those kinds change the page
    refreshes immediately if visible, otherwise on its next activation. Bursts
    of changes coalesce into a single refresh on the next event-loop turn.
    """

    title: str = ""
    watch_kinds: tuple[str, ...] = ()

    def __init__(self, ctx: AppContext, shell: Shell, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PageCanvas")
        self.ctx = ctx
        self.shell = shell
        self.route: Route | None = None
        self._dirty = True
        self._refresh_timer = QTimer(self, singleShot=True, interval=0)
        self._refresh_timer.timeout.connect(self._do_refresh)
        ctx.bus.subscribe(ItemsChanged, self._on_items_changed)

    def activate(self, route: Route) -> None:
        self.route = route
        if self._dirty:
            self._do_refresh()
        self.on_route(route)

    def on_route(self, route: Route) -> None:
        """Hook: react to the item id in the route (select/scroll to it)."""

    def refresh(self) -> None:
        """Hook: reload data from services and rebuild the view."""

    def focus_primary(self) -> None:
        """Hook: focus the page's main input (Ctrl+F target)."""

    def schedule_refresh(self) -> None:
        if self.isVisible():
            self._refresh_timer.start()
        else:
            self._dirty = True

    def _on_items_changed(self, event: ItemsChanged) -> None:
        if self.watch_kinds and event.touches(*self.watch_kinds):
            self.schedule_refresh()

    def _do_refresh(self) -> None:
        self._dirty = False
        self.refresh()
