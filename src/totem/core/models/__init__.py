"""ORM models. Importing this package registers every table on ``Base.metadata``."""

from totem.core.models.base import Base, new_id
from totem.core.models.details import (
    OPEN_TASK_STATUSES,
    JournalDetails,
    ProjectDetails,
    ProjectStatus,
    TaskDetails,
    TaskPriority,
    TaskStatus,
)
from totem.core.models.focus import FocusSession
from totem.core.models.item import Item, ItemKind, ItemLink, item_tags
from totem.core.models.meta import AppMeta
from totem.core.models.tag import Tag

__all__ = [
    "OPEN_TASK_STATUSES",
    "AppMeta",
    "Base",
    "FocusSession",
    "Item",
    "ItemKind",
    "ItemLink",
    "JournalDetails",
    "ProjectDetails",
    "ProjectStatus",
    "Tag",
    "TaskDetails",
    "TaskPriority",
    "TaskStatus",
    "item_tags",
    "new_id",
]
