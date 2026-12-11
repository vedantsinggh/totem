from __future__ import annotations

from totem.core.database import Database
from totem.core.events import EventBus, ItemsChanged


class Service:
    """Base for application services: owns transactions and publishes events."""

    def __init__(self, db: Database, bus: EventBus) -> None:
        self.db = db
        self.bus = bus

    def _changed(self, *kinds: str, ids: tuple[str, ...] = ()) -> None:
        self.bus.publish(ItemsChanged(kinds=frozenset(kinds), item_ids=frozenset(ids)))
