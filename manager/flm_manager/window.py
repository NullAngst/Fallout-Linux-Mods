"""The window, in three panes: the builds on the left, the open one in the middle, details of what is selected on the right.

    Original        Mods, Load order, Setup, Game settings
    NVForever, F3Forever
                    Mods, Load order, Build; only Build until it is installed

The log runs along the bottom. One job runs at a time, off this thread, and
the panes are locked while it does.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PyQt6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer
from PyQt6.QtGui import QCloseEvent, QIcon
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPlainTextEdit, QSplitter, QStackedWidget, QTabBar,
    QVBoxLayout, QWidget,
)

from flm_manager import build_states, finder, games, install_job, launch, nexus, nxm_job, pe_info, sources, theme, updates
from flm_manager.appimage_env import clean_environment
from flm_manager.build_states import FOREVER, ORIGINAL, SHORT
from flm_manager.builds_nav import BuildsNav
from flm_manager.components import Status, Step
from flm_manager.config_page import ConfigPage
from flm_manager.forever import releases
from flm_manager.forever.build import Build
from flm_manager.forever.project import for_game
from flm_manager.forever_jobs import ForeverJobs
from flm_manager.forever_page import ForeverPage
from flm_manager.games import FALLOUT3, GAMES, Game, resource
from flm_manager.inspector import Action, Details, Inspector
from flm_manager.instance import Listener
from flm_manager.mods_page import ModsPage
from flm_manager.plugins_page import PluginsPage
from flm_manager.session import Session
from flm_manager.settings import Settings
from flm_manager.settings_page import SettingsPage
from flm_manager.setup_page import SetupPage
from flm_manager.widgets import mark, open_url
from flm_manager.worker import Worker


def open_path(path: Path) -> None:
    """Opens a folder or file with the desktop's own program, outside the AppImage's libraries."""
    opener = shutil.which("xdg-open")
    if not opener:
        return
    qenv = QProcessEnvironment()
    for k, v in clean_environment().items():
        qenv.insert(k, v)
    p = QProcess()
    p.setProgram(opener)
    p.setArguments([str(path)])
    p.setProcessEnvironment(qenv)
    p.startDetached()


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.game = next((g for g in GAMES if g.key == settings.game), FALLOUT3)
        self.build_name = settings.build if settings.build in (ORIGINAL, FOREVER) else ORIGINAL
        self.installs: dict[str, list[finder.Install]] = {g.key: [] for g in GAMES}
        self.sessions: dict[str, Session | None] = {g.key: None for g in GAMES}
        self.builds: dict[str, Build | None] = {g.key: None for g in GAMES}
        self.statuses: dict[str, dict[str, Status]] = {g.key: {} for g in GAMES}
        self.details: dict[QWidget, Details | None] = {}
        self.last_page: dict[tuple[str, str], QWidget] = {}
        self.in_settings = False
        self.pending: list[Path] = []
        self.worker = Worker(self)
        self.setWindowTitle("FLM-Manager")
        icon = resource("manager/flm-manager.png")
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))
        self._build_panes()
        self.forever_jobs = ForeverJobs(self)
        self._connect()
        self.listener = Listener(self)
        self.listener.received.connect(self.handle_message)
        QTimer.singleShot(0, self.find_everything)

    # -- building --

    def _build_panes(self) -> None:
        self.nav = BuildsNav()
        self.inspector = Inspector()
        middle = QWidget()
        col = QVBoxLayout(middle)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        bar = QWidget()
        bar.setObjectName("bar")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bar.setFixedHeight(44)       # the same with the tabs hidden, on the Settings page
        line = QHBoxLayout(bar)
        line.setContentsMargins(16, 0, 16, 0)
        self.title = mark(QLabel(""), role="title")
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        # The selected tab is bold and so a little wider, but Qt keeps the width it gave the
        # whole row before. A pixel short was enough for scroll arrows on top of the last tab.
        self.tabs.setUsesScrollButtons(False)
        self.tabs.currentChanged.connect(lambda _i: self.tabs.updateGeometry())
        self.tabs.currentChanged.connect(self._tab_changed)
        self.working = mark(QLabel(""), role="small")
        line.addWidget(self.title)
        line.addSpacing(12)
        line.addWidget(self.tabs)
        line.addStretch(1)
        line.addWidget(self.working)
        col.addWidget(bar)

        self.output = QPlainTextEdit()
        self.output.setObjectName("log")
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(5000)
        self.setup_page = SetupPage()
        self.mods_page = ModsPage()
        self.plugins_page = PluginsPage(self.log)
        self.config_page = ConfigPage(self.log)
        self.forever_page = ForeverPage()
        self.settings_page = SettingsPage(self.settings, self.log)
        self.pages = QStackedWidget()
        for page in (self.mods_page, self.plugins_page, self.setup_page, self.config_page, self.forever_page, self.settings_page):
            self.pages.addWidget(page)
        col.addWidget(self.pages, 1)

        panes = QSplitter(Qt.Orientation.Horizontal)
        for w in (self.nav, middle, self.inspector):
            panes.addWidget(w)
        panes.setStretchFactor(1, 1)
        panes.setSizes([252, 700, 320])
        panes.setCollapsible(0, False)
        panes.setCollapsible(1, False)
        panes.setHandleWidth(1)
        whole = QSplitter(Qt.Orientation.Vertical)
        whole.addWidget(panes)
        whole.addWidget(self.output)
        whole.setStretchFactor(0, 1)
        whole.setSizes([700, 140])
        whole.setHandleWidth(1)
        self.setCentralWidget(whole)
        self.resize(1280, 860)

    def _connect(self) -> None:
        self.nav.picked.connect(self.show_build)
        self.nav.pressed.connect(self._nav_button)
        self.nav.mod_folder_requested.connect(self._open_mod_folder)
        self.nav.settings_requested.connect(self.show_settings)
        self.inspector.remove_requested.connect(lambda: self.forever_jobs.remove())
        for page in (self.setup_page, self.mods_page, self.plugins_page):
            page.selected.connect(lambda d, p=page: self._show_details(p, d))
        self.setup_page.go.connect(self.run_setup)
        self.setup_page.refresh_requested.connect(self.refresh)
        self.setup_page.find_requested.connect(lambda: self._find(self.game))
        self.setup_page.browse_requested.connect(self.browse)
        # Later, since opening a copy fills the very list that is telling us
        self.setup_page.copy_picked.connect(lambda i: QTimer.singleShot(0, lambda: self._open(self.game, i)))
        self.setup_page.install_requested.connect(self.install)
        self.setup_page.undo_requested.connect(self.undo_step)
        self.mods_page.install_requested.connect(self.install)
        self.mods_page.deploy_requested.connect(lambda: self.job("Deploy", lambda log: self.session.deploy(log)))
        self.mods_page.purge_requested.connect(self.purge)
        self.mods_page.open_folder.connect(open_path)
        self.mods_page.updates_requested.connect(self.check_updates)
        self.mods_page.settings_requested.connect(self.show_settings)
        self.settings_page.check_key_requested.connect(self.check_key)
        self.settings_page.open_folder.connect(open_path)
        self.settings_page.look_changed.connect(self._look_changed)
        # Reopened, not only refreshed: a Wine prefix set by hand changes every path
        self.settings_page.changed.connect(lambda: self._open(self.game, self.setup_page.copies.currentIndex()))
        page = self.forever_page
        page.get_requested.connect(self.forever_jobs.get)
        page.check_requested.connect(lambda: self.forever_jobs.look_for_updates(True))
        page.versions_requested.connect(self.forever_jobs.find_newest)
        page.choose_requested.connect(self.forever_jobs.choose)
        page.clone_requested.connect(self.forever_jobs.clone_again)
        page.shortcut_requested.connect(self.forever_jobs.shortcut)
        page.network_changed.connect(self.forever_jobs.set_network)
        page.open_folder.connect(open_path)
        page.log.connect(self.log)
        self.worker.line.connect(self.log)
        self.worker.started.connect(lambda t: self._busy(True, t))
        self.worker.done.connect(self._finished)

    # -- what is open --

    @property
    def session(self) -> Session | None:
        return self.sessions[self.game.key]

    @property
    def forever(self) -> Build | None:
        """The Forever build that is open, installed or not."""
        return self.builds[self.game.key] if self.build_name == FOREVER else None

    def show_build(self, game_key: str, build: str) -> None:
        self.game = games.by_key(game_key)
        self.build_name = build
        self.in_settings = False
        self.settings.game, self.settings.build = game_key, build
        self.settings.save()
        self.details.clear()
        self._show_open()
        if self.forever and not self.forever.installed:
            self.forever_jobs.find_newest()

    def show_settings(self) -> None:
        self.in_settings = True
        self._show_open()

    def show_page(self, page: QWidget) -> None:
        """Goes to a page of the open build, when it has that page."""
        self.last_page[(self.game.key, self.build_name)] = page
        self._fill_tabs()

    def _tab_pages(self) -> list[tuple[str, QWidget]]:
        if self.build_name == ORIGINAL:
            return [("Mods", self.mods_page), ("Load order", self.plugins_page), ("Setup", self.setup_page), ("Game settings", self.config_page)]
        if self.forever and self.forever.installed:
            return [("Mods", self.mods_page), ("Load order", self.plugins_page), ("Build", self.forever_page)]
        return [("Build", self.forever_page)]

    def _fill_tabs(self) -> None:
        self.tabs.setVisible(not self.in_settings)
        if self.in_settings:
            self.title.setText("Settings")
            self.pages.setCurrentWidget(self.settings_page)
            self._show_details()
            return
        self.title.setText(for_game(self.game).title if self.build_name == FOREVER else f"{SHORT[self.game.key]}, original")
        pages = self._tab_pages()
        want = self.last_page.get((self.game.key, self.build_name))
        if want not in [p for _t, p in pages]:
            s = self.session
            left = self.build_name == ORIGINAL and (not s or build_states.steps_left(s, self.statuses[self.game.key]))
            want = self.setup_page if left else pages[0][1]
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for text, _page in pages:
            self.tabs.addTab(text)
        self.tabs.setCurrentIndex([p for _t, p in pages].index(want))
        self.tabs.blockSignals(False)
        self._open_page(want)

    def _tab_changed(self, i: int) -> None:
        pages = self._tab_pages()
        if 0 <= i < len(pages):
            self.last_page[(self.game.key, self.build_name)] = pages[i][1]
            self._open_page(pages[i][1])

    def _open_page(self, page: QWidget) -> None:
        self.pages.setCurrentWidget(page)
        if page is self.config_page:
            # The game may have started or closed since the page was filled
            self.config_page.reload()
        self._show_details()

    # -- filling --

    def refresh(self) -> None:
        """Reads the open game again and fills every page."""
        s = self.session
        self.statuses[self.game.key] = build_states.statuses(s) if s else {}
        self._show_open()

    def refresh_builds(self) -> None:
        """Only what the Forever builds say about themselves, after an update check or a switch."""
        self.builds = {k: Build(s) if s else None for k, s in self.sessions.items()}
        self._show_nav()
        self.forever_page.show_build(self.forever)
        self._show_details()

    def _show_open(self) -> None:
        s = self.session
        self.builds = {k: Build(x) if x else None for k, x in self.sessions.items()}
        installed = self.forever if self.forever and self.forever.installed else None
        copies = self.installs[self.game.key]
        self.setup_page.show_copies(copies, next((i for i, c in enumerate(copies) if s and c.game == s.game_dir), -1))
        self.setup_page.show_session(self.game, s, self.statuses[self.game.key])
        self.mods_page.show_build(s, installed)
        self.plugins_page.show_build(s, installed)
        self.config_page.show_session(s)
        self.settings_page.show_session(s)
        self.forever_page.show_build(self.forever)
        self._show_nav()
        self._fill_tabs()

    def _show_nav(self) -> None:
        states = {}
        for g in GAMES:
            states[(g.key, ORIGINAL)] = build_states.original(self.sessions[g.key], self.statuses[g.key])
            states[(g.key, FOREVER)] = build_states.forever(self.builds[g.key])
        self.nav.show_states(states)
        self.nav.select(self.game.key, self.build_name, self.in_settings)

    def _look_changed(self) -> None:
        theme.apply(QApplication.instance(), self.settings.look)
        self._show_open()

    # -- the right pane --

    def _show_details(self, page: QWidget | None = None, d: Details | None = None) -> None:
        if page:
            self.details[page] = d
            if page is not self.pages.currentWidget():
                return
        self.inspector.show_details(self.details.get(self.pages.currentWidget()) or self._overview())
        b = self.forever
        if b and b.installed and not self.in_settings:
            self.inspector.show_foot(f"{b.title} runs in a sandbox", ("Network on. " if b.network else "No network. ")
                                     + "It sees its clone and your mods, and writes only in its own folder.")
        else:
            self.inspector.show_foot()

    def _overview(self) -> Details:
        s, b = self.session, self.forever
        if not s:
            return Details(self.game.title, "Not found yet. Its Setup page can look again, or take a folder you pick.")
        if self.build_name == FOREVER and b and not self.in_settings:
            if not b.installed:
                return Details(b.title, "Not installed. Your original copy stays as it is whether you try this or not.",
                               [("Made from", str(s.game_dir)), ("Store", s.install.store_name)])
            c = b.clone
            rows: list = [("Version", releases.label(b.tag)), ("Update", releases.label(b.update_tag), "warn") if b.update_tag else ("Update", f"None as of {b.checked}"),
                          ("Clone", "Out of date" if b.clone_is_stale() else "Shares space" if c and c.shared else "Full copy"),
                          ("Network", "On" if b.network else "Off"), ("Mods on", f"{len(b.on())} of {len(s.library.mods)}")]
            notes = f"{sources.github_releases_page(b.project.repo_for(b.channel))}/tag/{b.update_tag or b.tag}"
            actions = [Action("Release notes", lambda: open_url(notes), tip=notes), Action("Open its saves and settings", lambda: open_path(b.home))]
            if b.update_tag:
                actions.insert(0, Action("Update it", lambda: self.forever_jobs.get(None)))
            return Details(b.title, f"Runs {s.game.title} from its own clone. Select a mod or a plugin to see more about it.", rows, actions)
        exe = s.game.find_exe(s.game_dir)
        info = pe_info.read(exe) if exe else None
        drive = s.folders.drive_c if s.folders.drive_c and s.folders.drive_c.is_dir() else None
        rows = [("Store", s.install.store_name), ("Folder", str(s.game_dir)), ("Exe", info.version if info and info.version else "Not known"),
                ("Wine prefix", str(drive)) if drive else ("Wine prefix", "Not found. Start the game once from its launcher", "warn"),
                ("Mods on", f"{sum(m.enabled for m in s.library.mods)} of {len(s.library.mods)}")]
        actions = [Action("Open the game's folder", lambda: open_path(s.game_dir)),
                   Action("Open its ini files and saves", lambda: open_path(s.folders.my_games), bool(s.folders.my_games and s.folders.my_games.is_dir()))]
        return Details(s.game.title, "The game as your store installed it, with the setup and mods you put in.", rows, actions)

    # -- output and jobs --

    def log(self, text: str) -> None:
        self.output.appendPlainText(text)

    def _busy(self, busy: bool, title: str = "") -> None:
        # A job works on what was open when it started; changing that under it would mix the two up
        self.nav.set_busy(busy)
        self.pages.setEnabled(not busy)
        self.tabs.setEnabled(not busy)
        self.inspector.set_busy(busy)
        self.working.setText(f"{title}…" if busy else "")

    def _finished(self, title: str, ok: bool) -> None:
        self._busy(False)
        self.log(f"== {title}: {'done' if ok else 'failed, see above'}")
        if not ok:
            QMessageBox.warning(self, title, f"{title} did not finish:\n\n{self.worker.error}")

    def job(self, title: str, fn, after=None, needs_game: bool = True) -> bool:
        if needs_game and not self.session:
            QMessageBox.information(self, "No game", f"Pick your {self.game.title} folder first.")
            return False
        if self.worker.busy():
            QMessageBox.information(self, "Busy", "Something is still running; wait for it to finish.")
            return False
        self.log(f"== {title}")
        return self.worker.run(title, fn, lambda ok: (self.refresh(), after(ok) if after else None))

    # -- finding the games --

    def find_everything(self) -> None:
        for g in GAMES:
            self._find(g, show=False)
        self.show_build(self.game.key, self.build_name)
        self._install_pending()
        self.forever_jobs.look_for_updates()

    def _find(self, game: Game, select: Path | None = None, show: bool = True) -> None:
        extra = [i for i in self.installs[game.key] if select and i.game == select]
        found = finder.find_with(game, self.settings.of(game.key).last_install)
        self.installs[game.key] = found + [i for i in extra if all(i.game != f.game for f in found)]
        want = str(select or self.settings.of(game.key).last_install)
        index = next((i for i, inst in enumerate(self.installs[game.key]) if str(inst.game) == want), 0)
        self._open(game, index, show)

    def _open(self, game: Game, index: int, show: bool = True) -> None:
        copies = self.installs[game.key]
        inst = copies[index] if 0 <= index < len(copies) else None
        s = Session.open(game, inst, self.settings) if inst else None
        self.sessions[game.key] = s
        self.statuses[game.key] = build_states.statuses(s) if s else {}
        if inst and self.settings.of(game.key).last_install != str(inst.game):
            self.settings.of(game.key).last_install = str(inst.game)
            self.settings.save()
        if show:
            self._show_open()
            self._install_pending()

    def browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, f"Pick the folder holding {self.game.exe}", str(Path.home()))
        if not folder:
            return
        other = games.in_folder(Path(folder))
        if other and other.key != self.game.key:
            self.show_build(other.key, ORIGINAL)
        inst = finder.from_folder(self.game, Path(folder))
        if not inst:
            QMessageBox.warning(self, "Not the game", f"That folder does not hold {self.game.exe} and a Data folder.")
            return
        if all(i.game != inst.game for i in self.installs[self.game.key]):
            self.installs[self.game.key].append(inst)
        self._open(self.game, [i.game for i in self.installs[self.game.key]].index(inst.game))

    # -- the left pane --

    def _nav_button(self, game_key: str, build: str) -> None:
        s, b = self.sessions[game_key], self.builds[game_key]
        if build == ORIGINAL and s:
            try:
                launch.play(s.install, s.game, self.log)
            except (RuntimeError, OSError) as e:
                QMessageBox.information(self, "Play", str(e))
            return
        self.show_build(game_key, build)
        if build == ORIGINAL:
            self.show_page(self.setup_page)
        elif b and b.installed:
            self.forever_jobs.play(b)

    def _open_mod_folder(self) -> None:
        folder = self.settings.mod_folder(self.game.key)
        if folder and folder.is_dir():
            open_path(folder)
        else:
            self.log(f"No mod folder set for {self.game.title} yet. Pick the folder you download its mods into, then Save settings.")
            self.show_settings()

    # -- setup --

    def run_setup(self, picked: list) -> None:
        s = self.session
        if not picked or not s:
            self.log("Nothing ticked" if s else f"Pick your {self.game.title} folder first")
            return
        missing = [step.title for step, arc in picked
                   if step.nexus_id and not step.archive_optional and not arc and not step.status(s).done]
        if missing:
            QMessageBox.information(self, "Download needed", "These need a download first: " + ", ".join(missing)
                                    + ".\n\nSelect one to open its Nexus page or pick the file.")
            return

        def work(log) -> None:
            for step, arc in picked:
                log(f"-- {step.title}")
                step.apply(s, log, arc)
        self.setup_page.ticks.clear()
        self.job("Setup", work)

    def undo_step(self, step: Step) -> None:
        s = self.session
        if s and step.undo and QMessageBox.question(self, f"Undo {step.title}", step.undo_about) == QMessageBox.StandardButton.Yes:
            self.job(f"Undo {step.title}", lambda log: step.undo(s, log))

    # -- mods --

    def install(self, paths: list[Path]) -> None:
        if self.session:
            install_job.install(self, paths)
        else:
            self.pending += paths

    def _install_pending(self) -> None:
        if self.session and self.pending:
            paths, self.pending = self.pending, []
            self.install(paths)

    def purge(self) -> None:
        if QMessageBox.question(self, "Purge", "Take every mod out of the game folder and put back what they replaced? "
                                "The library keeps the mods; Deploy puts them back.") == QMessageBox.StandardButton.Yes:
            s = self.session
            self.job("Purge", lambda log: s.purge(log))

    def check_updates(self) -> None:
        s = self.session
        if not s:
            return
        if not self.settings.nexus_api_key:
            QMessageBox.information(self, "Nexus API key needed", "Checking for updates uses your Nexus API key. Add it on the Settings page.")
            self.show_settings()
            return
        found: list[updates.Update] = []
        self.job("Check for updates", lambda log: found.extend(updates.check(s.library, self.settings.nexus_api_key, s.game.nexus_game, log)),
                 lambda _ok: self.mods_page.show_updates(found))

    def check_key(self, key: str) -> None:
        got: dict = {}

        def ask(log) -> None:
            try:
                got["text"], got["ok"] = nexus.describe_account(nexus.validate(key)), True
            except nexus.NexusError as e:
                got["text"], got["ok"] = str(e), False
            log(got["text"])
        self.job("Check the Nexus key", ask, lambda _ok: self.settings_page.show_key_state(got.get("text", ""), got.get("ok", False)),
                 needs_game=False)

    # -- from outside --

    def handle_message(self, text: str) -> None:
        self.raise_()
        self.activateWindow()
        if text.startswith("nxm://"):
            nxm_job.handle(self, text)
        elif Path(text).is_file():
            self.install([Path(text)])

    def working_still(self) -> bool:
        return self.worker.busy() or self.forever_jobs.asking.busy()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.worker.busy() and QMessageBox.question(
                self, "Still working", "A job is still running. Quit anyway? It may leave things half done.") != QMessageBox.StandardButton.Yes:
            event.ignore()
            return
        event.accept()
