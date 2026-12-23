"""Step: hairylegs222's Unofficial Fallout 3 ESM Patcher.

An installer that rewrites the six vanilla masters in Data in place. Its page
asks players to back them up first, so this does, and it only counts as done
when a master actually changed.
"""

from __future__ import annotations

import datetime
import hashlib
import shutil
import tempfile
from pathlib import Path

from flm_manager import wine
from flm_manager.games import find_ci
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status
from flm_manager.steps.download import clear_stage, log_file, stage_in_game, unpack


def _stamp(s: Session) -> Path:
    return s.library.dir / "esm_patcher.done"


def _backup(s: Session) -> Path:
    return s.library.dir / "esm_originals"


def _masters(s: Session) -> dict[str, Path]:
    data = find_ci(s.game_dir, "Data") or s.game_dir / "Data"
    found = {name: find_ci(data, name) for name in s.game.masters}
    return {name: p for name, p in found.items() if p}


def _fingerprint(paths: dict[str, Path]) -> dict[str, str]:
    out = {}
    for name, p in paths.items():
        h = hashlib.sha1()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        out[name] = h.hexdigest()
    return out


def status(s: Session) -> Status:
    stamp = _stamp(s)
    return Status(True, "Ran " + stamp.read_text().strip()) if stamp.is_file() else Status(None, "Not run by FLM-Manager")


def run(s: Session, log: Log, archive: Path | None) -> None:
    if not archive:
        raise RuntimeError("Download the ESM Patcher from Nexus and pick the archive.")
    masters = _masters(s)
    if "Fallout3.esm" not in masters:
        raise RuntimeError("Fallout3.esm is not in the game's Data folder")
    backup = _backup(s)
    backup.mkdir(parents=True, exist_ok=True)
    for name, p in masters.items():
        if not (backup / name).is_file():
            shutil.copy2(p, backup / name)
    log(f"Backed up {len(masters)} master files to {backup}")
    before = _fingerprint(masters)
    changed: list[str] = []

    def patched() -> bool:
        changed[:] = [n for n, h in _fingerprint(masters).items() if h != before[n]]
        return bool(changed)

    try:
        with tempfile.TemporaryDirectory(prefix="flm-esm-") as tmp:
            unpacked = unpack(archive, Path(tmp))
            if not any(unpacked.rglob("*.exe")):
                raise RuntimeError(f"{archive.name} has no installer exe")
            staged = stage_in_game(s, unpacked, "esm_patcher")
        exe = sorted(staged.rglob("*.exe"))[0]
        log("The ESM Patcher opens its own window. Both of its folders should be the game's Data folder: "
            f"{find_ci(s.game_dir, 'Data') or s.game_dir / 'Data'}")
        log("Its last page may stay blank under Wine. Close the window when it stops working; what changed is checked afterwards.")
        wine.run(s.install, s.game, exe, s.scratch_prefix, log, done=patched, log_file=log_file(s, "esm_patcher.log"))
    finally:
        clear_stage(s)
    # The patcher gives the masters new dates, which is what the load order goes by
    s.sync_plugins([], [], log)
    log("Patched: " + ", ".join(changed))
    _stamp(s).write_text(f"{datetime.date.today().isoformat()} ({len(changed)} masters patched)")


def can_undo(s: Session) -> bool:
    return _stamp(s).is_file() and any(_backup(s).glob("*.esm"))


def undo(s: Session, log: Log) -> None:
    masters = _masters(s)
    for saved in sorted(_backup(s).glob("*.esm")):
        target = masters.get(saved.name, (find_ci(s.game_dir, "Data") or s.game_dir / "Data") / saved.name)
        shutil.copy2(saved, target)
        log(f"Put the original {saved.name} back")
    _stamp(s).unlink(missing_ok=True)
    s.sync_plugins([], [], log)
