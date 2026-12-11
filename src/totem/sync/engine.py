"""Laptop-side merge for phone <-> laptop sync.

One stateless exchange per call (the Penger daemon calls ``totem-sync
exchange``), so it works whether or not the desktop app is open:

    request  {"version": 1, "since": <cursor or null>, "changes": [doc, ...], "profile": {...}|null}
    response {"version": 1, "cursor": <new cursor>, "changes": [doc, ...], "conflicts": [id, ...],
              "profile": {...}|null}

Rules (nothing is silently lost):
  * Each phone change carries ``base_updated_at``: the laptop version it was made
    from (null for something created on the phone).
  * If the laptop copy did not change since that base, the phone version wins.
  * If both changed: deletion loses to an edit; text items (notes, journal,
    scratchpad) whose bodies differ keep the laptop version and add the phone's
    as a "(phone copy)" note; everything else keeps the newer edit.
  * Every applied change is stamped with the laptop clock, so the response
    hands it back and the phone records the laptop's version as its new base.

The cursor is the laptop ``updated_at`` of the newest document returned, so
clock differences between devices never matter for "what's new".
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, undefer

from totem.core.database import Database
from totem.core.models import FocusSession, Item, JournalDetails, ProjectDetails, TaskDetails
from totem.core.models.base import new_id
from totem.core.repositories import TagRepository
from totem.core.timeutil import utcnow
from totem.settings.manager import SettingsManager
from totem.sync.docs import SYNC_VERSION, SYNCED_KINDS, focus_doc, item_doc, parse_d, parse_ts, ts

TEXT_KINDS = ("note", "journal", "scratch")
# Parents before children so references resolve in one pass.
KIND_ORDER = {"project": 0, "collection": 0}
MAX_CHANGES = 5000


class SyncError(ValueError):
    pass


class SyncEngine:
    def __init__(self, db: Database, settings: SettingsManager | None = None) -> None:
        self.db = db
        self.settings = settings

    # -- public --------------------------------------------------------------
    def exchange(self, request: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(request, dict):
            raise SyncError("request must be an object")
        if int(request.get("version", SYNC_VERSION)) > SYNC_VERSION:
            raise SyncError("the phone app is newer than this TOTEM; update TOTEM on the laptop")
        changes = request.get("changes") or []
        if not isinstance(changes, list) or len(changes) > MAX_CHANGES:
            raise SyncError("changes must be a list of at most %d documents" % MAX_CHANGES)
        since = parse_ts(request.get("since"))

        conflicts: list[str] = []
        with self.db.session() as s:
            items = [c for c in changes if isinstance(c, dict) and c.get("type") == "item"]
            items.sort(key=lambda c: KIND_ORDER.get(str(c.get("kind")), 1))
            pending_refs: list[tuple[Item, dict]] = []
            for doc in items:
                item = self._apply_item(s, doc, conflicts)
                if item is not None:
                    pending_refs.append((item, doc))
            s.flush()
            for item, doc in pending_refs:  # resolve parent / project links now all items exist
                self._link(s, item, doc)
            for doc in changes:
                if isinstance(doc, dict) and doc.get("type") == "focus":
                    self._apply_focus(s, doc)

        profile = self._merge_profile(request.get("profile"))
        max_bytes = int(request.get("max_bytes") or 0)
        out, cursor, more = self.export(since, max(0, max_bytes))
        return {
            "version": SYNC_VERSION,
            "cursor": ts(cursor),
            "changes": out,
            "more": more,
            "conflicts": conflicts,
            "profile": profile,
        }

    def export(self, since: datetime | None, max_bytes: int = 0) -> tuple[list[dict[str, Any]], datetime | None, bool]:
        """Documents changed after ``since``, oldest first.

        With ``max_bytes`` the answer is cut into pages (Android's binder
        carries at most ~1 MB per call): ``more`` says another call is needed.
        Pages only break between different timestamps, so a ``>`` cursor never
        skips a document.
        """
        with self.db.session() as s:
            stmt = (
                select(Item)
                .where(Item.kind.in_(SYNCED_KINDS))
                .options(undefer(Item.content), selectinload(Item.tags), selectinload(Item.task),
                         selectinload(Item.project), selectinload(Item.journal))
            )
            focus_stmt = select(FocusSession)
            if since is not None:
                stmt = stmt.where(Item.updated_at > since)
                focus_stmt = focus_stmt.where(FocusSession.started_at > since)
            stream = [(i.updated_at, item_doc(i)) for i in s.scalars(stmt)]
            stream += [(f.started_at, focus_doc(f)) for f in s.scalars(focus_stmt)]
        stream.sort(key=lambda pair: pair[0])

        docs: list[dict[str, Any]] = []
        cursor = since
        used = 0
        for stamp, doc in stream:
            size = len(json.dumps(doc, ensure_ascii=False))
            if max_bytes and docs and used + size > max_bytes and stamp != cursor:
                return docs, cursor, True
            docs.append(doc)
            used += size
            cursor = stamp
        return docs, cursor, False

    # -- items ---------------------------------------------------------------
    def _apply_item(self, s: Session, doc: dict, conflicts: list[str]) -> Item | None:
        item_id = str(doc.get("id") or "")
        kind = str(doc.get("kind") or "")
        if not item_id or kind not in SYNCED_KINDS:
            return None
        existing = s.get(Item, item_id, options=[undefer(Item.content)])
        if existing is None:
            if doc.get("deleted_at"):
                return None  # created and deleted on the phone before we ever saw it
            item = Item(id=item_id, kind=kind, created_at=parse_ts(doc.get("created_at")) or utcnow())
            s.add(item)
            self._fill(s, item, doc)
            return item

        base = parse_ts(doc.get("base_updated_at"))
        concurrent = base is None or existing.updated_at > base
        if not concurrent:
            self._fill(s, existing, doc)
            return existing

        phone_deleted = bool(doc.get("deleted_at"))
        laptop_deleted = existing.deleted_at is not None
        if phone_deleted and not laptop_deleted:
            return None  # the laptop's edit beats the phone's delete
        if laptop_deleted and not phone_deleted:
            self._fill(s, existing, doc)  # the phone's edit brings it back
            existing.deleted_at = None
            return existing
        if kind in TEXT_KINDS and (doc.get("content") or "") != (existing.content or ""):
            copy = Item(id=new_id(), kind="note", created_at=utcnow())
            s.add(copy)
            self._fill(s, copy, {**doc, "kind": "note", "deleted_at": None,
                                 "title": f"{doc.get('title') or existing.title or 'Untitled'} (phone copy)"})
            conflicts.append(copy.id)
            return copy
        phone_time = parse_ts(doc.get("updated_at"))
        if phone_time and phone_time > existing.updated_at:
            self._fill(s, existing, doc)
            return existing
        existing.updated_at = utcnow()  # re-send the laptop version so the phone adopts it
        return None

    def _fill(self, s: Session, item: Item, doc: dict) -> None:
        item.kind = str(doc.get("kind") or item.kind)
        item.title = str(doc.get("title") or "")[:500]
        item.content = str(doc.get("content") or "")
        item.is_pinned = bool(doc.get("pinned"))
        item.is_favorite = bool(doc.get("favorite"))
        item.icon = doc.get("icon") or None
        props = doc.get("properties")
        item.properties = dict(props) if isinstance(props, dict) else {}
        item.deleted_at = parse_ts(doc.get("deleted_at"))
        tags = doc.get("tags")
        if isinstance(tags, list):
            item.tags = TagRepository(s).get_or_create(str(t) for t in tags)
        task = doc.get("task")
        if isinstance(task, dict):
            if item.task is None:
                item.task = TaskDetails()
            item.task.status = str(task.get("status") or "todo")
            item.task.priority = int(task.get("priority") or 0)
            item.task.due_date = parse_d(task.get("due_date"))
            item.task.completed_at = parse_ts(task.get("completed_at"))
        project = doc.get("project")
        if isinstance(project, dict):
            if item.project is None:
                item.project = ProjectDetails()
            item.project.status = str(project.get("status") or "active")
            item.project.start_date = parse_d(project.get("start_date"))
            item.project.due_date = parse_d(project.get("due_date"))
        journal = doc.get("journal")
        if isinstance(journal, dict) and journal.get("entry_date") and item.journal is None:
            day = parse_d(journal.get("entry_date"))
            taken = s.scalar(select(JournalDetails).where(JournalDetails.entry_date == day))
            if taken is None:
                item.journal = JournalDetails(entry_date=day)
            else:  # the laptop already has an entry for that day: keep this one as a note
                item.kind = "note"
        item.updated_at = utcnow()

    def _link(self, s: Session, item: Item, doc: dict) -> None:
        parent = doc.get("parent_id")
        item.parent_id = parent if parent and s.get(Item, parent) is not None else None
        task = doc.get("task")
        if item.task is not None and isinstance(task, dict):
            pid = task.get("project_id")
            item.task.project_id = pid if pid and s.get(Item, pid) is not None else None

    # -- focus & profile -----------------------------------------------------
    @staticmethod
    def _apply_focus(s: Session, doc: dict) -> None:
        session_id = str(doc.get("id") or "")
        if not session_id or s.get(FocusSession, session_id) is not None:
            return
        task_id = doc.get("task_id")
        s.add(FocusSession(
            id=session_id,
            started_at=parse_ts(doc.get("started_at")) or utcnow(),
            seconds=max(0, int(doc.get("seconds") or 0)),
            planned_seconds=max(0, int(doc.get("planned_seconds") or 0)),
            completed=bool(doc.get("completed")),
            task_id=task_id if task_id and s.get(Item, task_id) is not None else None,
        ))

    def _merge_profile(self, phone: Any) -> dict[str, Any] | None:
        if self.settings is None:
            return None
        current = self.settings.current.profile
        if isinstance(phone, dict):
            phone_time = parse_ts(phone.get("updated_at"))
            laptop_time = parse_ts(current.updated_at)
            if phone_time and (laptop_time is None or phone_time > laptop_time):
                with self.settings.edit() as st:
                    st.profile.name = str(phone.get("name") or "")[:60]
                    avatar = phone.get("avatar")
                    st.profile.avatar = dict(avatar) if isinstance(avatar, dict) else {}
                    st.profile.updated_at = ts(phone_time)
                current = self.settings.current.profile
        return {"type": "profile", "name": current.name, "avatar": dict(current.avatar),
                "updated_at": current.updated_at}
