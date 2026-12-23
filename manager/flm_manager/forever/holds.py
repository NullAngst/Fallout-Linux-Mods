"""What a mod is made of, and so whether a Forever engine can use it.

The engines read plugins, archives and loose files the way the game does.
They never load a DLL: the script functions of xNVSE, JIP LN and a few others
are built in, and a DLL that patches the original engine has nothing to patch.
So a mod that is only a DLL is not used, and one that has a DLL among other
files may or may not work without it.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from flm_manager.library import ROOT_FOLDER, Library, Mod

EXTENDER_FOLDERS = ("nvse/plugins/", "fose/plugins/")


@dataclass(frozen=True)
class Holds:
    plugins: int = 0
    archives: int = 0
    dlls: int = 0
    files: int = 0       # loose files the engine can read

    @property
    def usable(self) -> bool:
        return bool(self.plugins or self.archives or self.files)

    @property
    def text(self) -> str:
        parts = [name for n, name in ((self.dlls, "DLL"), (self.plugins, "plugins"), (self.archives, "archives"), (self.files, "files")) if n]
        return ", ".join(parts).capitalize().replace("Dll", "DLL") if parts else "Nothing"

    @property
    def in_forever(self) -> str:
        if not self.usable:
            return "Not used"
        return "All but its DLL" if self.dlls else "Used"


def of_mod(lib: Library, m: Mod) -> Holds:
    """The same for an installed mod, remembered until it is installed again: a big one has tens of thousands of files."""
    return _remembered(lib.path(m), m.installed)


@lru_cache(maxsize=2000)
def _remembered(mod_dir: Path, _installed: float) -> Holds:
    return of(mod_dir)


def of(mod_dir: Path) -> Holds:
    plugins = archives = dlls = files = 0
    if mod_dir.is_dir():
        for p in mod_dir.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(mod_dir).as_posix().lower()
            ext = p.suffix.lower()
            top = "/" not in rel
            if ext == ".dll":
                dlls += 1
            elif rel.startswith(ROOT_FOLDER.lower() + "/") or rel.startswith(EXTENDER_FOLDERS):
                # Beside the exe, or a DLL's own settings: both only matter to the original engine
                continue
            elif top and ext in (".esp", ".esm"):
                plugins += 1
            elif top and ext == ".bsa":
                archives += 1
            else:
                files += 1
    return Holds(plugins, archives, dlls, files)
