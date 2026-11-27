"""Application theme.

The light theme mirrors the layout/colour language of the OVITO Basic desktop
application (flat light-grey chrome, white lists, grey panel headers, black
viewports).  A dark variant is kept as an option.
"""
from __future__ import annotations

OVITO_QSS = """
* { font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif; font-size: 9pt; }
QMainWindow, QWidget { background: #f0f0f0; color: #1a1a1a; }
QMenuBar { background: #f0f0f0; border-bottom: 1px solid #d0d0d0; }
QMenuBar::item { padding: 4px 9px; background: transparent; }
QMenuBar::item:selected { background: #d8e6f5; }
QMenu { background: #ffffff; border: 1px solid #a8a8a8; padding: 2px; }
QMenu::item { padding: 4px 22px 4px 22px; }
QMenu::item:selected { background: #d8e6f5; color: #000; }
QMenu::separator { height: 1px; background: #d8d8d8; margin: 3px 6px; }
QToolBar { background: #f0f0f0; border: none; border-bottom: 1px solid #c8c8c8;
           spacing: 2px; padding: 3px 6px; }
QToolBar::separator { width: 1px; background: #c8c8c8; margin: 3px 4px; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 2px; padding: 3px; }
QToolButton:hover { background: #e5f1fb; border-color: #a8c8e8; }
QToolButton:pressed, QToolButton:checked { background: #cce4f7; border-color: #7aa7d0; }
QDockWidget::title { background: #808080; color: #ffffff; padding: 4px 8px;
                     font-weight: 600; }
QTreeWidget, QListWidget, QTableWidget, QPlainTextEdit, QTextEdit {
    background: #ffffff; border: 1px solid #b0b0b0; alternate-background-color: #f7f7f7;
    selection-background-color: #cce4f7; selection-color: #000; outline: 0;
}
QTreeWidget::item, QListWidget::item { padding: 2px 3px; }
QTreeWidget::item:hover, QListWidget::item:hover { background: #eaf3fb; }
QHeaderView::section { background: #e3e3e3; color: #222; padding: 3px 5px;
                       border: none; border-right: 1px solid #c8c8c8; border-bottom: 1px solid #b0b0b0;
                       font-weight: 600; }
QTableWidget { gridline-color: #e0e0e0; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QAbstractSpinBox {
    background: #ffffff; border: 1px solid #a8a8a8; border-radius: 2px; padding: 2px 4px;
    min-height: 17px; selection-background-color: #cce4f7; selection-color: #000;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border-color: #4a90d9; }
QComboBox QAbstractItemView { background: #ffffff; border: 1px solid #a8a8a8;
                              selection-background-color: #cce4f7; selection-color: #000; }
QCheckBox { spacing: 6px; }
QPushButton { background: #e6e6e6; border: 1px solid #adadad; border-radius: 2px; padding: 3px 10px; }
QPushButton:hover { background: #e5f1fb; border-color: #4a90d9; }
QPushButton:pressed { background: #cce4f7; }
QPushButton#primary { background: #4a90d9; border-color: #3a7ab9; color: white; font-weight: 600; }
QPushButton#primary:hover { background: #5aa0e9; }
QScrollBar:vertical { background: #f0f0f0; width: 13px; margin: 0; }
QScrollBar::handle:vertical { background: #c8c8c8; min-height: 22px; border: 1px solid #b0b0b0; }
QScrollBar::handle:vertical:hover { background: #b8b8b8; }
QScrollBar:horizontal { background: #f0f0f0; height: 13px; }
QScrollBar::handle:horizontal { background: #c8c8c8; min-width: 22px; border: 1px solid #b0b0b0; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QGroupBox { border: 1px solid #c0c0c0; border-radius: 0; margin-top: 9px; padding-top: 7px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 3px; color: #333333; }
QSplitter::handle { background: #c8c8c8; }
QSplitter::handle:horizontal { width: 4px; }
QSplitter::handle:vertical { height: 4px; }
QStatusBar { background: #f0f0f0; border-top: 1px solid #c8c8c8; color: #333; }
QStatusBar::item { border: none; }
QTabWidget::pane { border: 1px solid #b0b0b0; top: -1px; background: #f0f0f0; }
QTabBar::tab { background: #e6e6e6; color: #222; padding: 4px 12px; margin-right: 1px;
               border: 1px solid #b8b8b8; border-bottom: none; }
QTabBar::tab:selected { background: #f0f0f0; border-bottom: 1px solid #f0f0f0; }
QTabBar::tab:hover:!selected { background: #eef4fa; }
QToolTip { background: #ffffe1; color: #000; border: 1px solid #808080; padding: 3px 5px; }
QLabel#panelHint { color: #666666; }
QLabel#sectionTitle { font-size: 9pt; font-weight: 700; color: #1a1a1a; }
QLabel#sectionSub { color: #666666; }
QLabel#panelHeader { background: #808080; color: #ffffff; padding: 4px 8px; font-weight: 600; }
QFrame#card { background: #f0f0f0; border: none; }
QFrame#viewTitle { background: transparent; }
QWidget#viewportGrid { background: #000000; }
"""

DARK_QSS = """
* { font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif; font-size: 12px; }
QMainWindow, QWidget { background: #1b1e24; color: #d7dae0; }
QMenuBar { background: #15171c; border-bottom: 1px solid #2a2e37; }
QMenuBar::item { padding: 5px 10px; background: transparent; }
QMenuBar::item:selected { background: #2b303b; border-radius: 4px; }
QMenu { background: #20242b; border: 1px solid #333945; padding: 4px; }
QMenu::item { padding: 5px 22px 5px 20px; border-radius: 4px; }
QMenu::item:selected { background: #2f6feb; color: white; }
QToolBar { background: #15171c; border-bottom: 1px solid #2a2e37; spacing: 4px; padding: 4px; }
QToolButton { padding: 5px 8px; border-radius: 4px; color: #d7dae0; }
QToolButton:hover { background: #2b303b; }
QToolButton:checked { background: #2f6feb; color: white; }
QDockWidget::title { background: #20242b; padding: 6px 10px; border-bottom: 1px solid #2a2e37;
                     font-weight: 600; color: #9aa4b2; }
QTreeWidget, QListWidget, QTableWidget, QPlainTextEdit, QTextEdit {
    background: #181b21; border: 1px solid #2a2e37; border-radius: 6px;
    alternate-background-color: #1d2128; selection-background-color: #2f6feb;
    selection-color: white; outline: 0;
}
QTreeWidget::item, QListWidget::item { padding: 4px 6px; border-radius: 4px; }
QTreeWidget::item:hover, QListWidget::item:hover { background: #232833; }
QHeaderView::section { background: #20242b; color: #9aa4b2; padding: 5px 6px;
                       border: none; border-bottom: 1px solid #2a2e37; font-weight: 600; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QAbstractSpinBox {
    background: #14171c; border: 1px solid #333945; border-radius: 5px;
    padding: 4px 6px; min-height: 18px;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border-color: #2f6feb; }
QPushButton { background: #262b34; border: 1px solid #333945; border-radius: 5px; padding: 5px 12px; }
QPushButton:hover { background: #2f3540; }
QPushButton#primary { background: #2f6feb; border-color: #2f6feb; color: white; font-weight: 600; }
QGroupBox { border: 1px solid #2a2e37; border-radius: 6px; margin-top: 10px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #8f99a8; }
QSplitter::handle { background: #2a2e37; }
QStatusBar { background: #15171c; border-top: 1px solid #2a2e37; color: #8f99a8; }
QTabWidget::pane { border: 1px solid #2a2e37; border-radius: 6px; top: -1px; }
QTabBar::tab { background: #20242b; color: #9aa4b2; padding: 6px 14px; margin-right: 2px; }
QTabBar::tab:selected { background: #2b303b; color: #eef1f5; border-bottom: 2px solid #2f6feb; }
QToolTip { background: #111318; color: #dfe3ea; border: 1px solid #3a414d; padding: 5px 7px; }
QLabel#panelHint { color: #78828f; }
QLabel#sectionTitle { font-size: 14px; font-weight: 700; color: #eef1f5; }
QLabel#sectionSub { color: #78828f; }
QLabel#panelHeader { background: #2b303b; color: #eef1f5; padding: 6px 8px; font-weight: 600; }
QFrame#card { background: #20242b; border: 1px solid #2a2e37; border-radius: 8px; }
"""


def qss(theme: str) -> str:
    return DARK_QSS if theme == "dark" else OVITO_QSS


AI_PALETTES = {
    "light": {
        "panel_bg": "#f5f7fa", "header_bg": "#ffffff", "header_border": "#e2e6ec",
        "text": "#1f2328", "muted": "#6b7280", "faint": "#9aa3af",
        "accent": "#2f6feb", "accent_hover": "#1f5fd8", "accent_soft": "#e8f0fe",
        "ok": "#2e9e5b", "warn": "#c58a00", "error": "#d64545", "idle": "#9aa4b2",
        "context_bg": "#eef1f5", "context_text": "#5b6472",
        "flow_bg": "#f5f7fa",
        "user_bg": "#2f6feb", "user_text": "#ffffff",
        "assistant_bg": "#ffffff", "assistant_border": "#e2e6ec",
        "tool_bg": "#eef1f5", "tool_border": "#dde3ea", "tool_text": "#475569",
        "approval_bg": "#fff8e6", "approval_border": "#d9a400", "approval_text": "#5a4300",
        "code_bg": "#f3f4f6", "code_text": "#24292f", "code_border": "#e2e6ec",
        "composer_bg": "#ffffff", "composer_border": "#d7dde6",
        "chip_bg": "#eef2f7", "chip_border": "#dce3ec", "chip_hover": "#e2ebf8",
        "table_border": "#dfe3e9", "quote_border": "#cfd7e3",
        "link": "#2f6feb", "selection": "#cfe0ff",
        "scroll": "#c4cbd4", "shadow": "#d9dee6",
    },
    "dark": {
        "panel_bg": "#15171c", "header_bg": "#1b1e24", "header_border": "#2a2e37",
        "text": "#dfe3ea", "muted": "#8f99a8", "faint": "#6f7987",
        "accent": "#4c8dff", "accent_hover": "#6aa2ff", "accent_soft": "#1d2a3f",
        "ok": "#48c78e", "warn": "#e0b341", "error": "#f2777a", "idle": "#6f7987",
        "context_bg": "#1b1e24", "context_text": "#9aa4b2",
        "flow_bg": "#15171c",
        "user_bg": "#2f6feb", "user_text": "#ffffff",
        "assistant_bg": "#1b1e24", "assistant_border": "#2a2e37",
        "tool_bg": "#20242b", "tool_border": "#2f3540", "tool_text": "#c2c9d4",
        "approval_bg": "#2a2416", "approval_border": "#c9971a", "approval_text": "#f0d98a",
        "code_bg": "#0f1115", "code_text": "#e6edf3", "code_border": "#2a2e37",
        "composer_bg": "#1b1e24", "composer_border": "#333945",
        "chip_bg": "#20242b", "chip_border": "#2f3540", "chip_hover": "#262c37",
        "table_border": "#2f3540", "quote_border": "#333945",
        "link": "#6ea8ff", "selection": "#27436f",
        "scroll": "#3a424e", "shadow": "#0f1115",
    },
}


def ai_palette(theme: str) -> dict:
    """Semantic colours for the AI panel, matched to the main window theme."""
    return AI_PALETTES["dark" if theme == "dark" else "light"]


def _palette(theme: str):
    """Fusion palette matching the stylesheet, so native bits follow too."""
    from PySide6 import QtGui
    p = QtGui.QPalette()
    c = QtGui.QColor
    if theme == "dark":
        window, base, text, btn, btntext = c("#1b1e24"), c("#181b21"), c("#d7dae0"), c("#262b34"), c("#d7dae0")
        disabled, tip_bg, tip_text = c("#5c6572"), c("#20242b"), c("#dfe3ea")
    else:
        window, base, text, btn, btntext = c("#f0f0f0"), c("#ffffff"), c("#1a1a1a"), c("#e6e6e6"), c("#1a1a1a")
        disabled, tip_bg, tip_text = c("#9a9a9a"), c("#ffffe1"), c("#000000")
    p.setColor(QtGui.QPalette.Window, window)
    p.setColor(QtGui.QPalette.WindowText, text)
    p.setColor(QtGui.QPalette.Base, base)
    p.setColor(QtGui.QPalette.AlternateBase, c("#f7f7f7") if theme != "dark" else c("#1d2128"))
    p.setColor(QtGui.QPalette.Text, text)
    p.setColor(QtGui.QPalette.Button, btn)
    p.setColor(QtGui.QPalette.ButtonText, btntext)
    p.setColor(QtGui.QPalette.ToolTipBase, tip_bg)
    p.setColor(QtGui.QPalette.ToolTipText, tip_text)
    p.setColor(QtGui.QPalette.Highlight, c("#4a90d9") if theme != "dark" else c("#2f6feb"))
    p.setColor(QtGui.QPalette.HighlightedText, c("#ffffff"))
    p.setColor(QtGui.QPalette.Link, c("#2b6cb0"))
    p.setColor(QtGui.QPalette.PlaceholderText, disabled)
    for role in (QtGui.QPalette.WindowText, QtGui.QPalette.Text, QtGui.QPalette.ButtonText):
        p.setColor(QtGui.QPalette.Disabled, role, disabled)
    return p


def apply_theme(app, theme: str) -> None:
    app.setStyle("Fusion")
    app.setPalette(_palette(theme))