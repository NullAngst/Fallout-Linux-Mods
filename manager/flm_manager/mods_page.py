"""The Mods page: the installed mods in priority order, and behind a button the downloads waiting in your mod folder.

Both builds of a game share the mods and their order, lowest first, so the
last one wins a conflict. Whether a mod is on is each build's own. For the
original, changes reach the game with Deploy. A Forever build reads the
library directly, so they count from its next start.

Your mod folder (set in Settings) is where the archives you downloaded are
kept, as they came. Folders someone already extracted are listed too.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QStackedWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from flm_manager import components, deploy, mod_folder, sources, theme
from flm_manager.archives import EXTENSIONS
from flm_manager.forever import holds
from flm_manager.forever.build import Build
from flm_manager.inspector import Action, Details
from flm_manager.library import Mod
from flm_manager.session import Session
from flm_manager.updates import Update
from flm_manager.widgets import Table, help_text, mark, open_url, restyle

ON, MOD, HOLDS, STATE = range(4)


class ModsPage(QWidget):
    install_requested = pyqtSignal(list)   # [Path]
    deploy_requested = pyqtSignal()
    purge_requested = pyqtSignal()
    updates_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    open_folder = pyqtSignal(Path)
    selected = pyqtSignal(object)          # Details, or None for the build itself

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session: Session | None = None
        self.build: Build | None = None
        self.newer: dict[str, Update] = {}
        self.clash: dict[str, dict[str, list[str]]] = {}
        self._filling = False
        self.setAcceptDrops(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._installed())
        self.stack.addWidget(self._downloads())
        outer.addWidget(self.stack)

    # -- building --

    def _installed(self) -> QWidget:
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 10)
        self.waiting = QFrame()
        mark(self.waiting, role="notice")
        line = QHBoxLayout(self.waiting)
        self.waiting_text = QLabel("")
        self.waiting_text.setWordWrap(True)
        show = mark(QPushButton("Look and install"), primary=True)
        show.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        line.addWidget(self.waiting_text, 1)
        line.addWidget(show)
        edge = QHBoxLayout()
        edge.setContentsMargins(12, 10, 12, 0)
        edge.addWidget(self.waiting)
        col.addLayout(edge)

        self.table = Table(["On", "Mod", "Holds", "In this build"], [44, 300, 150, 150], MOD, draggable=True)
        self.table.itemChanged.connect(self._toggled)
        self.table.currentItemChanged.connect(lambda *_: self._select())
        self.table.itemDoubleClicked.connect(lambda *_: self._open_page())
        self.table.reordered.connect(self._reordered)
        col.addWidget(self.table, 1)
        self.empty = help_text()
        self.empty.setContentsMargins(16, 20, 16, 0)
        col.addWidget(self.empty)
        self.notice = QLabel("")
        self.notice.setWordWrap(True)
        self.notice.setContentsMargins(16, 0, 16, 0)
        col.addWidget(self.notice)
        self.hint = help_text()
        self.hint.setContentsMargins(16, 0, 16, 0)
        col.addWidget(self.hint)

        row = QHBoxLayout()
        row.setContentsMargins(16, 4, 16, 0)
        more = QPushButton("Install…")
        more.setToolTip("Downloads in your mod folder, or an archive or folder from anywhere")
        more.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        up = QPushButton("Up")
        up.clicked.connect(lambda: self._move(-1))
        down = QPushButton("Down")
        down.clicked.connect(lambda: self._move(1))
        self.updates_button = QPushButton("Check for updates")
        self.updates_button.setToolTip("Asks Nexus whether a newer file replaced the ones you installed. Uses your API key.")
        self.updates_button.clicked.connect(self.updates_requested)
        self.purge_button = QPushButton("Purge")
        self.purge_button.setToolTip("Take every mod out of the game folder and put back what they replaced. The mods stay installed here.")
        self.purge_button.clicked.connect(self.purge_requested)
        self.deploy_button = mark(QPushButton("Deploy"), primary=True)
        self.deploy_button.setToolTip("Put the mods that are on into the game")
        self.deploy_button.clicked.connect(self.deploy_requested)
        for b in (more, up, down, self.updates_button):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.purge_button)
        row.addWidget(self.deploy_button)
        col.addLayout(row)
        return page

    def _downloads(self) -> QWidget:
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 10)
        self.folder_hint = help_text()
        self.folder_hint.setContentsMargins(16, 14, 16, 4)
        col.addWidget(self.folder_hint)
        self.available = Table(["", "Download", "Nexus id", ""], [36, 380, 90, 160], 1)
        col.addWidget(self.available, 1)
        row = QHBoxLayout()
        row.setContentsMargins(16, 4, 16, 0)
        back = QPushButton("Back")
        back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        refresh = QPushButton("Look again")
        refresh.clicked.connect(self.fill_available)
        archive = QPushButton("An archive…")
        archive.setToolTip("From anywhere: a mod as downloaded, zip, 7z or rar")
        archive.clicked.connect(self._pick)
        folder = QPushButton("A folder…")
        folder.setToolTip("From anywhere: a mod somebody already extracted")
        folder.clicked.connect(self._pick_folder)
        self.set_folder = QPushButton("Set your mod folder")
        self.set_folder.clicked.connect(self.settings_requested)
        self.install_ticked = mark(QPushButton("Install ticked"), primary=True)
        self.install_ticked.clicked.connect(self._install_ticked)
        for b in (back, refresh, archive, folder):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.set_folder)
        row.addWidget(self.install_ticked)
        col.addLayout(row)
        return page

    # -- filling --

    def show_build(self, s: Session | None, build: Build | None) -> None:
        """Shows a game's mods as one of its builds has them. build is None for the original."""
        if not s or not self.session or s.library.dir != self.session.library.dir:
            self.newer = {}
            self.stack.setCurrentIndex(0)
        self.session, self.build = s, build
        for b in (self.purge_button, self.deploy_button):
            b.setVisible(build is None)
        self.fill()
        self.fill_available()

    def show_updates(self, found: list[Update]) -> None:
        self.newer = {u.mod_id: u for u in found}
        self.fill()
        self._say(f"{len(found)} mods have a newer file on Nexus. Select one to see it; download it into your mod folder and install it to replace "
                  "the old one." if found else "No newer files on Nexus", "warn" if found else "good")

    def _say(self, text: str, status: str = "warn") -> None:
        self.notice.setText(text)
        self.notice.setVisible(bool(text))
        restyle(self.notice, status=status)

    def _holds(self, m: Mod) -> holds.Holds:
        assert self.session
        return holds.of_mod(self.session.library, m)

    def _state(self, m: Mod, deployed: set[str], winning: set[str]) -> tuple[str, str]:
        if self.build:
            return self._holds(m).in_forever, {"Used": "good", "Not used": ""}.get(self._holds(m).in_forever, "warn")
        if m.enabled and m.id not in winning and m.id not in deployed:
            return "All overwritten", ""
        if m.enabled:
            return ("In the game", "good") if m.id in deployed else ("Not deployed yet", "warn")
        return ("Off, still in the game", "warn") if m.id in deployed else ("Off", "")

    def fill(self) -> None:
        self._filling = True
        place = self.table.place()
        self.table.clear()
        s = self.session
        mods = s.library.mods if s else []
        if s:
            self.clash = deploy.conflicts(s.library, self.build.on() if self.build else None)
            in_game = deploy.deployed_owner(s.library)
            wanted = {rel: mod_id for rel, (_, mod_id, _) in deploy.winners(s.library).items()}
            deployed, winning = set(in_game.values()), set(wanted.values())
            for m in mods:
                h = self._holds(m)
                state, status = self._state(m, deployed, winning)
                item = self.table.add(["", m.name, h.text, state], m.id,
                                      self.build.is_on(m) and h.usable if self.build else m.enabled, not self.build or h.usable)
                if m.id in self.newer:
                    item.setText(MOD, f"{m.name}  (newer: {self.newer[m.id].newest or 'marked old'})")
                self._tint(item, STATE, status)
                self._tint(item, HOLDS, "soft")
            self._say("Changes not in the game yet. Press Deploy." if not self.build and wanted != in_game else "")
        self._filling = False
        self.empty.setVisible(not mods)
        self.empty.setText("No mods installed yet. Press Install… to add some, or drop archives here." if s else "Pick your game's folder on the Setup page first.")
        self.table.setVisible(bool(mods))
        self.hint.setText("Drag rows to change the order. Lower wins when two mods ship the same file. "
                          + ("The order is shared with the original; what is on is this build's own, and counts from its next start." if self.build else ""))
        self.hint.setVisible(bool(mods))
        self.table.go_back(place)
        self._select()

    def _tint(self, item: QTreeWidgetItem, column: int, status: str) -> None:
        c = theme.colours(self.session.settings.look if self.session else theme.DEFAULT)
        item.setForeground(column, QBrush(QColor(c[status or "muted"])))

    def fill_available(self) -> None:
        self.available.clear()
        s = self.session
        folder = s.settings.mod_folder(s.game.key) if s else None
        self.set_folder.setVisible(bool(s) and not folder)
        self.install_ticked.setVisible(bool(folder))
        self.waiting.hide()
        if not s:
            self.folder_hint.setText("")
            return
        if not folder:
            self.folder_hint.setText(f"Set the folder you keep your downloaded mods in, for example {s.game.mod_folder_example}, and they are listed here. "
                                     "Keep the archives as they came; no need to extract them.")
            return
        installed = {m.source.lower() for m in s.library.mods}
        count = 0
        entries = mod_folder.scan(folder)
        for e in entries:
            done = e.path.name.lower() in installed
            setup = bool(e.nexus_id) and components.step_for_download(s.game, e.nexus_id) is not None
            count += not done and not setup
            self.available.add(["", e.path.name + ("/" if e.is_folder else ""), str(e.nexus_id or ""),
                                "Installed" if done else "Used by Setup" if setup else ""], str(e.path), None if setup else False)
        self.folder_hint.setText(f"In {folder}. Tick what to install; zip, 7z, rar and extracted folders all work." if entries
                                 else f"Nothing in {folder} yet. Download mods from Nexus into it, then press Look again.")
        if count:
            self.waiting_text.setText(f"{count} download{'s' if count > 1 else ''} in your mod folder {'are' if count > 1 else 'is'} not installed yet")
            self.waiting.show()

    # -- the selected mod --

    def _select(self) -> None:
        if self._filling:
            return
        s, key = self.session, self.table.key()
        mod = s.library.get(key) if s and key else None
        self.selected.emit(self._details(mod) if mod else None)

    def _details(self, m: Mod) -> Details:
        s = self.session
        assert s
        h = self._holds(m)
        title = self.build.title if self.build else ""
        if not self.build:
            text = "" if m.enabled else "Off: Deploy leaves it out of the game."
        elif not h.usable:
            text = f"Only a DLL for the original engine. {title} never loads DLLs, so there is nothing in it to use."
        elif h.dlls:
            text = (f"{title} never loads DLLs. It reads the rest of this mod, which may or may not work without its DLL. "
                    "It is off until you try it.")
        else:
            text = "Both engines read it the same way."
        c = self.clash.get(m.id, {})
        parts = [f"{word} {len(c[key])} file{'s' if len(c[key]) > 1 else ''}" for word, key in (("Wins", "wins"), ("Loses", "loses")) if c.get(key)]
        rows: list = [("Version", m.version or "Not known"), ("Holds", h.text)]
        new = self.newer.get(m.id)
        if new:
            rows.append(("On Nexus", new.newest or "Marked as old", "warn"))
        if self.build:
            rows += [("In Original", "On" if m.enabled else "Off"),
                     (f"In {title}", "On" if self.build.is_on(m) and h.usable else "Off" if h.usable else "Not used")]
        rows += [("Conflicts", ", ".join(parts) or "None"), ("From", m.source or "Added by hand")]
        nexus_id = m.nexus_id
        actions = [Action("Open on Nexus", self._open_page)] if nexus_id else []
        actions += [Action("Open its files", lambda: self.open_folder.emit(s.library.path(m))),
                    Action("Remove this mod", self._remove, tip="Deletes the installed copy, for both builds. Your download stays.")]
        return Details(m.name, text, rows, actions)

    # -- actions --

    def _open_page(self) -> None:
        s, key = self.session, self.table.key()
        mod = s.library.get(key) if s and key else None
        if mod and mod.nexus_id:
            open_url(sources.nexus_files_page(s.game.nexus_game, mod.nexus_id))

    def _toggled(self, item: QTreeWidgetItem, column: int) -> None:
        if self._filling or column != ON or not self.session:
            return
        key, on = item.data(0, Qt.ItemDataRole.UserRole), item.checkState(ON) == Qt.CheckState.Checked
        if self.build:
            self.build.set_mod(key, on)
        else:
            self.session.library.set_enabled(key, on)
        # Not from here: filling deletes the row Qt is still telling us about
        QTimer.singleShot(0, self.fill)

    def _reordered(self) -> None:
        if not self.session:
            return
        self.session.library.reorder(self.table.keys())
        self._order_changed()

    def _move(self, delta: int) -> None:
        key = self.table.key()
        if key and self.session:
            self.session.library.move(key, delta)
            self._order_changed()

    def _order_changed(self) -> None:
        build = Build(self.session)
        if build.installed:
            build.write_lists()
        self.fill()

    def _remove(self) -> None:
        s, key = self.session, self.table.key()
        mod = s.library.get(key) if s and key else None
        if not mod:
            return
        text = f"Remove {mod.name}? The installed copy is deleted, for both builds. Your download stays where it is."
        if QMessageBox.question(self, "Remove mod", text) == QMessageBox.StandardButton.Yes:
            s.library.remove(mod.id)
            self._order_changed()

    def _install_ticked(self) -> None:
        paths = [Path(k) for k in self.available.checked()]
        if paths:
            self.stack.setCurrentIndex(0)
            self.install_requested.emit(paths)

    def _start(self) -> str:
        folder = self.session.settings.mod_folder(self.session.game.key) if self.session else None
        return str(folder or Path.home() / "Downloads")

    def _pick(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, "Install mod archives", self._start(), "Archives (" + " ".join(f"*{e}" for e in EXTENSIONS) + ")")
        if names:
            self.stack.setCurrentIndex(0)
            self.install_requested.emit([Path(n) for n in names])

    def _pick_folder(self) -> None:
        name = QFileDialog.getExistingDirectory(self, "Install an extracted mod folder", self._start())
        if name:
            self.stack.setCurrentIndex(0)
            self.install_requested.emit([Path(name)])

    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        paths = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(EXTENSIONS)]
        if paths:
            self.install_requested.emit(paths)
