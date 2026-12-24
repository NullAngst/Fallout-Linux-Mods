"""The Build page of a Forever build: getting it, its version, its clone of the game, its network, and ways to start it.

Before it is installed the page says what Go does and offers the two kinds
of version. The list of versions comes from GitHub, asked for by the window
on a thread of its own.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from flm_manager.forever import holds, releases, sandbox, shortcuts
from flm_manager.forever.build import Build
from flm_manager.forever.releases import CHANNELS, NIGHTLY, STABLE, Release
from flm_manager.widgets import Section, help_text, mark


def _buttons(*buttons: QPushButton) -> QHBoxLayout:
    row = QHBoxLayout()
    for b in buttons:
        row.addWidget(b)
    row.addStretch(1)
    return row


def _scrolled(body: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(body)
    return area


class ForeverPage(QWidget):
    get_requested = pyqtSignal(object)        # Release, or None for the newest of the installed channel
    check_requested = pyqtSignal()
    versions_requested = pyqtSignal()         # the list for the Get page
    choose_requested = pyqtSignal()           # pick any version from a list
    clone_requested = pyqtSignal()
    shortcut_requested = pyqtSignal(bool)     # add or remove the menu entry
    network_changed = pyqtSignal(bool)
    open_folder = pyqtSignal(Path)
    log = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.build: Build | None = None
        self.newest: dict[str, Release | None] = {}
        self._filling = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.stack.addWidget(_scrolled(self._get_page()))
        self.stack.addWidget(_scrolled(self._build_page()))
        outer.addWidget(self.stack)

    # -- building --

    def _get_page(self) -> QWidget:
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(24, 20, 24, 20)
        col.setSpacing(10)
        self.get_title = mark(QLabel(""), role="inspector")
        self.get_text = help_text()
        self.problem = mark(QLabel(""), status="warn")
        self.problem.setWordWrap(True)
        for w in (self.get_title, self.get_text, self.problem):
            col.addWidget(w)
        col.addSpacing(6)
        col.addWidget(mark(QLabel("Which version"), role="heading"))
        self.choice: dict[str, QRadioButton] = {}
        self.choice_text: dict[str, QLabel] = {}
        for channel in CHANNELS:
            button = QRadioButton("")
            self.choice[channel] = button
            text = help_text()
            text.setContentsMargins(24, 0, 0, 0)
            self.choice_text[channel] = text
            col.addWidget(button)
            col.addWidget(text)
        col.addSpacing(6)
        col.addWidget(mark(QLabel("What Go does"), role="heading"))
        self.what = [help_text() for _ in range(4)]
        for label in self.what:
            col.addWidget(label)
        col.addSpacing(6)
        self.get_button = mark(QPushButton("Go"), primary=True)
        self.get_button.setMinimumWidth(120)
        self.get_button.clicked.connect(self._get)
        self.look_again = QPushButton("Ask GitHub again")
        self.look_again.clicked.connect(self.versions_requested)
        col.addLayout(_buttons(self.get_button, self.look_again))
        col.addStretch(1)
        return page

    def _build_page(self) -> QWidget:
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(24, 0, 24, 20)

        box = Section("Version")
        inner = box.column()
        self.version = QLabel("")
        self.version.setWordWrap(True)
        self.update_text = mark(QLabel(""), status="warn")
        self.update_text.setWordWrap(True)
        self.update_button = mark(QPushButton("Update"), primary=True)
        self.update_button.clicked.connect(lambda: self.get_requested.emit(None))
        check = QPushButton("Check for an update")
        check.clicked.connect(self.check_requested)
        other = QPushButton("Another version…")
        other.setToolTip("Go back to an older one, or move between stable and nightly")
        other.clicked.connect(self.choose_requested)
        for w in (self.version, self.update_text):
            inner.addWidget(w)
        inner.addLayout(_buttons(self.update_button, check, other))
        col.addWidget(box)

        box = Section("Its clone of the game")
        inner = box.column()
        self.clone_text = help_text()
        self.stale = mark(QLabel("The original's own files changed since this clone was made, by a setup step or a game update. Clone again to bring that over."),
                          status="warn")
        self.stale.setWordWrap(True)
        again = QPushButton("Clone again")
        again.clicked.connect(self.clone_requested)
        for w in (self.clone_text, self.stale):
            inner.addWidget(w)
        inner.addLayout(_buttons(again, self._folder_button("Open the clone", lambda b: b.clone.path if b.clone else None),
                                 self._folder_button("Open its saves and settings", lambda b: b.home)))
        col.addWidget(box)

        box = Section("Saves from the original")
        inner = box.column()
        self.old_saves = help_text()
        inner.addWidget(self.old_saves)
        col.addWidget(box)

        box = Section("Network")
        inner = box.column()
        self.network = QCheckBox("Let it use the network")
        self.network.toggled.connect(lambda on: None if self._filling else self.network_changed.emit(on))
        self.network_text = help_text()
        inner.addWidget(self.network)
        inner.addWidget(self.network_text)
        col.addWidget(box)

        box = Section("Start it without this window")
        inner = box.column()
        self.menu_button = QPushButton("")
        self.menu_button.clicked.connect(lambda: self.build and self.shortcut_requested.emit(not shortcuts.has_menu_entry(self.build.project)))
        inner.addLayout(_buttons(self.menu_button))
        self.steam_box = QWidget()
        steam = QVBoxLayout(self.steam_box)
        steam.setContentsMargins(0, 8, 0, 0)
        self.steam_text = help_text()
        steam.addWidget(self.steam_text)
        self.steam_line = QWidget()
        line = QHBoxLayout(self.steam_line)
        line.setContentsMargins(0, 0, 0, 0)
        self.steam_option = QLineEdit()
        self.steam_option.setReadOnly(True)
        self.steam_option.setAccessibleName("Steam launch option")
        copy = QPushButton("Copy")
        copy.clicked.connect(self._copy)
        line.addWidget(self.steam_option, 1)
        line.addWidget(copy)
        steam.addWidget(self.steam_line)
        inner.addWidget(self.steam_box)
        col.addWidget(box)
        col.addStretch(1)
        return page

    def _folder_button(self, label: str, where) -> QPushButton:
        button = QPushButton(label)

        def go() -> None:
            folder = where(self.build) if self.build else None
            if folder and folder.is_dir():
                self.open_folder.emit(folder)
        button.clicked.connect(go)
        return button

    # -- filling --

    def show_build(self, build: Build | None) -> None:
        if not build or not self.build or build.project != self.build.project:
            self.newest = {}
        self.build = build
        if not build or not build.installed:
            self.stack.setCurrentIndex(0)
            self._show_get(build)
        else:
            self.stack.setCurrentIndex(1)
            self._show_installed(build)

    def _show_get(self, b: Build | None) -> None:
        if not b:
            self.get_title.setText("Pick your game first")
            self.get_text.setText("This build is made from your copy of the game. Open Original on the left and point its Setup page at the game's folder.")
            self.problem.hide()
            self.get_button.setEnabled(False)
            return
        game, title = b.s.game.title, b.title
        self.get_title.setText(f"Get {title}")
        self.get_text.setText(f"A new engine, written from scratch, that runs {game} from its own files without Wine. It is young and unfinished. It gets a copy "
                              "of the game to itself, next to the original, so you can take it out again whenever you like.")
        problem = sandbox.check()
        self.problem.setText(problem or "")
        self.problem.setVisible(bool(problem))
        mods = b.s.library.mods
        kinds = [holds.of_mod(b.s.library, m) for m in mods if m.enabled]
        whole = sum(h.usable and not h.dlls for h in kinds)
        partly = sum(bool(h.usable and h.dlls) for h in kinds)
        self.what[0].setText("1.  Downloads the engine from GitHub, 0.7 GB, and checks it against the release's own checksum. It takes 1.8 GB once unpacked.")
        self.what[1].setText("2.  Clones the game's own files, without your deployed mods. On btrfs and XFS the clone shares its space with the original "
                             "and takes almost none. On other drives it is a full copy, and the space is checked first.")
        self.what[2].setText(f"3.  Carries over the {len(kinds)} mods that are on. Work as they are: {whole}. Left off for you to try, since they come with a DLL: {partly}. "
                             f"Only a DLL, which {title} never loads: {len(kinds) - whole - partly}." if kinds
                             else "3.  Uses the mods you install here. There are none on yet.")
        self.what[3].setText("4.  Locks it in: a bubblewrap sandbox with no network, that sees its clone and your mods and nothing else of yours, and writes "
                             "only in its own folder.")
        self._show_choice()

    def show_newest(self, newest: dict[str, Release | None], error: str = "") -> None:
        """What GitHub said, asked for with versions_requested."""
        self.newest = newest
        self._show_choice(error)

    def _show_choice(self, error: str = "") -> None:
        if not self.build:
            return
        for channel, name, what in ((STABLE, "Stable", "The newest release."),
                                    (NIGHTLY, "Nightly", "Built every day from unfinished work. Keeps its saves apart from the stable version's.")):
            r = self.newest.get(channel)
            self.choice[channel].setText(f"{name}, {r.label.removeprefix('nightly, ')}" if r else name)
            self.choice[channel].setEnabled(bool(r))
            self.choice_text[channel].setText(what if r else "None released yet." if channel in self.newest else error or "Asking GitHub…")
        picked = next((c for c in CHANNELS if self.choice[c].isChecked() and self.newest.get(c)), None)
        first = picked or next((c for c in CHANNELS if self.newest.get(c)), None)
        if first:
            self.choice[first].setChecked(True)
        self.look_again.setVisible(bool(error))
        self.get_button.setEnabled(bool(first) and self.problem.isHidden())

    def _show_installed(self, b: Build) -> None:
        self._filling = True
        label = releases.label(b.tag)
        self.version.setText(f"{label[:1].upper()}{label[1:]}" + ("" if b.channel == NIGHTLY else ", stable"))
        self.update_text.setText(f"{releases.label(b.update_tag)} is out. An update replaces the engine only: your mods, saves and settings stay." if b.update_tag else "")
        self.update_text.setVisible(bool(b.update_tag))
        self.update_button.setVisible(bool(b.update_tag))
        c = b.clone
        assert c
        self.clone_text.setText(f"{c.path}\n" + ("Shares its disk space with the original." if c.shared else "A full copy, since this drive cannot share space."))
        self.stale.setVisible(b.clone_is_stale())
        self.old_saves.setText(b.old_saves)
        self.network.setChecked(b.network)
        self.network_text.setText("Off unless you want co-op, which goes through the project's own server and can ask your router to open a port "
                                  "when you host. Playing alone needs no network. Counts from the next start.")
        self.menu_button.setText("Take it out of the application menu" if shortcuts.has_menu_entry(b.project) else "Add it to the application menu")
        store = b.s.install.store
        self.steam_box.setVisible(store in ("steam", "steam-flatpak"))
        native = store == "steam"
        self.steam_text.setText(
            f"To make Steam's own Play button start {b.title}, paste this under Properties, Launch Options, for {b.s.game.title} in Steam. "
            "Nothing in Steam is replaced: clear the line and Play starts the original again." if native
            else f"Steam's Play button cannot start {b.title} here, since the Flatpak Steam cannot run programs outside its own sandbox.")
        self.steam_line.setVisible(native)
        self.steam_option.setText(shortcuts.steam_option(b.project))
        self.steam_option.setCursorPosition(0)
        self._filling = False

    # -- actions --

    def _get(self) -> None:
        channel = next((c for c in CHANNELS if self.choice[c].isChecked()), None)
        release = self.newest.get(channel) if channel else None
        if release:
            self.get_requested.emit(release)

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.steam_option.text())
        self.log.emit("Copied the launch option")
