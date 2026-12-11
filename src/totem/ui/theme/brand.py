"""Brand assets (application icon, logo mark)."""

from __future__ import annotations

from functools import lru_cache
from importlib.resources import files
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICONS_DIR = Path(str(files("totem") / "resources" / "icons"))
APP_ICON = ICONS_DIR / "totem.svg"
MARK = ICONS_DIR / "totem-mark.svg"


def render_svg(path: Path, size: int, dpr: float = 1.0) -> QPixmap:
    renderer = QSvgRenderer(str(path))
    view = renderer.viewBoxF()
    aspect = view.width() / view.height() if view.height() else 1.0
    w, h = (size, size / aspect) if aspect >= 1 else (size * aspect, size)
    pm = QPixmap(QSize(round(size * dpr), round(size * dpr)))
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    x, y = (size - w) / 2 * dpr, (size - h) / 2 * dpr
    renderer.render(painter, QRectF(x, y, w * dpr, h * dpr))
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return pm


@lru_cache(maxsize=1)
def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 22, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(render_svg(APP_ICON, size))
    return icon


def mark(size: int, dpr: float) -> QPixmap:
    return render_svg(MARK, size, dpr)
