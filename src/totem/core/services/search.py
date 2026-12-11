from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import undefer

from totem.core.dto import ItemSummary, SearchResult
from totem.core.models import Item
from totem.core.repositories import ItemRepository
from totem.core.services.base import Service

SNIPPET_RADIUS = 48


def make_snippet(text: str, query: str, radius: int = SNIPPET_RADIUS) -> str:
    """One-line excerpt of ``text`` centered on the first match of ``query``."""
    flat = " ".join(text.split())
    pos = flat.lower().find(query.lower())
    if pos < 0:
        return flat[: radius * 2] + ("…" if len(flat) > radius * 2 else "")
    start = max(0, pos - radius)
    end = min(len(flat), pos + len(query) + radius)
    return ("…" if start else "") + flat[start:end] + ("…" if end < len(flat) else "")


def score_item(title: str, query: str) -> float:
    t, q = title.lower(), query.lower()
    if t == q:
        return 1.0
    if t.startswith(q):
        return 0.9
    if any(word.startswith(q) for word in t.split()):
        return 0.75
    if q in t:
        return 0.6
    return 0.3  # body-only match


class SearchService(Service):
    def search(self, query: str, *, limit: int = 30, kinds: Sequence[str] | None = None) -> list[SearchResult]:
        query = query.strip()
        if not query:
            return []
        with self.db.session() as s:
            # Bodies are deferred elsewhere; load them here for snippets.
            items: list[Item] = ItemRepository(s).search(
                query, limit=limit * 2, kinds=kinds, options=(undefer(Item.content),)
            )
            results = []
            for item in items:
                in_title = query.lower() in item.title.lower()
                results.append(
                    SearchResult(
                        item=ItemSummary.of(item),
                        snippet="" if in_title else make_snippet(item.content, query),
                        score=score_item(item.title, query),
                    )
                )
        results.sort(key=lambda r: (-r.score, -r.item.updated_at.timestamp()))
        return results[:limit]
