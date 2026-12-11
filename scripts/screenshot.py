"""Render TOTEM pages to PNG with sample data (for UI review and docs).

Usage: python scripts/screenshot.py OUT_DIR [--platform offscreen]
Uses a temporary workspace; never touches your real data.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path


def seed(ctx) -> None:  # noqa: ANN001
    from totem.core.models import ItemKind, TaskPriority, TaskStatus
    from totem.core.timeutil import local_today

    today = local_today()
    site = ctx.projects.create("Personal website redesign", due_date=today + timedelta(days=20))
    thesis = ctx.projects.create("Read 24 books this year")
    ctx.tasks.create("Draft homepage copy", due_date=today, priority=TaskPriority.HIGH, project_id=site.id)
    ctx.tasks.create("Renew passport", due_date=today - timedelta(days=2), priority=TaskPriority.URGENT)
    ctx.tasks.create("Pick a color palette", due_date=today + timedelta(days=1), project_id=site.id)
    ctx.tasks.create("Call the dentist", due_date=today + timedelta(days=3))
    ctx.tasks.create("Back up photo library", priority=TaskPriority.MEDIUM)
    done = ctx.tasks.create("Set up domain DNS", project_id=site.id)
    ctx.tasks.set_status(done.id, TaskStatus.DONE)
    b = ctx.tasks.create("Finish ‘The Pragmatic Programmer’", project_id=thesis.id)
    ctx.tasks.set_status(b.id, TaskStatus.DONE)
    ctx.tasks.create("Start ‘Thinking in Systems’", project_id=thesis.id)
    n1 = ctx.workspace.create(ItemKind.NOTE, "Spaced repetition — how it works",
                              content="Review just before you forget. Intervals grow: 1 day, 3 days, a week, a month.")
    n2 = ctx.workspace.create(ItemKind.NOTE, "Meeting notes: neighborhood garden",
                              content="Compost bins arrive Saturday. Sam brings seedlings. Water rota on the fridge.")
    n3 = ctx.workspace.create(ItemKind.NOTE, "Ideas for weekend trips", content="Lake hike, the old observatory, night market.")
    n4 = ctx.workspace.create(ItemKind.NOTE, "Rust ownership cheatsheet",
                              content="Each value has one owner. Borrow with & or &mut, never both at once.")
    n5 = ctx.workspace.create(ItemKind.NOTE, "13 small habits that make work feel lighter")
    ctx.workspace.set_favorite(n5.id, True)
    for note, color in ((n1, "lilac"), (n2, "lime"), (n3, "sky"), (n4, "coral"), (n5, "sun")):
        ctx.workspace.set_color(note.id, color)
    ctx.workspace.set_pinned(n1.id, True)
    books = ctx.workspace.create(ItemKind.COLLECTION, "Reading list")
    ctx.workspace.create(ItemKind.COLLECTION, "Courses")
    for title in ("Thinking in Systems", "Deep Work", "The Design of Everyday Things"):
        ctx.workspace.create(ItemKind.ENTRY, title, parent_id=books.id)
    ctx.workspace.set_pinned(books.id, True)
    ctx.capture.capture("Look into standing desk options")
    ctx.capture.capture("Gift idea for Sam: film camera")
    ctx.journal.entry_for()
    ctx.workspace.mark_opened(n3.id)
    ctx.workspace.mark_opened(site.id)

    # A few weeks of history so the momentum heatmap has something to show.
    import random
    from datetime import datetime as dt

    from totem.core.models import FocusSession, Item, TaskDetails
    from totem.core.timeutil import local_midnight_utc

    rng = random.Random(7)
    with ctx.db.session() as s:
        for back in range(1, 75):
            if rng.random() < 0.3 and back > 6:
                continue
            day = today - timedelta(days=back)
            for _ in range(rng.choice((1, 1, 2, 3, 5, 7))):
                stamp = local_midnight_utc(day) + timedelta(hours=rng.randint(8, 20))
                it = Item(kind="task", title="past task", created_at=stamp, updated_at=stamp)
                it.task = TaskDetails(status="done", completed_at=stamp)
                s.add(it)
        s.add(FocusSession(seconds=25 * 60, planned_seconds=25 * 60, completed=True))
    ctx.workspace.set_content(ctx.workspace.scratchpad().id,
                              "Wifi: garden-guest / sunflower42\nAsk Sam about the film camera lens")
    ctx.journal.set_mood(4)
    with ctx.settings.edit() as st:
        st.profile.name = "Alex"
        st.profile.avatar = {"hair": "bob", "top": "hoodie", "glasses": "round", "skin": 1, "cloth": 1,
                             "background": 1, "item": "none", "accent": 0}


def _chat(win) -> None:  # noqa: ANN001
    """Ask Tot with a canned exchange: no network, and nothing written to the system keyring."""
    win.buddy.api_key = lambda: "demo-key-in-memory-only"
    win.buddy.chat = lambda history, cb: cb(
        "Passport first: it's 2 days late and takes 15 minutes. Then the homepage copy, "
        "you're 33% into that project. Want a 25-minute focus on it?")
    win.navigate("assistant")
    win._pages["assistant"].send("Plan my day")


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "screenshots")
    out.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["TOTEM_HOME"] = tempfile.mkdtemp(prefix="totem-shot-")

    from PySide6.QtCore import QCoreApplication

    from totem.app.application import create_qapp
    from totem.core.context import AppContext
    from totem.settings.paths import AppPaths
    from totem.ui.theme import ThemeManager

    app = create_qapp(sys.argv[:1])
    ctx = AppContext.create(AppPaths.default())
    seed(ctx)
    theme = ThemeManager(app, "light")
    from totem.ui.main_window import MainWindow

    win = MainWindow(ctx)
    win.buddy.api_key = lambda: None  # never touch the real system keyring from screenshots
    win.resize(1360, 860)
    win.show()

    def settle() -> None:
        # Let animations (overlay fade, sidebar width) run to completion.
        deadline = time.monotonic() + 0.6
        while time.monotonic() < deadline:
            QCoreApplication.processEvents()
            time.sleep(0.01)

    shots = [
        ("home-light", lambda: win.navigate("home")),
        ("tasks-light", lambda: win.navigate("tasks")),
        ("notes-light", lambda: win.navigate("notes")),
        ("note-editor-light", lambda: win.open_item(ctx.workspace.list("note")[-1])),
        ("focus-running-light", lambda: (win.navigate("home"), win.focus.start())),
        ("home-dark", lambda: (win.focus.stop(), theme.set_mode("dark"))),
        ("notes-dark", lambda: win.navigate("notes")),
        ("palette-dark", lambda: (win.open_palette("all"), win.palette.input.setText("re"))),
        ("settings-dark", lambda: (win.palette.close_overlay(), win.navigate("settings"))),
        ("asktot-light", lambda: (theme.set_mode("light"), _chat(win))),
        ("portrait-home-light", lambda: (theme.set_mode("light"), win.navigate("home"), win.resize(430, 900))),
        ("portrait-tasks-light", lambda: win.navigate("tasks")),
        ("portrait-notes-light", lambda: win.navigate("notes")),
        ("portrait-home-dark", lambda: (theme.set_mode("dark"), win.navigate("home"))),
    ]
    for name, action in shots:
        action()
        settle()
        win.palette._populate() if win.palette.isVisible() else None
        settle()
        path = out / f"{name}.png"
        win.grab().save(str(path))
        print(path)
    ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
