"""Wire format: every synced thing is a flat JSON "document".

Documents are the contract between the desktop, the Penger daemon and the
Android app, so they are versioned (``SYNC_VERSION``) and use only JSON
primitives. Timestamps are ISO-8601 UTC strings ("2026-12-12T09:30:00.123456"),
dates are "YYYY-MM-DD".

Kinds:
  item   — any workspace item (note, task, project, journal, capture, scratch,
           collection, entry) with its kind-specific fields inlined
  focus  — one focus session (append-only)
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from totem.core.models import FocusSession, Item

SYNC_VERSION = 1

SYNCED_KINDS = ("note", "task", "project", "journal", "capture", "scratch", "collection", "entry")


def ts(value: datetime | None) -> str | None:
    return value.isoformat(timespec="microseconds") if value else None


def parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed.replace(tzinfo=None) if parsed.tzinfo is None else parsed.astimezone().replace(tzinfo=None)


def d(value: date | None) -> str | None:
    return value.isoformat() if value else None


def parse_d(value: Any) -> date | None:
    return date.fromisoformat(str(value)) if value else None


def item_doc(item: Item) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "type": "item",
        "id": item.id,
        "kind": item.kind,
        "title": item.title,
        "content": item.content,
        "parent_id": item.parent_id,
        "pinned": item.is_pinned,
        "favorite": item.is_favorite,
        "icon": item.icon,
        "properties": dict(item.properties or {}),
        "tags": sorted(t.name for t in item.tags),
        "created_at": ts(item.created_at),
        "updated_at": ts(item.updated_at),
        "deleted_at": ts(item.deleted_at),
    }
    if item.task is not None:
        t = item.task
        doc["task"] = {
            "status": t.status,
            "priority": t.priority,
            "due_date": d(t.due_date),
            "completed_at": ts(t.completed_at),
            "project_id": t.project_id,
        }
    if item.project is not None:
        p = item.project
        doc["project"] = {"status": p.status, "start_date": d(p.start_date), "due_date": d(p.due_date)}
    if item.journal is not None:
        doc["journal"] = {"entry_date": d(item.journal.entry_date)}
    return doc


def focus_doc(session: FocusSession) -> dict[str, Any]:
    return {
        "type": "focus",
        "id": session.id,
        "started_at": ts(session.started_at),
        "seconds": session.seconds,
        "planned_seconds": session.planned_seconds,
        "completed": session.completed,
        "task_id": session.task_id,
    }
