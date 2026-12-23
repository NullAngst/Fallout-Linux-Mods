"""The app's own settings, in ~/.config/flm-manager/settings.json (mode 600, since it holds the Nexus API key).

What belongs to one game (its mod folder, frame cap, ini fixes, the copy last
opened) is kept per game under "games". Files written before New Vegas was
added had those at the top level, for Fallout 3; load() moves them.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "flm-manager"


@dataclass
class GameSettings:
    mod_folder: str = ""                # folder holding the downloaded archives
    last_install: str = ""              # game folder last opened
    frame_cap: int = 60                 # dxvk.conf d3d9.maxFrameRate; the engine's physics break above 60 without a fix
    ini_fixes: list[str] | None = None  # None: the ones on by default for the game


@dataclass
class Settings:
    nexus_api_key: str = ""
    look: str = "slate"                 # slate, wasteland or vault (theme.py)
    keep_bsa_originals: bool = True
    game: str = "fo3"                   # game last shown in the window
    build: str = "original"             # and which of its builds: original or forever
    games: dict[str, GameSettings] = field(default_factory=dict)
    prefixes: dict[str, str] = field(default_factory=dict)   # game folder -> Wine prefix set by hand

    def of(self, game_key: str) -> GameSettings:
        return self.games.setdefault(game_key, GameSettings())

    def mod_folder(self, game_key: str) -> Path | None:
        value = self.of(game_key).mod_folder
        return Path(value).expanduser() if value else None

    @classmethod
    def load(cls) -> "Settings":
        path = config_dir() / "settings.json"
        try:
            data = json.loads(path.read_text())
            if not isinstance(data, dict):
                raise ValueError("not a settings file")
        except OSError:
            return cls()
        except ValueError:
            # Unreadable: keep it aside, since the next save would write over the API key in it
            try:
                shutil.copy2(path, path.with_name("settings.json.unreadable"))
            except OSError:
                pass
            return cls()
        return cls(**_known(cls, _migrate(data)))

    def save(self) -> None:
        d = config_dir()
        d.mkdir(parents=True, exist_ok=True)
        path = d / "settings.json"
        tmp = path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(asdict(self), f, indent=1)
        tmp.replace(path)


def _known(cls, data: dict) -> dict:
    """The entries this version has, so a file from a newer or older one still loads."""
    return {k: v for k, v in data.items() if k in cls.__dataclass_fields__}


def _migrate(data: dict) -> dict:
    games = {k: GameSettings(**_known(GameSettings, v)) for k, v in (data.get("games") or {}).items() if isinstance(v, dict)}
    if "games" not in data:
        fo3 = GameSettings()
        fo3.last_install = data.get("last_install", "")
        fo3.frame_cap = data.get("frame_cap", 60)
        fo3.ini_fixes = data.get("ini_fixes")
        games["fo3"] = fo3
        for key, folder in (data.get("mod_folders") or {}).items():
            games.setdefault(key, GameSettings()).mod_folder = folder
    # Up to v0.6.0 the looks were wasteland, the one it started with, and vault.
    # Only someone who picked vault has said which one they want.
    look = data.get("look") or ("vault" if data.get("theme") == "vault" else "slate")
    return {**data, "games": games, "look": look}
