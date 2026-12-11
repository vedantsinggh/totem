"""In-process publish/subscribe.

Services publish domain events after committing; UI pages subscribe to
refresh themselves. The bus is plain Python (no Qt) so services stay
testable headless. Handlers run synchronously on the publishing thread;
services are called from the UI thread, so handlers may touch widgets.
Background workers must hand results back to the UI thread before calling
services (see the AI module in a later milestone).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

log = logging.getLogger(__name__)

E = TypeVar("E")


@dataclass(frozen=True, slots=True)
class ItemsChanged:
    """Items of the given kinds were created, updated or deleted."""

    kinds: frozenset[str]
    item_ids: frozenset[str] = field(default_factory=frozenset)

    def touches(self, *kinds: str) -> bool:
        return not kinds or bool(self.kinds.intersection(kinds))


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_type: type[E], handler: Callable[[E], None]) -> Callable[[], None]:
        self._handlers[event_type].append(handler)

        def unsubscribe() -> None:
            try:
                self._handlers[event_type].remove(handler)
            except ValueError:
                pass

        return unsubscribe

    def publish(self, event: object) -> None:
        for handler in list(self._handlers.get(type(event), ())):
            try:
                handler(event)
            except Exception:  # one faulty subscriber must not break the others
                log.exception("Event handler failed for %s", type(event).__name__)
