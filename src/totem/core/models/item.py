"""The workspace item model.

Design: every piece of user content — note, task, project, journal entry,
collection, collection entry, inbox capture — is an :class:`Item`. Items share
identity, title, markdown body, hierarchy (``parent_id``), pin/favorite flags,
tags, links and timestamps. That uniform core is what makes global search,
"recently opened", pinning, nesting and backlinks work for every content type
without per-module code.

Kind-specific *queryable* fields (task due dates, project status, journal
day) live in small one-to-one detail tables so they can be indexed and
filtered efficiently. Free-form, user-defined fields (collection properties)
live in the ``properties`` JSON column.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import Column, ForeignKey, Index, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from totem.core.models.base import Base, TimestampMixin, new_id

if TYPE_CHECKING:
    from totem.core.models.details import JournalDetails, ProjectDetails, TaskDetails
    from totem.core.models.tag import Tag


class ItemKind(StrEnum):
    NOTE = "note"
    TASK = "task"
    PROJECT = "project"
    JOURNAL = "journal"
    COLLECTION = "collection"
    ENTRY = "entry"  # a record inside a collection
    CAPTURE = "capture"  # unprocessed inbox capture
    SCRATCH = "scratch"  # the single always-there scratchpad


item_tags = Table(
    "item_tags",
    Base.metadata,
    Column("item_id", ForeignKey("items.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class Item(TimestampMixin, Base):
    __tablename__ = "items"
    __table_args__ = (Index("ix_items_kind_deleted_updated", "kind", "deleted_at", "updated_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(500), default="")
    # Deferred: list views never load note bodies.
    content: Mapped[str] = mapped_column(Text, default="", deferred=True)
    parent_id: Mapped[str | None] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), index=True, default=None
    )
    sort_order: Mapped[float] = mapped_column(default=0.0)
    icon: Mapped[str | None] = mapped_column(String(64), default=None)
    is_pinned: Mapped[bool] = mapped_column(default=False, index=True)
    is_favorite: Mapped[bool] = mapped_column(default=False)
    # Reassign (don't mutate in place): plain JSON columns don't track mutation.
    properties: Mapped[dict[str, Any]] = mapped_column(default=dict)
    last_opened_at: Mapped[datetime | None] = mapped_column(index=True, default=None)
    # Soft delete: keeps a trash and gives a future sync layer tombstones.
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)

    task: Mapped["TaskDetails | None"] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        foreign_keys="TaskDetails.item_id",
        uselist=False,
    )
    project: Mapped["ProjectDetails | None"] = relationship(
        back_populates="item", cascade="all, delete-orphan", uselist=False
    )
    journal: Mapped["JournalDetails | None"] = relationship(
        back_populates="item", cascade="all, delete-orphan", uselist=False
    )
    tags: Mapped[list["Tag"]] = relationship(secondary=item_tags, back_populates="items")

    def __repr__(self) -> str:
        return f"<Item {self.kind} {self.id[:8]} {self.title!r}>"


class ItemLink(Base):
    """Directed link between two items (``[[wiki links]]``, references).

    Backlinks are the reverse lookup on ``target_id``.
    """

    __tablename__ = "item_links"

    source_id: Mapped[str] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), primary_key=True
    )
    target_id: Mapped[str] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), primary_key=True, index=True
    )
