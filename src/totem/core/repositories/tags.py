from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from totem.core.models import Tag


def normalize_tag(name: str) -> str:
    return " ".join(name.strip().lstrip("#").split())


class TagRepository:
    def __init__(self, session: Session) -> None:
        self.s = session

    def get_or_create(self, names: Iterable[str]) -> list[Tag]:
        tags: list[Tag] = []
        for raw in names:
            name = normalize_tag(raw)
            if not name:
                continue
            tag = self.s.scalar(select(Tag).where(func.lower(Tag.name) == name.lower()))
            if tag is None:
                tag = Tag(name=name)
                self.s.add(tag)
                self.s.flush()
            if tag not in tags:
                tags.append(tag)
        return tags

    def all(self) -> list[Tag]:
        return list(self.s.scalars(select(Tag).order_by(Tag.name)))
