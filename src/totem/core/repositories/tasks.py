from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session, aliased

from totem.core.models import OPEN_TASK_STATUSES, Item, ProjectDetails, TaskDetails, TaskStatus

ProjectItem = aliased(Item, name="project_item")

TaskRow = tuple[Item, TaskDetails, str | None]


class TaskRepository:
    def __init__(self, session: Session) -> None:
        self.s = session

    @staticmethod
    def _base() -> Select[tuple[Item, TaskDetails, str | None]]:
        return (
            select(Item, TaskDetails, ProjectItem.title)
            .join(TaskDetails, TaskDetails.item_id == Item.id)
            .outerjoin(ProjectItem, ProjectItem.id == TaskDetails.project_id)
            .where(Item.deleted_at.is_(None))
        )

    def get(self, item_id: str) -> TaskRow | None:
        row = self.s.execute(self._base().where(Item.id == item_id)).first()
        return tuple(row) if row else None  # type: ignore[return-value]

    def open_tasks(self, limit: int = 50, project_id: str | None = None) -> list[TaskRow]:
        """Open tasks: dated first (soonest first), then by priority."""
        stmt = self._base().where(TaskDetails.status.in_(OPEN_TASK_STATUSES))
        if project_id:
            stmt = stmt.where(TaskDetails.project_id == project_id)
        stmt = stmt.order_by(
            TaskDetails.due_date.is_(None),
            TaskDetails.due_date,
            TaskDetails.priority.desc(),
            Item.created_at,
        ).limit(limit)
        return [tuple(r) for r in self.s.execute(stmt)]  # type: ignore[misc]

    def due_by(self, day: date, limit: int = 30) -> list[TaskRow]:
        """Open tasks due on or before ``day`` (today's agenda incl. overdue)."""
        stmt = (
            self._base()
            .where(TaskDetails.status.in_(OPEN_TASK_STATUSES), TaskDetails.due_date <= day)
            .order_by(TaskDetails.due_date, TaskDetails.priority.desc(), Item.created_at)
            .limit(limit)
        )
        return [tuple(r) for r in self.s.execute(stmt)]  # type: ignore[misc]

    def all_tasks(self, limit: int = 500) -> list[TaskRow]:
        closed_last = case((TaskDetails.status.in_(OPEN_TASK_STATUSES), 0), else_=1)
        stmt = self._base().order_by(
            closed_last, TaskDetails.due_date.is_(None), TaskDetails.due_date, Item.created_at.desc()
        )
        return [tuple(r) for r in self.s.execute(stmt.limit(limit))]  # type: ignore[misc]

    def count_open(self) -> int:
        return self._count(TaskDetails.status.in_(OPEN_TASK_STATUSES))

    def count_due_on(self, day: date) -> int:
        return self._count(TaskDetails.status.in_(OPEN_TASK_STATUSES), TaskDetails.due_date == day)

    def count_overdue(self, today: date) -> int:
        return self._count(TaskDetails.status.in_(OPEN_TASK_STATUSES), TaskDetails.due_date < today)

    def count_completed_since(self, since_utc: datetime) -> int:
        return self._count(
            TaskDetails.status == TaskStatus.DONE.value, TaskDetails.completed_at >= since_utc
        )

    def _count(self, *conditions) -> int:  # noqa: ANN002
        stmt = (
            select(func.count())
            .select_from(TaskDetails)
            .join(Item, Item.id == TaskDetails.item_id)
            .where(Item.deleted_at.is_(None), *conditions)
        )
        return int(self.s.scalar(stmt) or 0)

    def project_progress(self, project_ids: list[str]) -> dict[str, tuple[int, int]]:
        """``{project_id: (total, done)}`` for non-cancelled tasks, one query."""
        if not project_ids:
            return {}
        done = func.sum(case((TaskDetails.status == TaskStatus.DONE.value, 1), else_=0))
        stmt = (
            select(TaskDetails.project_id, func.count(), done)
            .join(Item, Item.id == TaskDetails.item_id)
            .where(
                Item.deleted_at.is_(None),
                TaskDetails.project_id.in_(project_ids),
                TaskDetails.status != TaskStatus.CANCELLED.value,
            )
            .group_by(TaskDetails.project_id)
        )
        return {pid: (int(total), int(d or 0)) for pid, total, d in self.s.execute(stmt)}


class ProjectRepository:
    def __init__(self, session: Session) -> None:
        self.s = session

    def with_status(self, statuses: tuple[str, ...], limit: int = 50) -> list[tuple[Item, ProjectDetails]]:
        stmt = (
            select(Item, ProjectDetails)
            .join(ProjectDetails, ProjectDetails.item_id == Item.id)
            .where(Item.deleted_at.is_(None), ProjectDetails.status.in_(statuses))
            .order_by(ProjectDetails.due_date.is_(None), ProjectDetails.due_date, Item.updated_at.desc())
            .limit(limit)
        )
        return [tuple(r) for r in self.s.execute(stmt)]  # type: ignore[misc]
