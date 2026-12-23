"""Makes a Forever build's own copy of the game, so the original is never involved again.

On btrfs, XFS and the other filesystems that can, the clone is a reflink:
two sets of files sharing the same disk blocks, where changing one leaves the
other alone. It takes seconds and almost no space. Anywhere else it is a full
copy.

A reflink only works inside one filesystem. The clone goes in the mod library
when that is on the game's drive, or in a folder beside the game when it is
not.

Mods that are deployed in the game stay out of the clone: it gets the game's
own files, taken from the backup where a mod replaced one.
"""

from __future__ import annotations

import errno
import fcntl
import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from flm_manager import deploy
from flm_manager.ini_fixes import INVALIDATION_BSA
from flm_manager.library import Library
from flm_manager.steps.download import TOOLS_FOLDER

FICLONE = 0x40049409          # linux/fs.h
MARK = ".flm-clone"           # in a clone's top folder; nothing without it is ever deleted
SPARE = 1_000_000_000


@dataclass
class Clone:
    path: Path
    shared: bool                                     # reflinked, so it shares its space with the game
    sizes: dict[str, int] = field(default_factory=dict)   # the game's masters and archives when it was made


def _reflink(src: Path, dest: Path) -> None:
    with open(src, "rb") as a, open(dest, "wb") as b:
        fcntl.ioctl(b.fileno(), FICLONE, a.fileno())


def can_share(sample: Path, folder: Path) -> bool:
    """Whether files of sample's drive can be reflinked into folder."""
    probe = folder / ".flm-reflink-test"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        _reflink(sample, probe)
        return True
    except OSError:
        return False
    finally:
        probe.unlink(missing_ok=True)


def beside(game: Path, title: str) -> Path:
    return game.parent / f"{game.name} ({title})"


def files(lib: Library) -> dict[str, Path]:
    """{game-relative path: file to take it from} for the game as it is without mods."""
    game = lib.install.game
    ours = deploy.deployed_owner(lib)
    out: dict[str, Path] = {}
    for dirpath, dirs, names in os.walk(game, followlinks=True):   # Data may be a link to another drive
        dirs[:] = [d for d in dirs if d != TOOLS_FOLDER]
        for n in names:
            p = Path(dirpath) / n
            rel = p.relative_to(game).as_posix()
            if rel.lower() in ours or n.endswith(".flm-part") or n == INVALIDATION_BSA or not p.is_file():
                continue
            out[rel] = p
    if lib.backup.is_dir():
        for p in lib.backup.rglob("*"):
            rel = p.relative_to(lib.backup).as_posix()
            if p.is_file() and rel.lower() in ours:
                out[rel] = p
    return out


def _sizes(found: dict[str, Path]) -> dict[str, int]:
    """Sizes of the files setup steps change. Dates are no use: they hold the load order."""
    return {rel.lower(): p.stat().st_size for rel, p in found.items()
            if rel.lower().startswith("data/") and rel.count("/") == 1 and rel.lower().endswith((".esm", ".bsa"))}


def stale(lib: Library, clone: Clone) -> bool:
    """Whether the game's own files changed since the clone was made (a setup step, a game update)."""
    return _sizes(files(lib)) != clone.sizes


def make(lib: Library, title: str, inside: Path, log) -> Clone:
    """Clones the game to inside, or beside the game when only that can share space."""
    found = files(lib)
    if not found:
        raise RuntimeError(f"{lib.install.game} has no files to clone")
    sample = max(found.values(), key=lambda p: p.stat().st_size)
    total = sum(p.stat().st_size for p in found.values())
    place, shared = inside, True
    if not can_share(sample, inside.parent):
        place = beside(lib.install.game, title)
        if not can_share(sample, place.parent):
            place, shared = _roomiest(total, inside, place), False
    log(f"Cloning {len(found)} files ({total / 1e9:.1f} GB) to {place}")
    log("The clone shares its disk space with the game" if shared else "This drive cannot share space between copies, so it is a full copy")
    work = place.with_name(place.name + ".part")
    _delete(work)
    work.mkdir(parents=True)
    (work / MARK).write_text(json.dumps({"game": str(lib.install.game)}))
    try:
        done, shown = 0, 0
        for rel, src in found.items():
            dest = work / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if shared:
                try:
                    _reflink(src, dest)
                except OSError as e:
                    if e.errno not in (errno.EINVAL, errno.EOPNOTSUPP, errno.EXDEV):
                        raise
                    shutil.copyfile(src, dest)   # an empty file, or one on a drive of its own
            else:
                shutil.copyfile(src, dest)
            shutil.copystat(src, dest)
            done += src.stat().st_size
            if not shared and total and done * 10 // total > shown:
                shown = done * 10 // total
                log(f"  {shown * 10}%")
        _delete(place)
        work.rename(place)
    except BaseException:
        _delete(work)
        raise
    return Clone(place, shared, _sizes(found))


def _roomiest(total: int, *places: Path) -> Path:
    """The first place with room for a full copy."""
    for p in places:
        if shutil.disk_usage(p.parent).free > total + SPARE:
            return p
    free = max(shutil.disk_usage(p.parent).free for p in places)
    raise RuntimeError(f"A full copy of the game needs {(total + SPARE) / 1e9:.1f} GB, and the most there is on one drive is {free / 1e9:.1f} GB. "
                       "Nothing was copied.")


def _delete(folder: Path) -> None:
    """Deletes a clone. Refuses a folder that was not made here."""
    if not folder.exists():
        return
    if not (folder / MARK).is_file():
        raise RuntimeError(f"{folder} was not made by FLM-Manager, so it is left alone. Move it away and try again.")
    shutil.rmtree(folder)


def remove(clone: Clone) -> None:
    _delete(clone.path)
