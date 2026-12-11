"""Composition root: builds and wires every non-UI service.

UI code receives one :class:`AppContext` instead of reaching for globals,
which keeps pages testable with an in-memory database.
"""

from __future__ import annotations

from dataclasses import dataclass

from totem.core.database import Database
from totem.core.events import EventBus
from totem.core.services import (
    ActivityService,
    FocusService,
    CaptureService,
    DashboardService,
    JournalService,
    ProjectService,
    SearchService,
    TaskService,
    WorkspaceService,
)
from totem.security.key_store import KeyStore
from totem.settings.manager import SettingsManager
from totem.settings.paths import AppPaths


@dataclass
class AppContext:
    paths: AppPaths
    settings: SettingsManager
    db: Database
    bus: EventBus
    key_store: KeyStore
    workspace: WorkspaceService
    tasks: TaskService
    projects: ProjectService
    journal: JournalService
    dashboard: DashboardService
    search: SearchService
    capture: CaptureService
    focus: FocusService
    activity: ActivityService

    @classmethod
    def create(cls, paths: AppPaths, *, db: Database | None = None) -> "AppContext":
        paths.ensure()
        db = db or Database.open(paths.database_file)
        db.initialize()
        bus = EventBus()
        workspace = WorkspaceService(db, bus)
        tasks = TaskService(db, bus)
        return cls(
            paths=paths,
            settings=SettingsManager(paths.settings_file),
            db=db,
            bus=bus,
            key_store=KeyStore(),
            workspace=workspace,
            tasks=tasks,
            projects=ProjectService(db, bus),
            journal=JournalService(db, bus),
            dashboard=DashboardService(db, bus),
            search=SearchService(db, bus),
            capture=CaptureService(workspace, tasks),
            focus=FocusService(db, bus),
            activity=ActivityService(db, bus),
        )

    def close(self) -> None:
        self.db.dispose()
