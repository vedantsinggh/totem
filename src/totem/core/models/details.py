"""Kind-specific detail tables (one-to-one with :class:`Item`)."""

from __future__ import annotations

from datetime import date, datetime
from enum import IntEnum, StrEnum

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from totem.core.models.base import Base
from totem.core.models.item import Item


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    CANCELLED = "cancelled"

    @property
    def is_closed(self) -> bool:
        return self in (TaskStatus.DONE, TaskStatus.CANCELLED)


OPEN_TASK_STATUSES = (TaskStatus.TODO.value, TaskStatus.IN_PROGRESS.value)


class TaskPriority(IntEnum):
    NONE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    URGENT = 4


class ProjectStatus(StrEnum):
    PLANNED = "planned"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class TaskDetails(Base):
    __tablename__ = "tasks"

    item_id: Mapped[str] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(16), default=TaskStatus.TODO.value, index=True)
    priority: Mapped[int] = mapped_column(default=TaskPriority.NONE.value)
    due_date: Mapped[date | None] = mapped_column(index=True, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(index=True, default=None)
    project_id: Mapped[str | None] = mapped_column(
        ForeignKey("items.id", ondelete="SET NULL"), index=True, default=None
    )

    item: Mapped[Item] = relationship(back_populates="task", foreign_keys=[item_id])


class ProjectDetails(Base):
    __tablename__ = "projects"

    item_id: Mapped[str] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(16), default=ProjectStatus.ACTIVE.value, index=True)
    start_date: Mapped[date | None] = mapped_column(default=None)
    due_date: Mapped[date | None] = mapped_column(default=None)

    item: Mapped[Item] = relationship(back_populates="project")


class JournalDetails(Base):
    __tablename__ = "journal_entries"

    item_id: Mapped[str] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), primary_key=True
    )
    entry_date: Mapped[date] = mapped_column(unique=True)

    item: Mapped[Item] = relationship(back_populates="journal")
