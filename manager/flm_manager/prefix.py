"""The Wine prefix an install runs in, and the game's folders inside it.

The games keep their ini files and saves in Documents/My Games/<game> and
their active plugin list in AppData/Local/<game>/plugins.txt, inside the
prefix of whatever runs them: Proton's compatdata for Steam, the prefix
Heroic or Lutris was set up with, or the bottle. A prefix the player set by
hand on the Settings page wins over all of those.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from flm_manager.finder import Install
from flm_manager.games import Game, find_ci


@dataclass(frozen=True)
class Folders:
    drive_c: Path | None
    user: Path | None          # drive_c/users/<name>
    my_games: Path | None      # .../Documents/My Games/<game>, may not exist yet
    local_appdata: Path | None # .../AppData/Local/<game>, may not exist yet

    @property
    def plugins_txt(self) -> Path | None:
        return self.local_appdata / "plugins.txt" if self.local_appdata else None


def _steam_drive_c(inst: Install) -> Path | None:
    if not inst.steam_app:
        return None
    candidates = []
    # compatdata sits in the library the game is installed in
    for parent in inst.game.parents:
        if parent.name == "steamapps":
            candidates.append(parent / "compatdata" / str(inst.steam_app) / "pfx" / "drive_c")
            break
    if inst.steam_root:
        candidates.append(inst.steam_root / "steamapps/compatdata" / str(inst.steam_app) / "pfx" / "drive_c")
    for c in candidates:
        if c.is_dir():
            return c
    return candidates[0] if candidates else None


def _json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(errors="replace"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def heroic_settings(inst: Install) -> dict:
    """What Heroic runs this install with: the game's own settings over Heroic's defaults.

    A game whose settings were never opened in Heroic has no file of its own
    and runs with the defaults from config.json.
    """
    if not inst.heroic_config:
        return {}
    defaults = _json(inst.heroic_config.parent.parent / "config.json").get("defaultSettings")
    merged = dict(defaults) if isinstance(defaults, dict) else {}
    for value in _json(inst.heroic_config).values():
        if isinstance(value, dict) and ("winePrefix" in value or "wineVersion" in value):
            merged.update(value)
            break
    return merged


def _heroic_drive_c(inst: Install) -> Path | None:
    prefix = heroic_settings(inst).get("winePrefix")
    if not isinstance(prefix, str) or not prefix:
        return None
    p = Path(os.path.expanduser(prefix))
    # Proton prefixes keep the Wine prefix in pfx/
    for c in (p / "pfx" / "drive_c", p / "drive_c"):
        if c.is_dir():
            return c
    return p / "drive_c"


def _lutris_drive_c(inst: Install) -> Path | None:
    if not inst.lutris_config:
        return None
    try:
        text = inst.lutris_config.read_text(errors="replace")
    except OSError:
        return None
    m = re.search(r"^\s*prefix:\s*['\"]?(.+?)['\"]?\s*$", text, re.M)
    return Path(os.path.expanduser(m.group(1))) / "drive_c" if m else None


def drive_c_in(folder: Path) -> Path | None:
    """The drive_c of a prefix folder: the prefix itself, a Proton compatdata folder, or drive_c."""
    for c in (folder, folder / "drive_c", folder / "pfx/drive_c"):
        if c.name == "drive_c" and c.is_dir():
            return c
    return None


def drive_c(inst: Install) -> Path | None:
    """The drive_c the game runs in. For a game inside a prefix, that prefix wins."""
    if inst.prefix:
        return drive_c_in(inst.prefix)
    for parent in inst.game.parents:
        if parent.name == "drive_c" and (parent / "windows").is_dir():
            return parent
    if inst.bottle:
        return inst.bottle / "drive_c"
    for find in (_steam_drive_c, _heroic_drive_c, _lutris_drive_c):
        found = find(inst)
        if found:
            return found
    # Only for a copy no store is known for. A Heroic or Steam game whose
    # prefix was not found must not end up writing to the plain Wine prefix.
    default = Path.home() / ".wine/drive_c"
    return default if inst.store == "other" and default.is_dir() else None


def _pick_user(drive: Path, my_games_name: str) -> Path | None:
    users = drive / "users"
    try:
        names = [p for p in users.iterdir() if p.is_dir() and p.name.lower() not in ("public", "default")]
    except OSError:
        return None
    if not names:
        return None
    # The user that already has the game's folder, else Proton's or ours
    for u in names:
        docs = find_ci(u, "Documents") or find_ci(u, "My Documents")
        root = find_ci(docs, "My Games") if docs else None
        if root and find_ci(root, my_games_name):
            return u
    for preferred in ("steamuser", os.environ.get("USER", "")):
        for u in names:
            if preferred and u.name == preferred:
                return u
    return names[0]


def folders(inst: Install, game: Game) -> Folders:
    drive = drive_c(inst)
    if not drive or not drive.is_dir():
        return Folders(drive, None, None, None)
    docs_name, local_name = game.my_games_name(inst.game), game.appdata_name(inst.game)
    user = _pick_user(drive, docs_name)
    if not user:
        return Folders(drive, None, None, None)
    docs = find_ci(user, "Documents") or find_ci(user, "My Documents") or user / "Documents"
    my_games_root = find_ci(docs, "My Games") or docs / "My Games"
    my_games = find_ci(my_games_root, docs_name) or my_games_root / docs_name
    appdata = find_ci(user, "AppData")
    if appdata:
        local = find_ci(appdata, "Local") or appdata / "Local"
    else:
        old = find_ci(user, "Local Settings")
        local = (find_ci(old, "Application Data") if old else None) or user / "AppData/Local"
    local_game = find_ci(local, local_name) or local / local_name
    return Folders(drive, user, my_games, local_game)
