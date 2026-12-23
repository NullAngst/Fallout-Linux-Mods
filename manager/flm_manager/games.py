"""What FLM-Manager knows about each game: its files, folders and ids.

Everything else reads from this table. A third game would be one more entry
here, its steps in components.py and its settings in game_config.py.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from flm_manager import sources


TICKS = tuple(f"manager/icons/tick_{n}.png" for n in ("dark", "dark@2x", "light", "light@2x"))
EPIC_DLL = "EOSSDK-Win32-Shipping.dll"
FONTS = tuple(f"manager/fonts/{n}.ttf" for n in ("IBMPlexSans-Regular", "IBMPlexSans-Medium", "IBMPlexSans-SemiBold", "IBMPlexMono-Regular"))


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
    known_runtime: str               # the exe version the script extender needs
    our_plugin: str = ""             # this repo's plugin file name; "" when the game has none
    our_plugin_ini: str = ""
    our_plugin_build: str = ""       # repository path of the built DLL (AppImage bundle)
    our_plugin_default_ini: str = "" # repository path of the default ini
    epic_folder: str = ""            # name used in My Games and AppData by the Epic build, when it differs
    custom_ini: str = ""             # an ini in My Games whose lines win over the main one
    nam_activates: bool = False      # a <plugin>.nam file in Data makes the game load that plugin whatever plugins.txt says
    mod_folder_example: str = ""     # shown on the Settings page

    def find_exe(self, folder: Path) -> Path | None:
        """The game's exe in this folder, whatever its case."""
        return find_ci(folder, self.exe)

    def is_game_folder(self, folder: Path) -> bool:
        return folder.is_dir() and self.find_exe(folder) is not None and find_ci(folder, "Data") is not None

    def is_epic(self, folder: Path) -> bool:
        """The Epic Games build, told by the library only Epic installs (the check MO2 and LOOT use)."""
        return find_ci(folder, EPIC_DLL) is not None

    def my_games_name(self, folder: Path) -> str:
        return self.epic_folder if self.epic_folder and self.is_epic(folder) else self.my_games

    def appdata_name(self, folder: Path) -> str:
        return self.epic_folder if self.epic_folder and self.is_epic(folder) else self.local_appdata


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
    known_runtime="1.7.0.3",
    our_plugin="fo3_linux.dll",
    our_plugin_ini="fo3_linux.ini",
    our_plugin_build="build/Fallout_3/fo3_linux.dll",
    our_plugin_default_ini="Fallout_3/fo3_linux.ini",
    mod_folder_example="~/Games/Fallout_Mods/Fallout_3",
)

# No plugin of ours here: New Vegas Tick Fix, which is maintained, already
# does what fo3_linux does for Fallout 3 (tick fix, hashtables, fast exit).
NEW_VEGAS = Game(
    key="fnv",
    title="Fallout: New Vegas",
    exe="FalloutNV.exe",
    launcher="FalloutNVLauncher.exe",
    se_loader="nvse_loader.exe",
    se_name="xNVSE",
    se_plugins="NVSE/Plugins",
    my_games="FalloutNV",
    local_appdata="FalloutNV",
    ini_name="Fallout.ini",
    prefs_name="FalloutPrefs.ini",
    default_ini="Fallout_default.ini",
    steam_ids=(sources.STEAM_FNV, sources.STEAM_FNV_EAST),
    nexus_game=sources.NEXUS_GAME_FNV,
    masters=("FalloutNV.esm", "DeadMoney.esm", "HonestHearts.esm", "OldWorldBlues.esm", "LonesomeRoad.esm",
             "GunRunnersArsenal.esm", "CaravanPack.esm", "ClassicPack.esm", "MercenaryPack.esm", "TribalPack.esm"),
    vanilla_bsas=(
        "Fallout - Meshes.bsa", "Fallout - Textures.bsa", "Fallout - Textures2.bsa", "Fallout - Misc.bsa",
        "Fallout - Sound.bsa", "Fallout - Voices1.bsa", "Update.bsa",
        "DeadMoney - Main.bsa", "DeadMoney - Sounds.bsa",
        "HonestHearts - Main.bsa", "HonestHearts - Sounds.bsa",
        "OldWorldBlues - Main.bsa", "OldWorldBlues - Sounds.bsa",
        "LonesomeRoad - Main.bsa", "LonesomeRoad - Sounds.bsa",
        "GunRunnersArsenal - Main.bsa", "GunRunnersArsenal - Sounds.bsa",
        "CaravanPack - Main.bsa", "ClassicPack - Main.bsa", "MercenaryPack - Main.bsa", "TribalPack - Main.bsa",
    ),
    known_runtime="1.4.0.525",
    epic_folder="FalloutNV_Epic",
    custom_ini="FalloutCustom.ini",   # read by JIP LN NVSE
    nam_activates=True,
    mod_folder_example="~/Games/Fallout_Mods/New_Vegas",
)

GAMES: tuple[Game, ...] = (FALLOUT3, NEW_VEGAS)


def by_key(key: str) -> Game:
    for g in GAMES:
        if g.key == key:
            return g
    raise KeyError(key)


def by_nexus(name: str) -> Game | None:
    """The game a Nexus link is for, by the name Nexus uses in its addresses."""
    return next((g for g in GAMES if g.nexus_game == name.lower()), None)


def in_folder(folder: Path) -> Game | None:
    """Which game a folder holds."""
    return next((g for g in GAMES if g.is_game_folder(folder)), None)


def bundled() -> list[str]:
    """Every repository file the app needs, for manager/build_appimage.sh to put in the AppImage."""
    files = ["manager/flm-manager.png", "manager/flm_manager/known_mods.json", "manager/fonts/OFL.txt", *FONTS, *TICKS]
    for g in GAMES:
        files += [f for f in (g.our_plugin_build, g.our_plugin_default_ini) if f]
    return files
