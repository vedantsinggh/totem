"""Application bootstrap: logging, QApplication, context, theme, window."""

from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from totem import APP_ID, APP_NAME, DESKTOP_ID, __version__
from totem.settings.paths import AppPaths

log = logging.getLogger("totem")


def configure_logging(paths: AppPaths, level: int = logging.INFO) -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(level)
    stderr = logging.StreamHandler()
    stderr.setFormatter(fmt)
    stderr.setLevel(logging.WARNING)
    root.addHandler(stderr)
    try:
        file_handler = RotatingFileHandler(paths.data_dir / "totem.log", maxBytes=1_000_000, backupCount=2)
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)
    except OSError:
        pass


def create_qapp(argv: list[str]) -> QApplication:
    QCoreApplication.setApplicationName(APP_NAME)
    QCoreApplication.setApplicationVersion(__version__)
    QCoreApplication.setOrganizationName(APP_ID)
    # Wayland app_id / X11 WM_CLASS: lets Plasma match the window to
    # totem-workspace.desktop (taskbar icon, pinning, window rules).
    QGuiApplication.setDesktopFileName(DESKTOP_ID)
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(argv)
    return app  # type: ignore[return-value]


def _show_splash(app: QApplication):  # noqa: ANN202
    """Paint the logo immediately while the data layer imports.

    SQLAlchemy + pydantic take ~1.5 s to import on a cold Python 3.14
    interpreter; a splash keeps launch feeling instant. Only Qt is loaded
    at this point.
    """
    from PySide6.QtGui import QColor, QPainter, QPixmap
    from PySide6.QtWidgets import QSplashScreen

    from totem.ui.theme.brand import APP_ICON, render_svg

    dpr = app.primaryScreen().devicePixelRatio() if app.primaryScreen() else 1.0
    canvas = QPixmap(int(220 * dpr), int(220 * dpr))
    canvas.setDevicePixelRatio(dpr)
    canvas.fill(QColor("#F7F5F0"))
    painter = QPainter(canvas)
    painter.drawPixmap(60, 60, render_svg(APP_ICON, 100, dpr))
    painter.end()
    splash = QSplashScreen(canvas)
    splash.show()
    app.processEvents()
    return splash


def run(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    paths = AppPaths.default().ensure()
    configure_logging(paths)
    log.info("Starting TOTEM %s (data: %s)", __version__, paths.data_dir)

    # Import the data layer on a worker thread while Qt brings up the first
    # window (~1 s of mostly GIL-free C++ on Wayland). Only imports run
    # there; every object is created on the main thread afterwards.
    preload = threading.Thread(target=_preload, name="totem-preload", daemon=True)
    preload.start()
    app = create_qapp(argv)
    app.setWindowIcon(_app_icon())
    splash = _show_splash(app)
    preload.join()

    from totem.core.context import AppContext
    from totem.core.database import SchemaTooNewError
    from totem.ui.theme import ThemeManager

    try:
        ctx = AppContext.create(paths)
    except SchemaTooNewError as exc:
        splash.close()
        QMessageBox.critical(None, APP_NAME, f"{exc}\n\nPlease update TOTEM to open this workspace.")
        return 1

    ThemeManager(app, ctx.settings.current.appearance.theme)

    from totem.ui.main_window import MainWindow

    window = MainWindow(ctx)
    window.show()
    splash.finish(window)
    try:
        return app.exec()
    finally:
        ctx.close()


def _preload() -> None:
    try:
        import totem.core.context  # noqa: F401
        import totem.ui.main_window  # noqa: F401
    except Exception:  # the main thread re-imports and reports properly
        log.debug("Preload failed", exc_info=True)


def _app_icon():  # noqa: ANN202
    from totem.ui.theme.brand import app_icon

    return app_icon()
