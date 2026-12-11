"""In-window modal overlays and toasts.

Overlays are child widgets of the main window rather than separate popup
windows: Wayland compositors don't let clients position top-level popups
freely, and an in-window layer is also faster to show and simpler to style.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QLabel, QVBoxLayout, QWidget


class Overlay(QWidget):
    """Full-window scrim with a centered panel near the top."""

    PANEL_WIDTH = 620
    TOP_RATIO = 0.14

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self.setObjectName("Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.hide()
        self.panel = QFrame(self)
        self.panel.setObjectName("PalettePanel")
        self.panel_layout = QVBoxLayout(self.panel)
        self.panel_layout.setContentsMargins(0, 0, 0, 0)
        self.panel_layout.setSpacing(0)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self, duration=110)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        host.installEventFilter(self)

    def open(self) -> None:
        self._sync_geometry()
        self.raise_()
        self.show()
        self._fade.stop()
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

    def close_overlay(self) -> None:
        self.hide()
        if self.parentWidget():
            self.parentWidget().activateWindow()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.parentWidget() and event.type() == QEvent.Type.Resize and self.isVisible():
            self._sync_geometry()
        return False

    def _sync_geometry(self) -> None:
        host = self.parentWidget()
        self.setGeometry(host.rect())
        width = min(self.PANEL_WIDTH, host.width() - 48)
        self.panel.setFixedWidth(width)
        self.panel.adjustSize()
        self.panel.move((host.width() - width) // 2, int(host.height() * self.TOP_RATIO))

    def mousePressEvent(self, e: QMouseEvent) -> None:
        if not self.panel.geometry().contains(e.position().toPoint()):
            self.close_overlay()

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.close_overlay()
            return
        super().keyPressEvent(e)


class Toast(QLabel):
    """Transient bottom-center confirmation message."""

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self.setObjectName("PalettePanel")
        self.setContentsMargins(14, 8, 14, 8)
        self.hide()
        self._timer = QTimer(self, singleShot=True, interval=2200)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str) -> None:
        self.setText(text)
        self.adjustSize()
        host = self.parentWidget()
        self.move((host.width() - self.width()) // 2, host.height() - self.height() - 28)
        self.raise_()
        self.show()
        self._timer.start()
