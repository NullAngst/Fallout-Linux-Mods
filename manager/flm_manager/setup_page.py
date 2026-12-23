"""The Setup page: which copy of the game, the base setup steps with a tick each, one Go button, and the recommended mods.

A step's explanation, its download and its Undo are in the right pane when it
is selected. A step that needs a Nexus download finds the archive in the mod
folder by itself (or in the library, when a Mod Manager Download landed
there); picking one by hand is there for the rest.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QEvent, QObject, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from flm_manager import components, recommended, theme
from flm_manager.archives import EXTENSIONS
from flm_manager.finder import Install
from flm_manager.games import Game
from flm_manager.inspector import Action, Details
from flm_manager.session import Session
from flm_manager.widgets import Table, help_text, mark, open_url

WORDS = {True: ("Done", "good"), False: ("To do", "warn"), None: ("Unknown", "muted")}


class SetupPage(QWidget):
    go = pyqtSignal(list)                 # [(step, archive or None)]
    undo_requested = pyqtSignal(object)   # step
    install_requested = pyqtSignal(list)  # [Path], recommended mods from the mod folder
    refresh_requested = pyqtSignal()
    find_requested = pyqtSignal()
    browse_requested = pyqtSignal()
    copy_picked = pyqtSignal(int)         # index in the list of copies
    selected = pyqtSignal(object)         # Details, or None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session: Session | None = None
        self.game: Game | None = None
        self.statuses: dict[str, components.Status] = {}
        self.archives: dict[str, Path] = {}      # step key -> its download
        self.ticks: dict[str, bool] = {}         # steps ticked or unticked by hand since the last Go
        self.ready: list[Path] = []
        self._filling = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 10)
        outer.setSpacing(0)

        pick = QHBoxLayout()
        pick.setContentsMargins(16, 12, 16, 8)
        self.copies = QComboBox()
        self.copies.setAccessibleName("Copy of the game")
        self.copies.setMinimumContentsLength(20)
        self.copies.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.copies.currentIndexChanged.connect(self.copy_picked)
        find = QPushButton("Find")
        find.setToolTip("Look again in Steam, Heroic, Lutris, Bottles and ~/Games")
        find.clicked.connect(self.find_requested)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self.browse_requested)
        pick.addWidget(self.copies, 1)
        pick.addWidget(find)
        pick.addWidget(browse)
        outer.addLayout(pick)
        self.intro = help_text()
        self.intro.setContentsMargins(16, 0, 16, 10)
        outer.addWidget(self.intro)

        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 0, 0, 0)
        self.steps = Table(["Run", "Step", "State"], [48, 260, 300], 2)
        self.steps.currentItemChanged.connect(lambda *_: self._select(self.steps))
        self.steps.itemChanged.connect(self._ticked)
        col.addWidget(self.steps)
        rec = QHBoxLayout()
        rec.setContentsMargins(16, 16, 16, 0)
        rec.addWidget(mark(QLabel("Recommended mods"), role="heading"))
        rec.addStretch(1)
        self.install_ready = QPushButton("")
        self.install_ready.clicked.connect(lambda: self.install_requested.emit(self.ready))
        rec.addWidget(self.install_ready)
        col.addLayout(rec)
        self.mods = Table(["Mod", "State"], [300, 160], 0)
        self.mods.setHeaderHidden(True)
        self.mods.currentItemChanged.connect(lambda *_: self._select(self.mods))
        self.mods.itemDoubleClicked.connect(lambda item, _c: self._open_mod(item.data(0, Qt.ItemDataRole.UserRole)))
        col.addWidget(self.mods)
        col.addStretch(1)
        # A click on a row that is already current changes nothing in Qt, but may come from the other list
        for t in (self.steps, self.mods):
            t.itemClicked.connect(lambda _i, _c, table=t: self._select(table))
            t.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            # Both lists are as tall as their rows, so the wheel is for the page around them
            t.viewport().installEventFilter(self)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(body)
        outer.addWidget(self.scroll, 1)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(16, 8, 16, 0)
        again = QPushButton("Check again")
        again.clicked.connect(self.refresh_requested)
        self.go_button = mark(QPushButton("Go"), primary=True)
        self.go_button.setMinimumWidth(120)
        self.go_button.setToolTip("Runs the ticked steps, top to bottom")
        self.go_button.clicked.connect(lambda: self.go.emit(self.picked()))
        buttons.addWidget(again)
        buttons.addStretch(1)
        buttons.addWidget(self.go_button)
        outer.addLayout(buttons)

    def eventFilter(self, watched: QObject, e: QEvent) -> bool:
        if e.type() == QEvent.Type.Wheel:
            self.scroll.wheelEvent(e)
            return True
        return super().eventFilter(watched, e)

    # -- filling --

    def show_copies(self, installs: list[Install], index: int) -> None:
        self.copies.blockSignals(True)
        self.copies.clear()
        for inst in installs:
            self.copies.addItem(f"{inst.game}   ({inst.store_name})")
        self.copies.setCurrentIndex(index)
        self.copies.setEnabled(bool(installs))
        self.copies.blockSignals(False)

    def show_session(self, game: Game, s: Session | None, statuses: dict[str, components.Status]) -> None:
        if not s or not self.session or s.game_dir != self.session.game_dir:
            self.archives = {}
            self.ticks = {}
        self.game, self.session, self.statuses = game, s, statuses
        self.intro.setText(
            f"The base every other mod builds on: a patched, stable {game.title}. Steps already done are unticked. "
            "Set your mod folder on the Settings page and downloads are found by themselves; keep them as they came, no need to extract."
            if s else f"{game.title} was not found in Steam, Heroic, Lutris, Bottles or ~/Games. Press Browse and pick its folder, the one with {game.exe}.")
        self._filling = True
        keep = self.steps.key()
        self.steps.clear()
        steps = components.steps_for(game)
        for step in steps:
            st = statuses.get(step.key, components.Status(None, ""))
            word, colour = WORDS[st.done]
            if s and step.nexus_id and not (step.key in self.archives and self.archives[step.key].exists()):
                found = step.find_archive(s)
                self.archives.pop(step.key, None)
                if found:
                    self.archives[step.key] = found
            waiting = st.done is False and step.nexus_id and not step.archive_optional and step.key not in self.archives
            text = f"{word}: {st.text}" if st.text else word
            item = self.steps.add(["", step.title, f"{text}. Needs its download" if waiting else text], step.key,
                                  self.ticks.get(step.key, step.default and st.done is not True), bool(s))
            item.setForeground(2, QBrush(QColor(self._colour(colour))))
            item.setToolTip(2, st.text)
        self.steps.select(keep)
        self._fill_recommended()
        for t in (self.steps, self.mods):
            t.setFixedHeight(self._height(t))
        self._filling = False
        self.go_button.setEnabled(bool(s))
        self._select(self.steps)

    def _colour(self, name: str) -> str:
        return theme.colours(self.session.settings.look if self.session else theme.DEFAULT)[name]

    @staticmethod
    def _height(t: Table) -> int:
        rows = sum(t.sizeHintForRow(i) for i in range(t.topLevelItemCount()))
        return rows + (0 if t.isHeaderHidden() else t.header().sizeHint().height()) + 2

    def _fill_recommended(self) -> None:
        self.mods.clear()
        s = self.session
        self.ready = recommended.ready(s) if s else []
        self.install_ready.setText(f"Install the {len(self.ready)} in your mod folder" if self.ready else "None waiting in your mod folder")
        self.install_ready.setEnabled(bool(self.ready))
        assert self.game
        for rec in recommended.for_game(self.game.key):
            state = ("Installed" if rec.installed(s) else "In your mod folder" if rec.downloads(s) else "") if s else ""
            item = self.mods.add([rec.title, state], rec.title)
            item.setForeground(1, QBrush(QColor(self._colour("good"))))

    # -- the right pane --

    def _select(self, table: Table) -> None:
        if self._filling:
            return
        other = self.mods if table is self.steps else self.steps
        other.blockSignals(True)
        other.setCurrentItem(None)
        other.blockSignals(False)
        key = table.key()
        if not key or not self.game:
            self.selected.emit(None)
        elif table is self.steps:
            self.selected.emit(self._step_details(components.by_key(self.game, key)))
        else:
            self.selected.emit(self._mod_details(key))

    def _step_details(self, step: components.Step) -> Details:
        s = self.session
        st = self.statuses.get(step.key, components.Status(None, "Pick your game's folder first"))
        word, colour = WORDS[st.done]
        rows: list = [("State", word, colour) if colour != "muted" else ("State", word)]
        if st.text:
            rows.append(("Found", st.text))
        actions: list[Action] = []
        if step.nexus_id:
            arc = self.archives.get(step.key)
            rows.append(("Download", arc.name + ("/" if arc.is_dir() else "") if arc
                         else "None. This step can do without" if step.archive_optional else "Not in your mod folder yet"))
            actions += [Action("Open the Nexus page", lambda: open_url(step.page(s)), bool(s)),
                        *(Action(text, lambda u=url: open_url(u)) for text, url in step.also),
                        Action("Pick the download…", lambda: self._pick(step), bool(s),
                               "The file as downloaded. For a folder you extracted, pick any file inside it.")]
        if s and step.undo and step.can_undo(s):
            actions.append(Action("Undo", lambda: self.undo_requested.emit(step), tip=step.undo_about))
        return Details(step.title, step.about, rows, actions)

    def _mod_details(self, title: str) -> Details:
        assert self.game
        rec = next(r for r in recommended.for_game(self.game.key) if r.title == title)
        s = self.session
        rows: list = []
        if s:
            files = rec.downloads(s)
            rows.append(("State", "Installed", "good") if rec.installed(s) else ("State", "In your mod folder", "good") if files else ("State", "Not installed"))
            rows += [("Download", p.name) for p in files]
        actions = [Action("Open on Nexus", lambda: self._open_mod(title))]
        if s and rec.downloads(s) and not rec.installed(s):
            actions.insert(0, Action("Install it", lambda: self.install_requested.emit(rec.downloads(s))))
        return Details(title, rec.why, rows, actions)

    def _open_mod(self, title: str) -> None:
        assert self.game
        rec = next(r for r in recommended.for_game(self.game.key) if r.title == title)
        open_url(rec.url(self.game.nexus_game))

    # -- what Go runs --

    def _ticked(self, item, column: int) -> None:
        if not self._filling and column == 0:
            self.ticks[item.data(0, Qt.ItemDataRole.UserRole)] = item.checkState(0) == Qt.CheckState.Checked

    def picked(self) -> list[tuple[components.Step, Path | None]]:
        assert self.game
        ticked = set(self.steps.checked())
        return [(st, self.archives.get(st.key)) for st in components.steps_for(self.game) if st.key in ticked]

    def _pick(self, step: components.Step) -> None:
        start = self.session.settings.mod_folder(self.session.game.key) if self.session else None
        name, _ = QFileDialog.getOpenFileName(self, f"Pick the {step.title} download", str(start or Path.home() / "Downloads"),
                                              "Archives (" + " ".join(f"*{e}" for e in EXTENSIONS) + ");;Any file in an extracted folder (*)")
        if not name:
            return
        path = Path(name)
        # A file picked inside an extracted folder stands for the folder
        self.archives[step.key] = path if path.name.lower().endswith(EXTENSIONS) else path.parent
        assert self.game
        self.show_session(self.game, self.session, self.statuses)
