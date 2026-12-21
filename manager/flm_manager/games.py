"""What FLM-Manager knows about each game: its files, folders and ids.

Fallout 3 is the only game so far. New Vegas gets its own entry here once it
is ready (PLAN.md), and everything else reads from this table.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

from flm_manager import sources


def resource(rel: str) -> Path:
    """A file from the repository: bundled into the AppImage, or the checkout when run from source."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS")) / "repo" / rel
    return Path(__file__).resolve().parents[2] / rel


@dataclass(frozen=True)
class Game:
    key: str                         # fo3, fnv
    title: str
    exe: str                         # the game exe, case ignored
    launcher: str                    # the store's launcher exe
    se_loader: str                   # script extender loader
    se_name: str                     # FOSE, NVSE
    se_plugins: str                  # Data-relative plugins folder of the script extender
    my_games: str                    # Documents/My Games/<this>
    local_appdata: str               # AppData/Local/<this>, where plugins.txt lives
    ini_name: str                    # main game ini in My Games
    prefs_name: str
    default_ini: str                 # template in the game folder the game copies on first run
    steam_ids: tuple[int, ...]
    nexus_game: str
    masters: tuple[str, ...]         # base game and DLC masters, in load order
    vanilla_bsas: tuple[str, ...]    # Data-relative
    our_plugin: str                  # this repo's plugin file name
    our_plugin_ini: str
    our_plugin_build: str            # repository path of the built DLL (AppImage bundle)
    our_plugin_default_ini: str      # repository path of the default ini
    known_runtime: str               # the exe version the script extender and our plugin need
    notes: tuple[str, ...] = field(default_factory=tuple)

    def find_exe(self, folder: Path) -> Path | None:
        """The game's exe in this folder, whatever its case."""
        return find_ci(folder, self.exe)

    def is_game_folder(self, folder: Path) -> bool:
        return folder.is_dir() and self.find_exe(folder) is not None and find_ci(folder, "Data") is not None


def find_ci(folder: Path, name: str) -> Path | None:
    """An entry in folder named name, ignoring case, or None."""
    try:
        exact = folder / name
        if exact.exists():
            return exact
        lower = name.lower()
        for entry in folder.iterdir():
            if entry.name.lower() == lower:
                return entry
    except OSError:
        pass
    return None


def exists_ci(root: Path, rel: str) -> bool:
    """Whether root/rel exists, rel written with forward slashes in any case."""
    here: Path | None = root
    for part in rel.split("/"):
        here = find_ci(here, part) if here else None
    return here is not None


FALLOUT3 = Game(
    key="fo3",
    title="Fallout 3",
    exe="Fallout3.exe",
    launcher="FalloutLauncher.exe",
    se_loader="fose_loader.exe",
    se_name="FOSE",
    se_plugins="fose/plugins",
    my_games="Fallout3",
    local_appdata="Fallout3",
    ini_name="Fallout.ini",
    prefs_name="FalloutPrefs.ini",
    default_ini="Fallout_default.ini",
    steam_ids=(sources.STEAM_FO3_GOTY, sources.STEAM_FO3),
    nexus_game=sources.NEXUS_GAME_FO3,
    masters=("Fallout3.esm", "Anchorage.esm", "ThePitt.esm", "BrokenSteel.esm", "PointLookout.esm", "Zeta.esm"),
    vanilla_bsas=(
        "Fallout - Meshes.bsa", "Fallout - Textures.bsa", "Fallout - Misc.bsa",
        "Fallout - Sound.bsa", "Fallout - Voices.bsa", "Fallout - MenuVoices.bsa",
        "Anchorage - Main.bsa", "Anchorage - Sounds.bsa",
        "ThePitt - Main.bsa", "ThePitt - Sounds.bsa",
        "BrokenSteel - Main.bsa", "BrokenSteel - Sounds.bsa",
        "PointLookout - Main.bsa", "PointLookout - Sounds.bsa",
        "Zeta - Main.bsa", "Zeta - Sounds.bsa",
    ),
    our_plugin="fo3_linux.dll",
    our_plugin_ini="fo3_linux.ini",
    our_plugin_build="build/Fallout_3/fo3_linux.dll",
    our_plugin_default_ini="Fallout_3/fo3_linux.ini",
    known_runtime="1.7.0.3",
)

GAMES: tuple[Game, ...] = (FALLOUT3,)


def by_key(key: str) -> Game:
    for g in GAMES:
        if g.key == key:
            return g
    raise KeyError(key)


def bundled() -> list[str]:
    """Every repository file the app needs, for manager/build_appimage.sh to put in the AppImage."""
    files = ["manager/flm-manager.png", "manager/flm_manager/known_mods.json"]
    for g in GAMES:
        files += [g.our_plugin_build, g.our_plugin_default_ini]
    return files
