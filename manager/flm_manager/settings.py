"""The app's own settings, in ~/.config/flm-manager/settings.json (mode 600, since it holds the Nexus API key)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "flm-manager"


@dataclass
class Settings:
    nexus_api_key: str = ""
    theme: str = "wasteland"            # wasteland (dark) or vault (light)
    frame_cap: int = 60                 # dxvk.conf d3d9.maxFrameRate; the engine's physics break above 60 without a fix
    keep_bsa_originals: bool = True
    last_install: str = ""              # game folder last opened
    ini_fixes: list[str] = field(default_factory=lambda: ["archive_invalidation", "facegen", "multicore"])
    mod_folders: dict[str, str] = field(default_factory=dict)   # game key -> folder holding the downloaded archives

    def mod_folder(self, game_key: str) -> Path | None:
        value = self.mod_folders.get(game_key, "")
        return Path(value).expanduser() if value else None

    @classmethod
    def load(cls) -> "Settings":
        try:
            data = json.loads((config_dir() / "settings.json").read_text())
        except (OSError, ValueError):
            return cls()
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        try:
            return cls(**known)
        except TypeError:
            return cls()

    def save(self) -> None:
        d = config_dir()
        d.mkdir(parents=True, exist_ok=True)
        path = d / "settings.json"
        tmp = path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(asdict(self), f, indent=1)
        tmp.replace(path)
