"""Bring Penger's notes and to-do lists into TOTEM.

Penger keeps them as Markdown files in ~/Notes/Penger with a small index
(.penger-sync.json) naming each file's stable id and kind. This importer only
*reads* that folder. Notes become TOTEM notes; a to-do list becomes a project
whose checklist lines become tasks (done state and @desk/@out-style tags kept).

Running it again is safe: imported items remember their Penger id in
``properties["penger_id"]`` and are skipped next time.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from totem.core.context import AppContext
from totem.core.models import Item, ItemKind, TaskStatus

CHECK_LINE = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s?(.*)$")
TAG = re.compile(r"(?<!\w)[#@]([\w-]+)")
DEFAULT_DIR = Path(os.environ.get("PENGER_NOTES_DIR", Path.home() / "Notes" / "Penger"))


@dataclass
class ImportReport:
    notes: int = 0
    lists: int = 0
    tasks: int = 0
    skipped: int = 0

    def summary(self) -> str:
        return (f"Imported {self.notes} note(s) and {self.lists} to-do list(s) "
                f"with {self.tasks} task(s); {self.skipped} already imported.")


def read_penger_folder(folder: Path) -> list[dict]:
    """[{id, title, kind, body}] for every Markdown file, using Penger's ids where known."""
    if not folder.is_dir():
        return []
    try:
        index = json.loads((folder / ".penger-sync.json").read_text(encoding="utf-8")).get("files", {})
    except (OSError, ValueError):
        index = {}
    notes = []
    for path in sorted(folder.glob("*.md")):
        try:
            body = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        entry = index.get(path.name) or {}
        lines = [line for line in body.splitlines() if line.strip()]
        kind = entry.get("kind") or ("todo" if lines and all(CHECK_LINE.match(x) for x in lines) else "note")
        nid = entry.get("id") or hashlib.sha1(path.name.encode()).hexdigest()[:16]
        notes.append({"id": nid, "title": path.stem, "kind": kind, "body": body})
    return notes


def parse_checklist(body: str) -> list[tuple[bool, str]]:
    items = []
    for line in body.splitlines():
        match = CHECK_LINE.match(line)
        if match:
            items.append((match.group(1) in "xX", match.group(2).strip()))
        elif line.strip():
            items.append((False, line.strip().lstrip("-*+ ").strip()))
    return [(done, text) for done, text in items if text]


def _already(ctx: AppContext) -> set[str]:
    with ctx.db.session() as s:
        ids = set()
        for props in s.scalars(select(Item.properties).where(Item.deleted_at.is_(None))):
            if isinstance(props, dict) and props.get("penger_id"):
                ids.add(str(props["penger_id"]))
        return ids


def import_penger(ctx: AppContext, folder: Path = DEFAULT_DIR) -> ImportReport:
    report = ImportReport()
    seen = _already(ctx)
    for note in read_penger_folder(folder):
        if note["id"] in seen:
            report.skipped += 1
            continue
        origin = {"penger_id": note["id"], "source": "penger"}
        if note["kind"] == "todo":
            project = ctx.projects.create(note["title"], description="Imported from Penger")
            ctx.workspace._update(project.id, properties=origin)  # noqa: SLF001 (same package family)
            report.lists += 1
            for i, (done, text) in enumerate(parse_checklist(note["body"])):
                tags = TAG.findall(text)
                title = TAG.sub("", text).strip() or text
                task = ctx.tasks.create(title, project_id=project.id, tags=tags)
                ctx.workspace._update(task.id, properties={**origin, "penger_id": f"{note['id']}:{i}"})  # noqa: SLF001
                if done:
                    ctx.tasks.set_status(task.id, TaskStatus.DONE)
                report.tasks += 1
        else:
            created = ctx.workspace.create(ItemKind.NOTE, note["title"], content=note["body"], properties=origin)
            ctx.workspace.set_color(created.id, "lime")
            report.notes += 1
    return report
