from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from totem.core.dto import ProjectSummary, TaskSummary
from totem.core.models import (
    Item,
    ItemKind,
    ProjectDetails,
    ProjectStatus,
    TaskDetails,
    TaskPriority,
    TaskStatus,
)
from totem.core.repositories import ItemRepository, ProjectRepository, TagRepository, TaskRepository
from totem.core.services.base import Service
from totem.core.services.workspace import ItemNotFoundError
from totem.core.timeutil import utcnow


class TaskService(Service):
    def create(
        self,
        title: str,
        *,
        due_date: date | None = None,
        priority: TaskPriority | int = TaskPriority.NONE,
        project_id: str | None = None,
        parent_id: str | None = None,
        tags: Iterable[str] = (),
        notes: str = "",
    ) -> TaskSummary:
        with self.db.session() as s:
            item = Item(kind=ItemKind.TASK.value, title=title.strip(), content=notes, parent_id=parent_id)
            item.task = TaskDetails(
                due_date=due_date, priority=int(TaskPriority(priority)), project_id=project_id
            )
            if tags:
                item.tags = TagRepository(s).get_or_create(tags)
            ItemRepository(s).add(item)
            task_id = item.id
        self._changed(ItemKind.TASK.value, ids=(task_id,))
        return self.get(task_id)

    def get(self, task_id: str) -> TaskSummary:
        with self.db.session() as s:
            row = TaskRepository(s).get(task_id)
            if row is None:
                raise ItemNotFoundError(task_id)
            return TaskSummary.of(*row)

    def set_status(self, task_id: str, status: TaskStatus | str) -> TaskSummary:
        status = TaskStatus(status)
        with self.db.session() as s:
            task = self._details(s, task_id)
            task.status = status.value
            task.completed_at = utcnow() if status is TaskStatus.DONE else None
            task.item.updated_at = utcnow()
        self._changed(ItemKind.TASK.value, ItemKind.PROJECT.value, ids=(task_id,))
        return self.get(task_id)

    def toggle_done(self, task_id: str) -> TaskSummary:
        current = self.get(task_id)
        return self.set_status(task_id, TaskStatus.TODO if current.is_done else TaskStatus.DONE)

    def update(
        self,
        task_id: str,
        *,
        due_date: date | None | type[Ellipsis] = ...,
        priority: int | None = None,
        project_id: str | None | type[Ellipsis] = ...,
    ) -> TaskSummary:
        """Partial update; ``...`` means "leave unchanged" for nullable fields."""
        with self.db.session() as s:
            task = self._details(s, task_id)
            if due_date is not ...:
                task.due_date = due_date  # type: ignore[assignment]
            if priority is not None:
                task.priority = int(TaskPriority(priority))
            if project_id is not ...:
                task.project_id = project_id  # type: ignore[assignment]
            task.item.updated_at = utcnow()
        self._changed(ItemKind.TASK.value, ItemKind.PROJECT.value, ids=(task_id,))
        return self.get(task_id)

    def open_tasks(self, limit: int = 50, project_id: str | None = None) -> list[TaskSummary]:
        with self.db.session() as s:
            return [TaskSummary.of(*r) for r in TaskRepository(s).open_tasks(limit, project_id)]

    def all_tasks(self, limit: int = 500) -> list[TaskSummary]:
        with self.db.session() as s:
            return [TaskSummary.of(*r) for r in TaskRepository(s).all_tasks(limit)]

    @staticmethod
    def _details(s, task_id: str) -> TaskDetails:  # noqa: ANN001
        task = s.get(TaskDetails, task_id)
        if task is None or task.item.deleted_at is not None:
            raise ItemNotFoundError(task_id)
        return task


class ProjectService(Service):
    ACTIVE = (ProjectStatus.ACTIVE.value, ProjectStatus.PLANNED.value)

    def create(
        self,
        title: str,
        *,
        description: str = "",
        status: ProjectStatus | str = ProjectStatus.ACTIVE,
        start_date: date | None = None,
        due_date: date | None = None,
    ) -> ProjectSummary:
        with self.db.session() as s:
            item = Item(kind=ItemKind.PROJECT.value, title=title.strip(), content=description)
            item.project = ProjectDetails(
                status=ProjectStatus(status).value, start_date=start_date, due_date=due_date
            )
            ItemRepository(s).add(item)
            summary = ProjectSummary.of(item, item.project, 0, 0)
        self._changed(ItemKind.PROJECT.value, ids=(summary.id,))
        return summary

    def set_status(self, project_id: str, status: ProjectStatus | str) -> None:
        with self.db.session() as s:
            details = s.get(ProjectDetails, project_id)
            if details is None:
                raise ItemNotFoundError(project_id)
            details.status = ProjectStatus(status).value
            details.item.updated_at = utcnow()
        self._changed(ItemKind.PROJECT.value, ids=(project_id,))

    def active(self, limit: int = 20) -> list[ProjectSummary]:
        return self._list(self.ACTIVE, limit)

    def all(self, limit: int = 200) -> list[ProjectSummary]:
        return self._list(tuple(s.value for s in ProjectStatus), limit)

    def _list(self, statuses: tuple[str, ...], limit: int) -> list[ProjectSummary]:
        with self.db.session() as s:
            rows = ProjectRepository(s).with_status(statuses, limit)
            progress = TaskRepository(s).project_progress([item.id for item, _ in rows])
            return [
                ProjectSummary.of(item, details, *progress.get(item.id, (0, 0)))
                for item, details in rows
            ]
