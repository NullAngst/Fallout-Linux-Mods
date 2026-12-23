"""The Config page: FOV, display, mouse and startup settings in the game's own ini files."""

from __future__ import annotations

from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox,
    QVBoxLayout, QWidget,
)

from flm_manager import game_config
from flm_manager.game_config import INI, PREFS
from flm_manager.session import Session


class ConfigPage(QWidget):
    def __init__(self, log, parent=None):
        super().__init__(parent)
        self.log = log
        self.session: Session | None = None
        self.controls: dict[str, QWidget] = {}
        self.hints: dict[str, QLabel] = {}
        self.loaded: dict = {}
        self.touched: set[str] = set()
        self._filling = False
        outer = QVBoxLayout(self)
        intro = QLabel("Settings the game keeps in its own ini files. Close the game before saving: it writes its settings "
                       "back when it exits. Game defaults fills in this copy's own values; nothing changes until you save.")
        intro.setWordWrap(True)
        outer.addWidget(intro)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        col = QVBoxLayout(body)
        for group in game_config.GROUPS:
            box = QGroupBox(group)
            grid = QGridLayout(box)
            grid.setColumnStretch(2, 1)
            grid.setColumnMinimumWidth(0, 150)
            row = 0
            for st in (x for x in game_config.SETTINGS if x.group == group):
                if st.kind == "toggle":
                    w: QWidget = QCheckBox(st.title)
                    grid.addWidget(w, row, 0, 1, 2)
                else:
                    if st.integer:
                        w = QSpinBox()
                    else:
                        w = QDoubleSpinBox()
                        w.setDecimals(0)
                    w.setRange(int(st.minimum), int(st.maximum))
                    w.setMinimumWidth(110)
                    grid.addWidget(QLabel(st.title), row, 0)
                    grid.addWidget(w, row, 1)
                if isinstance(w, QCheckBox):
                    w.toggled.connect(lambda _v, k=st.key: self._touch(k))
                else:
                    w.valueChanged.connect(lambda _v, k=st.key: self._touch(k))
                hint = QLabel(st.help)
                hint.setWordWrap(True)
                hint.setProperty("role", "help")
                grid.addWidget(hint, row, 2)
                self.controls[st.key] = w
                self.hints[st.key] = hint
                row += 1
            if group == "Display":
                screen = QPushButton("Use this screen's size")
                screen.clicked.connect(self._screen_size)
                grid.addWidget(screen, row, 0, 1, 2)
            col.addWidget(box)
        col.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self.state = QLabel("")
        self.state.setWordWrap(True)
        self.state.setProperty("role", "help")
        outer.addWidget(self.state)
        buttons = QHBoxLayout()
        self.defaults_btn = QPushButton("Game defaults")
        self.defaults_btn.clicked.connect(self._defaults)
        self.reload_btn = QPushButton("Reload")
        self.reload_btn.clicked.connect(self.reload)
        self.save_btn = QPushButton("Save to the game's ini files")
        self.save_btn.setProperty("primary", True)
        self.save_btn.clicked.connect(self.save)
        buttons.addWidget(self.defaults_btn)
        buttons.addWidget(self.reload_btn)
        buttons.addStretch(1)
        buttons.addWidget(self.save_btn)
        outer.addLayout(buttons)
        self.show_session(None)

    # -- values in and out of the form --

    def _touch(self, key: str) -> None:
        if not self._filling:
            self.touched.add(key)

    def _fill(self, values: dict) -> None:
        self._filling = True
        try:
            self._set_values(values)
        finally:
            self._filling = False

    def _set_values(self, values: dict) -> None:
        for key, value in values.items():
            w = self.controls[key]
            if value is None:
                # Not in the files: do not keep showing the other game's value
                if isinstance(w, QCheckBox):
                    w.setChecked(False)
                else:
                    w.setValue(w.minimum())
                continue
            if isinstance(w, QCheckBox):
                w.setChecked(bool(value))
            else:
                w.setValue(int(round(value)) if isinstance(w, QSpinBox) else float(value))

    def _form(self) -> dict:
        """The settings to write: only ones the player touched, and only when they differ from what was read.

        Going by the difference alone would also write a value the form shows
        rounded, or one from the file that is outside the form's range.
        """
        out = {}
        for key, w in self.controls.items():
            if not w.isEnabled():
                continue
            value = w.isChecked() if isinstance(w, QCheckBox) else float(w.value())
            if key in self.touched and value != self.loaded.get(key):
                out[key] = value
        return out

    def _screen_size(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        if not screen:
            return
        size = screen.size()
        ratio = screen.devicePixelRatio()
        self.controls["width"].setValue(int(round(size.width() * ratio)))
        self.controls["height"].setValue(int(round(size.height() * ratio)))

    # -- actions --

    def show_session(self, s: Session | None) -> None:
        self.session = s
        for w in (self.defaults_btn, self.reload_btn, self.save_btn):
            w.setEnabled(bool(s))
        if not s:
            for w in self.controls.values():
                w.setEnabled(False)
            self.state.setText("Pick a game install first.")
            return
        self.reload()

    def reload(self) -> None:
        s = self.session
        if not s:
            return
        blocked = game_config.missing(s)
        for st in game_config.SETTINGS:
            self.controls[st.key].setEnabled(st.file not in blocked)
            self.hints[st.key].setText(st.help_text(s.game))
        self.loaded = game_config.read(s)
        self.touched.clear()
        self._fill(self.loaded)
        notes = []
        for which, label in ((INI, s.game.ini_name), (PREFS, s.game.prefs_name)):
            path = game_config.ini_file(s) if which == INI else game_config.prefs_file(s)
            notes.append(f"{label}: {blocked[which]}" if which in blocked else f"{label}: {path}")
        custom = game_config.custom_file(s)
        if custom:
            notes.append(f"{custom.name}: {custom} (its lines win over the others, and are changed along with them)")
        if game_config.game_running(s.game):
            notes.append(f"{s.game.title} is running; close it before saving.")
        self.state.setText("\n".join(notes))

    def _defaults(self) -> None:
        if self.session:
            values = game_config.game_defaults(self.session)
            self._fill(values)
            self.touched.update(k for k, v in values.items() if v is not None)
            self.log("Filled in the game's defaults; press Save to write them")

    def save(self) -> None:
        if not self.session:
            return
        try:
            changes = game_config.write(self.session, self._form(), self.log)
        except (RuntimeError, ValueError, OSError) as e:
            self.log(f"Game settings not saved: {e}")
            return
        if changes:
            self.log(f"Game settings saved ({len(changes)} lines changed)")
        self.reload()
