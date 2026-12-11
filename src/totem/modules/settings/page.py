from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QLineEdit,
    QPlainTextEdit,
    QWidget,
)

from totem import __version__
from totem.core.database import SCHEMA_VERSION
from totem.integrations.gemini.buddy import digest
from totem.integrations.gemini.client import pick_model
from totem.security.key_store import GEMINI_API_KEY, KeyStoreError
from totem.ui.components.basics import Button, Divider, IconLabel, Segmented, hbox, kbd, label, vbox
from totem.ui.components.page_header import PageHeader, scrolling_column
from totem.ui.pages.base import Page
from totem.ui.theme import manager


def _human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024:
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} TB"


class SettingsSection(QFrame):
    """Titled panel of label/control rows."""

    def __init__(self, title: str, icon: str, description: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        head = vbox(hbox(IconLabel(icon, 15, "text_secondary"), label(title, "h3"), None, spacing=8),
                    spacing=4)
        if description:
            head.addWidget(label(description, "faint", wrap=True))
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(24)
        self.grid.setVerticalSpacing(14)
        self.grid.setColumnStretch(0, 1)
        self._rows = 0
        self._row_layouts: list[QBoxLayout] = []
        root = vbox(head, 4, Divider(), 4, spacing=8, margins=(18, 16, 18, 18))
        root.addLayout(self.grid)
        self.setLayout(root)

    def add_row(self, title: str, help_text: str, control: QWidget | None, *, selectable: bool = False) -> None:
        text = vbox(label(title), spacing=2)
        if help_text:
            help_label = label(help_text, "faint", wrap=True)
            if selectable:
                help_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                help_label.setCursor(Qt.CursorShape.IBeamCursor)
            text.addWidget(help_label)
        row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        row.setSpacing(10)
        row.addLayout(text, 1)
        if control is not None:
            row.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        self._row_layouts.append(row)
        self.grid.addLayout(row, self._rows, 0)
        self._rows += 1

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        direction = QBoxLayout.Direction.TopToBottom if self.width() < 460 else QBoxLayout.Direction.LeftToRight
        for row in self._row_layouts:
            if row.direction() != direction:
                row.setDirection(direction)


class SettingsPage(Page):
    title = "Settings"

    def __init__(self, ctx, shell, parent=None) -> None:  # noqa: ANN001
        super().__init__(ctx, shell, parent)
        _, body = scrolling_column(self)
        body.addWidget(PageHeader("Settings", "Preferences are stored locally on this computer.", "settings"))

        appearance = SettingsSection("Appearance", "palette")
        self.theme = Segmented((("light", "Paper"), ("dark", "Ink")), ctx.settings.current.appearance.theme)
        self.theme.changed.connect(self._set_theme)
        appearance.add_row("Theme", "Switch anytime with Ctrl+Shift+L.", self.theme)
        body.addWidget(appearance)

        workspace = SettingsSection("Your data", "database",
                                    "Stored only on this computer, in one SQLite file. No account, no cloud, no tracking.")
        open_folder = Button("Open folder", icon_name="external",
                             on_click=lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(ctx.paths.data_dir))))
        workspace.add_row("Database", str(ctx.paths.database_file), open_folder, selectable=True)
        self.db_size = label("", "caption")
        workspace.add_row("Size", f"Schema version {SCHEMA_VERSION}", self.db_size)
        body.addWidget(workspace)

        profile = SettingsSection("You", "sparkles")
        profile.add_row("Name & avatar", "Shown in the sidebar and in Home’s greeting.",
                        Button("Edit avatar", on_click=shell.edit_profile))
        body.addWidget(profile)

        body.addWidget(self._buddy_section(ctx, shell))

        shortcuts = SettingsSection("Keyboard shortcuts", "keyboard")
        self._shortcuts = shortcuts
        body.addWidget(shortcuts)

        about = SettingsSection("About", "info")
        about.add_row("TOTEM", "A local-first personal workspace.", label(f"Version {__version__}", "caption"))
        body.addWidget(about)
        body.addStretch(1)
        self._shortcuts_built = False
        manager().changed.connect(lambda: self.theme.set_current(manager().mode))

    def refresh(self) -> None:
        path = self.ctx.paths.database_file
        size = sum(p.stat().st_size for p in path.parent.glob(path.name + "*") if p.is_file()) if path.exists() else 0
        self.db_size.setText(_human_size(size))
        if not self._shortcuts_built:
            self._shortcuts_built = True
            for cmd in sorted(self.shell.commands.all(), key=lambda c: (c.section, c.title)):
                if cmd.shortcut:
                    self._shortcuts.add_row(cmd.title, "", kbd(cmd.shortcut.replace("+", " ")))

    # -- Tot, the AI buddy ------------------------------------------------------
    def _buddy_section(self, ctx, shell) -> QWidget:  # noqa: ANN001
        buddy = shell.buddy
        section = SettingsSection(
            "Tot, your AI buddy", "sparkles",
            "Tot checks in like a friend and chats with you, using Google Gemini. "
            "Your API key stays in the system keyring, never in TOTEM's files.")
        self.key_field = QLineEdit()
        self.key_field.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_field.setMinimumWidth(220)
        self.key_status = label("", "faint")
        save_key = Button("Save", "primary", on_click=self._save_key)
        remove_key = Button("Remove", "ghost", on_click=self._remove_key)
        key_box = QWidget()
        key_box.setLayout(vbox(hbox(self.key_field, save_key, remove_key, spacing=6), self.key_status, spacing=4))
        section.add_row("Gemini API key", "Get one free at aistudio.google.com.", key_box)

        self.model_box = QComboBox()
        self.model_box.setMinimumWidth(200)
        self.model_box.addItem("Automatic (best Flash model)", "auto")
        current = ctx.settings.current.ai.model
        if current and current != "auto":
            self.model_box.addItem(current, current)
            self.model_box.setCurrentIndex(1)
        self.model_box.currentIndexChanged.connect(self._model_chosen)
        test = Button("Test connection", on_click=self._test)
        model_box = QWidget()
        model_box.setLayout(hbox(self.model_box, test, spacing=6))
        section.add_row("Model", "Loaded from what your key can use.", model_box)

        self.buddy_toggle = Segmented((("off", "Off"), ("on", "On")), "on" if ctx.settings.current.ai.buddy_enabled else "off")
        self.buddy_toggle.changed.connect(self._toggle_buddy)
        section.add_row(
            "Let Tot use Gemini with my workspace",
            "Tot then sends a short summary on its own every few hours: task titles and dates, note titles "
            "with a short preview, counts, your streak and first name. Never whole notes, the journal or the "
            "scratchpad. Off by default.", self.buddy_toggle)
        section.add_row("What Tot sends", "See the exact text before you allow it.",
                        Button("Preview", on_click=self._preview))
        self._sync_key_status()
        return section

    def _sync_key_status(self) -> None:
        buddy = self.shell.buddy
        key = buddy.api_key()
        self.key_status.setText(f"Saved: {self.ctx.key_store.mask(key)}" if key else "No key saved")

    def _save_key(self) -> None:
        text = self.key_field.text().strip()
        if not text:
            return
        try:
            self.ctx.key_store.set(GEMINI_API_KEY, text)
        except (KeyStoreError, ValueError) as exc:
            self.shell.toast(str(exc))
            return
        self.key_field.clear()
        self._sync_key_status()
        self.shell.toast("Key saved to your keyring")
        self._test()

    def _remove_key(self) -> None:
        try:
            self.ctx.key_store.delete(GEMINI_API_KEY)
        except KeyStoreError as exc:
            self.shell.toast(str(exc))
        self._sync_key_status()

    def _test(self) -> None:
        if not self.shell.buddy.has_key:
            self.shell.toast("Save an API key first")
            return
        self.key_status.setText("Testing…")

        def done(result: object) -> None:
            if isinstance(result, Exception):
                self.key_status.setText(str(result))
                return
            models = list(result)  # type: ignore[arg-type]
            chosen = self.ctx.settings.current.ai.model
            self.model_box.blockSignals(True)
            self.model_box.clear()
            self.model_box.addItem(f"Automatic ({pick_model(models) or 'none'})", "auto")
            for m in models:
                self.model_box.addItem(m, m)
            index = self.model_box.findData(chosen)
            self.model_box.setCurrentIndex(max(0, index))
            self.model_box.blockSignals(False)
            self.key_status.setText(f"Connected · {len(models)} models available")

        self.shell.buddy.test_connection(done)

    def _model_chosen(self, index: int) -> None:
        with self.ctx.settings.edit() as s:
            s.ai.model = self.model_box.itemData(index) or "auto"

    def _toggle_buddy(self, value: str) -> None:
        with self.ctx.settings.edit() as s:
            s.ai.buddy_enabled = value == "on"
        if value == "on":
            self.shell.buddy.check_in(force=True)

    def _preview(self) -> None:
        dialog = QDialog(self.window())
        dialog.setWindowTitle("What Tot sends to Gemini")
        text = QPlainTextEdit(digest(self.ctx))
        text.setReadOnly(True)
        text.setMinimumSize(560, 280)
        dialog.setLayout(vbox(label("What Tot sends to Gemini", "h2"),
                              label("This summary, plus Tot's personality, is all Gemini sees.", "muted", wrap=True),
                              text, hbox(None, Button("Close", "primary", on_click=dialog.accept)),
                              spacing=10, margins=(20, 18, 20, 16)))
        dialog.exec()

    def _set_theme(self, mode: str) -> None:
        with self.ctx.settings.edit() as s:
            s.appearance.theme = mode  # type: ignore[assignment]
