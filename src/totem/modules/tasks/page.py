"""Tasks: one list, four views, quick add, right-click to reschedule."""

from __future__ import annotations

from totem.app.navigation import Route
from totem.core.dto import TaskSummary
from totem.core.timeutil import local_today
from totem.modules.tasks.menu import task_menu
from totem.ui.components.basics import Segmented
from totem.ui.components.capture import CaptureBar
from totem.ui.components.page_header import PageHeader, scrolling_column
from totem.ui.components.panel import Panel
from totem.ui.components.rows import TaskRow
from totem.ui.pages.base import Page

VIEWS = (("today", "Today"), ("upcoming", "Upcoming"), ("all", "All"), ("done", "Done"))
EMPTY = {
    "today": "Nothing due today. Add one above, or plan from Upcoming.",
    "upcoming": "Nothing scheduled ahead. Add a date with @tomorrow or @fri.",
    "all": "No open tasks. Enjoy the quiet, or add one above.",
    "done": "Completed tasks will collect here.",
}


def filter_tasks(view: str, open_tasks: list[TaskSummary], all_tasks: list[TaskSummary]) -> list[TaskSummary]:
    today = local_today()
    if view == "today":
        return [t for t in open_tasks if t.due_date and t.due_date <= today]
    if view == "upcoming":
        return [t for t in open_tasks if t.due_date and t.due_date > today]
    if view == "done":
        done = [t for t in all_tasks if t.is_done]
        return sorted(done, key=lambda t: t.completed_at or t.updated_at, reverse=True)[:100]
    return open_tasks


class TasksPage(Page):
    title = "Tasks"
    watch_kinds = ("task", "project")

    def __init__(self, ctx, shell, parent=None) -> None:  # noqa: ANN001
        super().__init__(ctx, shell, parent)
        self.scroll, body = scrolling_column(self)
        self.view = "today"
        header = PageHeader("Tasks", icon="tasks")
        self.views = Segmented(VIEWS, self.view)
        self.views.changed.connect(self._set_view)
        header.add_action(self.views)
        body.addWidget(header)
        self.capture = CaptureBar(ctx, target="task", show_targets=False)
        self.capture.input.setPlaceholderText("Add a task…   e.g.  Pay rent @fri !high #home")
        body.addWidget(self.capture)
        self.panel = Panel("Today", empty_mood="happy")
        body.addWidget(self.panel)
        body.addStretch(1)
        self._rows: dict[str, TaskRow] = {}

    def refresh(self) -> None:
        open_tasks = self.ctx.tasks.open_tasks(limit=500)
        all_tasks = self.ctx.tasks.all_tasks() if self.view == "done" else []
        tasks = filter_tasks(self.view, open_tasks, all_tasks)
        self.panel.title_label.setText(dict(VIEWS)[self.view])
        self.panel._empty_text = EMPTY[self.view]
        self._rows = {}
        rows = []
        for task in tasks:
            row = TaskRow(task)
            row.toggle_requested.connect(self._toggle)
            row.activated.connect(lambda t=task: self._open(t))
            row.context_requested.connect(lambda pos, t=task, r=row: task_menu(self.ctx, self.shell, t, r).exec(pos))
            self._rows[task.id] = row
            rows.append(row)
        self.panel.set_rows(rows, count=len(rows))
        if self.route:
            self._select(self.route.item_id)

    def on_route(self, route: Route) -> None:
        if route.item_id and route.item_id not in self._rows:
            # Opened from elsewhere: switch to a view that shows the task.
            self.views.set_current("all")
            self._set_view("all")
        self._select(route.item_id)

    def focus_primary(self) -> None:
        self.capture.input.setFocus()

    def _set_view(self, view: str) -> None:
        self.view = view
        self.refresh()

    def _select(self, item_id: str | None) -> None:
        for task_id, row in self._rows.items():
            row.set_selected(task_id == item_id)
        if item_id in self._rows:
            self.scroll.ensureWidgetVisible(self._rows[item_id], 0, 80)

    def _toggle(self, task_id: str) -> None:
        task = self.ctx.tasks.toggle_done(task_id)
        if task.is_done:
            self.shell.toast(f"Nice! “{task.display_title}” done")

    def _open(self, task: TaskSummary) -> None:
        item = self.ctx.workspace.get(task.id)
        if item:
            self.ctx.workspace.mark_opened(item.id)
            self._select(item.id)
