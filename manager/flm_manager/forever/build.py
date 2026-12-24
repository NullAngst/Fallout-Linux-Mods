"""One Forever build: NVForever or F3Forever installed beside one copy of the game.

This owns the order of things. Everything it makes is in the library's
forever folder, apart from a clone that had to go beside the game:

    forever/
        state.json    what is installed, which mods are on, where the clone is
        plugins.json  the load order
        engine/       the engine, read only when it runs
        game/         the clone, when the library is on the game's drive
        home/         the engine's settings, saves and logs
        instance/     the lists it is given (profile.py)

The original game is only read, once, to make the clone. So taking the build
out again means deleting these, and there is nothing to repair.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

from flm_manager import load_order, plugins
from flm_manager.appimage_env import clean_environment
from flm_manager.forever import clone, controllers, engine, holds, profile, releases, sandbox, shortcuts
from flm_manager.forever.project import Project, for_game
from flm_manager.forever.releases import CHANNELS, NIGHTLY, STABLE, Release
from flm_manager.library import Mod
from flm_manager.session import Session

CHECK_EVERY = 3600          # seconds between looks at GitHub when nobody asked
STARTED_AFTER = 4.0         # an engine that ends sooner with an error did not start


class Build:
    def __init__(self, s: Session):
        self.s = s
        self.project: Project = for_game(s.game)
        self.dir = s.library.dir / "forever"
        self.engine_dir = self.dir / "engine"
        self.home = self.dir / "home"
        self.instance = self.dir / "instance"
        self.state_file = self.dir / "state.json"
        self.state: dict = {}
        self.load()

    # -- state --

    def load(self) -> None:
        try:
            data = json.loads(self.state_file.read_text())
            self.state = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.state = {}

    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=1))
        tmp.replace(self.state_file)

    @property
    def title(self) -> str:
        return self.project.title

    @property
    def tag(self) -> str:
        return str(self.state.get("tag") or "")

    @property
    def channel(self) -> str:
        """Where the installed version came from, and where updates are looked for."""
        value = self.state.get("channel")
        return value if value in CHANNELS else STABLE

    @property
    def clone(self) -> clone.Clone | None:
        c = self.state.get("clone")
        if not isinstance(c, dict) or not c.get("path"):
            return None
        return clone.Clone(Path(c["path"]), bool(c.get("shared")), dict(c.get("sizes") or {}))

    @property
    def installed(self) -> bool:
        c = self.clone
        return bool(self.tag and c and c.path.is_dir() and engine.program(self.engine_dir, self.project).is_file())

    @property
    def network(self) -> bool:
        return bool(self.state.get("network"))

    def set_network(self, on: bool) -> None:
        self.load()       # an update check may have saved since
        self.state["network"] = on
        self.save()

    def clone_is_stale(self) -> bool:
        c = self.clone
        return bool(c) and clone.stale(self.s.library, c)

    # -- versions --

    def newest(self, channel: str | None = None) -> Release | None:
        return releases.newest(self.project, channel or self.channel)

    def first_choice(self) -> Release:
        """What to install when nobody chose: the newest stable release, or a nightly while there is none."""
        for channel in (STABLE, NIGHTLY):
            found = releases.newest(self.project, channel)
            if found:
                return found
        raise RuntimeError(f"{self.title} has no Linux release on GitHub right now. Try again later.")

    def look_for_update(self, log, force: bool = False) -> None:
        """Asks GitHub for a newer version and remembers the answer. At most once an hour unless forced."""
        if not self.installed or (not force and time.time() - float(self.state.get("checked") or 0) < CHECK_EVERY):
            return
        found = self.newest()
        self.load()       # GitHub took its time, and something else may have saved
        self.state["checked"] = time.time()
        self.state["newest"] = found.tag if found and releases.is_newer(found, self.tag, self.channel) else ""
        self.save()
        if self.update_tag:
            log(f"{self.title}: {releases.label(self.update_tag)} is out, you have {releases.label(self.tag)}")
        else:
            log(f"{self.title}: {releases.label(self.tag)} is the newest {self.channel} version")

    @property
    def checked(self) -> str:
        """The day GitHub last answered, installing included."""
        day = time.localtime(float(self.state.get("checked") or 0))
        return f"{day.tm_mday} {time.strftime('%b', day)}"

    @property
    def update_tag(self) -> str:
        """The newer version the last look found, or ""."""
        tag = str(self.state.get("newest") or "")
        return tag if tag and releases.order(tag) > releases.order(self.tag) else ""

    # -- getting it, updating it, taking it out --

    def _not_running(self) -> None:
        if engine.running(self.project):
            raise RuntimeError(f"{self.title} is running. Quit it first.")

    def get(self, log, release: Release | None = None) -> None:
        """Installs or updates the engine, and the first time also makes the clone and carries the mods over."""
        problem = sandbox.check()
        if problem:
            raise RuntimeError(problem)
        self._not_running()
        release = release or (self.newest() if self.tag else self.first_choice())
        if not release:
            raise RuntimeError(f"{self.title} has no {self.channel} release on GitHub right now. Try again later.")
        first = not self.installed
        if self.tag != release.tag or not engine.program(self.engine_dir, self.project).is_file():
            engine.install(self.project, release, self.engine_dir, log)
            if self.tag and self.channel != release.channel:
                log("Stable and nightly versions keep their saves apart: the others are not gone, only not listed")
            self.state.update(tag=release.tag, channel=release.channel, published=release.published, newest="", checked=time.time())
            self.save()
        else:
            log(f"{self.title} {release.label} is already installed")
        c = self.clone
        if not c or not c.path.is_dir():
            self.clone_again(log)
        self._first_settings()
        if first and "mods" not in self.state:
            self._carry_over(log)
        self.write_lists()

    def clone_again(self, log) -> None:
        """Makes the clone, or replaces it after the original's own files changed."""
        self._not_running()
        old = self.clone
        made = clone.make(self.s.library, self.title, self.dir / "game", log)
        if old and old.path != made.path:
            clone.remove(old)
        self.state["clone"] = {"path": str(made.path), "shared": made.shared, "sizes": made.sizes}
        self.save()

    def _first_settings(self) -> None:
        """Tells the engine where its game is, so it does not ask. An existing settings file is left alone."""
        self.home.mkdir(parents=True, exist_ok=True)
        ini = self.home / self.project.ini_name
        if not ini.exists():
            ini.write_text(f"[Game]\nPath={sandbox.GAME}\nFirstStart=1\n")

    def _carry_over(self, log) -> None:
        """Turns on the mods that were on in the original and that the engine can use as they are."""
        lib = self.s.library
        on, partly, unused = [], [], []
        for m in lib.mods:
            h = holds.of_mod(lib, m)
            if not m.enabled:
                continue
            (unused if not h.usable else partly if h.dlls else on).append(m)
        self.state["mods"] = {m.id: m in on for m in lib.mods}
        self.save()
        memory = load_order.load(self.dir)
        order = [p.name for p in plugins.current_order(plugins.scan(self.s.game_dir))]
        if order:
            memory.saw(order, self.s.active_plugins())
            memory.save()
        if on:
            log("Carried over: " + ", ".join(m.name for m in on))
        if partly:
            log(f"Left off, since {self.title} skips their DLLs and they may not work without: " + ", ".join(m.name for m in partly))
        if unused:
            log("Not used, DLL only: " + ", ".join(m.name for m in unused))

    def remove(self, log, delete_saves: bool = False) -> None:
        """Takes the build out. The original was never part of it, so there is nothing to put back."""
        self._not_running()
        c = self.clone
        if c:
            clone.remove(c)
            log(f"Deleted the clone in {c.path}")
        for d in (self.engine_dir, self.instance):
            shutil.rmtree(d, ignore_errors=True)
        shortcuts.remove_menu_entry(self.project, log)
        log(f"Deleted {self.title}")
        for f in (self.state_file, self.dir / "plugins.json", self.dir / "machine-id"):
            f.unlink(missing_ok=True)
        if delete_saves:
            shutil.rmtree(self.home, ignore_errors=True)
            log("Deleted its saves and settings")
        elif self.home.is_dir():
            log(f"Its saves and settings are still in {self.home}, and are used again if you reinstall it")
        try:
            self.dir.rmdir()
        except OSError:
            pass
        self.state = {}
        log(f"{self.s.game.title} is back to your original copy, which was not changed")

    # -- mods and plugins --

    def is_on(self, mod: Mod) -> bool:
        return bool((self.state.get("mods") or {}).get(mod.id))

    def on(self) -> set[str]:
        return {m.id for m in self.s.library.mods if self.is_on(m)}

    def set_mod(self, mod_id: str, on: bool) -> None:
        self.load()
        self.state.setdefault("mods", {})[mod_id] = on
        self.save()
        self.write_lists()

    def adopt(self, mod_id: str, log) -> None:
        """Turns on a mod that was just installed for this build, when there is anything in it to use."""
        mod = self.s.library.get(mod_id)
        if not mod or not self.installed:
            return
        usable = holds.of_mod(self.s.library, mod).usable
        self.set_mod(mod_id, usable)
        log(f"{mod.name} is on in {self.title} only" if usable else f"{mod.name} is only a DLL, which {self.title} never loads, so it is off")

    def plugin_order(self) -> tuple[list[plugins.Plugin], list[str]]:
        """(plugins in load order, names of the active ones)."""
        c = self.clone
        if not c:
            return [], []
        memory = load_order.load(self.dir)
        order = profile.ordered(profile.scan(self.s.library, c.path, self.on()), memory, self.s.game)
        return order, profile.active(order, memory, plugins.forced_active(c.path, self.s.game))

    def save_plugins(self, order: list[plugins.Plugin], active: list[str]) -> None:
        memory = load_order.load(self.dir)
        memory.saw([p.name for p in order], active)
        memory.save()
        self.write_lists()

    def write_lists(self) -> None:
        c = self.clone
        if not c:
            return
        _, active = self.plugin_order()
        ini = self.s.folders.my_games / self.s.game.ini_name if self.s.folders.my_games else None
        profile.write(self.instance, self.s.library, self.on(), active, profile.archives(self.s.game, c.path, ini))

    # -- playing --

    def _old_saves(self) -> Path | None:
        folder = self.s.folders.my_games
        return next((folder / n for n in ("Saves", "saves") if (folder / n).is_dir()), None) if folder else None

    @property
    def old_saves(self) -> str:
        """What becomes of the original's saves in this build, in a sentence or two."""
        folder = self._old_saves()
        count = sum(p.suffix.lower() == ".fos" for p in folder.iterdir()) if folder else 0
        game = self.s.game.title
        if not count:
            return f"No saves of the original {game} were found."
        have = f"The original has {count} save{'s' if count > 1 else ''}. "
        if self.project.reads_old_saves:
            return have + f"{self.title}'s Load page can import them. It reads them and cannot change them."
        return have + f"{self.title} cannot read {game}'s own saves yet, so its Import finds none. They are untouched and still load in the original."

    def command(self, program: list[str] | None = None, env: dict[str, str] | None = None) -> list[str]:
        c = self.clone
        if not self.installed or not c:
            raise RuntimeError(f"{self.title} is not installed for this copy of {self.s.game.title}")
        mounts = sandbox.Mounts(self.engine_dir, c.path, self.instance, self.s.library.mods_dir, self.home, self._old_saves())
        start = [f"{sandbox.ENGINE}/{self.project.binary}", "--mo2", sandbox.INSTANCE, "--profile", profile.NAME]
        env, _names = controllers.add_to(clean_environment() if env is None else env, self.home)
        return sandbox.command(self.project, mounts, sandbox.machine_id(self.dir), self.network, program or start, env)

    def play(self, log, wait: bool = False) -> int:
        """Starts the game. Returns once it is up, or when it ends with wait."""
        problem = sandbox.check()
        if problem:
            raise RuntimeError(problem)
        if engine.running(self.project):
            raise RuntimeError(f"{self.title} is already running")
        self._first_settings()
        self.write_lists()
        logs = self.s.library.dir / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        output = logs / f"{self.project.key}.log"
        with open(output, "w", encoding="utf-8", errors="replace") as sink:
            game = subprocess.Popen(self.command(), stdin=subprocess.DEVNULL, stdout=sink, stderr=subprocess.STDOUT,
                                    env=clean_environment(), start_new_session=True)
        log(self.old_saves)
        _env, pads = controllers.add_to({}, self.home)
        if pads:
            log(f"Gave it the button layout of: {', '.join(pads)}")
        log(f"Started {self.title}, sandboxed, network {'on' if self.network else 'off'}. Its output goes to {output}")
        try:
            code = game.wait(timeout=None if wait else STARTED_AFTER)
        except subprocess.TimeoutExpired:
            return 0
        if code:
            tail = [ln for ln in output.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()][-6:]
            raise RuntimeError(f"{self.title} ended with code {code}. The end of its output:\n" + "\n".join(tail))
        return code
