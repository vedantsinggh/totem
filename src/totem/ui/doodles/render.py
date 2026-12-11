"""SVG -> QPixmap rendering with caching, shared by all doodles."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def screen_dpr() -> float:
    screen = QGuiApplication.primaryScreen()
    return screen.devicePixelRatio() if screen else 1.0


@lru_cache(maxsize=256)
def svg_pixmap(svg: str, width: int, height: int, dpr: float = 0.0) -> QPixmap:
    """Render ``svg`` into a ``width`` x ``height`` (logical px) pixmap,
    preserving aspect ratio and centering."""
    dpr = dpr or screen_dpr()
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    pm = QPixmap(QSize(round(width * dpr), round(height * dpr)))
    pm.fill(Qt.GlobalColor.transparent)
    view = renderer.viewBoxF()
    scale = min(width / view.width(), height / view.height()) if view.width() and view.height() else 1
    w, h = view.width() * scale, view.height() * scale
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF((width - w) / 2 * dpr, (height - h) / 2 * dpr, w * dpr, h * dpr))
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return pm
