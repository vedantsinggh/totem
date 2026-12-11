from __future__ import annotations

import pytest

from totem.app.commands import Command, CommandRegistry, fuzzy_score
from totem.app.navigation import Route, Navigator


def test_navigator_history():
    nav = Navigator(Route("home"))
    seen = []
    nav.subscribe(seen.append)
    nav.go("notes")
    nav.go(Route("tasks", "abc"))
    assert nav.can_go_back and not nav.can_go_forward
    nav.back()
    assert nav.current == Route("notes")
    nav.go("inbox")  # truncates forward history
    assert not nav.can_go_forward
    nav.back()
    nav.back()
    assert nav.current == Route("home") and not nav.can_go_back
    nav.forward()
    assert nav.current == Route("notes")
    assert [str(r) for r in seen] == ["notes", "tasks/abc", "notes", "inbox", "notes", "home", "notes"]


def test_navigator_same_route_reemits_without_history():
    nav = Navigator(Route("home"))
    seen = []
    nav.subscribe(seen.append)
    nav.go("home")
    assert seen == [Route("home")] and not nav.can_go_back


def test_fuzzy_score_ordering():
    assert fuzzy_score("set", "Settings") > fuzzy_score("set", "Reset view")
    assert fuzzy_score("nn", "New note") > 0
    assert fuzzy_score("xyz", "New note") == 0
    assert fuzzy_score("", "anything") > 0


def test_command_registry():
    reg = CommandRegistry()
    calls = []
    reg.register(Command("note.new", "New note", lambda: calls.append("n"), keywords=("create",)))
    reg.register(Command("go.settings", "Open settings", lambda: calls.append("s")))
    with pytest.raises(ValueError):
        reg.register(Command("note.new", "dup", lambda: None))
    assert reg.search("settings")[0].id == "go.settings"
    assert reg.search("create")[0].id == "note.new"
    reg.run("note.new")
    assert calls == ["n"]
