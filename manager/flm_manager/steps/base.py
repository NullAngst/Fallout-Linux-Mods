"""What a setup step is: its text, where its download comes from, and how to check, run and undo it."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from flm_manager import mod_folder, sources
from flm_manager.session import Session

Log = Callable[[str], None]


@dataclass(frozen=True)
class Status:
    done: bool | None      # None: cannot tell
    text: str


def never(_s: Session) -> bool:
    return False


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    about: str
    default: bool
    status: Callable[[Session], Status]
    run: Callable[[Session, Log, Path | None], None]
    undo: Callable[[Session, Log], None] | None = None
    can_undo: Callable[[Session], bool] = never
    undo_about: str = ""            # what Undo does, asked before it runs
    nexus_id: int | None = None     # needs an archive the user downloads from this Nexus page
    epic_nexus_id: int | None = None  # the page for the Epic Games build, when it needs another
    optional: bool = False
    names: tuple[str, ...] = ()     # words in the archive's name, when it was not downloaded from Nexus
    prefer: str = ""                # word that picks among a page's files, like "linux"
    archive_optional: bool = False  # runs without a picked archive (the script extenders have their own sites)
    also: tuple[tuple[str, str], ...] = ()  # other pages the step needs something from: (button text, address)

    def nexus_for(self, s: Session | None) -> int | None:
        if s and self.epic_nexus_id and s.game.is_epic(s.game_dir):
            return self.epic_nexus_id
        return self.nexus_id

    def page(self, s: Session) -> str:
        return sources.nexus_files_page(s.game.nexus_game, self.nexus_for(s) or 0)

    def find_archive(self, s: Session) -> Path | None:
        """This step's archive in the player's mod folder, or a Mod Manager Download that landed in the library."""
        nexus_id = self.nexus_for(s)
        if not nexus_id:
            return None
        found = mod_folder.find(s.settings.mod_folder(s.game.key), nexus_id, self.names, self.prefer)
        if found:
            return found
        marker = s.library.downloads / f".nexus-{nexus_id}"
        if marker.is_file():
            p = s.library.downloads / marker.read_text().strip()
            if p.exists():
                return p
        return None

    def apply(self, s: Session, log: Log, archive: Path | None = None) -> None:
        self.run(s, log, archive)


def remove_mod(s: Session, log: Log, mod_id: str) -> None:
    """Undo for a step that put its files in as a mod: take the mod out of the library and the game."""
    if s.library.get(mod_id):
        s.library.remove(mod_id)
        log(f"Removed {mod_id}")
        s.deploy(log)
