"""Navigation state with browser-style history (Qt-free, unit tested)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Route:
    module: str
    item_id: str | None = None

    def __str__(self) -> str:
        return f"{self.module}/{self.item_id}" if self.item_id else self.module


NavigationListener = Callable[[Route], None]


class Navigator:
    MAX_HISTORY = 100

    def __init__(self, initial: Route) -> None:
        self._history: list[Route] = [initial]
        self._index = 0
        self._listeners: list[NavigationListener] = []

    @property
    def current(self) -> Route:
        return self._history[self._index]

    @property
    def can_go_back(self) -> bool:
        return self._index > 0

    @property
    def can_go_forward(self) -> bool:
        return self._index < len(self._history) - 1

    def subscribe(self, listener: NavigationListener) -> None:
        self._listeners.append(listener)

    def go(self, route: Route | str) -> None:
        route = Route(route) if isinstance(route, str) else route
        if route == self.current:
            self._emit()  # re-activating the current page still refreshes it
            return
        del self._history[self._index + 1 :]
        self._history.append(route)
        if len(self._history) > self.MAX_HISTORY:
            del self._history[0]
        self._index = len(self._history) - 1
        self._emit()

    def back(self) -> None:
        if self.can_go_back:
            self._index -= 1
            self._emit()

    def forward(self) -> None:
        if self.can_go_forward:
            self._index += 1
            self._emit()

    def _emit(self) -> None:
        for listener in list(self._listeners):
            listener(self.current)
