"""What the window does with a Forever build: get it, update it, look for updates, clone again, start it, take it out.

Questions to GitHub run beside the window's own jobs, so looking for updates
never keeps anyone from playing.
"""

from __future__ import annotations

from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QMessageBox

from flm_manager.build_states import ORIGINAL
from flm_manager.forever import releases, shortcuts
from flm_manager.forever.build import Build
from flm_manager.forever.releases import CHANNELS, Release
from flm_manager.forever_dialogs import choose_version, confirm_remove
from flm_manager.worker import Worker


class ForeverJobs(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.asking = Worker(self)
        self.asking.line.connect(window.log)
        self.waiting: list[tuple] = []

    # -- asking GitHub --

    def _ask(self, fn, after) -> None:
        self.waiting.append((fn, after))
        self._next()

    def _next(self) -> None:
        if self.waiting and not self.asking.busy() and not self.asking.job:
            fn, after = self.waiting.pop(0)
            self.asking.run("Ask GitHub", fn, lambda _ok: (after(), self._next()))

    def look_for_updates(self, force: bool = False) -> None:
        """For every Forever build that is installed. Unless forced, at most once an hour each."""
        builds = [b for b in self.window.builds.values() if b and b.installed]

        def ask(log) -> None:
            for b in builds:
                try:
                    Build(b.s).look_for_update(log, force)
                except (OSError, ValueError) as e:
                    log(f"{b.title}: could not ask GitHub for updates: {e}")
        if builds:
            self._ask(ask, self.window.refresh_builds)

    def find_newest(self) -> None:
        """Fills in the versions on the Get page."""
        b = self.window.forever
        if not b:
            return
        got: dict = {"newest": {}, "error": ""}

        def ask(log) -> None:
            try:
                for channel in CHANNELS:
                    got["newest"][channel] = releases.newest(b.project, channel)
            except (OSError, ValueError) as e:
                got["error"] = f"Could not ask GitHub: {e}"
                log(got["error"])

        def show() -> None:
            now = self.window.forever
            if now and now.project == b.project:
                self.window.forever_page.show_newest(got["newest"], got["error"])
        self._ask(ask, show)

    # -- jobs --

    def get(self, release: Release | None) -> None:
        b = self.window.forever
        if not b:
            return
        had = b.installed

        def done(ok: bool) -> None:
            if ok and not had:
                self.window.show_page(self.window.mods_page)
        self.window.job(f"{'Update' if had else 'Get'} {b.title}", lambda log: Build(b.s).get(log, release), done)

    def choose(self) -> None:
        b = self.window.forever
        if not b:
            return
        found: list[Release] = []

        def picked(ok: bool) -> None:
            release = choose_version(b, found, self.window) if ok else None
            if release:
                self.get(release)
        self.window.job("List versions", lambda _log: found.extend(r for c in CHANNELS for r in releases.listing(b.project, c)), picked)

    def clone_again(self) -> None:
        b = self.window.forever

        def work(log) -> None:
            fresh = Build(b.s)
            fresh.clone_again(log)
            fresh.write_lists()
        if b:
            self.window.job(f"Clone {b.s.game.title} again", work)

    def shortcut(self, add: bool) -> None:
        b = self.window.forever
        if b:
            (shortcuts.add_menu_entry if add else shortcuts.remove_menu_entry)(b.project, self.window.log)
            self.window.refresh_builds()

    def remove(self) -> None:
        b = self.window.forever
        if not b or not b.installed:
            return
        yes, saves = confirm_remove(b, self.window)
        if yes:
            self.window.job(f"Remove {b.title}", lambda log: Build(b.s).remove(log, saves),
                            lambda ok: ok and self.window.show_build(b.s.game.key, ORIGINAL))

    def play(self, b: Build) -> None:
        if b.clone_is_stale():
            self.window.log(f"{b.title}'s clone is older than the original's files. Its Build page can clone it again.")
        self.window.job(f"Start {b.title}", lambda log: Build(b.s).play(log))

    def set_network(self, on: bool) -> None:
        b = self.window.forever
        if b and on and QMessageBox.question(
                self.window, "Turn the network on", f"{b.title} is somebody else's program, and with the network on it can send what it sees: "
                "its clone of the game, your mods, and its own saves. Turn it on?") != QMessageBox.StandardButton.Yes:
            self.window.refresh_builds()
            return
        if b:
            b.set_network(on)
            self.window.log(f"{b.title}: network {'on' if on else 'off'} from its next start")
            self.window.refresh_builds()
