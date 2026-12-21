"""The Setup page: the base setup steps with a checkbox each, and one Go button.

Steps that need a Nexus download show where to get it and a button to pick
the archive (or it is picked up from the library's downloads folder when a
Mod Manager Download landed there). Under them, the recommended mods.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from flm_manager import components, recommended, sources
from flm_manager.archives import EXTENSIONS
from flm_manager.games import exists_ci
from flm_manager.session import Session


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


class StepRow(QFrame):
    def __init__(self, step: components.Step, parent=None):
        super().__init__(parent)
        self.step = step
        self.archive: Path | None = None
        self.setObjectName("card")
        grid = QGridLayout(self)
        self.check = QCheckBox(step.title)
        self.check.setChecked(step.default)
        f = self.check.font()
        f.setBold(True)
        self.check.setFont(f)
        grid.addWidget(self.check, 0, 0)
        self.status = QLabel("…")
        grid.addWidget(self.status, 0, 1)
        about = QLabel(step.about)
        about.setWordWrap(True)
        about.setProperty("role", "help")
        grid.addWidget(about, 1, 0, 1, 2)
        if step.nexus_id:
            row = QHBoxLayout()
            page = QPushButton("Open the Nexus page")
            page.clicked.connect(lambda: open_url(sources.nexus_files_page(sources.NEXUS_GAME_FO3, step.nexus_id)))
            pick = QPushButton("Pick the archive…")
            pick.clicked.connect(self.pick)
            pick.setToolTip("The file as downloaded. An already extracted folder works too: pick any file inside it.")
            self.archive_label = QLabel("No archive picked")
            self.archive_label.setProperty("role", "help")
            row.addWidget(page)
            row.addWidget(pick)
            row.addWidget(self.archive_label, 1)
            grid.addLayout(row, 2, 0, 1, 2)
        grid.setColumnStretch(0, 1)

    def pick(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, f"Pick the {self.step.title} archive", str(Path.home() / "Downloads"),
                                              "Archives (" + " ".join(f"*{e}" for e in EXTENSIONS) + ");;Any file in an extracted folder (*)")
        if not name:
            return
        path = Path(name)
        # A file picked inside an extracted folder stands for the folder
        if not path.name.lower().endswith(EXTENSIONS):
            path = path.parent
        self.set_archive(path)

    def set_archive(self, path: Path | None) -> None:
        self.archive = path
        if self.step.nexus_id:
            self.archive_label.setText((path.name + ("/" if path.is_dir() else "")) if path else "No archive picked: set your mod folder in Settings, or pick it")

    def show_status(self, st: components.Status) -> None:
        mark = {True: ("Done", "good"), False: ("To do", "warn"), None: ("Unknown", "")}[st.done]
        self.status.setText(f"{mark[0]}: {st.text}")
        self.status.setProperty("status", mark[1])
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        if st.done and not self.step.optional:
            self.check.setChecked(False)


class SetupPage(QWidget):
    go = pyqtSignal(list)          # [(step, archive or None)]
    refresh_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        intro = QLabel("The base every other mod builds on: a patched, stable, up to date Fallout 3. Steps already done are "
                       "unticked; tick one to run it again. Downloads stay as they came (zip, 7z or rar), no need to extract "
                       "them. Set your mod folder on the Settings page and the archives below are found by themselves.")
        intro.setWordWrap(True)
        outer.addWidget(intro)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.col = QVBoxLayout(body)
        self.rows = [StepRow(step) for step in components.STEPS]
        for r in self.rows:
            self.col.addWidget(r)

        self.rec_box = QGroupBox("Recommended mods (download from Nexus, then install them on the Mods page)")
        self.rec_layout = QVBoxLayout(self.rec_box)
        self.col.addWidget(self.rec_box)
        self.col.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        refresh = QPushButton("Check again")
        refresh.clicked.connect(self.refresh_requested)
        self.go_button = QPushButton("Go")
        self.go_button.setProperty("primary", True)
        self.go_button.setMinimumWidth(140)
        self.go_button.clicked.connect(self._go)
        buttons.addWidget(refresh)
        buttons.addStretch(1)
        buttons.addWidget(self.go_button)
        outer.addLayout(buttons)

    def _go(self) -> None:
        self.go.emit([(r.step, r.archive) for r in self.rows if r.check.isChecked()])

    def show_session(self, s: Session | None, statuses: dict[str, components.Status]) -> None:
        for r in self.rows:
            if r.step.key in statuses:
                r.show_status(statuses[r.step.key])
            if s and r.step.nexus_id and (not r.archive or not r.archive.exists()):
                r.set_archive(r.step.find_archive(s))
        while self.rec_layout.count():
            item = self.rec_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not s:
            return
        for rec in recommended.for_game(s.game.key):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 2, 0, 2)
            text = QLabel(f"<b>{rec.title}</b><br>{rec.why}")
            text.setWordWrap(True)
            h.addWidget(text, 1)
            installed = bool(rec.plugin_or_file) and exists_ci(s.game_dir, rec.plugin_or_file)
            state = QLabel("Installed" if installed else "")
            state.setProperty("status", "good")
            h.addWidget(state)
            b = QPushButton("Open on Nexus")
            b.clicked.connect(lambda _c, u=rec.url(s.game.nexus_game): open_url(u))
            h.addWidget(b)
            self.rec_layout.addWidget(row)

    def set_busy(self, busy: bool) -> None:
        self.go_button.setEnabled(not busy)
