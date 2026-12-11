from __future__ import annotations

from datetime import date, timedelta

import pytest

from totem.core.database import SCHEMA_VERSION, Database
from totem.core.models import AppMeta, ItemKind, TaskStatus
from totem.core.services.activity import best_streak, current_streak
from totem.core.timeutil import local_today


def test_focus_log_and_summary(ctx):
    assert not ctx.focus.log(30)  # too short: ignored
    assert ctx.focus.log(25 * 60, planned_seconds=25 * 60, completed=True)
    assert ctx.focus.log(10 * 60)
    summary = ctx.focus.summary_for()
    assert summary.sessions == 2 and summary.minutes == 35
    assert ctx.focus.summary_for(local_today() - timedelta(days=1)).sessions == 0


def test_activity_counts_and_streak(ctx):
    t = ctx.tasks.create("x")
    ctx.tasks.set_status(t.id, TaskStatus.DONE)
    ctx.workspace.create(ItemKind.NOTE, "n")
    ctx.focus.log(120)
    snap = ctx.activity.snapshot(weeks=4)
    assert snap.today == 3
    assert snap.streak == 1 and snap.best_streak >= 1
    first = min(snap.days)
    assert first.weekday() == 0 and max(snap.days) == local_today()


def test_streak_rules():
    today = date(2026, 12, 11)
    days = {today - timedelta(days=i): 1 for i in (1, 2, 3)}
    days[today] = 0
    assert current_streak(days, today) == 3  # today still open: count through yesterday
    days[today] = 2
    assert current_streak(days, today) == 4
    days[today - timedelta(days=2)] = 0
    assert current_streak(days, today) == 2
    assert best_streak({today: 1, today + timedelta(days=1): 1, today + timedelta(days=3): 1}) == 2


def test_mood_roundtrip(ctx):
    assert ctx.journal.mood() is None
    ctx.journal.set_mood(4)
    assert ctx.journal.mood() == 4
    ctx.journal.set_mood(None)
    assert ctx.journal.mood() is None
    with pytest.raises(ValueError):
        ctx.journal.set_mood(9)


def test_scratchpad_is_singleton_and_hidden_from_lists(ctx):
    a = ctx.workspace.scratchpad()
    b = ctx.workspace.scratchpad()
    assert a.id == b.id and a.kind == "scratch"
    ctx.workspace.set_content(a.id, "remember the milk")
    assert ctx.workspace.content(a.id) == "remember the milk"
    assert ctx.workspace.list(ItemKind.NOTE) == []
    assert ctx.search.search("milk")[0].item.id == a.id


def test_v1_database_upgrades_to_current(tmp_path):
    db = Database.open(tmp_path / "t.db")
    db.initialize()
    with db.session() as s:
        s.get(AppMeta, "schema_version").value = "1"
    assert db.initialize() == SCHEMA_VERSION == 2
    db.dispose()


def test_dashboard_today_agenda(ctx):
    today = local_today()
    ctx.tasks.create("late", due_date=today - timedelta(days=1))
    ctx.tasks.create("now", due_date=today)
    ctx.tasks.create("later", due_date=today + timedelta(days=1))
    done = ctx.tasks.create("finished", due_date=today)
    ctx.tasks.set_status(done.id, TaskStatus.DONE)
    snap = ctx.dashboard.snapshot(today)
    assert [t.title for t in snap.today_tasks] == ["late", "now"]
    assert snap.done_today == 1


def test_nudges_prioritise_actionable_state():
    from totem.core.dto import DashboardStats
    from totem.modules.home.nudges import nudge_for
    from totem.ui.doodles.mascot import Mood

    calm = DashboardStats(open_tasks=2)
    assert nudge_for(calm, hour=14, focusing=True).mood is Mood.FOCUSED
    assert nudge_for(calm, hour=2).mood is Mood.SLEEPY
    over = nudge_for(DashboardStats(open_tasks=3, overdue=2, inbox_count=9), hour=10)
    assert "2 things are overdue" in over.text and over.mood is Mood.CURIOUS and over.action == "tasks"
    assert nudge_for(DashboardStats(inbox_count=6, open_tasks=1), hour=10).action == "inbox"
    assert nudge_for(calm, hour=15, done_today=4).mood is Mood.PROUD
    assert "5-day streak" in nudge_for(calm, hour=15, streak=5).text
    assert nudge_for(DashboardStats(), hour=15).mood is Mood.WAVE
    assert nudge_for(calm, hour=15, mood=1).action == "tasks"


def test_reading_journal_does_not_publish_events(ctx):
    from totem.core.events import ItemsChanged

    ctx.journal.entry_for()
    seen = []
    ctx.bus.subscribe(ItemsChanged, seen.append)
    ctx.journal.entry_for()
    ctx.journal.mood()
    ctx.workspace.scratchpad()
    assert seen == []


def test_note_cards_color_favorites_and_filter(ctx):
    a = ctx.workspace.create(ItemKind.NOTE, "Alpha", content="first   line\nsecond")
    b = ctx.workspace.create(ItemKind.NOTE, "Beta", content="about rust")
    ctx.workspace.set_favorite(a.id, True)
    ctx.workspace.set_color(b.id, "coral")
    cards = ctx.workspace.note_cards()
    assert [c.item.title for c in cards] == ["Alpha", "Beta"]
    assert cards[0].preview == "first line second"
    assert cards[1].item.color == "coral"
    assert [c.item.title for c in ctx.workspace.note_cards("rust")] == ["Beta"]
    ctx.workspace.set_color(b.id, None)
    assert ctx.workspace.get(b.id).color is None
