"""Module registry.

The sidebar, navigation, command palette and shortcuts are all derived from
this list, so adding a module means adding one ``ModuleSpec`` and one page
class — no edits to the main window. Page classes are imported lazily on
first navigation, which keeps startup fast as modules grow.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from totem.ui.pages.base import Page


@dataclass(frozen=True, slots=True)
class ModuleSpec:
    id: str
    title: str
    icon: str
    page: str  # "package.module:ClassName"
    placement: Literal["primary", "footer", "hidden"] = "primary"
    shortcut: str | None = None
    description: str = ""

    def load(self) -> type["Page"]:
        module_name, _, class_name = self.page.partition(":")
        return getattr(import_module(module_name), class_name)


MODULES: tuple[ModuleSpec, ...] = (
    ModuleSpec("home", "Home", "home", "totem.modules.home.page:HomePage", shortcut="Ctrl+1",
               description="Your day at a glance"),
    ModuleSpec("inbox", "Inbox", "inbox", "totem.modules.inbox.page:InboxPage", shortcut="Ctrl+2",
               description="Unprocessed captures"),
    ModuleSpec("tasks", "Tasks", "tasks", "totem.modules.tasks.page:TasksPage", shortcut="Ctrl+3"),
    ModuleSpec("notes", "Notes", "note", "totem.modules.notes.page:NotesPage", shortcut="Ctrl+4"),
    ModuleSpec("projects", "Projects", "project", "totem.modules.projects.page:ProjectsPage", shortcut="Ctrl+5"),
    ModuleSpec("journal", "Journal", "journal", "totem.modules.journal.page:JournalPage", shortcut="Ctrl+6"),
    ModuleSpec("assistant", "Ask Tot", "sparkles", "totem.modules.assistant.page:AssistantPage", shortcut="Ctrl+7"),
    ModuleSpec("settings", "Settings", "settings", "totem.modules.settings.page:SettingsPage",
               placement="footer", shortcut="Ctrl+,"),
    # Not shown in navigation until their milestones ship; data stays intact
    # and items of these kinds still open here (e.g. from search).
    ModuleSpec("collections", "Collections", "collection",
               "totem.modules.collections.page:CollectionsPage", placement="hidden"),
)  # fmt: skip

MODULES_BY_ID = {m.id: m for m in MODULES}

# Which module opens an item of a given kind.
KIND_TO_MODULE = {
    "note": "notes",
    "task": "tasks",
    "project": "projects",
    "journal": "journal",
    "collection": "collections",
    "entry": "collections",
    "capture": "inbox",
}
