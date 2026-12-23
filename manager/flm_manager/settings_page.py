"""The Settings page: how the window looks, the mod folder, Nexus access, how the base setup behaves, the Wine prefix, and fo3_linux's own options.

The mod folder, frame cap, ini fixes and prefix are the current game's; the
rest is shared. fo3_linux's box is only there for a game that has a plugin
of ours.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from flm_manager import ini_fixes, nexus, sources, theme
from flm_manager.bethesda_ini import BethesdaIni
from flm_manager.prefix import drive_c_in
from flm_manager.session import Session
from flm_manager.settings import Settings
from flm_manager.steps.our_plugin import installed_file
from flm_manager.widgets import Section, help_text, mark, open_url, restyle

# fo3_linux.ini options the form shows: section, key, label
OUR_OPTIONS = (
    ("TickFix", "Enabled", "Tick fix (60 FPS micro stutter)"),
    ("Hashtables", "Enabled", "Bigger lookup tables"),
    ("Exit", "FastExit", "Fast exit"),
    ("Experimental", "SuppressRendererLock", "Skip the renderer lock (experimental)"),
    ("Log", "Debug", "Debug logging in fo3_linux.log"),
)


class SettingsPage(QWidget):
    changed = pyqtSignal()
    look_changed = pyqtSignal()
    open_folder = pyqtSignal(Path)
    check_key_requested = pyqtSignal(str)

    def __init__(self, settings: Settings, log, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.log = log
        self.session: Session | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 0, 16, 10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 0, 12, 0)
        for box in (self._look_box(), self._mod_folder_box(), self._nexus_box(), self._base_box(), self._prefix_box(), self._plugin_box(), self._places_box()):
            col.addWidget(box)
        col.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.save_btn = mark(QPushButton("Save settings"), primary=True)
        self.save_btn.clicked.connect(self.save)
        row.addWidget(self.save_btn)
        outer.addLayout(row)

    # -- building --

    def _folder_row(self, field: QLineEdit, title: str, start: str) -> QHBoxLayout:
        row = QHBoxLayout()
        browse = QPushButton("Browse…")
        browse.clicked.connect(lambda: self._browse(field, title, start))
        row.addWidget(field, 1)
        row.addWidget(browse)
        return row

    def _browse(self, field: QLineEdit, title: str, start: str) -> None:
        name = QFileDialog.getExistingDirectory(self, title, str(Path(field.text().strip() or start).expanduser()))
        if name:
            field.setText(name)

    def _look_box(self) -> Section:
        box = Section("Look")
        row = QHBoxLayout(box.inner)
        row.setContentsMargins(0, 0, 0, 0)
        self.look = QComboBox()
        for key, label in theme.LABELS.items():
            self.look.addItem(label, key)
        self.look.setCurrentIndex(max(0, self.look.findData(self.settings.look)))
        self.look.currentIndexChanged.connect(self._look)
        row.addWidget(self.look)
        row.addStretch(1)
        return box

    def _look(self) -> None:
        self.settings.look = self.look.currentData()
        self.settings.save()
        self.look_changed.emit()

    def _mod_folder_box(self) -> Section:
        self.folder_box = Section("Your mod folder")
        col = self.folder_box.column()
        self.folder_help = help_text()
        col.addWidget(self.folder_help)
        self.mod_folder = QLineEdit()
        self.mod_folder.setPlaceholderText("Not set")
        row = self._folder_row(self.mod_folder, "Pick the folder you keep your downloaded mods in", "~/Games")
        open_it = QPushButton("Open")
        open_it.clicked.connect(self._open_mod_folder)
        row.addWidget(open_it)
        col.addLayout(row)
        return self.folder_box

    def _nexus_box(self) -> Section:
        box = Section("Nexus Mods")
        form = QFormLayout(box.inner)
        form.setContentsMargins(0, 0, 0, 0)
        self.key = QLineEdit(self.settings.nexus_api_key)
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Your personal API key from your Nexus account")
        show = QPushButton("Show")
        show.setCheckable(True)
        show.toggled.connect(lambda on: self.key.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        row = QHBoxLayout()
        row.addWidget(self.key, 1)
        row.addWidget(show)
        form.addRow("API key", row)
        row = QHBoxLayout()
        get_key = QPushButton("Get a key")
        get_key.clicked.connect(lambda: open_url(sources.NEXUS_API_KEY_PAGE))
        check = QPushButton("Check the key")
        check.clicked.connect(lambda: self.check_key_requested.emit(self.key.text().strip()))
        handler = QPushButton("Handle Mod Manager Download links")
        handler.clicked.connect(lambda: self.log("nxm handler: " + nexus.register_handler()))
        for b in (get_key, check, handler):
            row.addWidget(b)
        row.addStretch(1)
        form.addRow("", row)
        self.key_state = QLabel("")
        form.addRow("", self.key_state)
        return box

    def _base_box(self) -> Section:
        box = Section("Base setup")
        form = QFormLayout(box.inner)
        form.setContentsMargins(0, 0, 0, 0)
        self.cap = QSpinBox()
        self.cap.setRange(0, 360)
        self.cap.setSuffix(" FPS")
        self.cap.setMaximumWidth(160)
        self.cap.setSpecialValueText("No cap")
        form.addRow("Frame cap", self.cap)
        self.keep = QCheckBox("Keep the original archives when decompressing (uses a few GB, and Undo needs them)")
        self.keep.setChecked(self.settings.keep_bsa_originals)
        form.addRow("", self.keep)
        self.fix_boxes: dict[str, QCheckBox] = {}
        for i, fix in enumerate(ini_fixes.FIXES):
            fix_box = QCheckBox(fix.title)
            fix_box.setToolTip(fix.why)
            self.fix_boxes[fix.key] = fix_box
            form.addRow("Ini fixes" if i == 0 else "", fix_box)
        return box

    def _prefix_box(self) -> Section:
        box = Section("Wine prefix")
        col = box.column()
        self.prefix_help = help_text("Found by itself for Steam, Heroic, Lutris and Bottles. Set it only if the right pane says it was not found, or "
                                     "names the wrong one: the folder that holds drive_c, or Steam's compatdata folder for the game.")
        col.addWidget(self.prefix_help)
        self.prefix = QLineEdit()
        col.addLayout(self._folder_row(self.prefix, "Pick the Wine prefix this game runs in", "~"))
        return box

    def _plugin_box(self) -> Section:
        self.plugin_box = Section("fo3_linux plugin (takes effect next time the game starts)")
        col = self.plugin_box.column()
        self.our_boxes = {}
        for section, key, label in OUR_OPTIONS:
            option = QCheckBox(label)
            self.our_boxes[(section, key)] = option
            col.addWidget(option)
        self.our_state = help_text()
        col.addWidget(self.our_state)
        return self.plugin_box

    def _places_box(self) -> Section:
        box = Section("Folders")
        row = QHBoxLayout(box.inner)
        row.setContentsMargins(0, 0, 0, 0)
        for label, fn in (("Game", lambda: self.session.game_dir), ("Ini and saves", lambda: self.session.folders.my_games),
                          ("Mod library", lambda: self.session.library.dir), ("Logs", lambda: self.session.library.dir / "logs")):
            b = QPushButton(label)
            b.clicked.connect(lambda _c, f=fn: self.session and f() and self.open_folder.emit(f()))
            row.addWidget(b)
        row.addStretch(1)
        return box

    # -- filling --

    def _our_ini(self) -> Path | None:
        s = self.session
        return installed_file(s, s.game.our_plugin_ini) if s and s.game.our_plugin else None

    def show_session(self, s: Session | None) -> None:
        self.session = s
        self.save_btn.setEnabled(True)
        for box in (self.folder_box, self.cap, self.prefix, *self.fix_boxes.values()):
            box.setEnabled(bool(s))
        self.plugin_box.setVisible(bool(s and s.game.our_plugin))
        if not s:
            return
        mine = self.settings.of(s.game.key)
        self.folder_box.heading.setText(f"Your {s.game.title} mod folder")
        self.folder_help.setText(f"The folder you download {s.game.title} mods into, for example {s.game.mod_folder_example}. Keep the "
                                 "archives there as downloaded (zip, 7z or rar); FLM-Manager unpacks its own copy when it installs one. "
                                 f"The Setup page finds the patchers and {s.game.se_name} here, and the Mods page lists everything in it.")
        self.mod_folder.setText(mine.mod_folder)
        self.cap.setValue(mine.frame_cap)
        self.prefix.setText(self.settings.prefixes.get(str(s.game_dir), ""))
        self.prefix.setPlaceholderText(str(s.folders.drive_c) if s.folders.drive_c else "Not found")
        applies = {f.key for f in ini_fixes.for_game(s.game)}
        wanted = ini_fixes.wanted_keys(s.game, mine.ini_fixes)
        for key, box in self.fix_boxes.items():
            box.setVisible(key in applies)
            box.setChecked(key in wanted)
        ini = self._our_ini()
        for (section, key), box in self.our_boxes.items():
            box.setEnabled(bool(ini))
            box.setChecked(bool(ini) and BethesdaIni(ini).get(section, key) == "1")
        self.our_state.setText(str(ini) if ini else "Install fo3_linux on the Setup page first.")

    def show_key_state(self, text: str, ok: bool) -> None:
        self.key_state.setText(text)
        restyle(self.key_state, status="good" if ok else "bad")

    # -- actions --

    def _open_mod_folder(self) -> None:
        text = self.mod_folder.text().strip()
        folder = Path(text).expanduser() if text else None
        if folder and folder.is_dir():
            self.open_folder.emit(folder)

    def save(self) -> None:
        self.settings.nexus_api_key = self.key.text().strip()
        self.settings.keep_bsa_originals = self.keep.isChecked()
        if self.session:
            self._save_game(self.session)
        self.settings.save()
        self.log("Settings saved")
        self.changed.emit()

    def _save_game(self, s: Session) -> None:
        mine = self.settings.of(s.game.key)
        mine.frame_cap = self.cap.value()
        chosen = [f.key for f in ini_fixes.for_game(s.game) if self.fix_boxes[f.key].isChecked()]
        mine.ini_fixes = None if tuple(chosen) == ini_fixes.wanted_keys(s.game, None) else chosen
        folder = self.mod_folder.text().strip()
        if folder and not Path(folder).expanduser().is_dir():
            self.log(f"Mod folder {folder} does not exist; not saved")
        else:
            mine.mod_folder = str(Path(folder).expanduser()) if folder else ""
        prefix = self.prefix.text().strip()
        if prefix and not drive_c_in(Path(prefix).expanduser()):
            self.log(f"{prefix} is not a Wine prefix, since it holds no drive_c; not saved")
        elif prefix:
            self.settings.prefixes[str(s.game_dir)] = str(Path(prefix).expanduser())
        else:
            self.settings.prefixes.pop(str(s.game_dir), None)
        ini_path = self._our_ini()
        if ini_path:
            ini = BethesdaIni(ini_path)
            changed = [key for (section, key), box in self.our_boxes.items() if ini.set(section, key, "1" if box.isChecked() else "0")]
            if changed:
                ini.save()
                self.log(f"{ini_path.name}: changed {', '.join(changed)}")
