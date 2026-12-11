from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select

from totem.core.models import FocusSession
from totem.core.services.base import Service
from totem.core.timeutil import local_midnight_utc, local_today, utcnow

FOCUS_KIND = "focus"  # pseudo-kind used in ItemsChanged so dashboards refresh


@dataclass(frozen=True, slots=True)
class FocusSummary:
    seconds: int
    sessions: int

    @property
    def minutes(self) -> int:
        return self.seconds // 60


class FocusService(Service):
    MIN_SECONDS = 60  # shorter runs are accidental clicks, not focus

    def log(self, seconds: int, *, planned_seconds: int = 0, completed: bool = False, task_id: str | None = None) -> bool:
        """Record a finished or stopped session. Returns False if too short to keep."""
        if seconds < self.MIN_SECONDS:
            return False
        with self.db.session() as s:
            s.add(
                FocusSession(
                    started_at=utcnow(),
                    seconds=int(seconds),
                    planned_seconds=int(planned_seconds),
                    completed=completed,
                    task_id=task_id,
                )
            )
        self._changed(FOCUS_KIND)
        return True

    def summary_for(self, day: date | None = None) -> FocusSummary:
        day = day or local_today()
        start = local_midnight_utc(day)
        end = local_midnight_utc(date.fromordinal(day.toordinal() + 1))
        with self.db.session() as s:
            total, count = s.execute(
                select(func.coalesce(func.sum(FocusSession.seconds), 0), func.count()).where(
                    FocusSession.started_at >= start, FocusSession.started_at < end
                )
            ).one()
        return FocusSummary(seconds=int(total), sessions=int(count))
