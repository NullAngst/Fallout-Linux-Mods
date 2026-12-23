"""Step: this repository's own plugin, fo3_linux. New Vegas has none; NVTF does that job there."""

from __future__ import annotations

import filecmp
import shutil
import tempfile
from pathlib import Path

from flm_manager.games import find_ci, resource
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status, remove_mod

MOD_ID = "fo3_linux"


def installed_file(s: Session, name: str) -> Path | None:
    """A file of ours in the game's script extender plugins folder."""
    here = find_ci(s.game_dir, "Data")
    for part in (*s.game.se_plugins.split("/"), name):
        here = find_ci(here, part) if here else None
    return here


def status(s: Session) -> Status:
    there = installed_file(s, s.game.our_plugin)
    if not there:
        return Status(False, "Not installed")
    built = resource(s.game.our_plugin_build)
    if built.is_file() and not filecmp.cmp(there, built, shallow=False):
        return Status(False, "Installed, but not the build this FLM-Manager comes with. Go updates it and keeps your settings")
    return Status(True, "Installed")


def run(s: Session, log: Log, _archive: Path | None) -> None:
    built = resource(s.game.our_plugin_build)
    ini = resource(s.game.our_plugin_default_ini)
    if not built.is_file():
        raise RuntimeError(f"{s.game.our_plugin} is not in this build of FLM-Manager ({built}). Build it with CMake, or use the AppImage from the releases page.")
    folder = s.game.se_plugins
    existing = s.library.get(MOD_ID)
    staged_ini = s.library.path(existing) / folder / s.game.our_plugin_ini if existing else None
    with tempfile.TemporaryDirectory(prefix="flm-ini-") as tmp:
        # Keep the player's settings on updates
        keep = None
        if staged_ini and staged_ini.is_file():
            keep = Path(tmp) / s.game.our_plugin_ini
            shutil.copy2(staged_ini, keep)
        files = [(built, f"{folder}/{s.game.our_plugin}"), (keep or ini, f"{folder}/{s.game.our_plugin_ini}")]
        s.library.add_folder("fo3_linux (this repo's plugin)", files, id=MOD_ID, source=f"component:{MOD_ID}")
    log(f"Staged {s.game.our_plugin}" + (" (kept your settings)" if keep else ""))
    s.deploy(log)


def can_undo(s: Session) -> bool:
    return s.library.get(MOD_ID) is not None


def undo(s: Session, log: Log) -> None:
    remove_mod(s, log, MOD_ID)
