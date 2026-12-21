"""The Settings page: Nexus access, how the base setup behaves, and fo3_linux's own options."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from flm_manager import ini_fixes, nexus, sources
from flm_manager.bethesda_ini import BethesdaIni
from flm_manager.games import find_ci
from flm_manager.session import Session
from flm_manager.settings import Settings
from flm_manager.setup_page import open_url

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
    open_folder = pyqtSignal(Path)

    def __init__(self, settings: Settings, log, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.log = log
        self.session: Session | None = None
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        col = QVBoxLayout(body)

        mf = QGroupBox("Your mod folder")
        mform = QVBoxLayout(mf)
        mhint = QLabel("The folder you download Fallout 3 mods into, for example ~/Games/Fallout_Mods/Fallout_3. Keep the "
                       "archives there as downloaded (zip, 7z or rar); FLM-Manager unpacks its own copy when it installs one. "
                       "The Setup page finds the patchers and FOSE here, and the Mods page lists everything in it.")
        mhint.setWordWrap(True)
        mhint.setProperty("role", "help")
        mform.addWidget(mhint)
        mrow = QHBoxLayout()
        self.mod_folder = QLineEdit()
        self.mod_folder.setPlaceholderText("Not set")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse_mod_folder)
        open_mf = QPushButton("Open")
        open_mf.clicked.connect(lambda: self.mod_folder.text().strip() and Path(self.mod_folder.text().strip()).expanduser().is_dir()
                                and self.open_folder.emit(Path(self.mod_folder.text().strip()).expanduser()))
        mrow.addWidget(self.mod_folder, 1)
        mrow.addWidget(browse)
        mrow.addWidget(open_mf)
        mform.addLayout(mrow)
        col.addWidget(mf)

        nx = QGroupBox("Nexus Mods")
        form = QFormLayout(nx)
        self.key = QLineEdit(settings.nexus_api_key)
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Your personal API key from your Nexus account")
        show = QPushButton("Show")
        show.setCheckable(True)
        show.toggled.connect(lambda on: self.key.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        krow = QHBoxLayout()
        krow.addWidget(self.key, 1)
        krow.addWidget(show)
        form.addRow("API key", krow)
        brow = QHBoxLayout()
        get_key = QPushButton("Get a key")
        get_key.clicked.connect(lambda: open_url(sources.NEXUS_API_KEY_PAGE))
        check = QPushButton("Check the key")
        check.clicked.connect(self.check_key)
        handler = QPushButton("Handle Mod Manager Download links")
        handler.clicked.connect(lambda: self.log("nxm handler: " + nexus.register_handler()))
        brow.addWidget(get_key)
        brow.addWidget(check)
        brow.addWidget(handler)
        brow.addStretch(1)
        form.addRow("", brow)
        self.key_state = QLabel("")
        form.addRow("", self.key_state)
        col.addWidget(nx)

        base = QGroupBox("Base setup")
        bform = QFormLayout(base)
        self.cap = QSpinBox()
        self.cap.setRange(0, 360)
        self.cap.setValue(settings.frame_cap)
        self.cap.setSuffix(" FPS")
        self.cap.setSpecialValueText("No cap")
        bform.addRow("Frame cap", self.cap)
        self.keep = QCheckBox("Keep the original archives when decompressing (uses a few GB)")
        self.keep.setChecked(settings.keep_bsa_originals)
        bform.addRow("", self.keep)
        self.fix_boxes = {}
        for fix in ini_fixes.FIXES:
            box = QCheckBox(fix.title)
            box.setToolTip(fix.why)
            box.setChecked(fix.key in settings.ini_fixes)
            self.fix_boxes[fix.key] = box
            bform.addRow("Ini fix" if fix is ini_fixes.FIXES[0] else "", box)
        col.addWidget(base)

        ours = QGroupBox("fo3_linux plugin (takes effect next time the game starts)")
        oform = QVBoxLayout(ours)
        self.our_boxes = {}
        for section, key, label in OUR_OPTIONS:
            box = QCheckBox(label)
            self.our_boxes[(section, key)] = box
            oform.addWidget(box)
        self.our_state = QLabel("")
        self.our_state.setProperty("role", "help")
        oform.addWidget(self.our_state)
        col.addWidget(ours)

        places = QGroupBox("Folders")
        prow = QHBoxLayout(places)
        for label, fn in (("Game", lambda: self.session.game_dir), ("Ini and saves", lambda: self.session.folders.my_games),
                          ("Mod library", lambda: self.session.library.dir)):
            b = QPushButton(label)
            b.clicked.connect(lambda _c, f=fn: self.session and f() and self.open_folder.emit(f()))
            prow.addWidget(b)
        prow.addStretch(1)
        col.addWidget(places)
        col.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        save = QPushButton("Save settings")
        save.setProperty("primary", True)
        save.clicked.connect(self.save)
        row.addWidget(save)
        outer.addLayout(row)

    def _our_ini(self) -> Path | None:
        if not self.session:
            return None
        data = find_ci(self.session.game_dir, "Data")
        path = data
        for part in (*self.session.game.se_plugins.split("/"), self.session.game.our_plugin_ini):
            path = find_ci(path, part) if path else None
        return path

    def _browse_mod_folder(self) -> None:
        start = self.mod_folder.text().strip() or str(Path.home() / "Games")
        name = QFileDialog.getExistingDirectory(self, "Pick the folder you keep your downloaded mods in", str(Path(start).expanduser()))
        if name:
            self.mod_folder.setText(name)

    def show_session(self, s: Session | None) -> None:
        self.session = s
        key = s.game.key if s else "fo3"
        self.mod_folder.setText(self.settings.mod_folders.get(key, ""))
        ini = self._our_ini()
        for (section, key), box in self.our_boxes.items():
            box.setEnabled(bool(ini))
            box.setChecked(bool(ini) and BethesdaIni(ini).get(section, key) == "1")
        self.our_state.setText(str(ini) if ini else "Install fo3_linux on the Setup page first.")

    def check_key(self) -> None:
        try:
            info = nexus.validate(self.key.text().strip())
            self.key_state.setText(f"Works: {info.get('name', '?')}" + (" (Premium)" if info.get("is_premium") else ""))
            self.key_state.setProperty("status", "good")
        except nexus.NexusError as e:
            self.key_state.setText(str(e))
            self.key_state.setProperty("status", "bad")
        self.key_state.style().unpolish(self.key_state)
        self.key_state.style().polish(self.key_state)

    def save(self) -> None:
        s = self.settings
        s.nexus_api_key = self.key.text().strip()
        s.frame_cap = self.cap.value()
        s.keep_bsa_originals = self.keep.isChecked()
        s.ini_fixes = [k for k, b in self.fix_boxes.items() if b.isChecked()]
        key = self.session.game.key if self.session else "fo3"
        folder = self.mod_folder.text().strip()
        if folder and not Path(folder).expanduser().is_dir():
            self.log(f"Mod folder {folder} does not exist; not saved")
        elif folder:
            s.mod_folders[key] = str(Path(folder).expanduser())
        else:
            s.mod_folders.pop(key, None)
        s.save()
        ini_path = self._our_ini()
        if ini_path:
            ini = BethesdaIni(ini_path)
            changed = [key for (section, key), box in self.our_boxes.items() if ini.set(section, key, "1" if box.isChecked() else "0")]
            if changed:
                ini.save()
                self.log(f"fo3_linux.ini: changed {', '.join(changed)}")
        self.log("Settings saved")
        self.changed.emit()
