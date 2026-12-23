"""Step: the game's own archives stored uncompressed, and the ini lines an archive split in two needs."""

from __future__ import annotations

from pathlib import Path

from flm_manager import archive_list, decompress, ini_fixes
from flm_manager.bethesda_ini import BethesdaIni
from flm_manager.games import find_ci
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status


def _backup(s: Session) -> Path:
    return s.library.dir / "bsa_originals"


def _inis(s: Session, log: Log) -> list[BethesdaIni]:
    """Fallout.ini, and the default the game's launcher rebuilds it from, so a reset does not lose the new archives."""
    if not s.folders.my_games:
        raise RuntimeError("Could not find the game's Wine prefix, and an archive that has to be split needs its Fallout.ini changed. "
                           "Start the game once from its launcher, then try again.")
    path, created = ini_fixes.ensure_ini(s.game_dir, s.folders.my_games, s.game)
    if created:
        log(f"Created {path.name} from {s.game.default_ini}")
    out = [path]
    default = find_ci(s.game_dir, s.game.default_ini)
    if default:
        out.append(default)
    for p in out:
        ini_fixes.keep_original(p, log)
    return [BethesdaIni(p) for p in out]


def _list_parts(s: Session, log: Log, name: str, extra: list[str]) -> None:
    for ini in _inis(s, log):
        # A DLC's archives load by the plugin's name and are not in the list
        if archive_list.has(ini, name) and archive_list.add_after(ini, name, extra):
            ini.save()
            log(f"  Added {', '.join(extra)} to SArchiveList in {ini.path.name}")


def _unlist_parts(s: Session, log: Log, extra: list[str]) -> None:
    for ini in _inis(s, log):
        if archive_list.drop(ini, extra):
            ini.save()
            log(f"  Took {', '.join(extra)} out of SArchiveList in {ini.path.name}")


def _unlisted(s: Session) -> dict[str, list[str]]:
    """Split archives whose extra parts the game would not load, because its ini was reset since."""
    if not s.folders.my_games:
        return {}
    ini = BethesdaIni(ini_fixes.ini_path(s.folders.my_games, s.game))
    if not ini.lines:
        return {}
    data = find_ci(s.game_dir, "Data") or s.game_dir / "Data"
    out = {}
    for name, extra in decompress.read_parts(_backup(s)).items():
        missing = [n for n in extra if find_ci(data, n) and not archive_list.has(ini, n)]
        if missing and archive_list.has(ini, name):
            out[name] = missing
    return out


def status(s: Session) -> Status:
    present = [x for x in decompress.scan(s.game_dir, s.game, _backup(s)) if x.path]
    if not present:
        return Status(None, "No game archives found")
    unlisted = _unlisted(s)
    if unlisted:
        return Status(False, f"{', '.join(n for v in unlisted.values() for n in v)} missing from SArchiveList; run this step to add it")
    todo = [x.name for x in present if x.compressed]
    return Status(not todo, "All uncompressed" if not todo else f"{len(todo)} compressed")


def run(s: Session, log: Log, _archive: Path | None) -> None:
    def progress(name: str, done: int, total: int) -> None:
        if done == total or done % 2000 == 0:
            log(f"  {name}: {done}/{total}")
    for name, extra in _unlisted(s).items():
        _list_parts(s, log, name, extra)
    decompress.apply(s.game_dir, s.game, _backup(s), s.settings.keep_bsa_originals, log, progress,
                     on_parts=lambda name, extra: _list_parts(s, log, name, extra))


def can_undo(s: Session) -> bool:
    return any(x.backed_up for x in decompress.scan(s.game_dir, s.game, _backup(s)))


def undo(s: Session, log: Log) -> None:
    decompress.undo(s.game_dir, s.game, _backup(s), log, on_parts_gone=lambda _name, extra: _unlist_parts(s, log, extra))
