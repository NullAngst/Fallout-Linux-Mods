"""Steps: the patchers that change the game's exe.

    Fallout 3               lStewieAl's Anniversary Patcher: back to 1.7.0.3, 4GB aware, loads FOSE
    New Vegas, Steam, GOG   RoyBatty's 4GB Patcher: 4GB aware, loads xNVSE. It has a Linux build, used when picked
    New Vegas, Epic         lStewieAl's Epic Games Patcher: the same for the Epic exe

All of them work on the folder they sit in, so they are copied beside the exe,
run there and taken out again. The exe as it was is kept in the library first.
"""

from __future__ import annotations

import filecmp
import shutil
import tempfile
from pathlib import Path

from flm_manager import native, pe_info, wine
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status
from flm_manager.steps.download import find_file, log_file, unpack

FNV_BACKUP = "FalloutNV_backup.exe"   # what the 4GB Patcher itself leaves behind


def _original(s: Session) -> Path:
    return s.library.dir / "exe_original" / s.game.exe


def _info(s: Session) -> pe_info.ExeInfo | None:
    exe = s.game.find_exe(s.game_dir)
    return pe_info.read(exe) if exe else None


def _keep_original(s: Session, log: Log) -> None:
    exe = s.game.find_exe(s.game_dir)
    saved = _original(s)
    if exe:
        # Always the exe about to be patched: a game update makes an older copy useless
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(exe, saved)
        log(f"Kept {exe.name} as it was in {saved.parent}")


def can_undo(s: Session) -> bool:
    exe, saved = s.game.find_exe(s.game_dir), _original(s)
    return bool(exe) and saved.is_file() and not filecmp.cmp(exe, saved, shallow=False)


def undo(s: Session, log: Log) -> None:
    exe = s.game.find_exe(s.game_dir) or s.game_dir / s.game.exe
    shutil.copy2(_original(s), exe)
    log(f"Put the original {exe.name} back")


def _run_beside_exe(s: Session, log: Log, patcher: Path, output: str, done) -> None:
    """Copies the patcher and the files it came with beside the exe, runs it under Wine, and removes them."""
    copied: list[Path] = []
    try:
        for p in patcher.parent.rglob("*"):
            if not p.is_file():
                continue
            dest = s.game_dir / p.relative_to(patcher.parent)
            if dest.exists() and dest.name.lower() != patcher.name.lower() and not filecmp.cmp(p, dest, shallow=False):
                raise RuntimeError(f"{dest.name} is already in the game folder and is a different file; move it away first")
            fresh = not dest.exists()
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
            if fresh:
                copied.append(dest)
        log(f"Copied the patcher into the game folder: {', '.join(p.name for p in copied) or patcher.name}")
        wine.run(s.install, s.game, s.game_dir / patcher.name, s.scratch_prefix, log, done=done, log_file=log_file(s, output))
    finally:
        for p in copied:
            p.unlink(missing_ok=True)


def _finish(s: Session, log: Log, st: Status) -> None:
    log(st.text)
    if not st.done:
        raise RuntimeError("The patcher ran but the exe is not patched. Its output above says why; "
                           "if it says the exe is invalid or unknown, verify the game files in the store and try again.")


# -- Fallout 3 --

def fo3_status(s: Session) -> Status:
    info = _info(s)
    if not info:
        return Status(None, f"No readable {s.game.exe}")
    if info.version == s.game.known_runtime and info.large_address_aware:
        return Status(True, f"{s.game.exe} is {info.version} and 4GB aware")
    return Status(False, f"{s.game.exe} is {info.version or 'an unknown version'}"
                  + ("" if info.large_address_aware else ", not 4GB aware"))


def fo3_run(s: Session, log: Log, archive: Path | None) -> None:
    if fo3_status(s).done:
        log("Already patched")
        return
    if not archive:
        raise RuntimeError("Download the Fallout Anniversary Patcher from Nexus and pick the archive.")
    with tempfile.TemporaryDirectory(prefix="flm-patcher-") as tmp:
        patcher = find_file(unpack(archive, Path(tmp)), "Patcher.exe")
        if not patcher:
            raise RuntimeError(f"{archive.name} has no Patcher.exe; is it the Fallout Anniversary Patcher?")
        _keep_original(s, log)
        _run_beside_exe(s, log, patcher, "anniversary_patcher.log", lambda: fo3_status(s).done is True)
    _finish(s, log, fo3_status(s))


# -- New Vegas --

def _loads_nvse(s: Session) -> bool:
    """Whether the exe was changed by a patcher, not only 4GB aware the way GOG already ships it."""
    exe = s.game.find_exe(s.game_dir)
    if not exe:
        return False
    for before in (_original(s), s.game_dir / FNV_BACKUP):
        if before.is_file() and not filecmp.cmp(exe, before, shallow=False):
            return True
    return b"nvse_" in exe.read_bytes().lower()


def fnv_status(s: Session) -> Status:
    info = _info(s)
    if not info:
        return Status(None, f"No readable {s.game.exe}")
    if not info.large_address_aware:
        return Status(False, f"{s.game.exe} is not 4GB aware")
    if not _loads_nvse(s):
        return Status(False, f"{s.game.exe} is 4GB aware but not patched to load xNVSE")
    return Status(True, f"{s.game.exe} is 4GB aware and loads xNVSE")


def fnv_run(s: Session, log: Log, archive: Path | None) -> None:
    if fnv_status(s).done:
        log("Already patched")
        return
    epic = s.game.is_epic(s.game_dir)
    if not archive:
        raise RuntimeError(f"Download the {'Epic Games Patcher' if epic else '4GB Patcher'} from Nexus and pick the archive.")
    done = lambda: fnv_status(s).done is True
    with tempfile.TemporaryDirectory(prefix="flm-patcher-") as tmp:
        folder = unpack(archive, Path(tmp))
        programs = native.find_programs(folder)
        windows = find_file(folder, "Patcher.exe") if epic else (find_file(folder, "FNVpatch.exe") or next(iter(folder.rglob("*.exe")), None))
        if epic and not windows:
            raise RuntimeError(f"{archive.name} has no Patcher.exe. This is the Epic build, which needs the Epic Games Patcher.")
        if not programs and not windows:
            raise RuntimeError(f"{archive.name} holds no patcher")
        _keep_original(s, log)
        if programs and not epic:
            here = s.game_dir / programs[0].name
            if here.exists():
                here.unlink()
            shutil.copy2(programs[0], here)
            try:
                native.run(here, [], s.game_dir, log, log_file(s, "fnv_4gb_patcher.log"))
            finally:
                here.unlink(missing_ok=True)
        else:
            _run_beside_exe(s, log, windows, "fnv_4gb_patcher.log", done)
    _finish(s, log, fnv_status(s))
