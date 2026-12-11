from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from totem.core.models.base import Base, new_id
from totem.core.models.item import item_tags

if TYPE_CHECKING:
    from totem.core.models.item import Item


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    # NOCASE: "Work" and "work" are the same tag.
    name: Mapped[str] = mapped_column(String(80, collation="NOCASE"), unique=True)
    color: Mapped[str | None] = mapped_column(String(16), default=None)

    items: Mapped[list["Item"]] = relationship(secondary=item_tags, back_populates="tags")
