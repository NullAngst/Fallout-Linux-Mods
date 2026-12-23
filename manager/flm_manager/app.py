"""The window: pick the game and which copy of it, then Setup, Mods, Plugins, Config and Settings, with the output underneath."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from PyQt6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer
from PyQt6.QtGui import QCloseEvent, QIcon
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from flm_manager import components, finder, fomod_dialog, games, launch, nexus, pe_info, theme, updates
from flm_manager.appimage_env import clean_environment
from flm_manager.games import FALLOUT3, GAMES, Game, resource
from flm_manager.instance import Listener
from flm_manager.mod_install import file_state, stage
from flm_manager.library import unpack
from flm_manager.config_page import ConfigPage
from flm_manager.mods_page import ModsPage
from flm_manager.plugins_page import PluginsPage
from flm_manager.session import Session
from flm_manager.settings import Settings
from flm_manager.settings_page import SettingsPage
from flm_manager.setup_page import SetupPage
from flm_manager.version import __version__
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
        self.session: Session | None = None
        self.installs: list[finder.Install] = []
        self.worker = Worker(self)
        self.setWindowTitle("FLM-Manager")
        icon = resource("manager/flm-manager.png")
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))

        central = QWidget()
        col = QVBoxLayout(central)
        col.setContentsMargins(12, 10, 12, 6)
        top = QHBoxLayout()
        title = QLabel("FALLOUT LINUX MODS")
        title.setObjectName("appTitle")
        top.addWidget(title)
        ver = QLabel(__version__)
        ver.setObjectName("muted")
        top.addWidget(ver, 0, Qt.AlignmentFlag.AlignBottom)
        top.addStretch(1)
        top.addWidget(QLabel("Theme"))
        self.theme_box = QComboBox()
        for key, label in theme.LABELS.items():
            self.theme_box.addItem(label, key)
        self.theme_box.setCurrentIndex(max(0, self.theme_box.findData(settings.theme)))
        self.theme_box.currentIndexChanged.connect(self._theme)
        top.addWidget(self.theme_box)
        col.addLayout(top)

        pick = QHBoxLayout()
        self.game_box = QComboBox()
        for g in GAMES:
            self.game_box.addItem(g.title, g.key)
        self.game_box.setCurrentIndex(self.game_box.findData(self.game.key))
        self.game_box.currentIndexChanged.connect(lambda _i: self.show_game(games.by_key(self.game_box.currentData())))
        pick.addWidget(self.game_box)
        self.install_box = QComboBox()
        self.install_box.setMinimumWidth(500)
        self.install_box.currentIndexChanged.connect(self._picked)
        pick.addWidget(self.install_box, 1)
        self.find_btn = QPushButton("Find")
        self.find_btn.clicked.connect(self.find_installs)
        self.browse_btn = QPushButton("Browse…")
        self.browse_btn.clicked.connect(self.browse)
        self.play_btn = QPushButton("Play")
        self.play_btn.setProperty("primary", True)
        self.play_btn.setToolTip("Starts the game through its store, with what is deployed now")
        self.play_btn.clicked.connect(self.play)
        pick.addWidget(self.find_btn)
        pick.addWidget(self.browse_btn)
        pick.addWidget(self.play_btn)
        col.addLayout(pick)
        self.where = QLabel("")
        self.where.setProperty("role", "help")
        self.where.setWordWrap(True)
        col.addWidget(self.where)

        split = QSplitter(Qt.Orientation.Vertical)
        self.tabs = QTabWidget()
        self.setup_page = SetupPage(self.game)
        self.mods_page = ModsPage()
        self.plugins_page = PluginsPage(self.log)
        self.config_page = ConfigPage(self.log)
        self.settings_page = SettingsPage(settings, self.log)
        self.tabs.addTab(self.setup_page, "SETUP")
        self.tabs.addTab(self.mods_page, "MODS")
        self.tabs.addTab(self.plugins_page, "PLUGINS")
        self.tabs.addTab(self.config_page, "CONFIG")
        self.tabs.addTab(self.settings_page, "SETTINGS")
        # The game may have started or closed since the page was filled
        self.tabs.currentChanged.connect(lambda i: self.tabs.widget(i) is self.config_page and self.config_page.reload())
        split.addWidget(self.tabs)
        self.output = QPlainTextEdit()
        self.output.setObjectName("log")
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(5000)
        split.addWidget(self.output)
        split.setSizes([560, 200])
        col.addWidget(split, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")
        self.resize(1080, 860)

        self.setup_page.go.connect(self.run_setup)
        self.setup_page.refresh_requested.connect(self.refresh)
        self.mods_page.install_requested.connect(self.install_archives)
        self.mods_page.deploy_requested.connect(lambda: self.job("Deploy", lambda log: self.session.deploy(log)))
        self.mods_page.purge_requested.connect(self.purge)
        self.mods_page.open_folder.connect(open_path)
        self.mods_page.updates_requested.connect(self.check_updates)
        self.setup_page.install_requested.connect(self.install_archives)
        self.setup_page.undo_requested.connect(self.undo_step)
        self.settings_page.check_key_requested.connect(self.check_key)
        self.settings_page.open_folder.connect(open_path)
        # Reopened, not only refreshed: a Wine prefix set by hand changes every path
        self.settings_page.changed.connect(self._picked)
        self.worker.line.connect(self.log)
        self.worker.started.connect(lambda t: self._busy(True, t))
        self.worker.done.connect(self._finished)

        self.listener = Listener(self)
        self.listener.received.connect(self.handle_message)
        self.pending: list[Path] = []
        QTimer.singleShot(0, self.find_installs)

    # -- output --

    def log(self, text: str) -> None:
        self.output.appendPlainText(text)

    def _busy(self, busy: bool, title: str = "") -> None:
        self.setup_page.set_busy(busy)
        self.mods_page.set_busy(busy)
        # A job works on the game it was started for; switching under it would mix the two up
        for w in (self.game_box, self.install_box, self.find_btn, self.browse_btn):
            w.setEnabled(not busy)
        self.statusBar().showMessage(f"{title}…" if busy else "Ready")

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

    def _theme(self) -> None:
        self.settings.theme = self.theme_box.currentData()
        self.settings.save()
        theme.apply(QApplication.instance(), self.settings.theme)

    # -- picking the game --

    def show_game(self, game: Game) -> None:
        """Switches the whole window to another game."""
        if game.key == self.game.key:
            return
        self.game = game
        self.game_box.blockSignals(True)
        self.game_box.setCurrentIndex(self.game_box.findData(game.key))
        self.game_box.blockSignals(False)
        self.settings.game = game.key
        self.settings.save()
        self.setup_page.show_game(game)
        self.find_installs()

    def play(self) -> None:
        if not self.session:
            return
        try:
            launch.play(self.session.install, self.game, self.log)
        except (RuntimeError, OSError) as e:
            QMessageBox.information(self, "Play", str(e))

    def find_installs(self) -> None:
        self.installs = finder.find_with(self.game, self.settings.of(self.game.key).last_install)
        self._fill_installs()

    def _fill_installs(self, select: Path | None = None) -> None:
        self.install_box.blockSignals(True)
        self.install_box.clear()
        for inst in self.installs:
            self.install_box.addItem(f"{inst.game}   ({inst.store_name})", str(inst.game))
        self.install_box.blockSignals(False)
        if not self.installs:
            self.where.setText(f"{self.game.title} was not found in Steam, Heroic, Lutris, Bottles or ~/Games. Use Browse to pick its folder.")
            self.open(None)
            return
        want = str(select) if select else self.settings.of(self.game.key).last_install
        i = self.install_box.findData(want)
        self.install_box.setCurrentIndex(i if i >= 0 else 0)
        self._picked()

    def browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, f"Pick the folder holding {self.game.exe}", str(Path.home()))
        if not folder:
            return
        other = games.in_folder(Path(folder))
        if other:
            self.show_game(other)
        inst = finder.from_folder(self.game, Path(folder))
        if not inst:
            QMessageBox.warning(self, "Not the game", f"That folder does not hold {self.game.exe} and a Data folder.")
            return
        if all(i.game != inst.game for i in self.installs):
            self.installs.append(inst)
        self._fill_installs(inst.game)

    def _picked(self) -> None:
        i = self.install_box.currentIndex()
        self.open(self.installs[i] if 0 <= i < len(self.installs) else None)

    def open(self, inst: finder.Install | None) -> None:
        self.session = Session.open(self.game, inst, self.settings) if inst else None
        if inst:
            self.settings.of(self.game.key).last_install = str(inst.game)
            self.settings.save()
        self.refresh()
        if self.session and self.pending:
            paths, self.pending = self.pending, []
            self.install_archives(paths)

    def refresh(self) -> None:
        s = self.session
        statuses = {}
        if s:
            for step in components.steps_for(s.game):
                try:
                    statuses[step.key] = step.status(s)
                except Exception as e:
                    statuses[step.key] = components.Status(None, str(e))
            exe = s.game.find_exe(s.game_dir)
            info = pe_info.read(exe) if exe else None
            self.where.setText(
                f"{s.install.store_name}  |  exe {info.version if info else '?'}  |  prefix: "
                + (str(s.folders.drive_c) if s.folders.drive_c and s.folders.drive_c.is_dir() else "not found, start the game once from its launcher")
                + f"  |  library: {s.library.dir}")
        self.play_btn.setEnabled(bool(s and launch.command(s.install, s.game)))
        self.setup_page.show_session(s, statuses)
        self.mods_page.show_session(s)
        self.plugins_page.show_session(s)
        self.config_page.show_session(s)
        self.settings_page.show_session(s)

    # -- setup --

    def run_setup(self, picked: list) -> None:
        if not picked:
            self.log("Nothing ticked")
            return
        if not self.session:
            self.job("Setup", None)
            return
        s = self.session
        missing = [step.title for step, arc in picked
                   if step.nexus_id and not step.archive_optional and not arc and not step.status(s).done]
        if missing:
            QMessageBox.information(self, "Archive needed", "Pick the downloaded archive for: " + ", ".join(missing))
            return

        def work(log):
            for step, arc in picked:
                log(f"-- {step.title}")
                step.apply(s, log, arc)
        self.job("Setup", work)

    def undo_step(self, step: components.Step) -> None:
        s = self.session
        if not s or not step.undo or QMessageBox.question(self, f"Undo {step.title}", step.undo_about) != QMessageBox.StandardButton.Yes:
            return
        self.job(f"Undo {step.title}", lambda log: step.undo(s, log))

    # -- mods --

    def install_archives(self, paths: list[Path]) -> None:
        if not self.session:
            self.pending += paths
            return
        if not paths:
            return
        s = self.session
        path, rest = paths[0], paths[1:]
        tmp = tempfile.TemporaryDirectory(prefix="flm-unpack-")
        found: dict = {}

        def unpack_job(log):
            log(f"Unpacking {path.name}")
            found["folder"], found["installer"] = unpack(path, Path(tmp.name))

        def unpacked(ok: bool) -> None:
            if not ok:
                tmp.cleanup()
                return
            installer = found["installer"]
            choices = None
            if installer:
                choices = fomod_dialog.choose(installer, file_state(s), self)
                if choices is None:
                    self.log(f"Cancelled {path.name}")
                    tmp.cleanup()
                    self.install_archives(rest)
                    return

            def stage_job(log):
                stage(s, path, found["folder"], installer, choices, None, True, log)
                s.deploy(log)

            def staged(_ok: bool) -> None:
                tmp.cleanup()
                self.install_archives(rest)
            QTimer.singleShot(0, lambda: self.job(f"Install {path.name}", stage_job, staged))
        self.job(f"Unpack {path.name}", unpack_job, unpacked)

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
            self.tabs.setCurrentWidget(self.settings_page)
            return
        found: list[updates.Update] = []
        self.job("Check for updates", lambda log: found.extend(updates.check(s.library, self.settings.nexus_api_key, s.game.nexus_game, log)),
                 lambda _ok: self.mods_page.show_updates(found))

    def check_key(self, key: str) -> None:
        got: dict = {}

        def ask(log):
            try:
                got["text"], got["ok"] = nexus.describe_account(nexus.validate(key)), True
            except nexus.NexusError as e:
                got["text"], got["ok"] = str(e), False
            log(got["text"])
        self.job("Check the Nexus key", ask, lambda _ok: self.settings_page.show_key_state(got.get("text", ""), got.get("ok", False)),
                 needs_game=False)

    # -- Nexus links --

    def handle_message(self, text: str) -> None:
        self.raise_()
        self.activateWindow()
        if text.startswith("nxm://"):
            self.nxm(text)
        elif Path(text).is_file():
            self.install_archives([Path(text)])

    def nxm(self, url: str) -> None:
        try:
            link = nexus.parse(url)
        except nexus.NexusError as e:
            QMessageBox.warning(self, "Nexus link", str(e))
            return
        game = games.by_nexus(link.game)
        if not game:
            QMessageBox.information(self, "Another game", f"That link is for {link.game}. FLM-Manager handles "
                                    + " and ".join(g.title for g in GAMES) + ".")
            return
        if self.worker.busy():
            QMessageBox.information(self, "Busy", "Something is still running; wait for it to finish, then click the link again.")
            return
        self.show_game(game)
        s = self.session
        if not s:
            QMessageBox.information(self, "No game", f"Pick your {game.title} folder first, then click the link again.")
            return
        step = components.step_for_download(game, link.mod_id)
        if not self.settings.nexus_api_key:
            QMessageBox.information(self, "Nexus API key needed",
                                    "Add your Nexus API key on the Settings page, then click Mod Manager Download again.")
            self.tabs.setCurrentWidget(self.settings_page)
            return
        got: dict = {}

        def download(log):
            def progress(done, total):
                if total and (done == total or done % (8 << 20) < (1 << 20)):
                    log(f"  {done >> 20} of {total >> 20} MiB")
            path, info = nexus.download(self.settings.nexus_api_key, link, s.library.downloads, progress)
            got["path"], got["info"] = path, info
            log(f"Downloaded {path.name}")
            if step:
                (s.library.downloads / f".nexus-{link.mod_id}").write_text(path.name)

        def downloaded(ok: bool) -> None:
            if not ok:
                return
            if step:
                self.tabs.setCurrentWidget(self.setup_page)
                self.log(f"{got['path'].name} is ready on the Setup page; press Go")
                return
            self.install_archives([got["path"]])
        self.job(f"Download from Nexus ({link.mod_id})", download, downloaded)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.worker.busy() and QMessageBox.question(
                self, "Still working", "A job is still running. Quit anyway? It may leave things half done.") != QMessageBox.StandardButton.Yes:
            event.ignore()
            return
        event.accept()


def main(app: QApplication, nxm: str | None = None, archives: list[str] | None = None) -> int:
    app.setApplicationName("FLM-Manager")
    app.setDesktopFileName("flm-manager")
    settings = Settings.load()
    theme.apply(app, settings.theme)
    window = MainWindow(settings)
    window.show()
    if nxm:
        QTimer.singleShot(300, lambda: window.nxm(nxm))
    if archives:
        window.pending += [Path(a) for a in archives]
    return app.exec()
