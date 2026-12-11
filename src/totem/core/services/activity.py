"""Daily activity (for the heatmap) and streaks.

A day counts as active when you completed a task, created a note or journal
entry, captured something, or finished a focus session of at least a minute.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select

from totem.core.models import FocusSession, Item, ItemKind, TaskDetails, TaskStatus
from totem.core.services.base import Service
from totem.core.timeutil import local_midnight_utc, local_today, to_local

_CREATION_KINDS = (ItemKind.NOTE.value, ItemKind.JOURNAL.value, ItemKind.CAPTURE.value, ItemKind.PROJECT.value)


@dataclass(frozen=True, slots=True)
class ActivitySnapshot:
    days: dict[date, int]  # every day in the window, oldest first
    streak: int
    best_streak: int
    today: int
    week_total: int


def current_streak(days: dict[date, int], today: date) -> int:
    """Consecutive active days ending today, or yesterday if today is still empty."""
    day = today if days.get(today) else today - timedelta(days=1)
    streak = 0
    while days.get(day):
        streak += 1
        day -= timedelta(days=1)
    return streak


def best_streak(days: dict[date, int]) -> int:
    best = run = 0
    previous: date | None = None
    for day in sorted(d for d, n in days.items() if n):
        run = run + 1 if previous is not None and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    return best


class ActivityService(Service):
    def snapshot(self, weeks: int = 16, today: date | None = None) -> ActivitySnapshot:
        today = today or local_today()
        # Window starts on a Monday so heatmap columns are whole weeks.
        start = today - timedelta(days=today.weekday() + 7 * (weeks - 1))
        since = local_midnight_utc(start)
        counts: Counter[date] = Counter()

        def bump(stamps: list[datetime]) -> None:
            for stamp in stamps:
                counts[to_local(stamp).date()] += 1

        with self.db.session() as s:
            bump(list(s.scalars(
                select(TaskDetails.completed_at).where(
                    TaskDetails.status == TaskStatus.DONE.value, TaskDetails.completed_at >= since
                )
            )))
            bump(list(s.scalars(
                select(Item.created_at).where(Item.kind.in_(_CREATION_KINDS), Item.created_at >= since)
            )))
            bump(list(s.scalars(select(FocusSession.started_at).where(FocusSession.started_at >= since))))

        days = {start + timedelta(days=i): counts.get(start + timedelta(days=i), 0)
                for i in range((today - start).days + 1)}
        week_start = today - timedelta(days=today.weekday())
        return ActivitySnapshot(
            days=days,
            streak=current_streak(days, today),
            best_streak=best_streak(days),
            today=days.get(today, 0),
            week_total=sum(v for d, v in days.items() if d >= week_start),
        )
