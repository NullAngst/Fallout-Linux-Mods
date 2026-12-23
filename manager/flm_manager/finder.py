"""Finds the game where Steam (native or Flatpak), Heroic, Lutris and Bottles keep it.

Only folders and the launchers' own config files are read; nothing is changed.
Each search stops a few levels down, so a large library takes a second or two.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from flm_manager.games import Game

HOME = Path.home()

STEAM_NATIVE = (HOME / ".steam/steam", HOME / ".local/share/Steam", HOME / ".steam/root")
STEAM_FLATPAK = (HOME / ".var/app/com.valvesoftware.Steam/data/Steam", HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam")
HEROIC_CONFIGS = (
    (HOME / ".config/heroic", "heroic"),
    (HOME / ".var/app/com.heroicgameslauncher.hgl/config/heroic", "heroic-flatpak"),
)
LUTRIS_GAMES = (HOME / ".config/lutris/games", HOME / ".local/share/lutris/games", HOME / ".var/app/net.lutris.Lutris/config/lutris/games")
BOTTLES_ROOTS = (
    (HOME / ".var/app/com.usebottles.bottles/data/bottles/bottles", "bottles-flatpak"),
    (HOME / ".local/share/bottles/bottles", "bottles"),
)
OTHER_ROOTS = (HOME / "Games", HOME / ".wine/drive_c", HOME / "GOG Games")
SKIP = {"windows", "users", "programdata", "proton_dist", "shadercache", "compatdata", "temp", "__pycache__"}

STORE_NAMES = {
    "steam": "Steam",
    "steam-flatpak": "Steam (Flatpak)",
    "heroic": "Heroic",
    "heroic-flatpak": "Heroic (Flatpak)",
    "lutris": "Lutris",
    "bottles": "Bottles",
    "bottles-flatpak": "Bottles (Flatpak)",
    "other": "Other",
}


@dataclass(frozen=True)
class Install:
    game: Path                 # folder holding the exe and Data
    store: str                 # a key of STORE_NAMES
    steam_root: Path | None = None
    steam_app: int | None = None
    heroic_config: Path | None = None   # GamesConfig/<app>.json for Heroic games; may not exist
    heroic_app: str = ""                # Heroic's id for the game, and which of its stores it is from
    heroic_runner: str = ""
    lutris_config: Path | None = None
    bottle: Path | None = None          # the bottle folder (holds bottle.yml)
    prefix: Path | None = None          # a Wine prefix set by hand, which wins over the store's

    @property
    def store_name(self) -> str:
        return STORE_NAMES.get(self.store, self.store)


# Heroic's list of installed games per store: (file under its config folder, runner name)
HEROIC_STORES = (
    ("gog_store/installed.json", "gog"),
    ("legendaryConfig/legendary/installed.json", "legendary"),
    ("legendary_store/installed.json", "legendary"),      # older Heroic
    ("sideload_apps/library.json", "sideload"),
)


def _walk(root: Path, game: Game, depth: int, found: list[Path], nested: bool = False) -> None:
    """Collects game folders under root. nested keeps looking inside one: Epic
    puts a language copy ("Fallout New Vegas English") in the game's folder."""
    if depth < 0:
        return
    try:
        entries = list(os.scandir(root))
    except OSError:
        return
    if any(e.is_file() and e.name.lower() == game.exe.lower() for e in entries) and game.is_game_folder(root):
        found.append(root)
        if not nested:
            return
    for e in entries:
        if e.is_dir(follow_symlinks=False) and e.name.lower() not in SKIP and not e.name.startswith("."):
            _walk(Path(e.path), game, depth - 1, found, nested)


def steam_libraries(root: Path) -> list[Path]:
    """Every library folder a Steam install knows, its own first."""
    libraries = [root]
    vdf = root / "steamapps/libraryfolders.vdf"
    try:
        for path in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(errors="replace")):
            p = Path(path.replace("\\\\", "/"))
            if p not in libraries:
                libraries.append(p)
    except OSError:
        pass
    return libraries


def _steam(game: Game) -> list[Install]:
    out = []
    for roots, store in ((STEAM_NATIVE, "steam"), (STEAM_FLATPAK, "steam-flatpak")):
        for root in roots:
            if not (root / "steamapps").is_dir():
                continue
            for library in steam_libraries(root):
                for app in game.steam_ids:
                    manifest = library / f"steamapps/appmanifest_{app}.acf"
                    try:
                        text = manifest.read_text(errors="replace")
                    except OSError:
                        continue
                    m = re.search(r'"installdir"\s+"([^"]+)"', text)
                    if not m:
                        continue
                    folder = library / "steamapps/common" / m.group(1)
                    if game.is_game_folder(folder):
                        out.append(Install(folder, store, steam_root=root, steam_app=app))
    return out


def _heroic(game: Game) -> list[Install]:
    out = []
    for config, store in HEROIC_CONFIGS:
        for name, runner in HEROIC_STORES:
            try:
                data = json.loads((config / name).read_text(errors="replace"))
            except (OSError, ValueError):
                continue
            items = data.get("installed", data.get("games", data)) if isinstance(data, dict) else data
            if isinstance(items, dict):
                items = list(items.values())
            for item in items if isinstance(items, list) else []:
                if not isinstance(item, dict):
                    continue
                app = item.get("appName") or item.get("app_name") or ""
                path = item.get("install_path")
                if not path and isinstance(item.get("install"), dict):
                    path = item["install"].get("install_path")
                if not isinstance(path, str) or not path:
                    continue
                found: list[Path] = []
                _walk(Path(path), game, 1, found, nested=True)
                cfg = config / "GamesConfig" / f"{app}.json" if app else None
                for f in found:
                    out.append(Install(f, store, heroic_config=cfg, heroic_app=str(app), heroic_runner=runner))
    return out


def _lutris(game: Game) -> list[Install]:
    out = []
    for folder in LUTRIS_GAMES:
        try:
            ymls = list(folder.glob("*.yml"))
        except OSError:
            continue
        for yml in ymls:
            try:
                text = yml.read_text(errors="replace")
            except OSError:
                continue
            m = re.search(r"^\s*exe:\s*['\"]?(.+?)['\"]?\s*$", text, re.M)
            if not m or not m.group(1).lower().endswith(game.exe.lower()):
                continue
            exe = Path(m.group(1))
            if not exe.is_absolute():
                pm = re.search(r"^\s*prefix:\s*['\"]?(.+?)['\"]?\s*$", text, re.M)
                if pm:
                    exe = Path(pm.group(1)) / exe
            if game.is_game_folder(exe.parent):
                out.append(Install(exe.parent, "lutris", lutris_config=yml))
    return out


def _bottles(game: Game) -> list[Install]:
    out = []
    for root, store in BOTTLES_ROOTS:
        try:
            bottles = [Path(e.path) for e in os.scandir(root) if e.is_dir()]
        except OSError:
            continue
        for bottle in bottles:
            found: list[Path] = []
            _walk(bottle / "drive_c", game, 5, found)
            out += [Install(f, store, bottle=bottle) for f in found]
    return out


def _other(game: Game) -> list[Install]:
    found: list[Path] = []
    for root in OTHER_ROOTS:
        _walk(root, game, 4, found)
    return [Install(f, "other") for f in found]


def find(game: Game) -> list[Install]:
    """Every copy of the game the usual places have, without repeats."""
    unique: list[Install] = []
    seen: set[Path] = set()
    for search in (_steam, _heroic, _lutris, _bottles, _other):
        for inst in search(game):
            try:
                key = inst.game.resolve()
            except OSError:
                key = inst.game
            if key not in seen:
                seen.add(key)
                unique.append(inst)
    return unique


def find_with(game: Game, last: str) -> list[Install]:
    """find(), plus the copy last opened when it is somewhere only the player knew (picked with Browse)."""
    found = find(game)
    if last and all(str(i.game) != last for i in found):
        extra = from_folder(game, Path(last))
        if extra:
            found.append(extra)
    return found


def from_folder(game: Game, folder: Path) -> Install | None:
    """An Install for a folder the user picked: matched to a known store when it is one."""
    if not game.is_game_folder(folder):
        return None
    try:
        target = folder.resolve()
    except OSError:
        target = folder
    for inst in find(game):
        try:
            if inst.game.resolve() == target:
                return inst
        except OSError:
            continue
    for parent in [folder, *folder.parents]:
        if parent.name == "drive_c" and (parent.parent / "bottle.yml").is_file():
            return Install(folder, "bottles", bottle=parent.parent)
    return Install(folder, "other")
