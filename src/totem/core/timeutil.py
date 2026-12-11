"""Time helpers.

Convention: timestamps are stored as *naive UTC* datetimes (SQLite has no
timezone type). Calendar values (due dates, journal days) are plain ``date``
objects in the user's local calendar. Convert only at the UI edge.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def to_local(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC).astimezone()


def local_today() -> date:
    return datetime.now().astimezone().date()


def local_midnight_utc(day: date) -> datetime:
    """Naive UTC instant at which local ``day`` begins."""
    local = datetime(day.year, day.month, day.day).astimezone()
    return local.astimezone(UTC).replace(tzinfo=None)


def start_of_week(day: date) -> date:
    return day - timedelta(days=day.weekday())


def relative_time(value: datetime | None, now: datetime | None = None) -> str:
    """Compact relative label for a stored UTC timestamp: ``now``, ``5m``, ``3h``, ``Yesterday``."""
    if value is None:
        return ""
    now = now or utcnow()
    seconds = (now - value).total_seconds()
    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        return f"{int(seconds // 60)}m ago"
    local = to_local(value)
    local_now = to_local(now)
    days = (local_now.date() - local.date()).days
    if days == 0:
        return f"{int(seconds // 3600)}h ago"
    if days == 1:
        return "Yesterday"
    if days < 7:
        return local.strftime("%A")
    if local.year == local_now.year:
        return local.strftime("%b %-d")
    return local.strftime("%b %-d, %Y")


def due_label(due: date | None, today: date | None = None) -> str:
    if due is None:
        return ""
    today = today or local_today()
    delta = (due - today).days
    if delta < -1:
        return f"{-delta}d overdue"
    if delta == -1:
        return "Yesterday"
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Tomorrow"
    if delta < 7:
        return due.strftime("%A")
    if due.year == today.year:
        return due.strftime("%b %-d")
    return due.strftime("%b %-d, %Y")
