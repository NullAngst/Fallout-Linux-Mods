"""Puts the enabled mods into the game folder, and takes them out again.

Mods are hard-linked in when the library and the game share a filesystem
(instant, no extra space) and copied otherwise. When two mods ship the same
file, the one lower in the list wins, as in MO2 and Vortex.

Linux cares about case and Wine does not, so "Textures/foo.dds" from one mod
and "textures/Foo.dds" from the game are the same file here too: every path
is matched to what is already on disk without regard to case.

Game files a mod replaces are moved to the library's backup folder first and
put back by purge, so the game folder ends up exactly as it started.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from flm_manager.library import ROOT_FOLDER, Library

# Settings files players edit in the game folder: their edits are copied back
# to the mod before a redeploy so they are not lost
EDITABLE = (".ini", ".cfg", ".toml", ".json", ".txt")


@dataclass
class Result:
    linked: int = 0
    copied: int = 0
    removed: int = 0
    backed_up: int = 0
    restored: int = 0
    kept_edits: int = 0
    plugins_added: list[str] = field(default_factory=list)
    plugins_removed: list[str] = field(default_factory=list)


class CaseMap:
    """Finds the on-disk spelling of game paths, case ignored, with a cache per folder."""

    def __init__(self, root: Path):
        self.root = root
        self.cache: dict[Path, dict[str, str]] = {}

    def _listing(self, folder: Path) -> dict[str, str]:
        if folder not in self.cache:
            try:
                self.cache[folder] = {p.name.lower(): p.name for p in folder.iterdir()}
            except OSError:
                self.cache[folder] = {}
        return self.cache[folder]

    def real(self, rel: str) -> Path:
        here = self.root
        for part in rel.split("/"):
            name = self._listing(here).get(part.lower(), part)
            here = here / name
        return here

    def added(self, path: Path) -> None:
        self._listing(path.parent)[path.name.lower()] = path.name

    def gone(self, path: Path) -> None:
        self._listing(path.parent).pop(path.name.lower(), None)


def game_relative(mod_rel: str) -> str:
    """Where a staged file goes, relative to the game folder."""
    first, _, rest = mod_rel.partition("/")
    if first.lower() == ROOT_FOLDER.lower() and rest:
        return rest
    return f"Data/{mod_rel}"


def winners(lib: Library) -> dict[str, tuple[str, str, Path]]:
    """{lowercase game path: (game path, mod id, staged file)} for every enabled mod, last one winning."""
    out: dict[str, tuple[str, str, Path]] = {}
    for mod in lib.mods:
        if not mod.enabled:
            continue
        base = lib.path(mod)
        if not base.is_dir():
            continue
        for dirpath, _, files in os.walk(base):
            for f in files:
                src = Path(dirpath) / f
                rel = game_relative(src.relative_to(base).as_posix())
                out[rel.lower()] = (rel, mod.id, src)
    return out


def conflicts(lib: Library, on: set[str] | None = None) -> dict[str, dict[str, list[str]]]:
    """For each mod: files it wins ("wins": [...]) and files another mod takes from it ("loses": [...]).

    on is which mods to count, when not the ones enabled in the original.
    """
    owners: dict[str, list[str]] = {}
    for mod in lib.mods:
        if not (mod.enabled if on is None else mod.id in on) or not lib.path(mod).is_dir():
            continue
        base = lib.path(mod)
        for dirpath, _, files in os.walk(base):
            for f in files:
                rel = game_relative((Path(dirpath) / f).relative_to(base).as_posix()).lower()
                owners.setdefault(rel, []).append(mod.id)
    out: dict[str, dict[str, list[str]]] = {}
    for rel, ids in owners.items():
        if len(ids) < 2:
            continue
        for i in ids[:-1]:
            out.setdefault(i, {"wins": [], "loses": []})["loses"].append(rel)
        out.setdefault(ids[-1], {"wins": [], "loses": []})["wins"].append(rel)
    return out


def _load(lib: Library) -> dict:
    try:
        return json.loads(lib.deployed_file.read_text())
    except (OSError, ValueError):
        return {"files": {}, "dirs": []}


def _save(lib: Library, files: dict, dirs: list[str]) -> None:
    tmp = lib.deployed_file.with_suffix(".tmp")
    tmp.write_text(json.dumps({"files": files, "dirs": sorted(set(dirs))}, indent=0))
    tmp.replace(lib.deployed_file)


def _stamp(src: Path) -> list[int]:
    """What tells whether a staged file changed since it was deployed."""
    st = src.stat()
    return [st.st_size, st.st_mtime_ns]


def _unchanged(info: dict, src: Path, dest: Path) -> bool:
    """Whether what is in the game is still this staged file.

    A link is the same file. A copy (library and game on different drives) is
    left alone while the staged file has not changed since it was copied, so
    a redeploy does not write every file again or undo what was done to it in
    the game, such as the date that sets a plugin's place in the load order.
    """
    try:
        if os.path.samefile(dest, src):
            return True
        return info.get("stamp") == _stamp(src)
    except OSError:
        return False


def _place(src: Path, dest: Path, res: Result) -> None:
    try:
        os.link(src, dest)
        res.linked += 1
    except OSError:
        # Through a temporary name, so a full disk leaves no half-written file
        part = dest.with_name(dest.name + ".flm-part")
        try:
            shutil.copy2(src, part)
            part.replace(dest)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
        res.copied += 1


def _is_plugin(rel: str) -> bool:
    low = rel.lower()
    return low.startswith("data/") and low.count("/") == 1 and low.endswith((".esp", ".esm"))


def _keep_edits(lib: Library, old_files: dict, cmap: CaseMap, res: Result) -> None:
    for rel, info in old_files.items():
        if not rel.lower().endswith(EDITABLE):
            continue
        mod = lib.get(info.get("mod", ""))
        if not mod:
            continue
        dest = cmap.real(rel)
        src = lib.path(mod) / info.get("src", "")
        try:
            if dest.is_file() and src.is_file() and not os.path.samefile(dest, src) and dest.stat().st_mtime > src.stat().st_mtime:
                shutil.copy2(dest, src)
                res.kept_edits += 1
        except OSError:
            continue


def _remove_ours(lib: Library, rel: str, cmap: CaseMap, res: Result) -> None:
    dest = cmap.real(rel)
    if dest.is_file() or dest.is_symlink():
        dest.unlink()
        cmap.gone(dest)
        res.removed += 1
    saved = lib.backup / rel
    if saved.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(saved), dest)
        cmap.added(dest)
        res.restored += 1


def _prune(lib: Library, dirs: list[str], cmap: CaseMap, keep: set[str]) -> list[str]:
    left = []
    for rel in sorted(set(dirs), key=lambda d: d.count("/"), reverse=True):
        if rel.lower() in keep:
            left.append(rel)
            continue
        path = cmap.real(rel)
        try:
            path.rmdir()
            cmap.gone(path)
        except OSError:
            if path.is_dir():
                left.append(rel)
    return left


def deploy(lib: Library, log=print) -> Result:
    """Puts every enabled mod's files in the game and takes out what no longer belongs."""
    res = Result()
    game = lib.install.game
    cmap = CaseMap(game)
    old = _load(lib)
    old_files: dict = old.get("files", {})
    _keep_edits(lib, old_files, cmap, res)

    new = winners(lib)
    new_files: dict = {}
    created: list[str] = list(old.get("dirs", []))

    # Files no longer deployed, or now coming from another mod: take ours out
    for rel_key, info in list(old_files.items()):
        rel = info.get("path", rel_key)
        win = new.get(rel.lower())
        if win and win[1] == info.get("mod"):
            mod = lib.get(win[1])
            if mod and win[2] == lib.path(mod) / info.get("src", ""):
                continue
        _remove_ours(lib, rel, cmap, res)
        if _is_plugin(rel) and not win:
            res.plugins_removed.append(rel.split("/", 1)[1])
        old_files.pop(rel_key, None)
    still_ours = {info.get("path", k).lower() for k, info in old_files.items()}

    before = {info.get("path", k).lower(): info for k, info in old_files.items()}
    try:
        _place_all(lib, new, before, still_ours, cmap, new_files, created, res)
    except BaseException:
        # Stopped halfway (a full disk, say). Record what is in the game now,
        # old files not reached yet included, so the next deploy or purge
        # knows which files are ours and which are the game's.
        done = {k.lower() for k in new_files}
        left = {info.get("path", k): info for k, info in old_files.items() if info.get("path", k).lower() not in done}
        _save(lib, {**left, **new_files}, created)
        raise

    keep_dirs = set()
    for rel in new_files:
        parts = rel.lower().split("/")[:-1]
        for i in range(1, len(parts) + 1):
            keep_dirs.add("/".join(parts[:i]))
    dirs = _prune(lib, created, cmap, keep_dirs)
    _save(lib, new_files, dirs)
    log(f"Deployed {len(new_files)} files ({res.linked} linked, {res.copied} copied); "
        f"{res.removed} removed, {res.backed_up} game files backed up, {res.restored} restored")
    if res.kept_edits:
        log(f"Kept your edits to {res.kept_edits} settings file(s)")
    return res


def _place_all(lib: Library, new: dict, before: dict, still_ours: set[str], cmap: CaseMap,
               new_files: dict, created: list[str], res: Result) -> None:
    game = lib.install.game
    for key, (rel, mod_id, src) in new.items():
        mod = lib.get(mod_id)
        dest = cmap.real(rel)
        # Recorded and backed up under the spelling already on disk
        rel = dest.relative_to(game).as_posix()
        record = {"path": rel, "mod": mod_id, "src": src.relative_to(lib.path(mod)).as_posix()}
        # Recorded before anything moves: if this file fails, its original is
        # already in the backup folder and purge has to know to put it back
        new_files[rel] = record
        if key in still_ours and dest.is_file() and _unchanged(before.get(key, {}), src, dest):
            record["stamp"] = _stamp(src)
            continue
        # Create missing folders, remembering which were ours
        if "/" in rel:
            walk = ""
            for part in rel.rsplit("/", 1)[0].split("/"):
                walk = f"{walk}/{part}" if walk else part
                p = cmap.real(walk)
                if not p.exists():
                    p.mkdir()
                    cmap.added(p)
                    created.append(walk)
        dest = cmap.real(rel)
        if dest.exists() or dest.is_symlink():
            saved = lib.backup / rel
            if key not in still_ours and not saved.exists():
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dest), saved)
                res.backed_up += 1
            else:
                dest.unlink()
            cmap.gone(dest)
        _place(src, dest, res)
        cmap.added(dest)
        record["stamp"] = _stamp(src)
        if _is_plugin(rel) and key not in still_ours:
            res.plugins_added.append(rel.split("/", 1)[1])


def purge(lib: Library, log=print) -> Result:
    """Takes every deployed file out and puts back what they replaced."""
    res = Result()
    cmap = CaseMap(lib.install.game)
    old = _load(lib)
    _keep_edits(lib, old.get("files", {}), cmap, res)
    for rel_key, info in old.get("files", {}).items():
        rel = info.get("path", rel_key)
        _remove_ours(lib, rel, cmap, res)
        if _is_plugin(rel):
            res.plugins_removed.append(rel.split("/", 1)[1])
    _prune(lib, old.get("dirs", []), cmap, set())
    _save(lib, {}, [])
    log(f"Purged: {res.removed} files removed, {res.restored} game files restored")
    return res


def deployed_owner(lib: Library) -> dict[str, str]:
    """{lowercase game path: mod id} as last deployed."""
    return {info.get("path", k).lower(): info.get("mod", "") for k, info in _load(lib).get("files", {}).items()}
