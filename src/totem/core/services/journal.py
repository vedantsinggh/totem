from __future__ import annotations

from datetime import date

from sqlalchemy import select

from totem.core.dto import ItemSummary
from totem.core.models import Item, ItemKind, JournalDetails
from totem.core.repositories import ItemRepository
from totem.core.services.base import Service
from totem.core.timeutil import local_today


class JournalService(Service):
    def entry_for(self, day: date | None = None, *, create: bool = True) -> ItemSummary | None:
        """Return the entry for ``day`` (default: today), creating it if asked."""
        day = day or local_today()
        created = False
        with self.db.session() as s:
            item = s.scalar(
                select(Item)
                .join(JournalDetails, JournalDetails.item_id == Item.id)
                .where(JournalDetails.entry_date == day, Item.deleted_at.is_(None))
            )
            if item is None:
                if not create:
                    return None
                # A trashed entry for that day still owns the unique date: revive it.
                details = s.scalar(select(JournalDetails).where(JournalDetails.entry_date == day))
                if details is not None:
                    item = details.item
                    item.deleted_at = None
                else:
                    item = Item(kind=ItemKind.JOURNAL.value, title=day.strftime("%A, %B %-d, %Y"))
                    item.journal = JournalDetails(entry_date=day)
                    ItemRepository(s).add(item)
                created = True
            summary = ItemSummary.of(item)
        if created:  # reads must not publish: subscribers would refresh in a loop
            self._changed(ItemKind.JOURNAL.value, ids=(summary.id,))
        return summary

    MOODS = (1, 2, 3, 4, 5)

    def set_mood(self, mood: int | None, day: date | None = None) -> None:
        """Record how the day feels (1 = rough … 5 = great) on its journal entry."""
        if mood is not None and mood not in self.MOODS:
            raise ValueError(f"mood must be one of {self.MOODS}")
        entry = self.entry_for(day)
        with self.db.session() as s:
            item = s.get(Item, entry.id)
            props = dict(item.properties or {})
            if mood is None:
                props.pop("mood", None)
            else:
                props["mood"] = mood
            item.properties = props  # reassign: JSON columns don't track mutation
        self._changed(ItemKind.JOURNAL.value, ids=(entry.id,))

    def mood(self, day: date | None = None) -> int | None:
        entry = self.entry_for(day, create=False)
        if entry is None:
            return None
        with self.db.session() as s:
            return (s.get(Item, entry.id).properties or {}).get("mood")
