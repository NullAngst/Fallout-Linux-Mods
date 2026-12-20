"""The ini changes a modded Fallout 3 needs, in place of the old helper programs.

ArchiveInvalidation Invalidated (2009) did its job with a dummy archive and
two ini lines; that is done here directly. The multi-core lines are the
long-standing fix for the game crashing at start or on a new game with more
than a couple of CPU cores.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from flm_manager import bsa
from flm_manager.bethesda_ini import BethesdaIni
from flm_manager.games import Game, find_ci

INVALIDATION_BSA = "FLM - Invalidation.bsa"
BACKUP_SUFFIX = ".flm-backup"


@dataclass(frozen=True)
class Fix:
    key: str
    title: str
    why: str
    lines: tuple[tuple[str, str, str], ...]   # section, key, value


FIXES: tuple[Fix, ...] = (
    Fix(
        "archive_invalidation",
        "Archive invalidation",
        "Loose files from mods win over the game's archives, so texture and mesh replacers show up. "
        "Replaces ArchiveInvalidation Invalidated: the same two ini lines and a tiny archive first in the list.",
        (("Archive", "bInvalidateOlderFiles", "1"), ("Archive", "SInvalidationFile", "")),
    ),
    Fix(
        "facegen",
        "Mod NPC faces",
        "NPCs added by mods get the face and skin tone their author made instead of a mismatched head.",
        (("General", "bLoadFaceGenHeadEGTFiles", "1"),),
    ),
    Fix(
        "multicore",
        "Multi-core crash fix",
        "Stops the crash at start or on a new game that Fallout 3 has on CPUs with many cores.",
        (("General", "bUseThreadedAI", "1"), ("General", "iNumHWThreads", "2")),
    ),
)


def ini_path(my_games: Path, game: Game) -> Path:
    return find_ci(my_games, game.ini_name) or my_games / game.ini_name


def ensure_ini(game_folder: Path, my_games: Path, game: Game) -> tuple[Path, bool]:
    """Fallout.ini, created from the game's Fallout_default.ini the way the game does on first start.

    Returns the path and whether it was just created.
    """
    ini = ini_path(my_games, game)
    if ini.is_file():
        return ini, False
    default = find_ci(game_folder, game.default_ini)
    if not default:
        raise FileNotFoundError(f"{game.ini_name} does not exist yet and the game folder has no {game.default_ini}. Start the game once from its launcher.")
    my_games.mkdir(parents=True, exist_ok=True)
    shutil.copy2(default, ini)
    return ini, True


def status(my_games: Path | None, game: Game, wanted: tuple[str, ...]) -> dict[str, bool]:
    """Which of the wanted fixes are already in place."""
    out = {}
    ini = BethesdaIni(ini_path(my_games, game)) if my_games else None
    for fix in FIXES:
        if fix.key not in wanted:
            continue
        out[fix.key] = bool(ini and ini.lines) and all(ini.get(s, k) == v for s, k, v in fix.lines)
    return out


def apply(game_folder: Path, my_games: Path, game: Game, wanted: tuple[str, ...], log) -> None:
    ini_file, created = ensure_ini(game_folder, my_games, game)
    if created:
        log(f"Created {ini_file.name} from {game.default_ini}")
    backup = ini_file.with_name(ini_file.name + BACKUP_SUFFIX)
    if not backup.exists():
        shutil.copy2(ini_file, backup)
        log(f"Kept the original as {backup.name}")
    ini = BethesdaIni(ini_file)
    for fix in FIXES:
        if fix.key not in wanted:
            continue
        changed = [f"{k}={v}" for s, k, v in fix.lines if ini.set(s, k, v)]
        log(f"{fix.title}: {'set ' + ', '.join(changed) if changed else 'already set'}")
    if "archive_invalidation" in wanted:
        data = find_ci(game_folder, "Data") or game_folder / "Data"
        dummy = data / INVALIDATION_BSA
        if not dummy.is_file():
            bsa.write_invalidation_archive(dummy)
            log(f"Wrote {INVALIDATION_BSA} to Data")
        current = ini.get("Archive", "SArchiveList", "") or ""
        names = [n.strip() for n in current.split(",") if n.strip()]
        if not names or names[0].lower() != INVALIDATION_BSA.lower():
            names = [INVALIDATION_BSA] + [n for n in names if n.lower() != INVALIDATION_BSA.lower()]
            ini.set("Archive", "SArchiveList", ", ".join(names))
            log(f"Put {INVALIDATION_BSA} first in SArchiveList")
    ini.save()


def undo(game_folder: Path, my_games: Path, game: Game, log) -> None:
    """Puts the ini back as it was before the first change and removes the dummy archive."""
    ini_file = ini_path(my_games, game)
    backup = ini_file.with_name(ini_file.name + BACKUP_SUFFIX)
    if backup.is_file():
        shutil.copy2(backup, ini_file)
        log(f"Restored {ini_file.name} from {backup.name}")
    data = find_ci(game_folder, "Data")
    if data and (data / INVALIDATION_BSA).is_file():
        (data / INVALIDATION_BSA).unlink()
        log(f"Removed {INVALIDATION_BSA}")
