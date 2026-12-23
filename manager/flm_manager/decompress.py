"""Stores the game's own archives uncompressed, in place of the FO3 and FNV BSA Decompressors.

The game inflates every mesh, texture and misc file it streams in from a
compressed archive, on the same threads that load the world. Stored
uncompressed, those reads are plain copies, which cuts the hitch when new
areas load in. The cost is disk space: the archives roughly double.

An archive that would grow past what the engine can read is written as
several ("Fallout - Meshes.bsa" and "Fallout - Meshes2.bsa"). DLC parts load
by name like any DLC archive; the base game's have to be added to
SArchiveList, which on_parts does before the original is replaced, so a run
that stops halfway never leaves files the game cannot find.

Originals are copied to a backup folder first (unless the user says not to),
so undo puts them back exactly. Archives that hold nothing compressed, like
the voice and sound ones, are left alone. A file whose data is damaged in
the original archive stays compressed, exactly as it was, so the game reads
it the way it always has.

The New Vegas decompressor on Nexus also re-encodes some sound effects. That
is not done here.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from flm_manager import bsa
from flm_manager.games import Game, find_ci

GIB = 2**30
OnParts = Callable[[str, list[str]], None]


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
                compressed = bsa.is_compressed(path) and bsa.read(path).any_compressed()
            except (OSError, bsa.BsaError):
                compressed = None
        out.append(ArchiveState(name, path, compressed, (backup_dir / name).is_file()))
    return out


# -- which archives were split, and into what --

def _parts_file(backup_dir: Path) -> Path:
    return backup_dir.parent / "bsa_parts.json"


def read_parts(backup_dir: Path) -> dict[str, list[str]]:
    """{archive: [extra archives holding the rest of it]} for the ones that were split."""
    try:
        data = json.loads(_parts_file(backup_dir).read_text())
        return {k: list(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_parts(backup_dir: Path, parts: dict[str, list[str]]) -> None:
    f = _parts_file(backup_dir)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(parts, indent=1))
    tmp.replace(f)


def part_names(data: Path, name: str, count: int, known: list[str], game: Game) -> list[str]:
    """Names for count extra parts: "Fallout - Textures.bsa" gives Textures3 when Textures2 is taken."""
    out = list(known[:count])
    base = re.sub(r"\d+$", "", name[: -len(".bsa")])
    taken = {n.lower() for n in game.vanilla_bsas} | {n.lower() for n in out}
    n = 2
    while len(out) < count:
        candidate = f"{base}{n}.bsa"
        if candidate.lower() not in taken and not find_ci(data, candidate):
            out.append(candidate)
        n += 1
    return out


# -- doing it --

def _clear_leftovers(folder: Path) -> None:
    """Partial files from a run that was stopped or failed."""
    for pattern in ("*.flm-new", "*.flm-tmp"):
        for p in folder.glob(pattern):
            p.unlink(missing_ok=True)


def _check_space(jobs, game_folder: Path, backup_dir: Path, keep_originals: bool) -> None:
    """Enough room for the bigger archives, for one original beside its replacement, and for the backups."""
    grow = sum(new - s.path.stat().st_size for s, _, _, new in jobs)
    need_game = grow + max(s.path.stat().st_size for s, _, _, _ in jobs)
    need_backup = sum(s.path.stat().st_size for s, _, _, _ in jobs if keep_originals and not s.backed_up)
    backup_dir.mkdir(parents=True, exist_ok=True)
    same = os.stat(game_folder).st_dev == os.stat(backup_dir).st_dev
    if same:
        need_game += need_backup
    for where, folder, need in (("the game's drive", game_folder, need_game),
                                ("the mod library's drive, for the backups", backup_dir, 0 if same else need_backup)):
        free = shutil.disk_usage(folder).free
        if free < need:
            raise OSError(f"Not enough free space on {where}: about {need / GIB:.1f} GiB needed, {free / GIB:.1f} GiB free")


def apply(game_folder: Path, game: Game, backup_dir: Path, keep_originals: bool, log,
          progress: Callable[[str, int, int], None] | None = None, on_parts: OnParts | None = None,
          limit: int = bsa.MAX_ARCHIVE) -> int:
    """Decompresses every vanilla archive that needs it. Returns how many were rewritten.

    on_parts(archive, extra names) is called when an archive had to be split,
    once its extra parts are in place and before the original is replaced.
    """
    data = find_ci(game_folder, "Data") or game_folder / "Data"
    if data.is_dir():
        _clear_leftovers(data)
    todo = [s for s in scan(game_folder, game, backup_dir) if s.compressed and s.path]
    if not todo:
        log("Every game archive is already uncompressed")
        return 0
    jobs = []
    for s in todo:
        archive = bsa.read(s.path)
        sizes = bsa.uncompressed_sizes(archive)
        jobs.append((s, archive, bsa.plan_parts(archive, sizes, limit), sum(sum(row) for row in sizes)))
    _check_space(jobs, game_folder, backup_dir, keep_originals)
    recorded = read_parts(backup_dir)
    for s, archive, parts, _ in jobs:
        _one(s, archive, parts, data, game, backup_dir, keep_originals, recorded, log, progress, on_parts)
    return len(jobs)


def _one(s: ArchiveState, archive: bsa.Archive, parts, data: Path, game: Game, backup_dir: Path, keep_originals: bool,
         recorded: dict[str, list[str]], log, progress, on_parts: OnParts | None) -> None:
    assert s.path
    extra = part_names(data, s.name, len(parts) - 1, recorded.get(s.name, []), game)
    log(f"Decompressing {s.name} ({s.path.stat().st_size // 2**20} MiB)"
        + (f" into {len(parts)} archives, since the game cannot read one that big" if extra else ""))
    if keep_originals and not s.backed_up:
        partial = backup_dir / (s.name + ".part")
        shutil.copy2(s.path, partial)
        partial.replace(backup_dir / s.name)
    finals = [s.path] + [data / n for n in extra]
    temps = [p.with_name(p.name + ".flm-new") for p in finals]
    try:
        result = bsa.decompress_parts(archive, parts, temps, (lambda d, t: progress(s.name, d, t)) if progress else None)
        # Keep the archive's date, which some tools and the game's own
        # invalidation compare against loose files
        stat = s.path.stat()
        for t in temps:
            os.utime(t, (stat.st_atime, stat.st_mtime))
        if extra:
            recorded[s.name] = extra
            _save_parts(backup_dir, recorded)
            for t, p in list(zip(temps, finals))[1:]:
                t.replace(p)
            if on_parts:
                on_parts(s.name, extra)
        temps[0].replace(s.path)
    except BaseException:
        _clear_leftovers(data)
        raise
    log(f"  {result.inflated} files inflated, now " + " + ".join(f"{p.stat().st_size // 2**20} MiB" for p in finals))
    if extra:
        log("  The rest is in " + ", ".join(extra))
    if result.no_end_marker:
        log(f"  {len(result.no_end_marker)} packed without their end marker by Bethesda's tool, inflated in full anyway: "
            + ", ".join(result.no_end_marker))
    if result.kept:
        log(f"  {len(result.kept)} damaged in the original archive, kept compressed as they were: " + ", ".join(result.kept))


def undo(game_folder: Path, game: Game, backup_dir: Path, log, on_parts_gone: OnParts | None = None) -> int:
    """Puts the original archives back and removes the extra parts. Returns how many were restored."""
    data = find_ci(game_folder, "Data") or game_folder / "Data"
    recorded = read_parts(backup_dir)
    restored = 0
    for name in game.vanilla_bsas:
        saved = backup_dir / name
        if not saved.is_file():
            continue
        target = find_ci(data, name) or data / name
        partial = target.with_name(target.name + ".flm-new")
        shutil.copy2(saved, partial)
        partial.replace(target)
        saved.unlink()
        extra = recorded.pop(name, [])
        for n in extra:
            (data / n).unlink(missing_ok=True)
        if extra:
            _save_parts(backup_dir, recorded)
            if on_parts_gone:
                on_parts_gone(name, extra)
        log(f"Restored {name}" + (f" and removed {', '.join(extra)}" if extra else ""))
        restored += 1
    if not restored:
        log("No archive backups to restore. Steam or GOG's verify files puts the originals back.")
    return restored
