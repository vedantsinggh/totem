from __future__ import annotations

from datetime import date, timedelta

import pytest

from totem.core.events import ItemsChanged
from totem.core.models import ItemKind, TaskPriority, TaskStatus
from totem.core.services import CaptureTarget, ItemNotFoundError, parse_capture
from totem.core.timeutil import local_today


def test_create_and_get_item(ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "  Hello  ", content="# Body", tags=["work", "#Ideas"])
    assert note.title == "Hello"
    assert ctx.workspace.get(note.id) == note
    assert ctx.workspace.content(note.id) == "# Body"
    assert ctx.workspace.tags_of(note.id) == ["Ideas", "work"]


def test_tags_are_case_insensitive(ctx):
    a = ctx.workspace.create(ItemKind.NOTE, "a", tags=["Work"])
    b = ctx.workspace.create(ItemKind.NOTE, "b", tags=["work"])
    assert ctx.workspace.tags_of(a.id) == ["Work"]
    assert ctx.workspace.tags_of(b.id) == ["Work"]


def test_soft_delete_and_restore(ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "temp")
    ctx.workspace.set_pinned(note.id, True)
    ctx.workspace.delete(note.id)
    assert ctx.workspace.get(note.id) is None
    assert ctx.workspace.pinned() == []
    assert ctx.workspace.count(ItemKind.NOTE) == 0
    ctx.workspace.restore(note.id)
    assert ctx.workspace.get(note.id) is not None


def test_missing_item_raises(ctx):
    with pytest.raises(ItemNotFoundError):
        ctx.workspace.rename("nope", "x")


def test_mark_opened_does_not_bump_updated_at(ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "n")
    ctx.workspace.mark_opened(note.id)
    after = ctx.workspace.get(note.id)
    assert after.last_opened_at is not None
    assert after.updated_at == note.updated_at
    assert [i.id for i in ctx.workspace.recently_opened()] == [note.id]


def test_children_and_convert(ctx):
    coll = ctx.workspace.create(ItemKind.COLLECTION, "Books")
    ctx.workspace.create(ItemKind.ENTRY, "Dune", parent_id=coll.id, properties={"author": "Herbert"})
    assert [c.title for c in ctx.workspace.children(coll.id)] == ["Dune"]

    cap = ctx.workspace.create(ItemKind.CAPTURE, "call bank")
    converted = ctx.workspace.convert(cap.id, ItemKind.TASK)
    assert converted.kind == "task"
    assert ctx.tasks.get(cap.id).status == "todo"


def test_events_published(ctx):
    seen: list[ItemsChanged] = []
    ctx.bus.subscribe(ItemsChanged, seen.append)
    note = ctx.workspace.create(ItemKind.NOTE, "x")
    ctx.workspace.rename(note.id, "y")
    assert len(seen) == 2 and all(e.touches("note") for e in seen)
    assert note.id in seen[0].item_ids


def test_bus_isolates_faulty_handlers(ctx):
    seen = []
    ctx.bus.subscribe(ItemsChanged, lambda e: 1 / 0)
    unsubscribe = ctx.bus.subscribe(ItemsChanged, seen.append)
    ctx.workspace.create(ItemKind.NOTE, "x")
    unsubscribe()
    ctx.workspace.create(ItemKind.NOTE, "y")
    assert len(seen) == 1


def test_task_lifecycle(ctx):
    today = local_today()
    t = ctx.tasks.create("Write report", due_date=today, priority=TaskPriority.HIGH)
    assert t.status == "todo" and t.priority == 3 and t.due_date == today
    done = ctx.tasks.toggle_done(t.id)
    assert done.is_done and done.completed_at is not None
    reopened = ctx.tasks.toggle_done(t.id)
    assert reopened.status == "todo" and reopened.completed_at is None
    updated = ctx.tasks.update(t.id, due_date=None, priority=1)
    assert updated.due_date is None and updated.priority == 1


def test_open_tasks_ordering(ctx):
    today = local_today()
    ctx.tasks.create("undated low", priority=1)
    ctx.tasks.create("undated urgent", priority=4)
    ctx.tasks.create("later", due_date=today + timedelta(days=3))
    ctx.tasks.create("soon", due_date=today)
    finished = ctx.tasks.create("finished")
    ctx.tasks.set_status(finished.id, TaskStatus.DONE)
    titles = [t.title for t in ctx.tasks.open_tasks()]
    assert titles == ["soon", "later", "undated urgent", "undated low"]


def test_project_progress(ctx):
    p = ctx.projects.create("Launch")
    a = ctx.tasks.create("a", project_id=p.id)
    ctx.tasks.create("b", project_id=p.id)
    cancelled = ctx.tasks.create("c", project_id=p.id)
    ctx.tasks.set_status(a.id, TaskStatus.DONE)
    ctx.tasks.set_status(cancelled.id, TaskStatus.CANCELLED)
    (summary,) = ctx.projects.active()
    assert (summary.total_tasks, summary.done_tasks) == (2, 1)
    assert summary.progress == 0.5
    assert ctx.tasks.get(a.id).project_title == "Launch"


def test_dashboard_snapshot(ctx):
    today = local_today()
    ctx.tasks.create("due today", due_date=today)
    ctx.tasks.create("overdue", due_date=today - timedelta(days=2))
    done = ctx.tasks.create("done")
    ctx.tasks.set_status(done.id, TaskStatus.DONE)
    note = ctx.workspace.create(ItemKind.NOTE, "Idea")
    ctx.workspace.set_pinned(note.id, True)
    ctx.workspace.create(ItemKind.CAPTURE, "inbox thing")
    ctx.projects.create("Proj")

    snap = ctx.dashboard.snapshot(today)
    assert snap.stats.open_tasks == 2
    assert snap.stats.due_today == 1
    assert snap.stats.overdue == 1
    assert snap.stats.completed_this_week == 1
    assert snap.stats.inbox_count == 1
    assert snap.stats.note_count == 1
    assert [t.title for t in snap.upcoming_tasks] == ["overdue", "due today"]
    assert [n.title for n in snap.pinned] == ["Idea"]
    assert [p.title for p in snap.active_projects] == ["Proj"]


def test_search_ranks_title_over_body(ctx):
    ctx.workspace.create(ItemKind.NOTE, "Groceries", content="buy rust-colored paint")
    ctx.workspace.create(ItemKind.NOTE, "Rust ownership", content="borrowing rules")
    ctx.tasks.create("Learn rust macros")
    results = ctx.search.search("rust")
    assert [r.item.title for r in results][:1] == ["Rust ownership"]
    body_hit = next(r for r in results if r.item.title == "Groceries")
    assert "rust" in body_hit.snippet
    assert ctx.search.search("rust", kinds=["task"])[0].item.title == "Learn rust macros"
    assert ctx.search.search("   ") == []


def test_search_escapes_like_wildcards(ctx):
    ctx.workspace.create(ItemKind.NOTE, "100% done")
    ctx.workspace.create(ItemKind.NOTE, "unrelated")
    assert [r.item.title for r in ctx.search.search("%")] == ["100% done"]


def test_journal_entry_is_unique_per_day(ctx):
    day = date(2026, 3, 1)
    first = ctx.journal.entry_for(day)
    assert ctx.journal.entry_for(day).id == first.id
    ctx.workspace.delete(first.id)
    assert ctx.journal.entry_for(day, create=False) is None
    assert ctx.journal.entry_for(day).id == first.id  # revived, not duplicated


def test_parse_capture():
    monday = date(2026, 12, 7)  # a Monday
    p = parse_capture("Email Ana #work !high @fri", today=monday)
    assert p.title == "Email Ana" and p.tags == ("work",)
    assert p.priority == TaskPriority.HIGH and p.due_date == date(2026, 12, 11)
    assert parse_capture("Pay rent tomorrow", today=monday).due_date == date(2026, 12, 8)
    assert parse_capture("@mon standup", today=monday).due_date == date(2026, 12, 14)
    plain = parse_capture("Read about Monday", today=monday)
    assert plain.title == "Read about Monday" and plain.due_date is None
    assert parse_capture("x @2027-01-02").due_date == date(2027, 1, 2)
    assert parse_capture("Email me@host").title == "Email me@host"


def test_capture_targets(ctx):
    ctx.capture.capture("Inbox thought")
    task = ctx.capture.capture("Ship it !urgent #release", CaptureTarget.TASK)
    note = ctx.capture.capture("A note title", CaptureTarget.NOTE)
    assert ctx.capture.capture("   ") is None
    assert ctx.workspace.count(ItemKind.CAPTURE) == 1
    assert task.title == "Ship it" and task.priority == TaskPriority.URGENT
    assert ctx.workspace.tags_of(task.id) == ["release"]
    assert note.kind == "note"
