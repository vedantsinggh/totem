"""Right-click menu for any task row: the fast way to reschedule and prioritize."""

from __future__ import annotations

from datetime import timedelta

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QWidget

from totem.core.context import AppContext
from totem.core.dto import TaskSummary
from totem.core.timeutil import local_today
from totem.ui.dialogs.prompt import TextPromptDialog

PRIORITY_LABELS = ((4, "Urgent"), (3, "High"), (2, "Medium"), (1, "Low"), (0, "None"))


def task_menu(ctx: AppContext, shell, task: TaskSummary, parent: QWidget) -> QMenu:  # noqa: ANN001
    menu = QMenu(parent)
    menu.addAction("Mark as not done" if task.is_done else "Mark as done", lambda: ctx.tasks.toggle_done(task.id))

    def focus_on() -> None:
        shell.focus.set_task(task.id, task.display_title)
        shell.focus.start()
        shell.toast(f"Focusing on “{task.display_title}”")

    if not task.is_done:
        menu.addAction("Focus on this", focus_on)
    menu.addSeparator()

    today = local_today()
    due = menu.addMenu("Due")
    next_monday = today + timedelta(days=7 - today.weekday())
    for text, day in (("Today", today), ("Tomorrow", today + timedelta(days=1)),
                      ("Next week", next_monday), ("No date", None)):
        action = QAction(text, due, checkable=True)
        action.setChecked(task.due_date == day)
        action.triggered.connect(lambda _=False, d=day: ctx.tasks.update(task.id, due_date=d))
        due.addAction(action)

    prio = menu.addMenu("Priority")
    for value, text in PRIORITY_LABELS:
        action = QAction(text, prio, checkable=True)
        action.setChecked(task.priority == value)
        action.triggered.connect(lambda _=False, v=value: ctx.tasks.update(task.id, priority=v))
        prio.addAction(action)

    menu.addSeparator()

    def rename() -> None:
        title = TextPromptDialog.ask(parent.window(), "Rename task", "New name:", task.title, ok_text="Rename")
        if title:
            ctx.workspace.rename(task.id, title)

    menu.addAction("Rename…", rename)

    def delete() -> None:
        ctx.workspace.delete(task.id)
        shell.toast("Task moved to trash")

    menu.addAction("Delete", delete)
    return menu
