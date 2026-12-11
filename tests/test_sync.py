from __future__ import annotations

import json
from datetime import timedelta

from totem.core.models import ItemKind, TaskStatus
from totem.core.timeutil import local_today, utcnow
from totem.sync.docs import ts
from totem.sync.engine import SyncEngine
from totem.sync.penger_import import import_penger, parse_checklist


def engine(ctx):
    return SyncEngine(ctx.db, ctx.settings)


def first_sync(ctx):
    return engine(ctx).exchange({"version": 1, "since": None, "changes": []})


def doc_of(resp, item_id):
    return next(d for d in resp["changes"] if d["id"] == item_id)


def test_initial_export_includes_everything(ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "Hello", content="body", tags=["x"])
    proj = ctx.projects.create("P")
    task = ctx.tasks.create("T", project_id=proj.id, due_date=local_today())
    ctx.focus.log(120)
    resp = first_sync(ctx)
    assert resp["cursor"]
    n = doc_of(resp, note.id)
    assert n["content"] == "body" and n["tags"] == ["x"] and n["kind"] == "note"
    t = doc_of(resp, task.id)
    assert t["task"]["project_id"] == proj.id and t["task"]["due_date"] == local_today().isoformat()
    assert any(d["type"] == "focus" for d in resp["changes"])
    json.dumps(resp)  # pure JSON


def test_incremental_cursor(ctx):
    ctx.workspace.create(ItemKind.NOTE, "old")
    cursor = first_sync(ctx)["cursor"]
    new = ctx.workspace.create(ItemKind.NOTE, "new")
    resp = engine(ctx).exchange({"since": cursor, "changes": []})
    assert [d["id"] for d in resp["changes"]] == [new.id]
    again = engine(ctx).exchange({"since": resp["cursor"], "changes": []})
    assert again["changes"] == [] and again["cursor"] == resp["cursor"]


def test_phone_creates_items_and_links(ctx):
    now = ts(utcnow())
    changes = [
        {"type": "item", "id": "t1phone", "kind": "task", "title": "Buy milk", "updated_at": now,
         "task": {"status": "todo", "priority": 3, "due_date": local_today().isoformat(), "project_id": "p1phone"}},
        {"type": "item", "id": "p1phone", "kind": "project", "title": "Home", "updated_at": now,
         "project": {"status": "active"}},
        {"type": "focus", "id": "f1phone", "started_at": now, "seconds": 600, "completed": True},
    ]
    resp = engine(ctx).exchange({"since": None, "changes": changes})
    task = ctx.tasks.get("t1phone")
    assert task.project_title == "Home" and task.priority == 3
    assert ctx.focus.summary_for().minutes == 10
    assert doc_of(resp, "t1phone")["updated_at"]  # echoed back with the laptop's stamp as new base


def test_phone_edit_wins_when_laptop_unchanged(ctx):
    task = ctx.tasks.create("draft")
    resp = first_sync(ctx)
    d = doc_of(resp, task.id)
    edited = {**d, "title": "final", "task": {**d["task"], "status": "done"}, "base_updated_at": d["updated_at"]}
    engine(ctx).exchange({"since": resp["cursor"], "changes": [edited]})
    assert ctx.tasks.get(task.id).title == "final"
    assert ctx.tasks.get(task.id).status == TaskStatus.DONE.value


def test_concurrent_note_edit_keeps_both(ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "Plan", content="v1")
    resp = first_sync(ctx)
    base = doc_of(resp, note.id)
    ctx.workspace.set_content(note.id, "laptop v2")
    phone = {**base, "content": "phone v2", "base_updated_at": base["updated_at"], "updated_at": ts(utcnow())}
    out = engine(ctx).exchange({"since": resp["cursor"], "changes": [phone]})
    assert ctx.workspace.content(note.id) == "laptop v2"
    (copy_id,) = out["conflicts"]
    assert ctx.workspace.content(copy_id) == "phone v2"
    assert ctx.workspace.get(copy_id).title == "Plan (phone copy)"


def test_edit_beats_delete_both_ways(ctx):
    a = ctx.workspace.create(ItemKind.NOTE, "a", content="1")
    b = ctx.workspace.create(ItemKind.NOTE, "b", content="1")
    resp = first_sync(ctx)
    da, db_ = doc_of(resp, a.id), doc_of(resp, b.id)
    ctx.workspace.set_content(a.id, "laptop edit")      # laptop edits a, phone deletes a
    ctx.workspace.delete(b.id)                          # laptop deletes b, phone edits b
    changes = [
        {**da, "deleted_at": ts(utcnow()), "base_updated_at": da["updated_at"]},
        {**db_, "content": "phone edit", "base_updated_at": db_["updated_at"], "updated_at": ts(utcnow())},
    ]
    engine(ctx).exchange({"since": resp["cursor"], "changes": changes})
    assert ctx.workspace.get(a.id) is not None
    assert ctx.workspace.get(b.id) is not None and ctx.workspace.content(b.id) == "phone edit"


def test_phone_delete_applies_when_untouched(ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "bye")
    resp = first_sync(ctx)
    d = doc_of(resp, note.id)
    engine(ctx).exchange({"since": resp["cursor"],
                          "changes": [{**d, "deleted_at": ts(utcnow()), "base_updated_at": d["updated_at"]}]})
    assert ctx.workspace.get(note.id) is None


def test_journal_same_day_on_both_sides_never_collides(ctx):
    entry = ctx.journal.entry_for()
    phone = {"type": "item", "id": "jphone", "kind": "journal", "title": "phone diary", "content": "hi",
             "updated_at": ts(utcnow()), "journal": {"entry_date": local_today().isoformat()}}
    engine(ctx).exchange({"since": None, "changes": [phone]})
    assert ctx.journal.entry_for().id == entry.id
    assert ctx.workspace.get("jphone").kind == "note"


def test_profile_newest_wins(ctx):
    with ctx.settings.edit() as s:
        s.profile.name = "Laptop"
        s.profile.updated_at = ts(utcnow() - timedelta(hours=1))
    out = engine(ctx).exchange({"since": None, "changes": [],
                                "profile": {"name": "Phone", "avatar": {"hair": "bun"}, "updated_at": ts(utcnow())}})
    assert ctx.settings.current.profile.name == "Phone" and out["profile"]["avatar"] == {"hair": "bun"}
    stale = engine(ctx).exchange({"since": None, "changes": [],
                                  "profile": {"name": "Old", "updated_at": ts(utcnow() - timedelta(days=1))}})
    assert stale["profile"]["name"] == "Phone"


def test_rejects_newer_protocol_and_garbage(ctx):
    import pytest

    from totem.sync.engine import SyncError

    with pytest.raises(SyncError):
        engine(ctx).exchange({"version": 99})
    with pytest.raises(SyncError):
        engine(ctx).exchange({"changes": "nope"})
    # unknown kinds and malformed docs are ignored, not fatal
    engine(ctx).exchange({"changes": [{"type": "item", "id": "x", "kind": "spaceship"}, 5, None]})


def test_penger_import(ctx, tmp_path):
    folder = tmp_path / "Penger"
    folder.mkdir()
    (folder / "Trip.md").write_text("Pack the tent\nBring snacks")
    (folder / "Groceries.md").write_text("- [ ] milk @out\n- [x] eggs\n- [ ] bread\n")
    (folder / ".penger-sync.json").write_text(json.dumps(
        {"files": {"Groceries.md": {"id": "groc1234", "kind": "todo"}, "Trip.md": {"id": "trip1234", "kind": "note"}},
         "tombstones": {}}))
    report = import_penger(ctx, folder)
    assert (report.notes, report.lists, report.tasks) == (1, 1, 3)
    (trip,) = ctx.workspace.list(ItemKind.NOTE)
    assert ctx.workspace.content(trip.id).startswith("Pack the tent")
    tasks = {t.title: t for t in ctx.tasks.all_tasks()}
    assert tasks["eggs"].is_done and tasks["milk"].project_title == "Groceries"
    assert ctx.workspace.tags_of(tasks["milk"].id) == ["out"]
    again = import_penger(ctx, folder)
    assert again.skipped == 2 and again.notes == 0


def test_parse_checklist():
    assert parse_checklist("- [x] a\n* [ ] b\nplain\n\n") == [(True, "a"), (False, "b"), (False, "plain")]


def test_cli_exchange_roundtrip(tmp_path, monkeypatch, capsys):
    import io

    from totem.sync import cli

    monkeypatch.setenv("TOTEM_HOME", str(tmp_path))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"since": None, "changes": [
        {"type": "item", "id": "n1phone", "kind": "note", "title": "From phone", "content": "hi"}]})))
    assert cli.main(["exchange"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and any(d["id"] == "n1phone" for d in out["changes"])
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert cli.main(["exchange"]) == 2
    assert json.loads(capsys.readouterr().out)["ok"] is False


def test_paging_never_skips(ctx):
    for i in range(40):
        ctx.workspace.create(ItemKind.NOTE, f"note {i}", content="x" * 400)
    seen, cursor, pages = [], None, 0
    while True:
        resp = engine(ctx).exchange({"since": cursor, "changes": [], "max_bytes": 3000})
        seen += [d["id"] for d in resp["changes"] if d["type"] == "item"]
        cursor = resp["cursor"]
        pages += 1
        if not resp["more"]:
            break
    assert pages > 3
    assert len(seen) == len(set(seen)) == 40
