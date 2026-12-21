"""One opened game install: the game, where it lives, its prefix folders and its mod library.

Everything that acts on an install (the setup steps, the mod list, the CLI)
takes a Session, so they all agree on paths.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from flm_manager import deploy, plugins, prefix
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
        return cls(game, install, prefix.folders(install, game), Library(game, install), settings or Settings.load())

    @property
    def game_dir(self) -> Path:
        return self.install.game

    @property
    def scratch_prefix(self) -> Path:
        return self.library.dir / "wine"

    def deploy(self, log) -> deploy.Result:
        """Deploys the library and brings the plugin list along: new plugins active, masters first."""
        res = deploy.deploy(self.library, log)
        self.sync_plugins(res.plugins_added, res.plugins_removed, log)
        return res

    def purge(self, log) -> deploy.Result:
        res = deploy.purge(self.library, log)
        self.sync_plugins([], res.plugins_removed, log)
        return res

    def sync_plugins(self, added: list[str], removed: list[str], log) -> None:
        txt = self.folders.plugins_txt
        if not txt:
            log("Could not find the game's prefix, so plugins.txt was not updated")
            return
        found = plugins.scan(self.game_dir)
        names = {p.name.lower(): p.name for p in found}
        active = [a for a in plugins.read_active(txt) if a.lower() in names and a.lower() not in {r.lower() for r in removed}]
        if not active:
            # A fresh prefix: the game's own masters are active by default
            active = [names[m.lower()] for m in self.game.masters if m.lower() in names]
        for a in added:
            if a.lower() in names and a.lower() not in {x.lower() for x in active}:
                active.append(names[a.lower()])
        # New plugins go to the end of their group; sort() then only moves
        # what has to load after its masters
        added_l = {a.lower() for a in added}
        current = plugins.current_order(found)
        current = [p for p in current if p.name.lower() not in added_l] + [p for p in current if p.name.lower() in added_l]
        order = plugins.sort(current, self.game)
        plugins.apply_order(order)
        position = {p.name.lower(): i for i, p in enumerate(order)}
        active.sort(key=lambda n: position.get(n.lower(), 1 << 30))
        plugins.write_active(txt, active)
        if added or removed:
            log(f"Plugins: {len(active)} active" + (f", added {', '.join(added)}" if added else "")
                + (f", removed {', '.join(removed)}" if removed else ""))
