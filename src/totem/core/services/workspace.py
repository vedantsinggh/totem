"""Kind-agnostic operations on workspace items."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sqlalchemy import or_, update
from sqlalchemy.orm import undefer

from totem.core.dto import ItemSummary, NoteCard
from totem.core.models import Item, ItemKind, TaskDetails
from totem.core.repositories import ItemRepository, TagRepository
from totem.core.services.base import Service
from totem.core.timeutil import utcnow


class ItemNotFoundError(LookupError):
    pass


class WorkspaceService(Service):
    def create(
        self,
        kind: ItemKind | str,
        title: str = "",
        *,
        content: str = "",
        parent_id: str | None = None,
        properties: dict[str, Any] | None = None,
        tags: Iterable[str] = (),
    ) -> ItemSummary:
        kind = ItemKind(kind)
        with self.db.session() as s:
            item = Item(
                kind=kind.value,
                title=title.strip(),
                content=content,
                parent_id=parent_id,
                properties=dict(properties or {}),
            )
            if tags:
                item.tags = TagRepository(s).get_or_create(tags)
            ItemRepository(s).add(item)
            summary = ItemSummary.of(item)
        self._changed(kind.value, ids=(summary.id,))
        return summary

    def get(self, item_id: str) -> ItemSummary | None:
        with self.db.session() as s:
            item = ItemRepository(s).get(item_id)
            return ItemSummary.of(item) if item else None

    def content(self, item_id: str) -> str:
        with self.db.session() as s:
            return self._require(ItemRepository(s), item_id).content

    def rename(self, item_id: str, title: str) -> None:
        self._update(item_id, title=title.strip())

    def set_content(self, item_id: str, content: str) -> None:
        self._update(item_id, content=content)

    def set_pinned(self, item_id: str, pinned: bool) -> None:
        self._update(item_id, is_pinned=pinned)

    def set_favorite(self, item_id: str, favorite: bool) -> None:
        self._update(item_id, is_favorite=favorite)

    def mark_opened(self, item_id: str) -> None:
        with self.db.session() as s:
            kind = self._require(ItemRepository(s), item_id).kind
            # Opening is not an edit. Assigning updated_at to itself stops the
            # ORM-level ``onupdate`` from bumping it.
            s.execute(
                update(Item)
                .where(Item.id == item_id)
                .values(last_opened_at=utcnow(), updated_at=Item.updated_at)
                .execution_options(synchronize_session=False)
            )
        self._changed(kind, ids=(item_id,))

    def delete(self, item_id: str) -> None:
        """Move to trash (soft delete), including descendants' visibility."""
        with self.db.session() as s:
            item = self._require(ItemRepository(s), item_id)
            item.deleted_at = utcnow()
            item.is_pinned = False
            kind = item.kind
        self._changed(kind, ids=(item_id,))

    def restore(self, item_id: str) -> None:
        with self.db.session() as s:
            item = self._require(ItemRepository(s), item_id, include_deleted=True)
            item.deleted_at = None
            kind = item.kind
        self._changed(kind, ids=(item_id,))

    def convert(self, item_id: str, kind: ItemKind | str) -> ItemSummary:
        """Change an item's kind, e.g. process an inbox capture into a task."""
        kind = ItemKind(kind)
        with self.db.session() as s:
            item = self._require(ItemRepository(s), item_id)
            old_kind = item.kind
            item.kind = kind.value
            if kind is ItemKind.TASK and item.task is None:
                item.task = TaskDetails()
            summary = ItemSummary.of(item)
        self._changed(old_kind, kind.value, ids=(item_id,))
        return summary

    def set_color(self, item_id: str, color: str | None) -> None:
        with self.db.session() as s:
            item = self._require(ItemRepository(s), item_id)
            props = dict(item.properties or {})
            if color:
                props["color"] = color
            else:
                props.pop("color", None)
            item.properties = props
            kind = item.kind
        self._changed(kind, ids=(item_id,))

    def note_cards(self, query: str = "", limit: int = 300) -> list[NoteCard]:
        """Notes for the card grid: favorites first, then most recently edited."""
        with self.db.session() as s:
            stmt = (
                ItemRepository.live()
                .where(Item.kind == ItemKind.NOTE.value)
                .options(undefer(Item.content))
                .order_by(Item.is_favorite.desc(), Item.updated_at.desc())
                .limit(limit)
            )
            if query.strip():
                pattern = f"%{query.strip()}%"
                stmt = stmt.where(or_(Item.title.ilike(pattern), Item.content.ilike(pattern)))
            return [
                NoteCard(ItemSummary.of(i), " ".join(i.content.split())[:220]) for i in s.scalars(stmt)
            ]

    def scratchpad(self) -> ItemSummary:
        """The single scratchpad item, created on first use."""
        with self.db.session() as s:
            item = s.scalar(
                ItemRepository.live().where(Item.kind == ItemKind.SCRATCH.value).limit(1)
            )
            if item is None:
                item = ItemRepository(s).add(Item(kind=ItemKind.SCRATCH.value, title="Scratchpad"))
            return ItemSummary.of(item)

    def list(self, kind: ItemKind | str, *, limit: int | None = None) -> list[ItemSummary]:
        with self.db.session() as s:
            return [ItemSummary.of(i) for i in ItemRepository(s).by_kind([ItemKind(kind).value], limit=limit)]

    def children(self, parent_id: str) -> list[ItemSummary]:
        with self.db.session() as s:
            return [ItemSummary.of(i) for i in ItemRepository(s).children(parent_id)]

    def pinned(self) -> list[ItemSummary]:
        with self.db.session() as s:
            return [ItemSummary.of(i) for i in ItemRepository(s).pinned()]

    def recently_opened(self, limit: int = 8) -> list[ItemSummary]:
        with self.db.session() as s:
            return [ItemSummary.of(i) for i in ItemRepository(s).recently_opened(limit)]

    def count(self, kind: ItemKind | str) -> int:
        with self.db.session() as s:
            return ItemRepository(s).count(ItemKind(kind).value)

    def tags_of(self, item_id: str) -> list[str]:
        with self.db.session() as s:
            return sorted(t.name for t in self._require(ItemRepository(s), item_id).tags)

    def set_tags(self, item_id: str, names: Iterable[str]) -> None:
        with self.db.session() as s:
            item = self._require(ItemRepository(s), item_id)
            item.tags = TagRepository(s).get_or_create(names)
            item.updated_at = utcnow()
            kind = item.kind
        self._changed(kind, ids=(item_id,))

    # -- helpers ---------------------------------------------------------
    def _update(self, item_id: str, **fields: Any) -> None:
        with self.db.session() as s:
            item = self._require(ItemRepository(s), item_id)
            for name, value in fields.items():
                setattr(item, name, value)
            kind = item.kind
        self._changed(kind, ids=(item_id,))

    @staticmethod
    def _require(repo: ItemRepository, item_id: str, *, include_deleted: bool = False) -> Item:
        item = repo.get(item_id, include_deleted=include_deleted)
        if item is None:
            raise ItemNotFoundError(item_id)
        return item
