"""Immutable read models returned by services.

The UI never holds ORM objects: they are bound to sessions, lazy-load on
attribute access and can raise once detached. Services convert to these
plain frozen dataclasses before returning.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from totem.core.models import Item, ProjectDetails, TaskDetails


@dataclass(frozen=True, slots=True)
class ItemSummary:
    id: str
    kind: str
    title: str
    parent_id: str | None
    icon: str | None
    is_pinned: bool
    is_favorite: bool
    created_at: datetime
    updated_at: datetime
    last_opened_at: datetime | None
    color: str | None = None  # user-chosen card color key (notes)

    @property
    def display_title(self) -> str:
        return self.title.strip() or "Untitled"

    @classmethod
    def of(cls, item: Item) -> "ItemSummary":
        return cls(
            id=item.id,
            kind=item.kind,
            title=item.title,
            parent_id=item.parent_id,
            icon=item.icon,
            is_pinned=item.is_pinned,
            is_favorite=item.is_favorite,
            created_at=item.created_at,
            updated_at=item.updated_at,
            last_opened_at=item.last_opened_at,
            color=(item.properties or {}).get("color"),
        )


@dataclass(frozen=True, slots=True)
class NoteCard:
    item: ItemSummary
    preview: str  # first lines of the body, flattened


@dataclass(frozen=True, slots=True)
class TaskSummary:
    id: str
    title: str
    status: str
    priority: int
    due_date: date | None
    completed_at: datetime | None
    project_id: str | None
    project_title: str | None
    parent_id: str | None
    updated_at: datetime

    @property
    def is_done(self) -> bool:
        return self.status == "done"

    @property
    def display_title(self) -> str:
        return self.title.strip() or "Untitled task"

    @classmethod
    def of(cls, item: Item, task: TaskDetails, project_title: str | None = None) -> "TaskSummary":
        return cls(
            id=item.id,
            title=item.title,
            status=task.status,
            priority=task.priority,
            due_date=task.due_date,
            completed_at=task.completed_at,
            project_id=task.project_id,
            project_title=project_title,
            parent_id=item.parent_id,
            updated_at=item.updated_at,
        )


@dataclass(frozen=True, slots=True)
class ProjectSummary:
    id: str
    title: str
    status: str
    start_date: date | None
    due_date: date | None
    total_tasks: int
    done_tasks: int
    updated_at: datetime

    @property
    def progress(self) -> float:
        return self.done_tasks / self.total_tasks if self.total_tasks else 0.0

    @property
    def display_title(self) -> str:
        return self.title.strip() or "Untitled project"

    @classmethod
    def of(cls, item: Item, details: ProjectDetails, total: int, done: int) -> "ProjectSummary":
        return cls(
            id=item.id,
            title=item.title,
            status=details.status,
            start_date=details.start_date,
            due_date=details.due_date,
            total_tasks=total,
            done_tasks=done,
            updated_at=item.updated_at,
        )


@dataclass(frozen=True, slots=True)
class DashboardStats:
    open_tasks: int = 0
    due_today: int = 0
    overdue: int = 0
    completed_this_week: int = 0
    inbox_count: int = 0
    note_count: int = 0


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    stats: DashboardStats
    today_tasks: list[TaskSummary] = field(default_factory=list)
    done_today: int = 0
    upcoming_tasks: list[TaskSummary] = field(default_factory=list)
    recent_notes: list[ItemSummary] = field(default_factory=list)
    pinned: list[ItemSummary] = field(default_factory=list)
    active_projects: list[ProjectSummary] = field(default_factory=list)
    recently_opened: list[ItemSummary] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class SearchResult:
    item: ItemSummary
    snippet: str
    score: float
