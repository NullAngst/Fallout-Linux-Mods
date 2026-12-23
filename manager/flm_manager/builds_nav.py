"""The left pane: both games, the two builds of each, and a Play button for every one."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent, QMouseEvent
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from flm_manager.build_states import FOREVER, ORIGINAL, SHORT, RowState
from flm_manager.forever.project import for_game
from flm_manager.games import GAMES
from flm_manager.version import __version__
from flm_manager.widgets import mark, restyle


class _Row(QFrame):
    picked = pyqtSignal()
    pressed = pyqtSignal()

    def __init__(self, name: str, game_key: str):
        super().__init__()
        self.game_key = game_key
        mark(self, role="navRow")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"{SHORT[game_key]}, {name}")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        line = QHBoxLayout(self)
        line.setContentsMargins(13, 6, 8, 6)
        words = QVBoxLayout()
        words.setSpacing(0)
        self.name = QLabel(name)
        self.state = mark(QLabel(""), role="small")
        words.addWidget(self.name)
        words.addWidget(self.state)
        line.addLayout(words, 1)
        self.button = QPushButton("Play")
        self.button.clicked.connect(self.pressed)
        line.addWidget(self.button)

    def show_state(self, st: RowState) -> None:
        self.state.setText(st.text)
        restyle(self.state, status=st.status)
        self.button.setText(st.button)
        self.button.setEnabled(st.enabled)

    def set_selected(self, on: bool) -> None:
        restyle(self, selected=on)
        self.name.setStyleSheet("font-weight: 600;" if on else "")
        restyle(self.button, play=self.game_key if on else "")

    def mousePressEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.picked.emit()

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.picked.emit()
        else:
            super().keyPressEvent(e)


class BuildsNav(QWidget):
    picked = pyqtSignal(str, str)          # game key, build
    pressed = pyqtSignal(str, str)         # its button: Play, Get it or Find it
    mod_folder_requested = pyqtSignal()
    settings_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("nav")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setMinimumWidth(236)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 14, 0, 10)
        top = QHBoxLayout()
        top.setContentsMargins(16, 0, 12, 0)
        top.addWidget(mark(QLabel("FLM-Manager"), role="app"))
        top.addStretch(1)
        top.addWidget(mark(QLabel(__version__), role="small"))
        outer.addLayout(top)

        body = QWidget()
        body.setObjectName("navBody")
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 10, 0, 0)
        col.setSpacing(2)
        self.rows: dict[tuple[str, str], _Row] = {}
        for g in GAMES:
            head = mark(QLabel(SHORT[g.key]), game=g.key)
            head.setContentsMargins(16, 10, 0, 2)
            col.addWidget(head)
            for build, name in ((ORIGINAL, "Original"), (FOREVER, for_game(g).title)):
                row = _Row(name, g.key)
                row.picked.connect(lambda k=g.key, b=build: self.picked.emit(k, b))
                row.pressed.connect(lambda k=g.key, b=build: self.pressed.emit(k, b))
                self.rows[(g.key, build)] = row
                col.addWidget(row)
        col.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        low = QVBoxLayout()
        low.setContentsMargins(8, 0, 8, 0)
        folder = mark(QPushButton("Open mod folder"), quiet=True)
        folder.clicked.connect(self.mod_folder_requested)
        self.settings = mark(QPushButton("Settings"), quiet=True)
        self.settings.clicked.connect(self.settings_requested)
        low.addWidget(folder)
        low.addWidget(self.settings)
        outer.addLayout(low)

    def show_states(self, states: dict[tuple[str, str], RowState]) -> None:
        for key, st in states.items():
            self.rows[key].show_state(st)

    def select(self, game_key: str, build: str, in_settings: bool = False) -> None:
        for key, row in self.rows.items():
            row.set_selected(key == (game_key, build) and not in_settings)
        restyle(self.settings, selected=in_settings)

    def set_busy(self, busy: bool) -> None:
        for row in self.rows.values():
            row.setEnabled(not busy)
        self.settings.setEnabled(not busy)
