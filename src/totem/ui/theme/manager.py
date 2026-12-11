"""Runtime theme switching.

There is exactly one ThemeManager per QApplication. Custom-painted widgets
read colors via :func:`tokens` and repaint on :attr:`ThemeManager.changed`;
everything else is styled by the generated stylesheet.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from totem.ui.theme.stylesheet import build_stylesheet
from totem.ui.theme.tokens import DARK, PALETTES, Palette, Type

_manager: "ThemeManager | None" = None


def tokens() -> Palette:
    return _manager.palette if _manager else DARK


def manager() -> "ThemeManager":
    if _manager is None:
        raise RuntimeError("ThemeManager has not been created")
    return _manager


def pick_family(candidates: tuple[str, ...]) -> str | None:
    available = set(QFontDatabase.families())
    return next((f for f in candidates if f in available), None)


def load_bundled_fonts() -> None:
    """Register fonts shipped in resources/fonts (OFL licensed)."""
    from importlib.resources import files

    folder = files("totem") / "resources" / "fonts"
    for entry in folder.iterdir():
        if entry.name.endswith(".ttf"):
            QFontDatabase.addApplicationFont(str(entry))


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, app: QApplication, mode: str = "dark") -> None:
        super().__init__(app)
        global _manager
        _manager = self
        self._app = app
        self.palette = PALETTES.get(mode, DARK)
        # Fusion renders stylesheets predictably on every desktop. Window
        # decorations stay native: they are drawn by KWin, not the Qt style.
        app.setStyle("Fusion")
        load_bundled_fonts()
        family = pick_family(Type.FAMILY_CANDIDATES)
        font = QFont(family) if family else app.font()
        font.setPixelSize(Type.BASE)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        app.setFont(font)
        self.mono_family = pick_family(Type.MONO_CANDIDATES) or "monospace"
        self._apply()

    @property
    def mode(self) -> str:
        return self.palette.name

    def set_mode(self, mode: str) -> None:
        if mode == self.palette.name or mode not in PALETTES:
            return
        self.palette = PALETTES[mode]
        self._apply()
        self.changed.emit()

    def _apply(self) -> None:
        p = self.palette
        qp = QPalette()
        role = QPalette.ColorRole
        qp.setColor(role.Window, QColor(p.bg_app))
        qp.setColor(role.WindowText, QColor(p.text))
        qp.setColor(role.Base, QColor(p.bg_input))
        qp.setColor(role.AlternateBase, QColor(p.bg_surface))
        qp.setColor(role.Text, QColor(p.text))
        qp.setColor(role.Button, QColor(p.bg_surface))
        qp.setColor(role.ButtonText, QColor(p.text))
        qp.setColor(role.Highlight, QColor(p.accent))
        qp.setColor(role.HighlightedText, QColor(p.on_accent))
        qp.setColor(role.ToolTipBase, QColor(p.bg_elevated))
        qp.setColor(role.ToolTipText, QColor(p.text))
        qp.setColor(role.PlaceholderText, QColor(p.text_tertiary))
        qp.setColor(role.Link, QColor(p.accent_text))
        qp.setColor(QPalette.ColorGroup.Disabled, role.Text, QColor(p.text_disabled))
        qp.setColor(QPalette.ColorGroup.Disabled, role.ButtonText, QColor(p.text_disabled))
        self._app.setPalette(qp)
        self._app.setStyleSheet(build_stylesheet(p))
