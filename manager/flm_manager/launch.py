"""Starts the game the way its store does, so playtime, cloud saves and the store's Wine setup all apply.

    Steam        steam://rungameid/<id>, given to the right Steam (native or Flatpak)
    Heroic       heroic://launch with the game's id and store
    Lutris       lutris:rungame/<slug>
    Bottles      bottles-cli run in the game's bottle

A copy no launcher is known for cannot be started from here.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from urllib.parse import urlencode

from flm_manager.appimage_env import clean_environment
from flm_manager.finder import Install
from flm_manager.games import Game

STEAM_FLATPAK_APP = "com.valvesoftware.Steam"
HEROIC_FLATPAK_APP = "com.heroicgameslauncher.hgl"
LUTRIS_FLATPAK_APP = "net.lutris.Lutris"
BOTTLES_FLATPAK_APP = "com.usebottles.bottles"


def _flatpak(app: str, *args: str, command: str = "") -> list[str]:
    return ["flatpak", "run", *([f"--command={command}"] if command else []), app, *args]


def _lutris_slug(inst: Install) -> str:
    if not inst.lutris_config:
        return ""
    try:
        text = inst.lutris_config.read_text(errors="replace")
    except OSError:
        text = ""
    m = re.search(r"^\s*game_slug:\s*['\"]?([\w-]+)", text, re.M)
    # Lutris names the file <slug>-<timestamp>.yml
    return m.group(1) if m else re.sub(r"-\d{9,}$", "", inst.lutris_config.stem)


def command(inst: Install, game: Game) -> list[str] | None:
    """The command that starts this copy of the game, or None when nothing here knows how."""
    if inst.store == "steam" and inst.steam_app:
        return ["steam", f"steam://rungameid/{inst.steam_app}"]
    if inst.store == "steam-flatpak" and inst.steam_app:
        return _flatpak(STEAM_FLATPAK_APP, f"steam://rungameid/{inst.steam_app}")
    if inst.heroic_app:
        url = "heroic://launch?" + urlencode({"appName": inst.heroic_app, "runner": inst.heroic_runner})
        return _flatpak(HEROIC_FLATPAK_APP, url) if inst.store == "heroic-flatpak" else ["xdg-open", url]
    if inst.store == "lutris":
        slug = _lutris_slug(inst)
        if not slug:
            return None
        url = f"lutris:rungame/{slug}"
        flatpak = LUTRIS_FLATPAK_APP in str(inst.lutris_config)
        return _flatpak(LUTRIS_FLATPAK_APP, url) if flatpak else ["lutris", url]
    if inst.bottle:
        exe = game.find_exe(inst.game)
        args = ["run", "-b", inst.bottle.name, "-e", str(exe)]
        if inst.store == "bottles-flatpak":
            return _flatpak(BOTTLES_FLATPAK_APP, *args, command="bottles-cli")
        return ["bottles-cli", *args]
    return None


def play(inst: Install, game: Game, log) -> None:
    """Starts the game and returns at once. Raises RuntimeError when it cannot."""
    cmd = command(inst, game)
    if not cmd:
        raise RuntimeError(f"This copy of {game.title} was not found in Steam, Heroic, Lutris or Bottles, "
                           "so start it the way you usually do.")
    if not shutil.which(cmd[0]):
        raise RuntimeError(f"{cmd[0]} is not installed, and it is what starts this copy of {game.title}")
    subprocess.Popen(cmd, env=clean_environment(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    log(f"Asked {inst.store_name} to start {game.title}")
