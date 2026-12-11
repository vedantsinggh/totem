"""Query construction for items. Repositories never commit; services do."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.interfaces import ORMOption

from totem.core.models import Item, ItemLink


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ItemRepository:
    def __init__(self, session: Session) -> None:
        self.s = session

    @staticmethod
    def live() -> Select[tuple[Item]]:
        return select(Item).where(Item.deleted_at.is_(None))

    def get(self, item_id: str, *, include_deleted: bool = False) -> Item | None:
        item = self.s.get(Item, item_id)
        if item is None or (item.deleted_at is not None and not include_deleted):
            return None
        return item

    def add(self, item: Item) -> Item:
        self.s.add(item)
        self.s.flush()
        return item

    def by_kind(
        self, kinds: Sequence[str], *, limit: int | None = None, parent_id: str | None = None
    ) -> list[Item]:
        stmt = self.live().where(Item.kind.in_(kinds))
        if parent_id is not None:
            stmt = stmt.where(Item.parent_id == parent_id)
        stmt = stmt.order_by(Item.updated_at.desc())
        if limit:
            stmt = stmt.limit(limit)
        return list(self.s.scalars(stmt))

    def children(self, parent_id: str) -> list[Item]:
        stmt = self.live().where(Item.parent_id == parent_id).order_by(Item.sort_order, Item.title)
        return list(self.s.scalars(stmt))

    def pinned(self, limit: int = 20) -> list[Item]:
        stmt = self.live().where(Item.is_pinned.is_(True)).order_by(Item.sort_order, Item.title)
        return list(self.s.scalars(stmt.limit(limit)))

    def recently_opened(self, limit: int = 8) -> list[Item]:
        stmt = (
            self.live()
            .where(Item.last_opened_at.is_not(None))
            .order_by(Item.last_opened_at.desc())
            .limit(limit)
        )
        return list(self.s.scalars(stmt))

    def count(self, kind: str) -> int:
        stmt = select(func.count()).select_from(Item).where(
            Item.kind == kind, Item.deleted_at.is_(None)
        )
        return int(self.s.scalar(stmt) or 0)

    def search(
        self,
        query: str,
        *,
        limit: int = 30,
        kinds: Sequence[str] | None = None,
        options: Sequence[ORMOption] = (),
    ) -> list[Item]:
        """Substring match on title or body (case-insensitive for ASCII).

        Adequate for thousands of items. Milestone 5 moves search to an
        SQLite FTS5 index behind this same method signature.
        """
        pattern = f"%{_escape_like(query)}%"
        stmt = self.live().where(
            or_(Item.title.ilike(pattern, escape="\\"), Item.content.ilike(pattern, escape="\\"))
        )
        if kinds:
            stmt = stmt.where(Item.kind.in_(kinds))
        stmt = stmt.order_by(Item.updated_at.desc()).limit(limit).options(*options)
        return list(self.s.scalars(stmt))

    def backlinks(self, target_id: str) -> list[Item]:
        stmt = (
            self.live()
            .join(ItemLink, ItemLink.source_id == Item.id)
            .where(ItemLink.target_id == target_id)
            .order_by(Item.updated_at.desc())
        )
        return list(self.s.scalars(stmt))
