"""Stores the game's own archives uncompressed, in place of FO3 BSA Decompressor.

The game inflates every mesh, texture and misc file it streams in from a
compressed archive, on the same threads that load the world. Stored
uncompressed, those reads are plain copies, which cuts the hitch when new
areas load in. The cost is disk space: the archives roughly double.

Originals are moved to a backup folder first (unless the user says not to),
so undo puts them back exactly. Archives that hold nothing compressed, like
the voice and sound ones, are left alone. A file whose data is damaged in
the original archive stays compressed, exactly as it was, so the game reads
it the way it always has.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from flm_manager import bsa
from flm_manager.games import Game, find_ci


@dataclass
class ArchiveState:
    name: str
    path: Path | None
    compressed: bool | None   # None when missing or unreadable
    backed_up: bool


def scan(game_folder: Path, game: Game, backup_dir: Path) -> list[ArchiveState]:
    data = find_ci(game_folder, "Data") or game_folder / "Data"
    out = []
    for name in game.vanilla_bsas:
        path = find_ci(data, name)
        compressed = None
        if path:
            try:
                compressed = bsa.read(path).needs_decompress()
            except (OSError, bsa.BsaError):
                compressed = None
        out.append(ArchiveState(name, path, compressed, (backup_dir / name).is_file()))
    return out


def _clear_leftovers(path: Path) -> None:
    """Partial files from a run that was stopped or failed."""
    for name in (path.name + ".flm-new", path.name + ".flm-new.flm-tmp", path.name + ".flm-tmp"):
        (path.parent / name).unlink(missing_ok=True)


def apply(game_folder: Path, game: Game, backup_dir: Path, keep_originals: bool, log, progress=None) -> int:
    """Decompresses every vanilla archive that needs it. Returns how many were rewritten."""
    states = scan(game_folder, game, backup_dir)
    for s in states:
        if s.path:
            _clear_leftovers(s.path)
    todo = [s for s in states if s.compressed]
    if not todo:
        log("Every game archive is already uncompressed")
        return 0
    need = sum(s.path.stat().st_size for s in todo) * 3
    free = shutil.disk_usage(game_folder).free
    if free < need:
        raise OSError(f"Not enough free space: about {need // 2**30 + 1} GiB needed in the game's drive, {free // 2**30} GiB free")
    done = 0
    for s in todo:
        assert s.path
        log(f"Decompressing {s.name} ({s.path.stat().st_size // 2**20} MiB)")
        if keep_originals and not s.backed_up:
            backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s.path, backup_dir / s.name)
        tmp = s.path.with_name(s.path.name + ".flm-new")
        try:
            result = bsa.decompress(s.path, tmp, progress=(lambda d, t, n=s.name: progress(n, d, t)) if progress else None)
        except BaseException:
            _clear_leftovers(s.path)
            raise
        stat = s.path.stat()
        tmp.replace(s.path)
        # Keep the archive's date, which some tools and the game's own
        # invalidation compare against loose files
        os.utime(s.path, (stat.st_atime, stat.st_mtime))
        log(f"  {result.inflated} files inflated, now {s.path.stat().st_size // 2**20} MiB")
        if result.no_end_marker:
            log(f"  {len(result.no_end_marker)} packed without their end marker by Bethesda's tool, inflated in full anyway: "
                + ", ".join(result.no_end_marker))
        if result.kept:
            log(f"  {len(result.kept)} damaged in the original archive, kept compressed as they were: " + ", ".join(result.kept))
        done += 1
    return done


def undo(game_folder: Path, game: Game, backup_dir: Path, log) -> int:
    data = find_ci(game_folder, "Data") or game_folder / "Data"
    restored = 0
    for name in game.vanilla_bsas:
        saved = backup_dir / name
        if saved.is_file():
            target = find_ci(data, name) or data / name
            shutil.copy2(saved, target)
            saved.unlink()
            log(f"Restored {name}")
            restored += 1
    if not restored:
        log("No archive backups to restore. Steam or GOG's verify files puts the originals back.")
    return restored
