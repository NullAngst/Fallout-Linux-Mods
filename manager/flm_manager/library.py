"""The mod library for one game install: staged mods, their order, and where it all lives.

Each mod is unpacked once into its own folder under the library, laid out as
it goes under Data. A top-level folder named Root holds files that go beside
the game's exe instead (script extenders, loaders). Nothing touches the game
until deploy.py copies or links the enabled mods in.

    ~/.local/share/flm-manager/<game>/<install>/
        state.json        mods in priority order, lowest first, enabled or not
        mods/<id>/        a mod's files
        downloads/        archives fetched through Nexus or dropped in
        deployed.json     what deploy put in the game, owned by which mod
        backup/           game files a mod replaced, put back on purge
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from flm_manager import archives, fomod
from flm_manager.finder import Install
from flm_manager.games import Game

ROOT_FOLDER = "Root"
# Things that only appear in a mod's Data folder; their presence marks the
# folder an archive's files should be installed from
DATA_MARKERS = {
    "meshes", "textures", "sound", "music", "menus", "fose", "nvse", "shaders", "video",
    "strings", "scripts", "lodsettings", "trees", "facegen", "distantlod", "grass", "config",
    "fonts", "interface", "materials", "shadersfx", "keywords", "mcm", "mits", "dllplugins",
}
DATA_EXTENSIONS = (".esp", ".esm", ".bsa")
ROOT_EXTENSIONS = (".exe", ".dll", ".asi")
# Files in an archive that are documentation, never installed
SKIP_NAMES = re.compile(r"(?i)^(readme.*|.*\.(txt|pdf|rtf|htm|html|md|url|jpg|png|psd)|changelog.*|license.*)$")


def base_dir() -> Path:
    root = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    return Path(root) / "flm-manager"


def slug(path: Path) -> str:
    """A folder name for an install: readable, and unique per game folder."""
    digest = hashlib.sha1(str(path.resolve()).encode()).hexdigest()[:8]
    name = re.sub(r"[^A-Za-z0-9._ -]+", "", path.name).strip() or "game"
    return f"{name} {digest}"


@dataclass
class Mod:
    id: str
    name: str
    enabled: bool = True
    version: str = ""
    source: str = ""            # archive file name, or "component:<key>"
    nexus_id: int | None = None
    file_id: int | None = None
    installed: float = field(default_factory=time.time)
    choices: dict = field(default_factory=dict)   # FOMOD choices, "step,group" -> [options]


STAGING = ".staging-"


class UnsafePath(Exception):
    pass


class Destinations:
    """Where a mod's files go inside its library folder.

    Mods are written for Windows, where "Textures/a.dds" and
    "textures/A.dds" are one file. A FOMOD's later option often replaces an
    earlier one's file spelled differently, so every path is matched to what
    this mod already has without regard to case. An installer is also only
    allowed to write inside the mod: a destination with ".." or a drive
    letter in it is refused.
    """

    def __init__(self) -> None:
        self.spelling: dict[str, str] = {}

    def place(self, dest: str) -> str:
        parts = [p for p in dest.replace("\\", "/").split("/") if p not in ("", ".")]
        if not parts or any(p == ".." or ":" in p for p in parts):
            raise UnsafePath(f"refusing to install to {dest!r}: it points outside the mod")
        here = ""
        for p in parts:
            key = f"{here}/{p}".lower()
            here = self.spelling.setdefault(key, f"{here}/{p}")
        return here[1:]


class Library:
    def __init__(self, game: Game, install: Install, root: Path | None = None):
        self.game = game
        self.install = install
        self.dir = (root or base_dir()) / game.key / slug(install.game)
        self.mods_dir = self.dir / "mods"
        self.downloads = self.dir / "downloads"
        self.backup = self.dir / "backup"
        self.state_file = self.dir / "state.json"
        self.deployed_file = self.dir / "deployed.json"
        for d in (self.mods_dir, self.downloads, self.backup):
            d.mkdir(parents=True, exist_ok=True)
        self.mods: list[Mod] = []
        self.load()

    # -- state --

    def load(self) -> None:
        self.mods = []
        try:
            data = json.loads(self.state_file.read_text())
            # Entries this version does not know are dropped, so a list written
            # by a newer version still loads instead of reading as empty
            fields = Mod.__dataclass_fields__
            self.mods = [Mod(**{k: v for k, v in m.items() if k in fields}) for m in data.get("mods", [])]
        except OSError:
            pass
        except (ValueError, TypeError, AttributeError):
            shutil.copy2(self.state_file, self.state_file.with_name("state.json.unreadable"))
        # Folders without an entry (copied in by hand) are listed, turned off
        known = {m.id for m in self.mods}
        for d in sorted(self.mods_dir.iterdir()):
            if d.is_dir() and d.name not in known and not d.name.startswith("."):
                self.mods.append(Mod(d.name, d.name, enabled=False))

    def save(self) -> None:
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"game": str(self.install.game), "mods": [asdict(m) for m in self.mods]}, indent=1))
        tmp.replace(self.state_file)

    def get(self, mod_id: str) -> Mod | None:
        return next((m for m in self.mods if m.id == mod_id), None)

    def path(self, mod: Mod) -> Path:
        return self.mods_dir / mod.id

    def new_id(self, name: str) -> str:
        base = re.sub(r"[^A-Za-z0-9._ -]+", "", name).strip()[:60] or "mod"
        candidate, n = base, 2
        while (self.mods_dir / candidate).exists() or self.get(candidate):
            candidate = f"{base} ({n})"
            n += 1
        return candidate

    def by_nexus(self, nexus_id: int) -> Mod | None:
        return next((m for m in self.mods if m.nexus_id == nexus_id), None)

    def move(self, mod_id: str, delta: int) -> None:
        i = next(i for i, m in enumerate(self.mods) if m.id == mod_id)
        j = max(0, min(len(self.mods) - 1, i + delta))
        self.mods.insert(j, self.mods.pop(i))
        self.save()

    def reorder(self, ids: list[str]) -> None:
        """Puts the mods in this order. Any it does not name keep their place at the end."""
        place = {mod_id: i for i, mod_id in enumerate(ids)}
        self.mods.sort(key=lambda m: place.get(m.id, len(place)))
        self.save()

    def set_enabled(self, mod_id: str, enabled: bool) -> None:
        mod = self.get(mod_id)
        if mod:
            mod.enabled = enabled
            self.save()

    def remove(self, mod_id: str) -> None:
        """Takes a mod out of the library. Deploy again to take it out of the game."""
        mod = self.get(mod_id)
        if not mod:
            return
        shutil.rmtree(self.path(mod), ignore_errors=True)
        self.mods.remove(mod)
        self.save()

    # -- adding --

    def add_folder(self, name: str, files: list[tuple[Path, str]], **meta) -> Mod:
        """Stages a mod from (source file, game-relative destination) pairs.

        A destination starting with Root/ goes beside the exe; everything else
        under Data. Replaces a mod of the same id if meta gives one.
        """
        mod_id = meta.pop("id", None) or self.new_id(name)
        target = self.mods_dir / mod_id
        # Left by a crash in the middle of an install
        for old in self.mods_dir.glob(STAGING + "*"):
            shutil.rmtree(old, ignore_errors=True)
        work = Path(tempfile.mkdtemp(prefix=STAGING, dir=self.mods_dir))
        where = Destinations()
        try:
            for src, dest in files:
                out = work / where.place(dest)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, out)
            if target.exists():
                shutil.rmtree(target)
            work.rename(target)
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)
            raise
        existing = self.get(mod_id)
        if existing:
            existing.name = name
            for k, v in meta.items():
                setattr(existing, k, v)
            existing.installed = time.time()
            mod = existing
        else:
            mod = Mod(mod_id, name, **meta)
            self.mods.append(mod)
        self.save()
        return mod


def find_data_root(folder: Path) -> tuple[Path, Path | None]:
    """(folder to install into Data, folder to install beside the exe or None) for an unpacked archive."""
    here = folder
    # Step through lone wrapper folders: "ModName v1.2/Data/..." and the like
    for _ in range(4):
        entries = [p for p in here.iterdir() if not p.name.startswith(".")]
        dirs = [p for p in entries if p.is_dir()]
        files = [p for p in entries if p.is_file() and not SKIP_NAMES.match(p.name)]
        data = next((d for d in dirs if d.name.lower() == "data"), None)
        if data:
            return data, here
        if any(d.name.lower() in DATA_MARKERS for d in dirs) or any(f.suffix.lower() in DATA_EXTENSIONS for f in files):
            return here, None
        if len(dirs) == 1 and not files:
            here = dirs[0]
            continue
        break
    # Loaders and DLLs with nothing for Data: the whole thing goes beside the exe
    if any(p.suffix.lower() in ROOT_EXTENSIONS for p in here.rglob("*") if p.is_file()):
        return here / "__none__", here
    return here, None


def plan_plain(folder: Path) -> list[tuple[Path, str]]:
    """Files to stage from an unpacked archive with no FOMOD."""
    data, root = find_data_root(folder)
    out: list[tuple[Path, str]] = []
    if data.is_dir():
        for p in data.rglob("*"):
            if p.is_file() and not (p.parent == data and SKIP_NAMES.match(p.name)):
                out.append((p, p.relative_to(data).as_posix()))
    if root:
        for p in root.iterdir():
            if p.is_file() and p.suffix.lower() in ROOT_EXTENSIONS + (".ini", ".cfg", ".toml", ".json"):
                out.append((p, f"{ROOT_FOLDER}/{p.name}"))
    return out


def unpack(archive: Path, scratch: Path) -> tuple[Path, fomod.Installer | None]:
    """The folder to install from, and its FOMOD installer if it has one.

    An archive is unpacked into scratch. A folder (a mod someone extracted by
    hand) is read where it is; nothing in it is changed.
    """
    if archive.is_dir():
        folder = archive
    else:
        archives.extract(archive, scratch)
        folder = scratch
    root = fomod.find_root(folder)
    return folder, fomod.load(root) if root else None
