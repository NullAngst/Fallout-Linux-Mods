"""Which Forever engine goes with which game, and what its files are called.

NVForever is an open source engine written from scratch that reads New
Vegas's own files, in the way OpenMW does for Morrowind. F3Forever is the
same engine for Fallout 3. Neither changes the game's files: they are
programs of their own, with their own settings and saves.
"""

from __future__ import annotations

from dataclasses import dataclass

from flm_manager import sources
from flm_manager.games import FALLOUT3, NEW_VEGAS, Game


@dataclass(frozen=True)
class Project:
    key: str
    title: str
    game: str             # Game.key
    repo: str
    nightly_repo: str
    binary: str           # the engine's program in a release
    home_env: str         # the variable that says where it keeps settings and saves
    ini_name: str         # its settings file in that folder

    def repo_for(self, channel: str) -> str:
        return self.nightly_repo if channel == "nightly" else self.repo


NVFOREVER = Project("nvforever", "NVForever", NEW_VEGAS.key, sources.NVFOREVER_REPO, sources.NVFOREVER_NIGHTLY_REPO,
                    "nvforever", "NVFOREVER_HOME", "NVForever.ini")
F3FOREVER = Project("f3forever", "F3Forever", FALLOUT3.key, sources.F3FOREVER_REPO, sources.F3FOREVER_NIGHTLY_REPO,
                    "f3forever", "F3FOREVER_HOME", "F3Forever.ini")

PROJECTS = (F3FOREVER, NVFOREVER)


def for_game(game: Game) -> Project:
    return next(p for p in PROJECTS if p.game == game.key)
