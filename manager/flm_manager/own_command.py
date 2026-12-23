"""How the desktop, or Steam, starts this app from outside: the AppImage's path, or Python when run from source."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def own_command(*args: str) -> str:
    """The command line that starts this app with args, quoted for a .desktop file or a Steam launch option."""
    appimage = os.environ.get("APPIMAGE")
    start = f'"{appimage}"' if appimage else f'"{sys.executable}" -m flm_manager'
    return " ".join([start, *args])


def applications_folder() -> Path:
    """Where a user's own menu entries go."""
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"
