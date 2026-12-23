"""The Setup page: the base setup steps with a checkbox each, and one Go button.

Steps that need a Nexus download show where to get it and a button to pick
the archive (or it is picked up from the mod folder, or the library when a
Mod Manager Download landed there). Steps that can be taken back have an Undo
button once done. Under them, the recommended mods, with a button to install
the ones already downloaded. The steps are the current game's.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from flm_manager import components, recommended
from flm_manager.archives import EXTENSIONS
from flm_manager.games import Game
from flm_manager.session import Session


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


class StepRow(QFrame):
    undo_requested = pyqtSignal(object)   # the step

    def __init__(self, step: components.Step, parent=None):
        super().__init__(parent)
        self.step = step
        self.archive: Path | None = None
        self.session: Session | None = None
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
        grid.addWidget(about, 1, 0)
        self.undo = QPushButton("Undo")
        self.undo.setToolTip(step.undo_about)
        self.undo.clicked.connect(lambda: self.undo_requested.emit(self.step))
        self.undo.hide()
        grid.addWidget(self.undo, 1, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        if step.nexus_id:
            row = QHBoxLayout()
            page = QPushButton("Open the Nexus page")
            page.clicked.connect(lambda: self.session and open_url(step.page(self.session)))
            pick = QPushButton("Pick the archive…")
            pick.clicked.connect(self.pick)
            pick.setToolTip("The file as downloaded. An already extracted folder works too: pick any file inside it.")
            self.archive_label = QLabel("No archive picked")
            self.archive_label.setProperty("role", "help")
            row.addWidget(page)
            for label, address in step.also:
                extra = QPushButton(label)
                extra.clicked.connect(lambda _c, u=address: open_url(u))
                row.addWidget(extra)
            row.addWidget(pick)
            row.addWidget(self.archive_label, 1)
            grid.addLayout(row, 2, 0, 1, 2)
        grid.setColumnStretch(0, 1)

    def pick(self) -> None:
        start = self.session.settings.mod_folder(self.session.game.key) if self.session else None
        name, _ = QFileDialog.getOpenFileName(self, f"Pick the {self.step.title} archive", str(start or Path.home() / "Downloads"),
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

    def show_session(self, s: Session | None) -> None:
        if s is None or self.session is None or s.game_dir != self.session.game_dir:
            self.set_archive(None)
        self.session = s
        self.undo.setVisible(bool(s and self.step.undo and self.step.can_undo(s)))
        if s and self.step.nexus_id and (not self.archive or not self.archive.exists()):
            self.set_archive(self.step.find_archive(s))

    def show_status(self, st: components.Status) -> None:
        mark = {True: ("Done", "good"), False: ("To do", "warn"), None: ("Unknown", "")}[st.done]
        self.status.setText(f"{mark[0]}: {st.text}")
        self.status.setProperty("status", mark[1])
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        if st.done and not self.step.optional:
            self.check.setChecked(False)


class SetupPage(QWidget):
    go = pyqtSignal(list)                 # [(step, archive or None)]
    undo_requested = pyqtSignal(object)   # step
    install_requested = pyqtSignal(list)  # [Path], recommended mods from the mod folder
    refresh_requested = pyqtSignal()

    def __init__(self, game: Game, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        self.intro = QLabel("")
        self.intro.setWordWrap(True)
        outer.addWidget(self.intro)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.col = QVBoxLayout(body)
        self.rows: list[StepRow] = []

        self.rec_box = QGroupBox("Recommended mods")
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
        self.show_game(game)

    def show_game(self, game: Game) -> None:
        """Lists another game's steps."""
        for r in self.rows:
            # Hidden first: deletion waits for the event loop, and until then it would be drawn over the new rows
            r.hide()
            self.col.removeWidget(r)
            r.deleteLater()
        self.rows = [StepRow(step) for step in components.steps_for(game)]
        for i, r in enumerate(self.rows):
            r.undo_requested.connect(self.undo_requested)
            self.col.insertWidget(i, r)
        self.intro.setText(f"The base every other mod builds on: a patched, stable, up to date {game.title}. Steps already done "
                           "are unticked; tick one to run it again. Downloads stay as they came (zip, 7z or rar), no need to "
                           "extract them. Set your mod folder on the Settings page and the archives below are found by themselves.")

    def _go(self) -> None:
        self.go.emit([(r.step, r.archive) for r in self.rows if r.check.isChecked()])

    def show_session(self, s: Session | None, statuses: dict[str, components.Status]) -> None:
        for r in self.rows:
            r.show_session(s)
            if r.step.key in statuses:
                r.show_status(statuses[r.step.key])
        while self.rec_layout.count():
            item = self.rec_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        if not s:
            return
        ready = recommended.ready(s)
        top = QWidget()
        bar = QHBoxLayout(top)
        bar.setContentsMargins(0, 0, 0, 4)
        hint = QLabel("Download the ones you want into your mod folder, then install them here or on the Mods page.")
        hint.setProperty("role", "help")
        hint.setWordWrap(True)
        bar.addWidget(hint, 1)
        self.install_ready = QPushButton(f"Install the {len(ready)} in your mod folder" if ready else "None waiting in your mod folder")
        self.install_ready.setEnabled(bool(ready) and self.go_button.isEnabled())
        self.install_ready.clicked.connect(lambda: self.install_requested.emit(ready))
        bar.addWidget(self.install_ready)
        self.rec_layout.addWidget(top)
        for rec in recommended.for_game(s.game.key):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 2, 0, 2)
            text = QLabel(f"<b>{rec.title}</b><br>{rec.why}")
            text.setWordWrap(True)
            h.addWidget(text, 1)
            state = QLabel("Installed" if rec.installed(s) else "In your mod folder" if rec.downloads(s) else "")
            state.setProperty("status", "good")
            h.addWidget(state)
            b = QPushButton("Open on Nexus")
            b.clicked.connect(lambda _c, u=rec.url(s.game.nexus_game): open_url(u))
            h.addWidget(b)
            self.rec_layout.addWidget(row)

    def set_busy(self, busy: bool) -> None:
        self.go_button.setEnabled(not busy)
        for r in self.rows:
            r.undo.setEnabled(not busy)
        if busy and self.rec_layout.count() and self.rec_layout.itemAt(0).widget():
            self.rec_layout.itemAt(0).widget().setEnabled(False)
