from __future__ import annotations

from totem.core.dto import ProjectSummary
from totem.ui.components.rows import ProjectRow
from totem.ui.pages.item_list import ItemListPage


class ProjectsPage(ItemListPage):
    title = "Projects"
    kind = "project"
    icon = "project"
    subtitle = "Outcomes you are working toward, with their tasks and notes."
    list_title = "All projects"
    new_label = "New project"
    prompt_title = "New project"
    watch_kinds = ("project", "task")
    empty_text = "No projects yet."

    def load(self) -> list[ProjectSummary]:
        return self.ctx.projects.all()

    def make_row(self, entry: ProjectSummary) -> ProjectRow:
        return ProjectRow(entry)

    def create(self, title: str):  # noqa: ANN201
        return self.ctx.workspace.get(self.ctx.projects.create(title).id)
