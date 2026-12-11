from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from totem.core.models.base import Base, new_id
from totem.core.timeutil import utcnow


class FocusSession(Base):
    """One focus-timer run (completed or stopped early)."""

    __tablename__ = "focus_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    started_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    seconds: Mapped[int] = mapped_column(default=0)
    planned_seconds: Mapped[int] = mapped_column(default=0)
    completed: Mapped[bool] = mapped_column(default=False)
    task_id: Mapped[str | None] = mapped_column(
        ForeignKey("items.id", ondelete="SET NULL"), index=True, default=None
    )
