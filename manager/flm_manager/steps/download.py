"""Reading a step's download: unpacking it, finding things in it, and giving Windows tools a place to run."""

from __future__ import annotations

import shutil
from pathlib import Path

from flm_manager import archives
from flm_manager.session import Session

TOOLS_FOLDER = "_flm-tools"


def unpack(source: Path, tmp: Path) -> Path:
    """The folder to read a download from: the folder itself if it was extracted by hand, else a fresh unpack."""
    if source.is_dir():
        return source
    archives.extract(source, tmp)
    return tmp


def find_file(folder: Path, name: str) -> Path | None:
    for p in folder.rglob("*"):
        if p.is_file() and p.name.lower() == name.lower():
            return p
    return None


def log_file(s: Session, name: str) -> Path:
    """Where a tool's full output goes."""
    logs = s.library.dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    return logs / name


def stage_in_game(s: Session, source: Path, name: str) -> Path:
    """Copies a tool's folder into the game folder.

    Flatpak protontricks has its own /tmp and sees only folders it was given,
    so a tool unpacked in the host's /tmp is out of its reach ("Could not
    translate the specified Unix filename"). The game folder is the one place
    every runner can see, since that is where the tools do their work.
    """
    dest = s.game_dir / TOOLS_FOLDER / name
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(source, dest)
    return dest


def clear_stage(s: Session) -> None:
    shutil.rmtree(s.game_dir / TOOLS_FOLDER, ignore_errors=True)
