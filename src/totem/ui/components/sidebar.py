"""Application sidebar: brand, search, module navigation, workspace tree."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from totem.app.modules import MODULES, ModuleSpec
from totem.core.context import AppContext
from totem.core.dto import ItemSummary
from totem.core.events import ItemsChanged
from totem.core.models import ItemKind
from totem.ui.components.basics import IconButton
from totem.ui.theme import KIND_ICONS, icons, manager, tokens
from totem.ui.window_chrome import make_draggable

EXPANDED_WIDTH = 236
COLLAPSED_WIDTH = 52
NAV_HEIGHT = 30

_ITEM_ROLE = Qt.ItemDataRole.UserRole
_LOADED_ROLE = Qt.ItemDataRole.UserRole + 1
_ACTION_NEW_COLLECTION = "__new_collection__"


class NavButton(QAbstractButton):
    """Sidebar entry: icon, label, optional count/shortcut hint; painted for
    pixel-level control in both expanded and collapsed modes."""

    def __init__(self, icon_name: str, text: str, *, hint: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.icon_name = icon_name
        self.setText(text)
        self._hint = hint
        self._count = 0
        self._active = False
        self._collapsed = False
        self._hover = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(NAV_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        manager().changed.connect(self.update)

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

    def set_count(self, count: int) -> None:
        self._count = count
        self.update()

    def set_collapsed(self, collapsed: bool) -> None:
        self._collapsed = collapsed
        self.setToolTip(self.text() if collapsed else "")
        self.update()

    def enterEvent(self, e) -> None:  # noqa: ANN001
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:  # noqa: ANN001
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def sizeHint(self) -> QSize:
        return QSize(EXPANDED_WIDTH - 16, NAV_HEIGHT)

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        if self._active or self._hover or self.isDown():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.bg_active if (self._active or self.isDown()) else p.bg_hover))
            painter.drawRoundedRect(rect, 6, 6)
        if self.hasFocus():
            painter.setPen(QColor(p.accent))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)

        icon_color = p.accent_text if self._active else p.text_secondary
        icon_x = (self.width() - 16) / 2 if self._collapsed else 10
        pm = icons.pixmap(self.icon_name, icon_color, 16)
        painter.drawPixmap(int(icon_x), int((self.height() - 16) / 2), pm)

        if self._collapsed:
            if self._count:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(p.accent))
                painter.drawEllipse(QRectF(self.width() - 13, 6, 6, 6))
            return

        font = self.font()
        font.setWeight(QFont.Weight.DemiBold if self._active else QFont.Weight.Medium)
        painter.setFont(font)
        painter.setPen(QColor(p.text if (self._active or self._hover) else p.text_secondary))
        text_rect = QRectF(34, 0, self.width() - 34 - 40, self.height())
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())

        right = self._hint or (str(self._count) if self._count else "")
        if right:
            small = self.font()
            small.setPixelSize(11)
            painter.setFont(small)
            painter.setPen(QColor(p.text_tertiary))
            painter.drawText(
                QRectF(0, 0, self.width() - 10, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                right,
            )


class WorkspaceTree(QTreeWidget):
    """Pinned items and collections, with lazily-loaded nested children."""

    item_activated = Signal(object)  # ItemSummary
    new_collection = Signal()

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setHeaderHidden(True)
        self.setIndentation(14)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setIconSize(QSize(15, 15))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setExpandsOnDoubleClick(False)
        self.itemClicked.connect(self._on_click)
        self.itemActivated.connect(self._on_click)
        self.itemExpanded.connect(self._load_children)

    def rebuild(self) -> None:
        expanded_ids = self._expanded_ids()
        self.clear()
        # Only pinned items: the sidebar stays short. Right-click > Pin adds more.
        pinned = self.ctx.workspace.pinned()
        if pinned:
            section = self._section("Pinned")
            for item in pinned:
                section.addChild(self._node(item))
            section.setExpanded(True)
        # Re-expand nested nodes the user had open (reloads their children).
        for i in range(self.topLevelItemCount()):
            top = self.topLevelItem(i)
            for j in range(top.childCount()):
                child = top.child(j)
                data = child.data(0, _ITEM_ROLE)
                if isinstance(data, ItemSummary) and data.id in expanded_ids:
                    child.setExpanded(True)

    def _expanded_ids(self) -> set[str]:
        ids: set[str] = set()
        for i in range(self.topLevelItemCount()):
            top = self.topLevelItem(i)
            for j in range(top.childCount()):
                child = top.child(j)
                data = child.data(0, _ITEM_ROLE)
                if child.isExpanded() and isinstance(data, ItemSummary):
                    ids.add(data.id)
        return ids

    def _section(self, title: str) -> QTreeWidgetItem:
        p = tokens()
        item = QTreeWidgetItem([title.upper()])
        font = self.font()
        font.setPixelSize(11)
        font.setWeight(QFont.Weight.DemiBold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6)
        item.setFont(0, font)
        item.setForeground(0, QColor(p.text_tertiary))
        item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        item.setSizeHint(0, QSize(0, 30))
        self.addTopLevelItem(item)
        return item

    def _node(self, summary: ItemSummary) -> QTreeWidgetItem:
        p = tokens()
        node = QTreeWidgetItem([summary.display_title])
        node.setData(0, _ITEM_ROLE, summary)
        node.setIcon(0, icons.icon(summary.icon or KIND_ICONS.get(summary.kind, "hash"), p.text_tertiary, 15))
        node.setToolTip(0, summary.display_title)
        node.setSizeHint(0, QSize(0, 28))
        # Collections (and any item) may have children; probe lazily on expand.
        if summary.kind == ItemKind.COLLECTION.value:
            node.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator)
        return node

    def _load_children(self, node: QTreeWidgetItem) -> None:
        summary = node.data(0, _ITEM_ROLE)
        if not isinstance(summary, ItemSummary) or node.data(0, _LOADED_ROLE):
            return
        node.setData(0, _LOADED_ROLE, True)
        for child in self.ctx.workspace.children(summary.id):
            node.addChild(self._node(child))
        if node.childCount() == 0:
            node.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicator)

    def _on_click(self, node: QTreeWidgetItem, _col: int = 0) -> None:
        data = node.data(0, _ITEM_ROLE)
        if data == _ACTION_NEW_COLLECTION:
            self.new_collection.emit()
        elif isinstance(data, ItemSummary):
            if node.childIndicatorPolicy() == QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator:
                node.setExpanded(True)
            self.item_activated.emit(data)
        elif node.parent() is None:
            node.setExpanded(not node.isExpanded())

    def drawBranches(self, painter, rect, index) -> None:  # noqa: ANN001
        """Small chevrons instead of the platform branch decoration."""
        item = self.itemFromIndex(index)
        if item is None or item.parent() is None:
            return
        has_children = (
            item.childCount() > 0
            or item.childIndicatorPolicy() == QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator
        )
        if not has_children:
            return
        name = "chevron-down" if item.isExpanded() else "chevron-right"
        pm = icons.pixmap(name, tokens().text_tertiary, 12)
        painter.drawPixmap(rect.right() - 13, rect.center().y() - 6, pm)


class NewButton(QAbstractButton):
    """The big ink "+ New" button (a round "+" when the sidebar is compact)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._collapsed = False
        self._hover = False
        self.setFixedHeight(40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("New task or note (Ctrl+N)")
        manager().changed.connect(self.update)

    def set_collapsed(self, collapsed: bool) -> None:
        self._collapsed = collapsed
        self.update()

    def enterEvent(self, e) -> None:  # noqa: ANN001
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:  # noqa: ANN001
        self._hover = False
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(p.ink_hover if self._hover else p.ink_fill))
        if self._collapsed:
            d = 36
            rect = QRectF((self.width() - d) / 2, 2, d, d)
            painter.drawEllipse(rect)
            plus_center = rect.center()
        else:
            rect = QRectF(0, 0, self.width(), self.height())
            painter.drawRoundedRect(rect, 20, 20)
            plus_center = QPointF(22, rect.center().y())
            font = self.font()
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(QColor(p.on_ink))
            painter.drawText(QRectF(38, 0, self.width() - 40, self.height()), Qt.AlignmentFlag.AlignVCenter, "New")
            hint = self.font()
            hint.setPixelSize(11)
            painter.setFont(hint)
            on_ink = QColor(p.on_ink)
            on_ink.setAlpha(140)
            painter.setPen(on_ink)
            painter.drawText(QRectF(0, 0, self.width() - 14, self.height()),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, "Ctrl N")
        painter.setPen(QPen(QColor(p.on_ink), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        c = plus_center
        painter.drawLine(QPointF(c.x() - 6, c.y()), QPointF(c.x() + 6, c.y()))
        painter.drawLine(QPointF(c.x(), c.y() - 6), QPointF(c.x(), c.y() + 6))


class ProfileChip(QAbstractButton):
    """Avatar + name at the bottom of the sidebar; opens the avatar builder."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from totem.ui.doodles.widgets import AvatarWidget

        self.ctx = ctx
        self._collapsed = False
        self._hover = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(44)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.avatar = AvatarWidget(ctx.settings.current.profile.avatar, 30, self)
        self.avatar.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.avatar.move(7, 7)
        ctx.settings.subscribe(lambda s: (self.avatar.set_config(s.profile.avatar), self.update()))
        manager().changed.connect(self.update)

    def set_collapsed(self, collapsed: bool) -> None:
        self._collapsed = collapsed
        self.avatar.move(4 if collapsed else 7, 7)
        self.setToolTip("Edit your avatar" if collapsed else "")
        self.update()

    def enterEvent(self, e) -> None:  # noqa: ANN001
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:  # noqa: ANN001
        self._hover = False
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: ANN001
        p = tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.bg_hover))
            painter.drawRoundedRect(QRectF(self.rect()), 10, 10)
        if self._collapsed:
            return
        name = self.ctx.settings.current.profile.name.strip() or "You"
        font = self.font()
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(p.text))
        painter.drawText(QRectF(46, 6, self.width() - 52, 18), Qt.AlignmentFlag.AlignVCenter, name)
        small = self.font()
        small.setPixelSize(11)
        painter.setFont(small)
        painter.setPen(QColor(p.text_tertiary))
        hint = "Edit avatar" if self.ctx.settings.current.profile.avatar else "Make your avatar"
        painter.drawText(QRectF(46, 22, self.width() - 52, 16), Qt.AlignmentFlag.AlignVCenter, hint)


class Sidebar(QFrame):
    navigate_requested = Signal(str)
    item_requested = Signal(object)  # ItemSummary
    search_requested = Signal()
    new_collection_requested = Signal()
    theme_toggle_requested = Signal()
    collapse_changed = Signal(bool)
    profile_requested = Signal()
    new_requested = Signal()

    def __init__(self, ctx: AppContext, collapsed: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.ctx = ctx
        self._collapsed = collapsed
        self._auto_collapsed = False
        self._buttons: dict[str, NavButton] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 10, 8, 10)
        root.setSpacing(2)

        # Brand row: Tot's head + wordmark. Poke Tot and it hops.
        from totem.ui.doodles.widgets import MascotWidget

        self._mark = MascotWidget("calm", 26, body=False)
        self._mark.setToolTip("Hi, I’m Tot!")
        self._wordmark = QLabel("totem")
        self._wordmark.setProperty("role", "wordmark")
        self._collapse_btn = IconButton("sidebar", "Toggle sidebar (Ctrl+\\)", size=26, icon_size=15,
                                        color_token="text_tertiary")
        self._collapse_btn.clicked.connect(self.toggle_collapsed)
        self._brand_host = QWidget()
        self._brand = QHBoxLayout(self._brand_host)
        self._brand.setContentsMargins(6, 0, 0, 10)
        self._brand.setSpacing(7)
        self._brand.addWidget(self._mark)
        self._brand.addWidget(self._wordmark)
        self._brand.addStretch(1)
        self._brand.addWidget(self._collapse_btn)
        root.addWidget(self._brand_host)
        make_draggable(self._brand_host)  # the sidebar top is part of the title bar

        self.new_btn = NewButton()
        self.new_btn.clicked.connect(self.new_requested)
        root.addWidget(self.new_btn)
        root.addSpacing(12)

        footer_specs: list[ModuleSpec] = []
        for spec in MODULES:
            if spec.placement == "hidden":
                continue
            if spec.placement == "footer":
                footer_specs.append(spec)
                continue
            root.addWidget(self._make_button(spec))

        root.addSpacing(10)
        self.tree = WorkspaceTree(ctx)
        self.tree.item_activated.connect(self.item_requested)
        self.tree.new_collection.connect(self.new_collection_requested)
        root.addWidget(self.tree, 1)

        self._spacer = QWidget()
        self._spacer.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        root.addWidget(self._spacer, 1)

        # Live focus timer indicator (hidden while idle).
        self.focus_btn = NavButton("clock", "Focus")
        self.focus_btn.clicked.connect(lambda: self.navigate_requested.emit("home"))
        self.focus_btn.hide()
        root.addWidget(self.focus_btn)

        for spec in footer_specs:
            root.addWidget(self._make_button(spec))

        root.addSpacing(6)
        self.profile = ProfileChip(ctx)
        self.profile.clicked.connect(self.profile_requested)
        root.addWidget(self.profile)

        self._anim = QVariantAnimation(self, duration=160, easingCurve=QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(lambda w: self.setFixedWidth(int(w)))

        self._refresh_timer = QTimer(self, singleShot=True, interval=0)
        self._refresh_timer.timeout.connect(self.refresh)
        ctx.bus.subscribe(ItemsChanged, lambda _e: self._refresh_timer.start())
        manager().changed.connect(self._on_theme)

        self._apply_collapsed(animate=False)
        self._on_theme()

    # -- public ------------------------------------------------------------
    def set_active(self, module_id: str) -> None:
        for mid, btn in self._buttons.items():
            btn.set_active(mid == module_id)

    def refresh(self) -> None:
        if "inbox" in self._buttons:
            self._buttons["inbox"].set_count(self.ctx.workspace.count(ItemKind.CAPTURE))
        self.tree.rebuild()

    @property
    def collapsed(self) -> bool:
        return self._collapsed

    def toggle_collapsed(self) -> None:
        if self._auto_collapsed:
            return  # window too narrow: the sidebar stays compact
        self._collapsed = not self._collapsed
        self._apply_collapsed(animate=True)
        self.collapse_changed.emit(self._collapsed)

    def set_auto_collapsed(self, auto: bool) -> None:
        """Compact the sidebar on narrow/portrait windows without touching the
        user's saved preference."""
        if auto == self._auto_collapsed:
            return
        self._auto_collapsed = auto
        self._collapse_btn.setEnabled(not auto)
        self._apply_collapsed(animate=False)

    # -- internals ---------------------------------------------------------
    def _make_button(self, spec: ModuleSpec) -> NavButton:
        btn = NavButton(spec.icon, spec.title)
        if spec.shortcut:
            btn.setStatusTip(spec.shortcut)
        btn.clicked.connect(lambda _=False, mid=spec.id: self.navigate_requested.emit(mid))
        self._buttons[spec.id] = btn
        return btn

    def _all_nav(self) -> list[NavButton]:
        return [*self._buttons.values(), self.focus_btn]

    def bind_focus(self, focus) -> None:  # noqa: ANN001
        """Show the running focus timer in the sidebar."""
        from totem.ui.focus import FocusState

        def sync() -> None:
            active = focus.state is not FocusState.IDLE
            self.focus_btn.setVisible(active)
            if active:
                paused = focus.state is FocusState.PAUSED
                self.focus_btn.setText("Paused" if paused else (focus.task_title or "Focusing"))
                self.focus_btn._hint = focus.fmt(focus.remaining)
                self.focus_btn.setToolTip(f"Focus · {focus.fmt(focus.remaining)} left")
                self.focus_btn.set_active(not paused)

        focus.ticked.connect(sync)
        focus.state_changed.connect(lambda _s: sync())
        sync()

    def _apply_collapsed(self, *, animate: bool) -> None:
        collapsed = self._collapsed or self._auto_collapsed
        for btn in self._all_nav():
            btn.set_collapsed(collapsed)
        self._wordmark.setVisible(not collapsed)
        self.tree.setVisible(not collapsed)
        self._spacer.setVisible(collapsed)
        self._brand.setContentsMargins(0 if collapsed else 6, 0, 0, 8)
        self._mark.setVisible(not collapsed)
        self.profile.set_collapsed(collapsed)
        self.new_btn.set_collapsed(collapsed)
        target = COLLAPSED_WIDTH if collapsed else EXPANDED_WIDTH
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self.width())
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self.setFixedWidth(target)

    def _on_theme(self) -> None:
        self.tree.rebuild()
