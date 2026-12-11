"""Application stylesheet generated from tokens.

Widgets opt into variants through dynamic properties, e.g.
``button.setProperty("variant", "primary")`` or
``label.setProperty("role", "muted")``. Keep selectors flat and few: QSS
cost grows with selector complexity on every repolish.
"""

from __future__ import annotations

from string import Template

from totem.ui.theme.tokens import Palette, Radius, Type

_QSS = Template(
    """
* { outline: none; }
QWidget { color: $text; font-size: ${base}px; }
QMainWindow, #ContentArea, #PageCanvas { background: $bg_app; }
#Sidebar { background: $bg_sidebar; border-right: 1px solid $border; }
#TopBar { background: $bg_app; border-bottom: 1px solid $border; }
#Root { background: $bg_app; border: 1px solid $border_strong; }
#Root[maximized="true"] { border: none; }
#SearchPill { background: $bg_surface; border: 1px solid $border; border-radius: 15px; }
#SearchPill:hover { border-color: $border_strong; }

QToolTip {
    background: $bg_elevated; color: $text; border: 1px solid $border_strong;
    padding: 4px 8px; border-radius: ${r_sm}px; font-size: ${sm}px;
}

QScrollArea, QAbstractScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical {
    background: $scrollbar; border-radius: 3px; min-height: 32px; margin: 2px 3px;
}
QScrollBar::handle:vertical:hover { background: $scrollbar_hover; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
QScrollBar::handle:horizontal {
    background: $scrollbar; border-radius: 3px; min-width: 32px; margin: 3px 2px;
}
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }

QLineEdit, QPlainTextEdit, QTextEdit {
    background: $bg_input; border: 1px solid $border; border-radius: ${r_md}px;
    padding: 6px 10px; selection-background-color: $accent; selection-color: $on_accent;
}
QLineEdit:hover { border-color: $border_strong; }
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus { border-color: $accent; }
QLineEdit[variant="bare"] { background: transparent; border: none; padding: 0; }
QLineEdit[variant="large"] {
    background: transparent; border: none; padding: 0; font-size: ${md}px;
}

QPushButton {
    background: $bg_surface; border: 1px solid $border_strong; border-radius: ${r_md}px;
    padding: 5px 12px; color: $text; font-weight: 500;
}
QPushButton:hover { background: $bg_hover; }
QPushButton:pressed { background: $bg_active; }
QPushButton:disabled { color: $text_disabled; border-color: $border; }
QPushButton[variant="primary"] {
    background: $ink_fill; border-color: $ink_fill; color: $on_ink; font-weight: 600;
    border-radius: 15px; padding: 6px 16px;
}
QPushButton[variant="primary"]:hover { background: $ink_hover; border-color: $ink_hover; }
QPushButton[variant="accent"] {
    background: $accent; border-color: $accent; color: $on_accent; font-weight: 600;
    border-radius: 15px; padding: 6px 16px;
}
QPushButton[variant="accent"]:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton[variant="pill"] {
    background: $bg_surface; border: 1px solid $border_strong; border-radius: 11px;
    padding: 3px 11px; min-height: 16px; font-size: ${sm}px; color: $text_secondary;
}
QPushButton[variant="pill"]:hover { color: $text; border-color: $text_tertiary; }
QPushButton[variant="pill-gold"] {
    background: $gold_muted; border: 1px solid $gold; border-radius: 11px;
    padding: 3px 11px; min-height: 16px; font-size: ${sm}px; color: $text; font-weight: 600;
}
QPushButton[variant="pill-danger"] {
    background: $bg_surface; border: 1px solid $border_strong; border-radius: 11px;
    padding: 3px 11px; min-height: 16px; font-size: ${sm}px; color: $danger;
}
QPushButton[variant="pill"]:checked { background: $ink_fill; color: $on_ink; border-color: $ink_fill; }
QPushButton[variant="ghost"] {
    background: transparent; border-color: transparent; color: $text_secondary;
}
QPushButton[variant="ghost"]:hover { background: $bg_hover; color: $text; }
QPushButton[variant="link"] {
    background: transparent; border: none; color: $text_tertiary; padding: 2px 4px;
    font-size: ${sm}px; font-weight: 500;
}
QPushButton[variant="link"]:hover { color: $accent_text; }
QPushButton[variant="danger"] { color: $danger; }
QPushButton[variant="segment"] {
    background: transparent; border: none; border-radius: ${r_sm}px; padding: 3px 10px;
    color: $text_secondary; font-size: ${sm}px;
}
QPushButton[variant="segment"]:hover { color: $text; }
QPushButton[variant="segment"]:checked { background: $ink_fill; color: $on_ink; }
#Segmented {
    background: $bg_app; border: 1px solid $border; border-radius: 12px;
}
QPushButton[variant="segment"] { border-radius: 9px; }

QToolButton {
    background: transparent; border: none; border-radius: ${r_md}px; padding: 4px;
}
QToolButton:hover { background: $bg_hover; }
QToolButton:pressed, QToolButton:checked { background: $bg_active; }
QToolButton:disabled { background: transparent; }
QToolButton::menu-indicator { image: none; width: 0; }

QMenu {
    background: $bg_elevated; border: 1px solid $border_strong; border-radius: ${r_lg}px;
    padding: 4px;
}
QMenu::item { padding: 6px 28px 6px 10px; border-radius: ${r_sm}px; color: $text; }
QMenu::item:selected { background: $bg_hover; }
QMenu::item:disabled { color: $text_disabled; }
QMenu::separator { height: 1px; background: $border; margin: 4px 6px; }
QMenu::icon { padding-left: 6px; }
QMenu::indicator { width: 14px; height: 14px; padding-left: 6px; }

QLabel { background: transparent; }
QLabel[role="h1"] { font-family: "$display"; font-size: 40px; font-weight: 700; }
QLabel[role="display"] { font-family: "$display"; font-size: 46px; font-weight: 700; }
QLineEdit[variant="title"] {
    background: transparent; border: none; padding: 0; font-family: "$display"; font-size: 32px; font-weight: 700;
}
QPlainTextEdit[variant="page"] {
    background: transparent; border: none; padding: 0; font-size: 15px;
}
QLabel[role="hero"] { font-family: "$display"; font-size: 34px; font-weight: 700; }
QLabel[role="h2"] { font-family: "$display"; font-size: 18px; font-weight: 700; }
QLabel[role="h3"] { font-family: "$display"; font-size: 15px; font-weight: 700; }
QLabel[role="wordmark"] { font-family: "$display"; font-size: 21px; font-weight: 800; }
QLabel[role="hand"] { font-family: "$hand"; font-size: 21px; color: $text; }
QLabel[role="timer"] { font-family: "$display"; font-size: 40px; font-weight: 700; }
QLabel[role="big"] { font-family: "$display"; font-size: 30px; font-weight: 700; }
QLabel[role="section"] {
    font-size: ${xs}px; font-weight: 600; color: $text_tertiary;
}
QLabel[role="muted"] { color: $text_secondary; }
QLabel[role="faint"] { color: $text_tertiary; font-size: ${sm}px; }
QLabel[role="caption"] { color: $text_secondary; font-size: ${sm}px; }
QLabel[role="metric"] { font-family: "$display"; font-size: ${xl}px; font-weight: 700; }
QLabel[role="metric-danger"] { font-family: "$display"; font-size: ${xl}px; font-weight: 700; color: $danger; }
QLabel[role="chip"] {
    background: $bg_surface; border: 1px solid $border_strong; border-radius: 11px;
    padding: 2px 9px; font-size: ${sm}px; color: $text_secondary;
}
QLabel[role="chip-gold"] {
    background: $gold_muted; border: 1px solid $gold; border-radius: 11px;
    padding: 2px 9px; font-size: ${sm}px; color: $text; font-weight: 600;
}
QLabel[role="kbd"] {
    color: $text_tertiary; background: $bg_active; border: 1px solid $border_strong;
    border-radius: ${r_sm}px; padding: 0px 5px; font-size: ${xs}px;
}
QLabel[role="badge"] {
    color: $text_secondary; background: $bg_active; border-radius: 8px;
    padding: 0px 6px; font-size: ${xs}px; font-weight: 600;
}
QLabel[role="badge-accent"] {
    color: $accent_text; background: $accent_muted; border-radius: 8px;
    padding: 0px 6px; font-size: ${xs}px; font-weight: 600;
}
QLabel[role="badge-danger"] { color: $danger; font-size: ${sm}px; }
QLabel[role="badge-warning"] { color: $warning; font-size: ${sm}px; }

#Panel { background: $bg_surface; border: 1px solid $border; border-radius: ${r_lg}px; }
#Hero { background: $bg_surface; border: 1px solid $border; border-radius: ${r_xl}px; }
#Bubble { background: $bg_app; border: 2px solid $doodle_ink; border-radius: 16px; }
#Scratch { background: transparent; border: none; padding: 2px 4px; font-size: ${md}px; }
#PanelHeader { border-bottom: 1px solid $border; }
#Banner {
    background: $gold_muted; border: 1px solid $border; border-radius: ${r_lg}px;
}
#CaptureBar {
    background: $bg_surface; border: 2px solid $border; border-radius: ${r_lg}px;
}
#CaptureBar[focused="true"] { border: 2px solid $doodle_ink; }
#Divider { background: $border; }
#VDivider { background: $border; }

#Overlay { background: $scrim; }
#PalettePanel {
    background: $bg_elevated; border: 2px solid $doodle_ink; border-radius: 16px;
}
#PaletteInput {
    background: transparent; border: none; padding: 0; font-size: ${lg}px;
}
#PaletteFooter { border-top: 1px solid $border; }

QListView, QTreeView, QListWidget, QTreeWidget {
    background: transparent; border: none; show-decoration-selected: 0;
}
QTreeView::item, QListView::item {
    padding: 4px 6px; border-radius: ${r_md}px; color: $text_secondary;
}
QTreeView::item:hover, QListView::item:hover { background: $bg_hover; color: $text; }
QTreeView::item:selected, QListView::item:selected { background: $bg_active; color: $text; }
QTreeView::branch { background: transparent; image: none; border-image: none; }

QComboBox {
    background: $bg_input; border: 1px solid $border_strong; border-radius: ${r_md}px;
    padding: 4px 10px; min-height: 18px;
}
QComboBox:hover { border-color: $text_tertiary; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox QAbstractItemView {
    background: $bg_elevated; border: 1px solid $border_strong; selection-background-color: $bg_hover;
    padding: 4px; outline: none;
}

QDialog { background: $bg_elevated; }
QMessageBox { background: $bg_elevated; }
"""
)


def build_stylesheet(p: Palette) -> str:
    return _QSS.substitute(
        p.as_dict(),
        xs=Type.XS,
        sm=Type.SM,
        base=Type.BASE,
        md=Type.MD,
        lg=Type.LG,
        xl=Type.XL,
        xxl=Type.XXL,
        r_sm=Radius.SM,
        r_md=Radius.MD,
        r_lg=Radius.LG,
        r_xl=Radius.XL,
        display=Type.DISPLAY,
        hand=Type.HAND,
    )
