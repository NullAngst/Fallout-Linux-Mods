"""Steps: the script extenders. FOSE for Fallout 3, xNVSE for New Vegas.

Both come from the player's own download when there is one. Without one,
FOSE is fetched from its own site (its authors ask that nobody else hosts
it) and xNVSE from its GitHub releases.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from flm_manager import downloads, pe_info, sources
from flm_manager.games import find_ci
from flm_manager.library import ROOT_FOLDER
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status, remove_mod
from flm_manager.steps.download import unpack


@dataclass(frozen=True)
class Extender:
    mod_id: str                       # its id in the mod library
    title: str
    prefix: str                       # what its own files start with
    core: str                         # the DLL that has to be there
    suffixes: tuple[str, ...]
    fetch: Callable[[Session, Log], Path]
    home: str


def _fetch_fose(s: Session, log: Log) -> Path:
    archive = s.library.downloads / Path(sources.FOSE_URL).name
    if not archive.is_file():
        log(f"No FOSE archive picked; trying {sources.FOSE_URL}")
        downloads.fetch(sources.FOSE_URL, archive)
    return archive


def _fetch_xnvse(s: Session, log: Log) -> Path:
    log("No xNVSE archive picked; getting the newest release from GitHub")
    release = downloads.get_json(sources.XNVSE_RELEASE_API)
    asset = next((a for a in release.get("assets", []) if a.get("name", "").lower().endswith((".7z", ".zip"))), None)
    if not asset:
        raise OSError("the newest xNVSE release has no archive attached")
    archive = s.library.downloads / Path(asset["name"]).name
    if not archive.is_file():
        downloads.fetch(asset["browser_download_url"], archive)
    log(f"xNVSE {release.get('tag_name', '')}")
    return archive


FOSE = Extender("FOSE", "FOSE (script extender)", "fose_", "fose_1_7.dll", (".dll", ".exe"), _fetch_fose, sources.FOSE_HOME)
# The .pdb files name xNVSE's own functions in crash logs
XNVSE = Extender("xNVSE", "xNVSE (script extender)", "nvse_", "nvse_1_4.dll", (".dll", ".exe", ".pdb"), _fetch_xnvse, sources.XNVSE_HOME)


def _for(s: Session) -> Extender:
    return FOSE if s.game.key == "fo3" else XNVSE


def _old_fose(s: Session) -> bool:
    """FOSE 1.2 and earlier ship DLLs for older exes too; 1.3 dropped them."""
    mod = s.library.get(FOSE.mod_id)
    return bool(mod) and find_ci(s.library.path(mod) / ROOT_FOLDER, "fose_1_6.dll") is not None


def _version(path: Path) -> str:
    """xNVSE stamps its DLL 0.6.4.9 for 6.4.9."""
    info = pe_info.read(path)
    parts = info.version.split(".") if info and info.version else []
    return ".".join(parts[1:]) if len(parts) == 4 and parts[0] == "0" and parts[1] != "0" else ""


def status(s: Session) -> Status:
    x = _for(s)
    core = find_ci(s.game_dir, x.core)
    if not core or not find_ci(s.game_dir, s.game.se_loader):
        return Status(False, "Not installed")
    if x is FOSE and _old_fose(s):
        return Status(False, "FOSE 1.2 is installed; pick the 1.3 beta 2 archive")
    version = _version(core) if x is XNVSE else ""
    return Status(True, " ".join(filter(None, ("Installed", version))) + ("" if s.library.get(x.mod_id) else " (by hand, not by FLM-Manager)"))


def _files(s: Session, x: Extender, folder: Path) -> list[tuple[Path, str]]:
    out = []
    for p in folder.rglob("*"):
        if not p.is_file():
            continue
        if p.name.lower().startswith(x.prefix) and p.suffix.lower() in x.suffixes:
            out.append((p, f"{ROOT_FOLDER}/{p.name}"))
        elif p.name.lower() == "nvse_config.ini" and x is XNVSE:
            out.append((_kept_ini(s, x) or p, f"NVSE/{p.name}"))
    return out


def _kept_ini(s: Session, x: Extender) -> Path | None:
    """The player's own nvse_config.ini, kept over an update's."""
    data = find_ci(s.game_dir, "Data")
    nvse = find_ci(data, "NVSE") if data else None
    return find_ci(nvse, "nvse_config.ini") if nvse and s.library.get(x.mod_id) else None


def run(s: Session, log: Log, archive: Path | None) -> None:
    x = _for(s)
    if not archive:
        try:
            archive = x.fetch(s, log)
        except OSError as e:
            raise RuntimeError(f"Could not download {s.game.se_name} ({e}). Download it yourself from Nexus or {x.home}, "
                               "then pick the archive (or put it in your mod folder) and press Go again.") from e
    with tempfile.TemporaryDirectory(prefix="flm-se-") as tmp:
        work = Path(tmp) / "unpacked"
        files = _files(s, x, unpack(archive, work))
        if not any(d.lower().endswith("/" + x.core) for _, d in files):
            raise RuntimeError(f"{archive.name} does not hold {x.core}. Is it {s.game.se_name}? A damaged download can cause this too.")
        # The kept ini may be the staged file itself, which staging replaces
        safe = []
        for src, dest in files:
            if src.suffix.lower() == ".ini":
                copy = Path(tmp) / src.name
                shutil.copy2(src, copy)
                src = copy
            safe.append((src, dest))
        s.library.add_folder(x.title, safe, id=x.mod_id, source=archive.name)
    log(f"Staged {s.game.se_name} from {archive.name}: {', '.join(Path(d).name for _, d in files if not d.endswith('.pdb'))}")
    s.deploy(log)
    if x is FOSE and _old_fose(s):
        log("This is FOSE 1.2. It works, but 1.3 beta 2 is the current one: pick fose_v1_3_beta2.7z to replace it.")


def can_undo(s: Session) -> bool:
    return s.library.get(_for(s).mod_id) is not None


def undo(s: Session, log: Log) -> None:
    remove_mod(s, log, _for(s).mod_id)
