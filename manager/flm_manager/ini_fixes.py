"""The ini changes a modded Fallout 3 or New Vegas needs, in place of the old helper programs.

ArchiveInvalidation Invalidated (2009) did its job with a dummy archive and
two ini lines; that is done here directly, for both games. The multi-core
lines are the long-standing fix for Fallout 3 crashing at start or on a new
game with more than a couple of CPU cores. New Vegas does not crash that way;
its thread count follows Viva New Vegas.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from flm_manager import archive_list, bsa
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
    games: tuple[str, ...]                    # game keys it applies to
    default_for: tuple[str, ...]              # game keys it is on for unless the player says otherwise


FIXES: tuple[Fix, ...] = (
    Fix(
        "archive_invalidation",
        "Archive invalidation",
        "Loose files from mods win over the game's archives, so texture and mesh replacers show up. "
        "Replaces ArchiveInvalidation Invalidated: the same two ini lines and a tiny archive first in the list.",
        (("Archive", "bInvalidateOlderFiles", "1"), ("Archive", "SInvalidationFile", "")),
        ("fo3", "fnv"), ("fo3", "fnv"),
    ),
    Fix(
        "facegen",
        "Mod NPC faces",
        "NPCs added by mods get the face and skin tone their author made instead of a mismatched head. In New Vegas "
        "it is off by default: turn it on if a mod's NPCs have heads that do not match their bodies.",
        (("General", "bLoadFaceGenHeadEGTFiles", "1"),),
        ("fo3", "fnv"), ("fo3",),
    ),
    Fix(
        "multicore",
        "Multi-core crash fix",
        "Stops the crash at start or on a new game that Fallout 3 has on CPUs with many cores.",
        (("General", "bUseThreadedAI", "1"), ("General", "iNumHWThreads", "2")),
        ("fo3",), ("fo3",),
    ),
    Fix(
        "threads",
        "Thread count",
        "Sets iNumHWThreads to 3, the value Viva New Vegas uses.",
        (("General", "iNumHWThreads", "3"),),
        ("fnv",), ("fnv",),
    ),
)


def for_game(game: Game) -> tuple[Fix, ...]:
    return tuple(f for f in FIXES if game.key in f.games)


def wanted_keys(game: Game, chosen: list[str] | None) -> tuple[str, ...]:
    """The fixes to apply: the player's choice, or the game's defaults when they made none."""
    if chosen is None:
        return tuple(f.key for f in for_game(game) if game.key in f.default_for)
    return tuple(f.key for f in for_game(game) if f.key in chosen)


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


def keep_original(ini_file: Path, log) -> None:
    """A copy of an ini as it was before the first change, made once."""
    backup = ini_file.with_name(ini_file.name + BACKUP_SUFFIX)
    if ini_file.is_file() and not backup.exists():
        shutil.copy2(ini_file, backup)
        log(f"Kept the original as {backup.name}")


def status(my_games: Path | None, game: Game, wanted: tuple[str, ...], game_folder: Path | None = None) -> dict[str, bool]:
    """Which of the wanted fixes are already in place."""
    out = {}
    ini = BethesdaIni(ini_path(my_games, game)) if my_games else None
    for fix in for_game(game):
        if fix.key not in wanted:
            continue
        ok = bool(ini and ini.lines) and all(ini.get(s, k) == v for s, k, v in fix.lines)
        if ok and fix.key == "archive_invalidation":
            data = find_ci(game_folder, "Data") if game_folder else None
            ok = archive_list.has(ini, INVALIDATION_BSA) and (data is None or (data / INVALIDATION_BSA).is_file())
        out[fix.key] = ok
    return out


def apply(game_folder: Path, my_games: Path, game: Game, wanted: tuple[str, ...], log) -> None:
    ini_file, created = ensure_ini(game_folder, my_games, game)
    if created:
        log(f"Created {ini_file.name} from {game.default_ini}")
    keep_original(ini_file, log)
    ini = BethesdaIni(ini_file)
    for fix in for_game(game):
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
        if archive_list.put_first(ini, INVALIDATION_BSA):
            log(f"Put {INVALIDATION_BSA} first in SArchiveList")
    ini.save()


def undo(game_folder: Path, my_games: Path, game: Game, log) -> None:
    """Takes the fixes out again: each line back to the game's own default, the dummy archive gone.

    Settings changed elsewhere since (FOV, extra archives) stay.
    """
    ini_file = ini_path(my_games, game)
    default = find_ci(game_folder, game.default_ini)
    defaults = BethesdaIni(default) if default else None
    if ini_file.is_file():
        ini = BethesdaIni(ini_file)
        for fix in for_game(game):
            for s, k, v in fix.lines:
                if ini.get(s, k) != v:
                    continue
                original = defaults.get(s, k) if defaults else None
                if original is None:
                    ini.remove(s, k)
                    log(f"Removed {k}")
                elif ini.set(s, k, original):
                    log(f"{k}={original}")
        if archive_list.drop(ini, [INVALIDATION_BSA]):
            log(f"Took {INVALIDATION_BSA} out of SArchiveList")
        ini.save()
    data = find_ci(game_folder, "Data")
    if data and (data / INVALIDATION_BSA).is_file():
        (data / INVALIDATION_BSA).unlink()
        log(f"Removed {INVALIDATION_BSA}")
