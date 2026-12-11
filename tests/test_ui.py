"""Headless UI smoke tests (QT_QPA_PLATFORM=offscreen, set in conftest)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from totem.app.modules import MODULES
from totem.app.navigation import Route
from totem.core.models import ItemKind
from totem.ui.theme import ThemeManager, manager


@pytest.fixture
def window(qtbot, qapp, ctx):
    ThemeManager(qapp, ctx.settings.current.appearance.theme)
    from totem.ui.main_window import MainWindow

    win = MainWindow(ctx)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


def test_every_module_page_loads(window):
    for spec in MODULES:
        window.navigate(spec.id)
        assert window.stack.currentWidget() is window._pages[spec.id]
        assert window.navigator.current.module == spec.id
    window.navigator.back()
    assert window.navigator.current.module == MODULES[-2].id


def test_home_capture_creates_task_and_updates_dashboard(window, qtbot, ctx):
    home = window._pages["home"]
    home.capture.set_target("task")
    qtbot.keyClicks(home.capture.input, "Water plants @tomorrow !high #home")
    qtbot.keyClick(home.capture.input, Qt.Key.Key_Return)
    (task,) = ctx.tasks.open_tasks()
    assert task.title == "Water plants" and task.priority == 3
    qtbot.waitUntil(lambda: home.today_card.rows.count() >= 2)  # "Next up" heading + the task
    assert home.capture.input.text() == ""


def test_open_item_records_recent_and_routes(window, ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "Field notes")
    window.open_item(note)
    assert window.navigator.current.module == "notes"
    assert window.navigator.current.item_id == note.id
    assert window.topbar.crumb_item.text() == "Field notes"
    assert ctx.workspace.recently_opened()[0].id == note.id


def test_command_palette_search_and_run(window, qtbot, ctx):
    ctx.workspace.create(ItemKind.NOTE, "Quantum computing primer")
    window.open_palette("all")
    assert window.palette.isVisible()
    qtbot.keyClicks(window.palette.input, "quantum")
    qtbot.waitUntil(lambda: any(
        window.palette.list.item(i).data(Qt.ItemDataRole.UserRole).title == "Quantum computing primer"
        for i in range(window.palette.list.count())
    ))
    qtbot.keyClick(window.palette.input, Qt.Key.Key_Return)
    assert not window.palette.isVisible()
    assert window.navigator.current.module == "notes"

    window.open_palette("all")
    window.palette.input.setText("go to settings")
    window.palette._populate()
    qtbot.keyClick(window.palette.input, Qt.Key.Key_Return)
    assert window.navigator.current.module == "settings"


def test_capture_overlay_note_opens_note(window, qtbot, ctx):
    window.open_capture("note")
    qtbot.keyClicks(window.capture_overlay.bar.input, "Ideas for the garden")
    qtbot.keyClick(window.capture_overlay.bar.input, Qt.Key.Key_Return)
    (note,) = ctx.workspace.list(ItemKind.NOTE)
    assert note.title == "Ideas for the garden"
    assert window.navigator.current.item_id == note.id
    assert not window.capture_overlay.isVisible()


def test_theme_toggle_persists(window, ctx):
    assert manager().mode == "dark"
    window.toggle_theme()
    assert manager().mode == "light"
    assert ctx.settings.current.appearance.theme == "light"
    window.toggle_theme()
    assert manager().mode == "dark"


def test_sidebar_collapse_persists_and_tree_lists_pinned(window, qtbot, ctx):
    note = ctx.workspace.create(ItemKind.NOTE, "Recipes")
    ctx.workspace.set_pinned(note.id, True)
    qtbot.waitUntil(lambda: "Recipes" in _tree_texts(window.sidebar.tree))
    window.sidebar.toggle_collapsed()
    assert ctx.settings.current.appearance.sidebar_collapsed is True


def test_inbox_process_capture_into_task(window, ctx):
    cap = ctx.workspace.create(ItemKind.CAPTURE, "Fix bike brakes")
    window.navigate("inbox")
    inbox = window._pages["inbox"]
    inbox.process(ctx.workspace.get(cap.id), ItemKind.TASK)
    assert ctx.workspace.count(ItemKind.CAPTURE) == 0
    assert ctx.tasks.get(cap.id).title == "Fix bike brakes"


def _tree_texts(tree) -> list[str]:  # noqa: ANN001
    texts = []
    for i in range(tree.topLevelItemCount()):
        top = tree.topLevelItem(i)
        texts += [top.child(j).text(0) for j in range(top.childCount())]
    return texts


def test_reserved_shortcuts_beat_widgets_that_claim_them(window, qtbot):
    """A focused widget that claims every shortcut (as rich text editors do)
    must not block app shortcuts such as Ctrl+K."""
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QLineEdit

    class Greedy(QLineEdit):
        def event(self, e):  # noqa: ANN001, ANN202
            if e.type() == QEvent.Type.ShortcutOverride:
                e.accept()
                return True
            return super().event(e)

    greedy = Greedy(window._pages["home"])
    greedy.show()
    window.activateWindow()
    greedy.setFocus()
    qtbot.waitUntil(greedy.hasFocus)
    qtbot.keyClick(greedy, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    assert window.palette.isVisible()


def test_focus_timer_logs_session(window, ctx, monkeypatch):
    focus = window.focus
    focus.set_minutes(1)
    focus.start()
    assert window.sidebar.focus_btn.isVisibleTo(window.sidebar)
    monkeypatch.setattr(type(focus), "elapsed", property(lambda self: 61.0))
    focus._tick()  # simulate the timer reaching the end
    assert focus.state.value == "idle"
    assert ctx.focus.summary_for().sessions == 1
    assert ctx.settings.current.focus.minutes == 1


def test_scratchpad_autosave(window, qtbot, ctx):
    home = window._pages["home"]
    home.scratch_card.editor.setPlainText("buy stamps")
    qtbot.waitUntil(lambda: home.scratch_card.status.text() == "Saved", timeout=3000)
    assert ctx.workspace.content(ctx.workspace.scratchpad().id) == "buy stamps"


def test_home_does_not_refresh_in_a_loop(window, qtbot):
    home = window._pages["home"]
    calls = []
    original = home.refresh
    home.refresh = lambda: (calls.append(1), original())
    window.navigate("home")
    qtbot.wait(300)
    assert len(calls) <= 1


def test_profile_saved_from_builder(window, ctx, monkeypatch):
    from totem.ui.dialogs.avatar_builder import AvatarBuilderDialog

    monkeypatch.setattr(AvatarBuilderDialog, "edit", classmethod(lambda cls, *a: ({"hair": "bun"}, "Sam")))
    window.edit_profile()
    assert ctx.settings.current.profile.name == "Sam"
    assert ctx.settings.current.profile.avatar == {"hair": "bun"}


def test_portrait_window_compacts_layout(window, qtbot):
    window.resize(420, 860)
    qtbot.waitUntil(lambda: window.sidebar.width() <= 60)
    home = window._pages["home"]
    qtbot.waitUntil(lambda: home.columns.wide is False)
    window.sidebar.toggle_collapsed()  # ignored while auto-compacted
    assert window.sidebar.width() <= 60
    window.resize(1400, 860)
    qtbot.waitUntil(lambda: home.columns.wide is True)
    qtbot.waitUntil(lambda: window.sidebar.width() > 200)


def test_tasks_views_and_quick_reschedule(window, qtbot, ctx):
    from datetime import timedelta

    from totem.core.timeutil import local_today

    today = local_today()
    ctx.tasks.create("today thing", due_date=today)
    later = ctx.tasks.create("later thing", due_date=today + timedelta(days=3))
    ctx.tasks.create("someday thing")
    window.navigate("tasks")
    page = window._pages["tasks"]
    titles = lambda: [r.task.title for r in page._rows.values()]  # noqa: E731
    assert titles() == ["today thing"]
    page._set_view("upcoming")
    assert titles() == ["later thing"]
    page._set_view("all")
    assert len(titles()) == 3
    ctx.tasks.update(later.id, due_date=today)  # what "Due > Today" does
    page._set_view("today")
    qtbot.waitUntil(lambda: sorted(titles()) == ["later thing", "today thing"])


def test_note_card_title_wrapping_only_elides_when_cut(qapp):
    from PySide6.QtGui import QFont

    from totem.modules.notes.cards import _wrapped_lines

    font = QFont()
    font.setPixelSize(19)
    short = _wrapped_lines("Ideas for weekend trips", font, 400, 3)
    assert short == ["Ideas for weekend trips"]
    long = _wrapped_lines("word " * 80, font, 120, 2)
    assert len(long) == 2 and long[-1].endswith("…")


def test_notes_wall_and_editor_autosave(window, qtbot, ctx):
    window.navigate("notes")
    page = window._pages["notes"]
    page.create_new()
    assert page.stack.currentWidget() is page.editor
    qtbot.keyClicks(page.editor.title, "Groceries")
    page.editor.body.setPlainText("eggs, bread")
    qtbot.waitUntil(lambda: page.editor.status.text() == "Saved", timeout=3000)
    note = ctx.workspace.list("note")[0]
    assert note.title == "Groceries" and ctx.workspace.content(note.id) == "eggs, bread"
    page.editor._set_color("lime")
    assert ctx.workspace.get(note.id).color == "lime"
    page.editor._go_back()
    assert window.navigator.current == Route("notes")
    qtbot.waitUntil(lambda: any(getattr(c, "card", None) and c.card.item.id == note.id for c in page.grid.cards))


def test_custom_title_bar_is_frameless(window):
    from PySide6.QtCore import Qt

    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert window.topbar.controls.close_btn.isVisible()


def test_external_sync_refreshes_open_app(window, qtbot, ctx):
    import os
    import time

    from totem.sync.engine import SyncEngine

    SyncEngine(ctx.db, ctx.settings).exchange({"changes": [
        {"type": "item", "id": "fromphone1", "kind": "task", "title": "Phone task", "task": {"status": "todo"}}]})
    ctx.paths.sync_stamp.touch()
    future = time.time() + 5
    os.utime(ctx.paths.sync_stamp, (future, future))
    window._check_external_sync()
    window.navigate("tasks")
    window._pages["tasks"]._set_view("all")
    qtbot.waitUntil(lambda: "fromphone1" in window._pages["tasks"]._rows)


def test_ask_tot_without_key_offers_setup(window):
    window.navigate("assistant")
    page = window._pages["assistant"]
    assert page.setup_btn.isVisibleTo(page) and not page.input.isVisibleTo(page)


def test_ask_tot_chat_roundtrip(window, qtbot, ctx, monkeypatch, memory_keyring):
    from totem.security.key_store import GEMINI_API_KEY

    ctx.key_store.set(GEMINI_API_KEY, "test-key-123456")
    sent = []

    def fake_chat(history, on_reply):
        sent.append(history[-1].text)
        on_reply("Start with the passport. Ten minutes, then a break.")

    monkeypatch.setattr(window.buddy, "chat", fake_chat)
    window.navigate("assistant")
    page = window._pages["assistant"]
    page.refresh()
    page.send("Plan my day")
    assert sent == ["Plan my day"]
    assert [m.role for m in page.history] == ["user", "model"]


def test_buddy_messages_drive_home_bubble(window, qtbot, ctx, memory_keyring):
    from totem.integrations.gemini.buddy import BuddyMessage
    from totem.security.key_store import GEMINI_API_KEY

    ctx.key_store.set(GEMINI_API_KEY, "test-key-123456")
    with ctx.settings.edit() as s:
        s.ai.buddy_enabled = True
    window.buddy.messages = [BuddyMessage("You crushed it yesterday. Same energy?", "proud", "tasks")]
    window.buddy.messages_changed.emit()
    home = window._pages["home"]
    window.navigate("home")
    qtbot.waitUntil(lambda: "crushed" in home.hero.bubble._full)
