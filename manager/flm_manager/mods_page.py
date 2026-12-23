"""The Mods page: your mod folder on top, the installed mods underneath.

Your mod folder (set on the Settings page) is where the archives you
downloaded are kept, as they came: zip, 7z or rar, no need to extract. Tick
the ones to install and press Install ticked. Folders someone already
extracted are listed and install the same way.

Installed mods are in priority order, lowest first, so the last one wins a
conflict. Tick to enable, Up and Down to change who wins, then Deploy to put
it all in the game. Mods the base setup put in (FOSE, fo3_linux) show here
too and can be turned off like any other.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QSplitter, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from flm_manager import components, deploy, mod_folder, sources
from flm_manager.archives import EXTENSIONS
from flm_manager.session import Session
from flm_manager.setup_page import open_url
from flm_manager.updates import Update


class ModsPage(QWidget):
    install_requested = pyqtSignal(list)   # [Path]
    deploy_requested = pyqtSignal()
    purge_requested = pyqtSignal()
    updates_requested = pyqtSignal()
    open_folder = pyqtSignal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session: Session | None = None
        self.newer: dict[str, Update] = {}
        self.setAcceptDrops(True)
        outer = QVBoxLayout(self)
        split = QSplitter(Qt.Orientation.Vertical)

        # Your mod folder
        self.folder_box = QGroupBox("Your mod folder")
        fcol = QVBoxLayout(self.folder_box)
        self.folder_hint = QLabel("")
        self.folder_hint.setWordWrap(True)
        self.folder_hint.setProperty("role", "help")
        fcol.addWidget(self.folder_hint)
        self.available = QTreeWidget()
        self.available.setHeaderLabels(["Download", "Nexus id", "Installed"])
        self.available.setRootIsDecorated(False)
        self.available.setColumnWidth(0, 460)
        self.available.setMinimumHeight(140)
        fcol.addWidget(self.available, 1)
        frow = QHBoxLayout()
        self.install_ticked = QPushButton("Install ticked")
        self.install_ticked.setProperty("primary", True)
        self.install_ticked.clicked.connect(self._install_ticked)
        open_mods = QPushButton("Open mod folder")
        open_mods.clicked.connect(self._open_mod_folder)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.fill_available)
        frow.addWidget(open_mods)
        frow.addWidget(refresh)
        frow.addStretch(1)
        frow.addWidget(self.install_ticked)
        fcol.addLayout(frow)
        split.addWidget(self.folder_box)

        # Installed mods
        box = QGroupBox("Installed mods (lower in the list wins when two ship the same file)")
        col = QVBoxLayout(box)
        hint = QLabel("Changes reach the game when you Deploy. Archives can also be dropped here, or come from "
                      "Mod Manager Download on Nexus once the handler is set up in Settings.")
        hint.setWordWrap(True)
        hint.setProperty("role", "help")
        col.addWidget(hint)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Mod", "Version", "Source", "Conflicts"])
        self.tree.setRootIsDecorated(False)
        self.tree.itemChanged.connect(self._toggled)
        self.tree.setColumnWidth(0, 360)
        self.tree.setColumnWidth(1, 170)
        self.tree.itemDoubleClicked.connect(self._open_page)
        col.addWidget(self.tree, 1)
        self.notice = QLabel("")
        self.notice.setProperty("status", "warn")
        col.addWidget(self.notice)

        row = QHBoxLayout()
        add = QPushButton("Install archive…")
        add.setToolTip("A mod archive as downloaded: zip, 7z or rar")
        add.clicked.connect(self._pick)
        add_folder = QPushButton("Install folder…")
        add_folder.setToolTip("A mod that was already extracted")
        add_folder.clicked.connect(self._pick_folder)
        up = QPushButton("Up")
        up.clicked.connect(lambda: self._move(-1))
        down = QPushButton("Down")
        down.clicked.connect(lambda: self._move(1))
        remove = QPushButton("Remove")
        remove.clicked.connect(self._remove)
        folder = QPushButton("Open its files")
        folder.setToolTip("The installed copy of the selected mod, in the library")
        folder.clicked.connect(self._open)
        library = QPushButton("Open library")
        library.setToolTip("Where FLM-Manager keeps the installed copies. A mod folder copied into mods/ here shows up in the list, turned off.")
        library.clicked.connect(self._open_library)
        self.updates_button = QPushButton("Check for updates")
        self.updates_button.setToolTip("Asks Nexus whether a newer file replaced the ones you installed. Uses your API key. Double-click a mod to open its page.")
        self.updates_button.clicked.connect(self.updates_requested)
        purge = QPushButton("Purge")
        purge.setToolTip("Take every mod out of the game folder and put back what they replaced. The library is kept.")
        purge.clicked.connect(self.purge_requested)
        self.deploy_button = QPushButton("Deploy")
        self.deploy_button.setProperty("primary", True)
        self.deploy_button.clicked.connect(self.deploy_requested)
        for b in (add, add_folder, folder, library):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.updates_button)
        col.addLayout(row)
        row = QHBoxLayout()
        for b in (up, down, remove):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(purge)
        row.addWidget(self.deploy_button)
        col.addLayout(row)
        split.addWidget(box)
        split.setChildrenCollapsible(False)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        split.setSizes([360, 360])
        outer.addWidget(split)
        self._filling = False

    # -- filling --

    def show_session(self, s: Session | None) -> None:
        if not s or not self.session or s.library.dir != self.session.library.dir:
            self.newer = {}
        self.session = s
        self.fill()
        self.fill_available()

    def show_updates(self, found: list[Update]) -> None:
        self.newer = {u.mod_id: u for u in found}
        self.fill()
        self.notice.setText(f"{len(found)} mod(s) have a newer file on Nexus: double-click one to open its page, download it "
                            "into your mod folder, and install it to replace the old one" if found else "No newer files on Nexus")

    def _open_page(self, item: QTreeWidgetItem, _column: int) -> None:
        mod = self.session.library.get(item.data(0, Qt.ItemDataRole.UserRole)) if self.session else None
        if mod and mod.nexus_id:
            open_url(sources.nexus_files_page(self.session.game.nexus_game, mod.nexus_id))

    def _mod_folder(self) -> Path | None:
        return self.session.settings.mod_folder(self.session.game.key) if self.session else None

    def fill_available(self) -> None:
        self.available.clear()
        folder = self._mod_folder()
        if not self.session:
            self.folder_hint.setText("")
            return
        if not folder:
            self.folder_box.setTitle("Your mod folder")
            self.folder_hint.setText("Set the folder you keep your downloaded mods in on the Settings page, for example "
                                     f"{self.session.game.mod_folder_example}. Keep the archives as downloaded; no need to extract them.")
            return
        self.folder_box.setTitle(f"Your mod folder: {folder}")
        entries = mod_folder.scan(folder)
        self.folder_hint.setText("Archives as downloaded (zip, 7z, rar) and already extracted folders. Tick and Install. "
                                 f"The base setup's own downloads (patchers, {self.session.game.se_name}) are used from the Setup page."
                                 if entries else "Nothing here yet. Download mods from Nexus into this folder, then press Refresh.")
        installed = {m.source.lower() for m in self.session.library.mods}
        for e in entries:
            done = e.path.name.lower() in installed
            setup = bool(e.nexus_id) and components.step_for_download(self.session.game, e.nexus_id) is not None
            item = QTreeWidgetItem([e.path.name + ("/" if e.is_folder else ""), str(e.nexus_id or ""),
                                    "yes" if done else ("Setup page" if setup else "")])
            item.setData(0, Qt.ItemDataRole.UserRole, str(e.path))
            if not setup:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(0, Qt.CheckState.Unchecked)
            self.available.addTopLevelItem(item)

    def _install_ticked(self) -> None:
        paths = []
        for i in range(self.available.topLevelItemCount()):
            item = self.available.topLevelItem(i)
            if item.checkState(0) == Qt.CheckState.Checked:
                paths.append(Path(item.data(0, Qt.ItemDataRole.UserRole)))
        if paths:
            self.install_requested.emit(paths)

    def _open_mod_folder(self) -> None:
        folder = self._mod_folder()
        if folder and folder.is_dir():
            self.open_folder.emit(folder)
        else:
            QMessageBox.information(self, "No mod folder", "Set your mod folder on the Settings page first.")

    def _open_library(self) -> None:
        if self.session:
            self.open_folder.emit(self.session.library.mods_dir)

    def _pick_folder(self) -> None:
        start = str(self._mod_folder() or Path.home())
        name = QFileDialog.getExistingDirectory(self, "Install an extracted mod folder", start)
        if name:
            self.install_requested.emit([Path(name)])

    def fill(self) -> None:
        self._filling = True
        selected = self._selected_id()
        self.tree.clear()
        if not self.session:
            self._filling = False
            return
        lib = self.session.library
        clash = deploy.conflicts(lib)
        owners = deploy.deployed_owner(lib)
        deployed_mods = set(owners.values())
        for m in lib.mods:
            c = clash.get(m.id, {})
            text = []
            if c.get("wins"):
                text.append(f"wins {len(c['wins'])}")
            if c.get("loses"):
                text.append(f"loses {len(c['loses'])}")
            newer = self.newer.get(m.id)
            version = m.version if not newer else f"{m.version} -> {newer.newest or 'old version'}".strip()
            item = QTreeWidgetItem([m.name, version, m.source, ", ".join(text)])
            item.setData(0, Qt.ItemDataRole.UserRole, m.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked if m.enabled else Qt.CheckState.Unchecked)
            if c:
                item.setToolTip(3, "\n".join(["Wins:"] + c.get("wins", [])[:20] + ["", "Loses:"] + c.get("loses", [])[:20]))
            self.tree.addTopLevelItem(item)
            if m.id == selected:
                self.tree.setCurrentItem(item)
        undeployed = any(m.enabled and m.id not in deployed_mods for m in lib.mods) or any(
            not m.enabled and m.id in deployed_mods for m in lib.mods)
        self.notice.setText("Changes not deployed yet" if undeployed else "")
        self._filling = False

    # -- actions --

    def _selected_id(self) -> str | None:
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def _toggled(self, item: QTreeWidgetItem, column: int) -> None:
        if self._filling or column != 0 or not self.session:
            return
        self.session.library.set_enabled(item.data(0, Qt.ItemDataRole.UserRole), item.checkState(0) == Qt.CheckState.Checked)
        self.notice.setText("Changes not deployed yet")

    def _move(self, delta: int) -> None:
        mod_id = self._selected_id()
        if mod_id and self.session:
            self.session.library.move(mod_id, delta)
            self.fill()
            self.notice.setText("Changes not deployed yet")

    def _remove(self) -> None:
        mod_id = self._selected_id()
        if not mod_id or not self.session:
            return
        if QMessageBox.question(self, "Remove mod", f"Remove {mod_id} from the library? Deploy afterwards to take it out of the game.") \
                == QMessageBox.StandardButton.Yes:
            self.session.library.remove(mod_id)
            self.fill()

    def _open(self) -> None:
        mod_id = self._selected_id()
        if mod_id and self.session:
            self.open_folder.emit(self.session.library.mods_dir / mod_id)

    def _pick(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, "Install mod archives", str(self._mod_folder() or Path.home() / "Downloads"),
                                                "Archives (" + " ".join(f"*{e}" for e in EXTENSIONS) + ")")
        if names:
            self.install_requested.emit([Path(n) for n in names])

    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        paths = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(EXTENSIONS)]
        if paths:
            self.install_requested.emit(paths)

    def set_busy(self, busy: bool) -> None:
        for b in (self.deploy_button, self.install_ticked, self.updates_button):
            b.setEnabled(not busy)
