"""SQLite engine, sessions and schema versioning."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from totem.core import models  # noqa: F401  (registers tables)
from totem.core.models import AppMeta, Base

log = logging.getLogger(__name__)

SCHEMA_VERSION = 2

# Ordered upgrade steps: MIGRATIONS[n] upgrades a database from version n to
# n + 1. Each step receives a session inside the upgrade transaction. New
# tables are created by ``create_all``; steps handle altered columns and data.
Migration = Callable[[Session], None]
MIGRATIONS: dict[int, Migration] = {
    # v2 adds the focus_sessions table, which create_all() already created.
    1: lambda _s: None,
}


class SchemaTooNewError(RuntimeError):
    """The database was written by a newer TOTEM version."""


def _configure_sqlite(dbapi_connection, _record) -> None:  # noqa: ANN001
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    # WAL: readers never block the writer; much faster small autosave writes.
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


class Database:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        event.listen(engine, "connect", _configure_sqlite)
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    @classmethod
    def open(cls, path: Path) -> "Database":
        path.parent.mkdir(parents=True, exist_ok=True)
        return cls(create_engine(f"sqlite:///{path}"))

    @classmethod
    def in_memory(cls) -> "Database":
        # StaticPool: one shared connection, otherwise every session would
        # see its own empty in-memory database.
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        return cls(engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Transactional scope: commit on success, roll back on error."""
        session = self._sessions()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    def initialize(self) -> int:
        """Create/upgrade the schema. Returns the resulting schema version."""
        Base.metadata.create_all(self.engine)
        with self.session() as s:
            row = s.get(AppMeta, "schema_version")
            version = int(row.value) if row else SCHEMA_VERSION
            if version > SCHEMA_VERSION:
                raise SchemaTooNewError(
                    f"Database schema v{version} is newer than this TOTEM (v{SCHEMA_VERSION})."
                )
            while version < SCHEMA_VERSION:
                log.info("Migrating database schema v%d -> v%d", version, version + 1)
                MIGRATIONS[version](s)
                version += 1
            if row is None:
                s.add(AppMeta(key="schema_version", value=str(version)))
            else:
                row.value = str(version)
        return version

    def schema_version(self) -> int | None:
        with self.session() as s:
            value = s.scalar(select(AppMeta.value).where(AppMeta.key == "schema_version"))
            return int(value) if value is not None else None

    def dispose(self) -> None:
        self.engine.dispose()
