"""Quick capture: one line of text into the inbox, a task or a note.

Inline syntax (all optional, anywhere in the line):

* ``#tag``                      tag
* ``!1`` … ``!4`` / ``!low`` ``!med`` ``!high`` ``!urgent``   priority
* ``@today`` ``@tomorrow`` ``@mon`` … ``@sun`` ``@2026-12-24``  due date
* a trailing bare ``today`` / ``tomorrow`` is also read as a due date

Dates use ``@`` so that ordinary words ("Read about Monday") are never
mistaken for due dates.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum

from totem.core.dto import ItemSummary, TaskSummary
from totem.core.models import ItemKind, TaskPriority
from totem.core.services.base import Service
from totem.core.services.tasks import TaskService
from totem.core.services.workspace import WorkspaceService
from totem.core.timeutil import local_today

_PRIORITIES = {
    "1": TaskPriority.LOW, "low": TaskPriority.LOW,
    "2": TaskPriority.MEDIUM, "med": TaskPriority.MEDIUM, "medium": TaskPriority.MEDIUM,
    "3": TaskPriority.HIGH, "high": TaskPriority.HIGH,
    "4": TaskPriority.URGENT, "urgent": TaskPriority.URGENT,
}  # fmt: skip
_WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class CaptureTarget(StrEnum):
    INBOX = "inbox"
    TASK = "task"
    NOTE = "note"


@dataclass(frozen=True, slots=True)
class ParsedCapture:
    title: str
    due_date: date | None = None
    priority: TaskPriority = TaskPriority.NONE
    tags: tuple[str, ...] = field(default_factory=tuple)


def _parse_date(token: str, today: date) -> date | None:
    token = token.lower()
    if token in ("today", "tod"):
        return today
    if token in ("tomorrow", "tmr", "tom"):
        return today + timedelta(days=1)
    if token[:3] in _WEEKDAYS and len(token) >= 3:
        target = _WEEKDAYS.index(token[:3])
        ahead = (target - today.weekday()) % 7 or 7  # always the *next* such day
        return today + timedelta(days=ahead)
    try:
        return date.fromisoformat(token)
    except ValueError:
        return None


def parse_capture(text: str, today: date | None = None) -> ParsedCapture:
    today = today or local_today()
    words: list[str] = []
    due: date | None = None
    priority = TaskPriority.NONE
    tags: list[str] = []
    for token in text.split():
        if token.startswith("#") and len(token) > 1:
            tag = token[1:]
            if tag.lower() not in (t.lower() for t in tags):
                tags.append(tag)
        elif token.startswith("!") and token[1:].lower() in _PRIORITIES:
            priority = _PRIORITIES[token[1:].lower()]
        elif token.startswith("@") and (parsed := _parse_date(token[1:], today)):
            due = parsed
        else:
            words.append(token)
    if due is None and words and words[-1].lower() in ("today", "tomorrow"):
        due = _parse_date(words.pop(), today)
    return ParsedCapture(title=" ".join(words), due_date=due, priority=priority, tags=tuple(tags))


class CaptureService(Service):
    def __init__(self, workspace: WorkspaceService, tasks: TaskService) -> None:
        super().__init__(workspace.db, workspace.bus)
        self._workspace = workspace
        self._tasks = tasks

    def capture(self, text: str, target: CaptureTarget | str = CaptureTarget.INBOX) -> ItemSummary | TaskSummary | None:
        target = CaptureTarget(target)
        if not text.strip():
            return None
        if target is CaptureTarget.TASK:
            parsed = parse_capture(text)
            if not parsed.title:
                return None
            return self._tasks.create(
                parsed.title, due_date=parsed.due_date, priority=parsed.priority, tags=parsed.tags
            )
        if target is CaptureTarget.NOTE:
            return self._workspace.create(ItemKind.NOTE, text.strip())
        return self._workspace.create(ItemKind.CAPTURE, text.strip())
