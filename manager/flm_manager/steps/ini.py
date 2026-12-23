"""Step: the game ini fixes (archive invalidation, mod NPC faces, thread count)."""

from __future__ import annotations

from pathlib import Path

from flm_manager import ini_fixes
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status

NO_PREFIX = ("Could not find the game's Wine prefix. Start the game once from its launcher, then try again, "
             "or set the prefix on the Settings page.")


def _wanted(s: Session) -> tuple[str, ...]:
    return ini_fixes.wanted_keys(s.game, s.settings.of(s.game.key).ini_fixes)


def status(s: Session) -> Status:
    if not s.folders.my_games:
        return Status(None, "Could not find the game's Wine prefix")
    st = ini_fixes.status(s.folders.my_games, s.game, _wanted(s), s.game_dir)
    missing = [f.title for f in ini_fixes.for_game(s.game) if f.key in st and not st[f.key]]
    return Status(not missing, "All set" if not missing else "Not set: " + ", ".join(missing))


def run(s: Session, log: Log, _archive: Path | None) -> None:
    if not s.folders.my_games:
        raise RuntimeError(NO_PREFIX)
    ini_fixes.apply(s.game_dir, s.folders.my_games, s.game, _wanted(s), log)


def can_undo(s: Session) -> bool:
    return bool(s.folders.my_games) and any(ini_fixes.status(s.folders.my_games, s.game, _wanted(s), s.game_dir).values())


def undo(s: Session, log: Log) -> None:
    if s.folders.my_games:
        ini_fixes.undo(s.game_dir, s.folders.my_games, s.game, log)
