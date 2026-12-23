"""One opened game install: the game, where it lives, its prefix folders and its mod library.

Everything that acts on an install (the setup steps, the mod list, the CLI)
takes a Session, so they all agree on paths.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from flm_manager import deploy, load_order, plugins, prefix
from flm_manager.finder import Install
from flm_manager.games import Game
from flm_manager.library import Library
from flm_manager.settings import Settings


@dataclass
class Session:
    game: Game
    install: Install
    folders: prefix.Folders
    library: Library
    settings: Settings

    @classmethod
    def open(cls, game: Game, install: Install, settings: Settings | None = None) -> "Session":
        settings = settings or Settings.load()
        by_hand = settings.prefixes.get(str(install.game))
        if by_hand:
            install = replace(install, prefix=Path(by_hand))
        return cls(game, install, prefix.folders(install, game), Library(game, install), settings)

    @property
    def game_dir(self) -> Path:
        return self.install.game

    @property
    def scratch_prefix(self) -> Path:
        return self.library.dir / "wine"

    def active_plugins(self) -> list[str]:
        """Active plugins as the game sees them: plugins.txt, plus any it loads regardless."""
        active = plugins.read_active(self.folders.plugins_txt)
        have = {a.lower() for a in active}
        forced = plugins.forced_active(self.game_dir, self.game)
        return active + [p.name for p in plugins.scan(self.game_dir) if p.name.lower() in forced - have]

    def deploy(self, log) -> deploy.Result:
        """Deploys the library and brings the plugin list along: new plugins active, masters first."""
        before = self._order()
        res = deploy.deploy(self.library, log)
        self.sync_plugins(res.plugins_added, res.plugins_removed, log, before)
        return res

    def purge(self, log) -> deploy.Result:
        before = self._order()
        res = deploy.purge(self.library, log)
        self.sync_plugins([], res.plugins_removed, log, before)
        return res

    def _order(self) -> list[str]:
        return [p.name for p in plugins.current_order(plugins.scan(self.game_dir))]

    def sync_plugins(self, added: list[str], removed: list[str], log, before: list[str] | None = None) -> None:
        """Rewrites plugins.txt and the load order after plugins came or went.

        before is the order from just before the change. Deploying can write a
        plugin's file again and with it the date its place depends on, so the
        order is put back from names, not read from the files afterwards.
        """
        txt = self.folders.plugins_txt
        if not txt:
            log("Could not find the game's prefix, so plugins.txt was not updated")
            return
        found = plugins.scan(self.game_dir)
        names = {p.name.lower(): p.name for p in found}
        was_active = plugins.read_active(txt)
        memory = load_order.load(self.library.dir)
        if before is not None and was_active:
            memory.saw(before, was_active)
        # By what is there now: a removed mod may have uncovered the game's own copy
        active = [a for a in was_active if a.lower() in names]
        if not active:
            # A fresh prefix: the game's own masters are active by default
            active = [names[m.lower()] for m in self.game.masters if m.lower() in names]
        for a in added:
            if a.lower() in names and a.lower() not in {x.lower() for x in active} and not memory.was_off(a):
                active.append(names[a.lower()])
        current = memory.arrange(plugins.current_order(found), before)
        order = plugins.sort(current, self.game)
        plugins.apply_order(order)
        position = {p.name.lower(): i for i, p in enumerate(order)}
        active.sort(key=lambda n: position.get(n.lower(), 1 << 30))
        plugins.write_active(txt, active)
        memory.saw([p.name for p in order], active)
        memory.save()
        gone = [r for r in removed if r.lower() not in names]
        if added or gone:
            log(f"Plugins: {len(active)} active" + (f", added {', '.join(added)}" if added else "")
                + (f", removed {', '.join(gone)}" if gone else ""))

    def save_plugins(self, order: list[plugins.Plugin], active: list[str]) -> None:
        """Writes the order and active list the player set on the Load order page."""
        if not self.folders.plugins_txt:
            raise RuntimeError("Could not find the game's prefix, so there is no plugins.txt to write")
        plugins.apply_order(order)
        position = {p.name.lower(): i for i, p in enumerate(order)}
        active = sorted(active, key=lambda n: position.get(n.lower(), 1 << 30))
        plugins.write_active(self.folders.plugins_txt, active)
        memory = load_order.load(self.library.dir)
        memory.saw([p.name for p in order], active)
        memory.save()
