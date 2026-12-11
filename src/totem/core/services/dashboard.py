from __future__ import annotations

from datetime import date

from totem.core.dto import DashboardSnapshot, DashboardStats, ItemSummary, ProjectSummary, TaskSummary
from totem.core.models import ItemKind
from totem.core.repositories import ItemRepository, ProjectRepository, TaskRepository
from totem.core.services.base import Service
from totem.core.services.tasks import ProjectService
from totem.core.timeutil import local_midnight_utc, local_today, start_of_week


class DashboardService(Service):
    """Read-only aggregation for the Home page, in a single session."""

    def snapshot(self, today: date | None = None) -> DashboardSnapshot:
        today = today or local_today()
        with self.db.session() as s:
            items = ItemRepository(s)
            tasks = TaskRepository(s)

            stats = DashboardStats(
                open_tasks=tasks.count_open(),
                due_today=tasks.count_due_on(today),
                overdue=tasks.count_overdue(today),
                completed_this_week=tasks.count_completed_since(
                    local_midnight_utc(start_of_week(today))
                ),
                inbox_count=items.count(ItemKind.CAPTURE.value),
                note_count=items.count(ItemKind.NOTE.value),
            )
            project_rows = ProjectRepository(s).with_status(ProjectService.ACTIVE, limit=5)
            progress = tasks.project_progress([i.id for i, _ in project_rows])

            return DashboardSnapshot(
                stats=stats,
                today_tasks=[TaskSummary.of(*r) for r in tasks.due_by(today)],
                done_today=tasks.count_completed_since(local_midnight_utc(today)),
                upcoming_tasks=[TaskSummary.of(*r) for r in tasks.open_tasks(limit=8)],
                recent_notes=[
                    ItemSummary.of(i) for i in items.by_kind([ItemKind.NOTE.value], limit=6)
                ],
                pinned=[ItemSummary.of(i) for i in items.pinned(limit=8)],
                active_projects=[
                    ProjectSummary.of(i, d, *progress.get(i.id, (0, 0))) for i, d in project_rows
                ],
                recently_opened=[ItemSummary.of(i) for i in items.recently_opened(limit=6)],
            )
