"""The Mods page: the library in priority order, lowest first, so the last one wins a conflict.

Tick to enable, Up and Down to change who wins, then Deploy to put it all in
the game. Archives can be dropped on the list. Mods the base setup put in
(FOSE, fo3_linux) show here too and can be turned off like any other.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from flm_manager import deploy
from flm_manager.archives import EXTENSIONS
from flm_manager.session import Session


class ModsPage(QWidget):
    install_requested = pyqtSignal(list)   # [Path]
    deploy_requested = pyqtSignal()
    purge_requested = pyqtSignal()
    open_folder = pyqtSignal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session: Session | None = None
        self.setAcceptDrops(True)
        col = QVBoxLayout(self)
        hint = QLabel("Lower in the list wins when two mods ship the same file. Changes reach the game when you Deploy. "
                      "Drop archives here, or use Mod Manager Download on Nexus once the handler is set up in Settings.")
        hint.setWordWrap(True)
        hint.setProperty("role", "help")
        col.addWidget(hint)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Mod", "Version", "Source", "Conflicts"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(False)
        self.tree.itemChanged.connect(self._toggled)
        self.tree.setColumnWidth(0, 360)
        col.addWidget(self.tree, 1)
        self.notice = QLabel("")
        self.notice.setProperty("status", "warn")
        col.addWidget(self.notice)

        row = QHBoxLayout()
        add = QPushButton("Install archive…")
        add.clicked.connect(self._pick)
        up = QPushButton("Up")
        up.clicked.connect(lambda: self._move(-1))
        down = QPushButton("Down")
        down.clicked.connect(lambda: self._move(1))
        remove = QPushButton("Remove")
        remove.clicked.connect(self._remove)
        folder = QPushButton("Open its folder")
        folder.clicked.connect(self._open)
        purge = QPushButton("Purge")
        purge.setToolTip("Take every mod out of the game folder and put back what they replaced. The library is kept.")
        purge.clicked.connect(self.purge_requested)
        self.deploy_button = QPushButton("Deploy")
        self.deploy_button.setProperty("primary", True)
        self.deploy_button.clicked.connect(self.deploy_requested)
        for b in (add, up, down, remove, folder):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(purge)
        row.addWidget(self.deploy_button)
        col.addLayout(row)
        self._filling = False

    # -- filling --

    def show_session(self, s: Session | None) -> None:
        self.session = s
        self.fill()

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
            item = QTreeWidgetItem([m.name, m.version, m.source, ", ".join(text)])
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
        names, _ = QFileDialog.getOpenFileNames(self, "Install mod archives", str(Path.home() / "Downloads"),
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
        self.deploy_button.setEnabled(not busy)
