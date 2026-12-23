"""The window's looks: Slate (the default), Wasteland (dark, green on olive) and Vault (light, blue and gold).

Flat colours and one-pixel lines; the tick in a checkbox is the only image. All three share one stylesheet;
a look is only its colours. Each game has a colour of its own, used for its
name and the Play button of the build that is open. The typeface is IBM Plex,
bundled in manager/fonts (SIL Open Font License).
"""

from __future__ import annotations

from PyQt6.QtGui import QColor, QFontDatabase, QPalette
from PyQt6.QtWidgets import QApplication

from flm_manager.games import FONTS, resource

LOOKS = {
    "slate": {
        "bg": "#11161b", "panel": "#161d24", "log": "#0c1014", "line": "#2c3742", "faint": "#1f2830", "button": "#3c4a57",
        "hover": "#1b242c", "selected": "#22303c", "text": "#dce4ea", "soft": "#b4c2cd", "muted": "#98a8b5",
        "accent": "#8fcbee", "on_accent": "#11161b", "good": "#a3e08c", "warn": "#f4c867", "bad": "#f08a6a",
        "fo3": "#a3e08c", "fnv": "#f4c867", "on_game": "#11161b",
    },
    "wasteland": {
        "bg": "#0e120e", "panel": "#141a14", "log": "#0a0d0a", "line": "#2b3a2b", "faint": "#1d271d", "button": "#3f543f",
        "hover": "#182118", "selected": "#223522", "text": "#cfe8c9", "soft": "#acc6a6", "muted": "#8fa78a",
        "accent": "#4fd96f", "on_accent": "#08110a", "good": "#4fd96f", "warn": "#e0b84a", "bad": "#ec7d69",
        "fo3": "#4fd96f", "fnv": "#e0b84a", "on_game": "#08110a",
    },
    "vault": {
        "bg": "#f3f5f9", "panel": "#e9edf3", "log": "#ffffff", "line": "#b9c3d3", "faint": "#d9e0ea", "button": "#93a1b8",
        "hover": "#e4e9f1", "selected": "#cfddf3", "text": "#1c2433", "soft": "#3f4b60", "muted": "#55627a",
        "accent": "#1d4f9e", "on_accent": "#ffffff", "good": "#2a6e34", "warn": "#855a00", "bad": "#a8321e",
        "fo3": "#2a6e34", "fnv": "#855a00", "on_game": "#ffffff",
    },
}
LABELS = {"slate": "Slate (dark)", "wasteland": "Wasteland (dark, green)", "vault": "Vault (light)"}
DEFAULT = "slate"


def colours(look: str) -> dict[str, str]:
    return LOOKS.get(look, LOOKS[DEFAULT])


def stylesheet(look: str) -> str:
    c = colours(look)
    tick = resource(f"manager/icons/tick_{'light' if c['on_accent'] == '#ffffff' else 'dark'}.png").as_posix()
    return f"""
QWidget {{ background: {c['bg']}; color: {c['text']}; font-family: "IBM Plex Sans"; font-size: 14px;
    selection-background-color: {c['selected']}; selection-color: {c['text']}; }}
QLabel, QCheckBox, QRadioButton {{ background: transparent; }}
QToolTip {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['line']}; padding: 4px; }}
QLabel[role="app"] {{ font-size: 15px; font-weight: 600; }}
QLabel[role="title"] {{ font-size: 16px; font-weight: 600; }}
QLabel[role="heading"] {{ font-size: 15px; font-weight: 600; }}
QLabel[role="inspector"] {{ font-size: 20px; font-weight: 600; }}
QLabel[role="help"] {{ color: {c['soft']}; }}
QLabel[role="small"] {{ color: {c['muted']}; font-size: 12px; }}
QLabel[role="key"] {{ color: {c['muted']}; }}
QLabel[game="fo3"] {{ color: {c['fo3']}; font-weight: 500; }}
QLabel[game="fnv"] {{ color: {c['fnv']}; font-weight: 500; }}
QLabel[status="good"] {{ color: {c['good']}; }}
QLabel[status="warn"] {{ color: {c['warn']}; }}
QLabel[status="bad"] {{ color: {c['bad']}; }}

QWidget#nav, QWidget#nav QScrollArea, QWidget#navBody {{ background: {c['bg']}; }}
QFrame[role="navRow"] {{ background: transparent; border: none; border-left: 3px solid transparent; }}
QFrame[role="navRow"]:hover {{ background: {c['hover']}; }}
QFrame[role="navRow"]:focus {{ border-left-color: {c['muted']}; }}
QFrame[role="navRow"][selected="true"] {{ background: {c['selected']}; }}
QFrame[role="navRow"] QLabel {{ background: transparent; }}
QWidget#inspector, QWidget#inspector QScrollArea, QWidget#inspectorBody, QWidget#foot {{ background: {c['panel']}; }}
QFrame[role="line"] {{ background: {c['line']}; border: none; max-height: 1px; min-height: 1px; }}
QWidget#bar {{ border-bottom: 1px solid {c['line']}; }}
QFrame[role="notice"] {{ background: {c['panel']}; border: 1px solid {c['line']}; }}

QTabBar {{ background: transparent; border: none; }}
QTabBar::tab {{ background: transparent; color: {c['soft']}; padding: 12px 14px 11px 14px; border: none; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {c['text']}; font-weight: 600; border-bottom-color: {c['accent']}; }}
QTabBar::tab:hover:!selected {{ color: {c['text']}; }}
QTabBar::tab:focus {{ color: {c['accent']}; }}


QGroupBox {{ border: 1px solid {c['line']}; border-radius: 3px; margin-top: 10px; padding: 12px 8px 8px 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}

QPushButton {{ background: transparent; color: {c['text']}; border: 1px solid {c['button']}; border-radius: 3px; padding: 7px 14px; min-height: 18px; }}
QPushButton:hover {{ background: {c['hover']}; border-color: {c['muted']}; }}
QPushButton:focus {{ border-color: {c['accent']}; }}
QPushButton:pressed {{ background: {c['selected']}; }}
QPushButton:disabled {{ color: {c['muted']}; border-color: {c['faint']}; }}
QPushButton[primary="true"] {{ background: {c['accent']}; color: {c['on_accent']}; border-color: {c['accent']}; font-weight: 600; }}
QPushButton[primary="true"]:hover, QPushButton[primary="true"]:focus {{ border-color: {c['text']}; }}
QPushButton[primary="true"]:disabled {{ background: {c['line']}; color: {c['muted']}; border-color: {c['line']}; }}
QPushButton[play="fo3"] {{ background: {c['fo3']}; color: {c['on_game']}; border-color: {c['fo3']}; font-weight: 600; }}
QPushButton[play="fnv"] {{ background: {c['fnv']}; color: {c['on_game']}; border-color: {c['fnv']}; font-weight: 600; }}
QPushButton[play="fo3"]:hover, QPushButton[play="fnv"]:hover, QPushButton[play="fo3"]:focus, QPushButton[play="fnv"]:focus {{ border-color: {c['text']}; }}
QPushButton[play="fo3"]:disabled, QPushButton[play="fnv"]:disabled {{ background: {c['line']}; color: {c['muted']}; border-color: {c['line']}; }}
QPushButton[danger="true"] {{ color: {c['bad']}; border-color: {c['bad']}; }}
QPushButton[quiet="true"] {{ border-color: transparent; text-align: left; padding-left: 8px; }}
QPushButton[quiet="true"]:hover {{ background: {c['hover']}; }}
QPushButton[quiet="true"]:focus {{ border-color: {c['accent']}; }}
QPushButton[quiet="true"][selected="true"] {{ background: {c['selected']}; }}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {c['log']}; color: {c['text']}; border: 1px solid {c['button']}; border-radius: 3px; padding: 5px 7px; min-height: 18px; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {c['accent']}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ color: {c['muted']}; border-color: {c['line']}; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 18px; border-left: 1px solid {c['line']}; background: {c['panel']}; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 18px; border-left: 1px solid {c['line']}; background: {c['panel']}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ width: 0; height: 0; border-left: 4px solid {c['panel']}; border-right: 4px solid {c['panel']}; border-bottom: 5px solid {c['text']}; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ width: 0; height: 0; border-left: 4px solid {c['panel']}; border-right: 4px solid {c['panel']}; border-top: 5px solid {c['text']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{ width: 0; height: 0; border-left: 4px solid {c['log']}; border-right: 4px solid {c['log']}; border-top: 5px solid {c['text']}; margin-right: 8px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['line']}; selection-background-color: {c['selected']}; selection-color: {c['text']}; }}

QTreeWidget, QListWidget, QTextBrowser {{ background: {c['bg']}; color: {c['text']}; border: none; outline: none; }}
QTreeWidget::item, QListWidget::item {{ min-height: 34px; padding: 0 6px; border: none; border-bottom: 1px solid {c['faint']}; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {c['hover']}; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {c['selected']}; color: {c['text']}; }}
QHeaderView {{ background: {c['bg']}; border: none; }}
QHeaderView::section {{ background: {c['bg']}; color: {c['muted']}; border: none; border-bottom: 1px solid {c['line']}; padding: 7px 6px; font-weight: 500; }}
QPlainTextEdit#log {{ background: {c['log']}; color: {c['soft']}; border: none; border-top: 1px solid {c['line']}; font-family: "IBM Plex Mono"; font-size: 13px; padding: 6px 10px; }}

QCheckBox, QRadioButton {{ spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator, QListWidget::indicator, QTreeWidget::indicator {{ width: 14px; height: 14px; border: 1px solid {c['muted']}; border-radius: 2px; background: {c['log']}; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked, QListWidget::indicator:checked, QTreeWidget::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked, QTreeWidget::indicator:checked {{ image: url("{tick}"); }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled, QListWidget::indicator:disabled, QTreeWidget::indicator:disabled {{ background: {c['line']}; border-color: {c['line']}; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {c['muted']}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['button']}; min-height: 30px; border-radius: 3px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {c['button']}; min-width: 30px; border-radius: 3px; margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QSplitter::handle {{ background: {c['line']}; }}
"""


def load_fonts() -> None:
    for rel in FONTS:
        file = resource(rel)
        if file.is_file():
            QFontDatabase.addApplicationFont(str(file))


def apply(app: QApplication, look: str) -> None:
    c = colours(look)
    app.setStyle("Fusion")
    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, QColor(c["bg"]))
    p.setColor(QPalette.ColorRole.WindowText, QColor(c["text"]))
    p.setColor(QPalette.ColorRole.Base, QColor(c["log"]))
    p.setColor(QPalette.ColorRole.Text, QColor(c["text"]))
    p.setColor(QPalette.ColorRole.Button, QColor(c["panel"]))
    p.setColor(QPalette.ColorRole.ButtonText, QColor(c["text"]))
    p.setColor(QPalette.ColorRole.Link, QColor(c["accent"]))
    p.setColor(QPalette.ColorRole.PlaceholderText, QColor(c["muted"]))
    p.setColor(QPalette.ColorRole.Highlight, QColor(c["selected"]))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor(c["text"]))
    app.setPalette(p)
    app.setStyleSheet(stylesheet(look))
