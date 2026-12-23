"""The two looks: Wasteland (dark, Pip-Boy green on scorched olive) and Vault (light, Vault-Tec blue and gold).

Flat, no images. Headings are set in the desktop's monospace face for a
terminal feel; everything else uses the desktop's own font.
"""

from __future__ import annotations

from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

THEMES = {
    "wasteland": {
        "bg": "#0e120e", "surface": "#141a14", "raised": "#1b231b", "border": "#2b3a2b", "hover": "#223022",
        "text": "#cfe8c9", "muted": "#7f977b", "accent": "#3fcf5f", "accent_hover": "#5be27a", "on_accent": "#08110a",
        "input": "#0a0d0a", "selection": "#1f5a2c", "good": "#3fcf5f", "warn": "#e0b84a", "bad": "#e0644f",
    },
    "vault": {
        "bg": "#e9edf3", "surface": "#f3f5f9", "raised": "#ffffff", "border": "#b9c3d3", "hover": "#dde4ee",
        "text": "#1c2433", "muted": "#5d6a80", "accent": "#1d4f9e", "accent_hover": "#2763c2", "on_accent": "#f6d24a",
        "input": "#ffffff", "selection": "#bfd2f2", "good": "#2f7a3a", "warn": "#a5730a", "bad": "#a8321e",
    },
}
LABELS = {"wasteland": "Wasteland (dark)", "vault": "Vault (light)"}


def stylesheet(name: str) -> str:
    c = THEMES.get(name, THEMES["wasteland"])
    return f"""
QWidget {{ background: {c['bg']}; color: {c['text']}; selection-background-color: {c['selection']}; selection-color: {c['text']}; }}
QLabel, QCheckBox, QRadioButton {{ background: transparent; }}
QToolTip {{ background: {c['raised']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px; }}
QLabel#appTitle {{ font-family: monospace; font-size: 20px; font-weight: bold; letter-spacing: 3px; color: {c['accent']}; }}
QLabel#heading {{ font-family: monospace; font-size: 15px; font-weight: bold; letter-spacing: 1px; }}
QLabel#muted, QLabel[role="help"] {{ color: {c['muted']}; }}
QLabel[status="good"] {{ color: {c['good']}; }}
QLabel[status="warn"] {{ color: {c['warn']}; }}
QLabel[status="bad"] {{ color: {c['bad']}; }}
QTabWidget::pane {{ border: 1px solid {c['border']}; border-top: 2px solid {c['accent']}; background: {c['surface']}; top: -1px; }}
QTabBar::tab {{ font-family: monospace; font-weight: bold; letter-spacing: 1px; background: {c['bg']}; color: {c['muted']};
    padding: 7px 20px; border: 1px solid {c['border']}; border-bottom: none; margin-right: 2px; }}
QTabBar::tab:selected {{ background: {c['accent']}; color: {c['on_accent']}; border-color: {c['accent']}; }}
QTabBar::tab:hover:!selected {{ background: {c['hover']}; color: {c['text']}; }}
QGroupBox {{ background: {c['surface']}; border: 1px solid {c['border']}; margin-top: 16px; padding: 12px 10px 8px 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 6px; font-family: monospace; font-weight: bold; color: {c['accent']}; background: {c['surface']}; }}
QFrame#card {{ background: {c['raised']}; border: 1px solid {c['border']}; }}
QPushButton {{ background: {c['raised']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 6px 14px; }}
QPushButton:hover {{ background: {c['hover']}; border-color: {c['muted']}; }}
QPushButton:disabled {{ color: {c['muted']}; background: {c['surface']}; }}
QPushButton[primary="true"] {{ background: {c['accent']}; color: {c['on_accent']}; border-color: {c['accent']}; font-weight: bold; }}
QPushButton[primary="true"]:hover {{ background: {c['accent_hover']}; }}
QPushButton[primary="true"]:disabled {{ background: {c['border']}; color: {c['muted']}; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QListWidget, QTreeWidget, QTextBrowser {{
    background: {c['input']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 3px 5px; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QListWidget:focus, QTreeWidget:focus {{ border-color: {c['accent']}; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 18px; border-left: 1px solid {c['border']}; background: {c['raised']}; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 18px; border-left: 1px solid {c['border']}; background: {c['raised']}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ width: 0; height: 0; border-left: 4px solid {c['raised']}; border-right: 4px solid {c['raised']}; border-bottom: 5px solid {c['text']}; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ width: 0; height: 0; border-left: 4px solid {c['raised']}; border-right: 4px solid {c['raised']}; border-top: 5px solid {c['text']}; }}
QComboBox QAbstractItemView {{ background: {c['raised']}; selection-background-color: {c['accent']}; selection-color: {c['on_accent']}; }}
QListWidget::item, QTreeWidget::item {{ padding: 3px; }}
QListWidget::item:selected, QTreeWidget::item:selected {{ background: {c['selection']}; color: {c['text']}; }}
QHeaderView::section {{ background: {c['raised']}; color: {c['muted']}; border: none; border-right: 1px solid {c['border']}; padding: 4px; }}
QPlainTextEdit#log {{ font-family: monospace; font-size: 12px; }}
QCheckBox::indicator, QRadioButton::indicator, QListWidget::indicator, QTreeWidget::indicator {{ width: 13px; height: 13px; border: 1px solid {c['muted']}; background: {c['input']}; }}
QRadioButton::indicator {{ border-radius: 7px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked, QListWidget::indicator:checked, QTreeWidget::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QCheckBox::indicator:disabled {{ background: {c['border']}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: {c['bg']}; width: 10px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QSplitter::handle {{ background: {c['border']}; }}
QProgressBar {{ border: 1px solid {c['border']}; background: {c['input']}; text-align: center; }}
QProgressBar::chunk {{ background: {c['accent']}; }}
"""


def apply(app: QApplication, name: str) -> None:
    c = THEMES.get(name, THEMES["wasteland"])
    palette = QPalette()
    for role, key in (
        (QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.Base, "input"), (QPalette.ColorRole.AlternateBase, "surface"),
        (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.WindowText, "text"), (QPalette.ColorRole.Button, "raised"),
        (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Highlight, "accent"), (QPalette.ColorRole.HighlightedText, "on_accent"),
        (QPalette.ColorRole.ToolTipBase, "raised"), (QPalette.ColorRole.ToolTipText, "text"), (QPalette.ColorRole.PlaceholderText, "muted"),
        (QPalette.ColorRole.Link, "accent"),
    ):
        palette.setColor(role, QColor(c[key]))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(name))


def color(name: str, key: str) -> str:
    return THEMES.get(name, THEMES["wasteland"])[key]
