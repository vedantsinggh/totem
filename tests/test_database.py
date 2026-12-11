from __future__ import annotations

import pytest
from sqlalchemy import inspect, text

from totem.core.database import SCHEMA_VERSION, Database, SchemaTooNewError
from totem.core.models import AppMeta, Item, ItemKind, TaskDetails


def test_initialize_creates_schema_on_disk(tmp_path):
    db = Database.open(tmp_path / "nested" / "totem.db")
    assert db.initialize() == SCHEMA_VERSION
    tables = set(inspect(db.engine).get_table_names())
    assert {"items", "tasks", "projects", "journal_entries", "tags", "item_tags", "item_links", "app_meta"} <= tables
    assert db.schema_version() == SCHEMA_VERSION
    db.dispose()


def test_initialize_is_idempotent(tmp_path):
    path = tmp_path / "totem.db"
    for _ in range(2):
        db = Database.open(path)
        db.initialize()
        db.dispose()
    db = Database.open(path)
    assert db.schema_version() == SCHEMA_VERSION
    db.dispose()


def test_pragmas_enabled(tmp_path):
    db = Database.open(tmp_path / "totem.db")
    db.initialize()
    with db.engine.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert conn.execute(text("PRAGMA journal_mode")).scalar() == "wal"
    db.dispose()


def test_newer_schema_is_refused():
    db = Database.in_memory()
    db.initialize()
    with db.session() as s:
        s.get(AppMeta, "schema_version").value = str(SCHEMA_VERSION + 1)
    with pytest.raises(SchemaTooNewError):
        db.initialize()


def test_session_rolls_back_on_error():
    db = Database.in_memory()
    db.initialize()
    with pytest.raises(RuntimeError):
        with db.session() as s:
            s.add(Item(kind=ItemKind.NOTE.value, title="never saved"))
            s.flush()
            raise RuntimeError("boom")
    with db.session() as s:
        assert s.query(Item).count() == 0


def test_hard_delete_cascades_to_details():
    db = Database.in_memory()
    db.initialize()
    with db.session() as s:
        item = Item(kind=ItemKind.TASK.value, title="t")
        item.task = TaskDetails()
        s.add(item)
        s.flush()
        item_id = item.id
    with db.session() as s:
        s.execute(text("DELETE FROM items WHERE id = :id"), {"id": item_id})
    with db.session() as s:
        assert s.get(TaskDetails, item_id) is None
