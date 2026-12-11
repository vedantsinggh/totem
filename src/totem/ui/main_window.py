"""Main window: sidebar + top bar + lazily created pages + overlays."""

from __future__ import annotations

import logging
import shutil
import subprocess

from PySide6.QtCore import QByteArray, QEvent, QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from totem import APP_NAME
from totem.app.commands import Command, CommandRegistry
from totem.app.modules import KIND_TO_MODULE, MODULES, MODULES_BY_ID
from totem.app.navigation import Navigator, Route
from totem.core.context import AppContext
from totem.core.dto import ItemSummary
from totem.core.models import ItemKind
from totem.settings.schema import AppSettings
from totem.ui.components.basics import IconButton, IconLabel, hbox, label, repolish
from totem.ui.components.capture import CONFIRMATIONS, CaptureOverlay
from totem.ui.components.command_palette import CommandPalette
from totem.ui.components.overlay import Toast
from totem.ui.components.sidebar import Sidebar
from totem.ui.dialogs.avatar_builder import AvatarBuilderDialog
from totem.ui.dialogs.prompt import TextPromptDialog
from totem.core.timeutil import utcnow
from totem.core.events import ItemsChanged
from totem.core.services import FOCUS_KIND
from totem.sync.docs import SYNCED_KINDS, ts
from totem.ui.buddy_controller import BuddyController
from totem.ui.focus import FocusController
from totem.ui.pages.base import Page
from totem.ui.theme import manager
from totem.ui.theme.brand import app_icon
from totem.ui.window_chrome import ResizeFrame, WindowControls, make_draggable

log = logging.getLogger(__name__)


class SearchPill(QFrame):
    """Search field look-alike in the title bar; opens the command palette."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SearchPill")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(30)
        self.setMinimumWidth(36)
        self.setMaximumWidth(280)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.text = label("Search", "faint")
        self.hint = label("Ctrl K", "faint")
        self.setLayout(hbox(IconLabel("search", 14, "text_tertiary"), self.text, None, self.hint,
                            spacing=8, margins=(10, 0, 10, 0)))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(260, 30)

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        self.text.setVisible(self.width() > 110)
        self.hint.setVisible(self.width() > 170)

    def mouseReleaseEvent(self, e) -> None:  # noqa: ANN001
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class TopBar(QFrame):
    """TOTEM's own title bar: history, breadcrumb, search, window controls.

    Empty space drags the window; double-click maximizes.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(48)
        self.back = IconButton("arrow-left", "Back (Alt+Left)", size=28, icon_size=15)
        self.forward = IconButton("arrow-right", "Forward (Alt+Right)", size=28, icon_size=15)
        self.crumb_module = label("", "muted")
        self.crumb_sep = label("/", "faint")
        self.crumb_item = label("")
        self.crumb_item.setMinimumWidth(1)
        self.search = SearchPill()
        self.controls = WindowControls()
        self.setLayout(hbox(self.back, self.forward, 6, self.crumb_module, self.crumb_sep, self.crumb_item, None,
                            self.search, 10, self.controls, spacing=4, margins=(10, 0, 8, 0)))
        make_draggable(self)

    def set_crumbs(self, module: str, item: str | None) -> None:
        self.crumb_module.setText(module)
        self.crumb_item.setText(item or "")
        self._sync_crumbs()

    def resizeEvent(self, e) -> None:  # noqa: ANN001
        super().resizeEvent(e)
        self._sync_crumbs()

    def _sync_crumbs(self) -> None:
        show_item = bool(self.crumb_item.text()) and self.width() >= 520
        self.crumb_sep.setVisible(show_item)
        self.crumb_item.setVisible(show_item)


class _ShortcutGuard(QObject):
    """Let app shortcuts win over widgets that claim key sequences.

    A focused widget can accept a ShortcutOverride event to keep a key for
    itself (text editors do this for their editing bindings), which would
    make e.g. the command palette unreachable while typing. Swallowing the
    override for TOTEM's reserved sequences lets the QShortcut fire.
    """

    def __init__(self, reserved: set[str], parent: QObject) -> None:
        super().__init__(parent)
        self._reserved = {QKeySequence(s)[0].toCombined() for s in reserved}

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.ShortcutOverride and isinstance(event, QKeyEvent):
            if event.keyCombination().toCombined() in self._reserved:
                return True
        return False


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        # TOTEM draws its own title bar (see TopBar / window_chrome).
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        # Small minimum so the window works tiled or rotated to portrait.
        self.setMinimumSize(360, 480)
        self.resize(1320, 840)

        self._pages: dict[str, Page] = {}
        self.commands = CommandRegistry()
        self.navigator = Navigator(Route("home"))
        self.focus = FocusController(ctx, self)
        self.buddy = BuddyController(ctx, self)
        self.focus.finished.connect(self._focus_finished)

        central = QWidget()
        central.setObjectName("Root")
        central.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(1, 1, 1, 1)  # room for the hairline window border
        root.setSpacing(0)

        self.sidebar = Sidebar(ctx, collapsed=ctx.settings.current.appearance.sidebar_collapsed)
        self.sidebar.navigate_requested.connect(self.navigate)
        self.sidebar.item_requested.connect(self.open_item)
        self.sidebar.search_requested.connect(lambda: self.open_palette("all"))
        self.sidebar.collapse_changed.connect(self._persist_sidebar)
        self.sidebar.profile_requested.connect(self.edit_profile)
        self.sidebar.bind_focus(self.focus)
        root.addWidget(self.sidebar)

        content = QWidget()
        content.setObjectName("ContentArea")
        col = QVBoxLayout(content)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.topbar = TopBar()
        self.topbar.back.clicked.connect(self.navigator.back)
        self.topbar.forward.clicked.connect(self.navigator.forward)
        self.topbar.search.clicked.connect(lambda: self.open_palette("all"))
        col.addWidget(self.topbar)
        self.stack = QStackedWidget()
        col.addWidget(self.stack, 1)
        root.addWidget(content, 1)

        self.palette = CommandPalette(central, ctx, self.commands)
        self.palette.item_chosen.connect(self.open_item)
        self.capture_overlay = CaptureOverlay(central, ctx)
        self.capture_overlay.captured.connect(self._on_captured)
        self._toast = Toast(central)

        self._resize_frame = ResizeFrame(self)
        self._sync_mtime = self._stamp_mtime()
        self._sync_watch = QTimer(self, interval=1500)
        self._sync_watch.timeout.connect(self._check_external_sync)
        self._sync_watch.start()
        self.sidebar.new_requested.connect(self.new_contextual)

        self._register_commands()
        self._install_shortcuts()
        ctx.settings.subscribe(self._on_settings)
        self.navigator.subscribe(self._show_route)
        self._restore_geometry()
        self.sidebar.refresh()
        self._show_route(self.navigator.current)

    # -- Shell API (used by pages) -------------------------------------------
    def navigate(self, route: Route | str) -> None:
        self.navigator.go(route)

    def open_item(self, item: ItemSummary) -> None:
        self.ctx.workspace.mark_opened(item.id)
        self.navigate(Route(KIND_TO_MODULE.get(item.kind, "home"), item.id))

    def open_capture(self, target: str = "inbox") -> None:
        self.palette.hide()
        self.capture_overlay.open_for(target)

    def open_palette(self, mode: str = "all") -> None:
        self.capture_overlay.hide()
        if self.palette.isVisible() and self.palette.mode == mode:
            self.palette.close_overlay()
            return
        self.palette.open_mode(mode)

    def _stamp_mtime(self) -> float:
        try:
            return self.ctx.paths.sync_stamp.stat().st_mtime
        except OSError:
            return 0.0

    def _check_external_sync(self) -> None:
        """The phone synced through Penger while we're open: reload and refresh everything."""
        mtime = self._stamp_mtime()
        if mtime == self._sync_mtime:
            return
        self._sync_mtime = mtime
        self.ctx.settings.reload()
        self.ctx.bus.publish(ItemsChanged(kinds=frozenset({*SYNCED_KINDS, FOCUS_KIND})))
        self.toast("Synced with your phone")

    def new_contextual(self) -> None:
        """The sidebar "+": a new note on the Notes page, quick capture elsewhere."""
        if self.navigator.current.module == "notes":
            self._page("notes").create_new()
        else:
            self.open_capture("task")

    def toast(self, text: str) -> None:
        self._toast.show_message(text)

    def edit_profile(self) -> None:
        profile = self.ctx.settings.current.profile
        result = AvatarBuilderDialog.edit(self, dict(profile.avatar), profile.name)
        if result:
            config, name = result
            with self.ctx.settings.edit() as s:
                s.profile.avatar = config
                s.profile.name = name
                s.profile.updated_at = ts(utcnow())
            self.toast("Looking good!")

    # -- actions ---------------------------------------------------------------
    def toggle_theme(self) -> None:
        with self.ctx.settings.edit() as s:
            s.appearance.theme = "light" if s.appearance.theme == "dark" else "dark"

    def new_collection(self) -> None:
        name = TextPromptDialog.ask(self, "New collection", "Name your collection, e.g. Reading list, Courses, Recipes:")
        if name:
            self.open_item(self.ctx.workspace.create(ItemKind.COLLECTION, name))

    def open_today(self) -> None:
        entry = self.ctx.journal.entry_for()
        if entry:
            self.open_item(entry)

    def focus_search_in_page(self) -> None:
        page = self.stack.currentWidget()
        if isinstance(page, Page):
            page.focus_primary()

    # -- internals ---------------------------------------------------------
    def _page(self, module_id: str) -> Page:
        page = self._pages.get(module_id)
        if page is None:
            spec = MODULES_BY_ID[module_id]
            page = spec.load()(self.ctx, self)
            self._pages[module_id] = page
            self.stack.addWidget(page)
        return page

    def _show_route(self, route: Route) -> None:
        if route.module not in MODULES_BY_ID:
            log.warning("Unknown route %s", route)
            return
        page = self._page(route.module)
        self.stack.setCurrentWidget(page)
        page.activate(route)
        self.sidebar.set_active(route.module)
        item = self.ctx.workspace.get(route.item_id) if route.item_id else None
        self.topbar.set_crumbs(MODULES_BY_ID[route.module].title, item.display_title if item else None)
        self.topbar.back.setEnabled(self.navigator.can_go_back)
        self.topbar.forward.setEnabled(self.navigator.can_go_forward)

    def _focus_finished(self, minutes: int) -> None:
        self.toast(f"Focus session done: {minutes} minutes. Take a breather!")
        QApplication.alert(self)  # flash the taskbar entry if TOTEM is in the background
        notify = shutil.which("notify-send")
        if notify and not self.isActiveWindow():
            subprocess.Popen(  # noqa: S603  fixed argv, no shell
                [notify, "--app-name=TOTEM", "--icon=totem-workspace", "Focus session complete",
                 f"{minutes} minutes of focus. Nice work!"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

    def _on_captured(self, target: str, created: object) -> None:
        self.toast(CONFIRMATIONS[target])
        if target == "note" and isinstance(created, ItemSummary):
            self.open_item(created)

    def _register_commands(self) -> None:
        add = self.commands.register
        add(Command("palette.open", "Command palette", lambda: self.open_palette("all"), "General", "Ctrl+K", "command"))
        add(Command("palette.switcher", "Quick switcher", lambda: self.open_palette("items"), "General", "Ctrl+P",
                    "search", ("jump", "go to", "open")))
        add(Command("note.new", "New note", lambda: self.open_capture("note"), "Create", "Ctrl+N", "note", ("create",)))
        add(Command("task.new", "New task", lambda: self.open_capture("task"), "Create", "Ctrl+Shift+N", "tasks",
                    ("create", "todo")))
        add(Command("capture.inbox", "Capture to inbox", lambda: self.open_capture("inbox"), "Create", "Ctrl+Shift+I",
                    "inbox", ("quick", "capture")))
        add(Command("journal.today", "Open today’s journal", self.open_today, "Create", "Ctrl+J", "journal",
                    ("daily", "diary")))
        for spec in (m for m in MODULES if m.placement != "hidden"):
            add(Command(f"go.{spec.id}", f"Go to {spec.title}", lambda mid=spec.id: self.navigate(mid), "Navigate",
                        spec.shortcut, spec.icon, (spec.title.lower(),)))
        add(Command("nav.back", "Back", self.navigator.back, "Navigate", "Alt+Left", "arrow-left"))
        add(Command("nav.forward", "Forward", self.navigator.forward, "Navigate", "Alt+Right", "arrow-right"))
        add(Command("page.find", "Focus page input", self.focus_search_in_page, "Navigate", "Ctrl+F", "search"))
        add(Command("focus.toggle", "Start / pause focus timer", self.focus.toggle, "Focus", "Ctrl+Shift+F", "clock",
                    ("pomodoro", "timer", "deep work")))
        add(Command("focus.stop", "Stop focus timer", self.focus.stop, "Focus", None, "x", ("pomodoro", "timer")))
        add(Command("profile.edit", "Edit your avatar", self.edit_profile, "General", None, "sparkles",
                    ("profile", "name", "avatar", "me")))
        add(Command("view.sidebar", "Toggle sidebar", self.sidebar.toggle_collapsed, "View", "Ctrl+\\", "sidebar"))
        add(Command("view.theme", "Toggle Paper / Ink theme", self.toggle_theme, "View", "Ctrl+Shift+L", "sun",
                    ("appearance", "dark", "light", "mode")))
        add(Command("app.quit", "Quit TOTEM", self.close, "General", "Ctrl+Q", "x", ("exit",)))

    def _install_shortcuts(self) -> None:
        reserved = set()
        for cmd in self.commands.all():
            if not cmd.shortcut:
                continue
            shortcut = QShortcut(QKeySequence(cmd.shortcut), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(cmd.handler)
            if cmd.shortcut.startswith("Ctrl"):
                reserved.add(cmd.shortcut)
        reserved.discard("Ctrl+F")  # keep native find inside future editors
        self._guard = _ShortcutGuard(reserved, self)
        QApplication.instance().installEventFilter(self._guard)

    def _on_settings(self, settings: AppSettings) -> None:
        manager().set_mode(settings.appearance.theme)

    def _persist_sidebar(self, collapsed: bool) -> None:
        with self.ctx.settings.edit() as s:
            s.appearance.sidebar_collapsed = collapsed

    def _restore_geometry(self) -> None:
        geometry = self.ctx.settings.current.window.geometry
        if geometry:
            self.restoreGeometry(QByteArray.fromBase64(geometry.encode()))

    COMPACT_SIDEBAR_BELOW = 820

    def resizeEvent(self, event) -> None:  # noqa: ANN001
        super().resizeEvent(event)
        self.sidebar.set_auto_collapsed(self.width() < self.COMPACT_SIDEBAR_BELOW)
        self._resize_frame.update_geometry()

    def changeEvent(self, event) -> None:  # noqa: ANN001
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._resize_frame.update_geometry()
            self.topbar.controls.max_btn.update()
            # Square, borderless edges when maximized; a hairline frame otherwise.
            maximized = self.isMaximized() or self.isFullScreen()
            self.centralWidget().setProperty("maximized", maximized)
            margin = 0 if maximized else 1
            self.centralWidget().layout().setContentsMargins(margin, margin, margin, margin)
            repolish(self.centralWidget())

    def closeEvent(self, event: QCloseEvent) -> None:
        try:
            with self.ctx.settings.edit() as s:
                s.window.geometry = bytes(self.saveGeometry().toBase64()).decode()
        except Exception:  # never block closing on a settings write
            log.exception("Could not save window geometry")
        QApplication.instance().removeEventFilter(self._guard)
        super().closeEvent(event)
