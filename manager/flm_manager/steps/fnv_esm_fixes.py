"""Step: Ultimate Edition ESM Fixes, for New Vegas.

It ships as an .mpi package, the installer format Tale of Two Wastelands
uses. SulfurNitride's mpi_installer reads those natively on Linux, so no Wine
is needed. The fixed masters are written to a folder of ours and go in as a
mod: the game's own are backed up by deploy and come back when it is removed.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from flm_manager import mod_folder, native, sources
from flm_manager.library import plan_plain
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status, remove_mod
from flm_manager.steps.download import log_file, unpack

MOD_ID = "ESM Fixes"


def _installer(s: Session) -> Path | None:
    """mpi_installer: on the PATH, or its download in the mod folder."""
    found = shutil.which("mpi_installer")
    if found:
        return Path(found)
    return mod_folder.find(s.settings.mod_folder(s.game.key), sources.MPI_INSTALLER,
                           ("mpi_installer", "mpi installer", "ttw_linux", "ttw linux"))


def status(s: Session) -> Status:
    if s.library.get(MOD_ID):
        return Status(True, "Installed as a mod")
    if not _installer(s):
        return Status(None, "Not installed; also needs the MPI installer in your mod folder")
    return Status(None, "Not installed")


def _program(source: Path, tmp: Path) -> tuple[Path, bool]:
    """(the installer's program, whether it is the command line one)."""
    if source.is_file() and native.is_elf(source):
        return source, "gui" not in source.name.lower()
    programs = native.find_programs(unpack(source, tmp))
    for p in programs:
        if p.name.lower() == "mpi_installer":
            return p, True
    for p in programs:
        if "gui" in p.name.lower():
            return p, False
    raise RuntimeError(f"{source.name} has no mpi_installer program in it")


def run(s: Session, log: Log, archive: Path | None) -> None:
    if not archive:
        raise RuntimeError("Download Ultimate Edition ESM Fixes from Nexus and pick the archive.")
    old = s.library.get(MOD_ID)
    if not old or not old.enabled:
        _build(s, log, archive)
        return
    # Run again for an update: the installer has to read the game's own
    # masters, not the fixed ones that are in their place now
    s.library.set_enabled(MOD_ID, False)
    s.deploy(log)
    try:
        _build(s, log, archive)
    except BaseException:
        s.library.set_enabled(MOD_ID, True)
        s.deploy(log)
        raise


def _build(s: Session, log: Log, archive: Path) -> None:
    installer = _installer(s)
    if not installer:
        raise RuntimeError("This step also needs the Linux MPI installer. Download it from "
                           f"{sources.nexus_files_page(sources.NEXUS_SITE, sources.MPI_INSTALLER)} into your mod folder.")
    # Beside the library, not in /tmp: the masters come to several hundred MB
    s.library.dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="esm-fixes-", dir=s.library.dir) as tmp:
        work = Path(tmp)
        package = next(iter(sorted(unpack(archive, work / "package").rglob("*.mpi"))), None)
        if not package:
            raise RuntimeError(f"{archive.name} has no .mpi package in it")
        program, cli = _program(installer, work / "installer")
        out = work / "out"
        out.mkdir()
        if cli:
            code = native.run(program, ["install", "--mpi", str(package), "--fnv", str(s.game_dir), "--dest", str(out)],
                              program.parent, log, log_file(s, "esm_fixes.log"))
        else:
            log("The installer opens its own window. Set these in it, press Install, and close it when it is done:")
            log(f"  MPI file:          {package}")
            log(f"  Fallout New Vegas: {s.game_dir}")
            log(f"  Destination:       {out}")
            code = native.run(program, [], program.parent, log, log_file(s, "esm_fixes.log"))
        made = [(p, d) for p, d in plan_plain(out) if p.suffix.lower() in (".esm", ".esp")]
        if code != 0 or not made:
            raise RuntimeError("The installer did not write any fixed masters. Its output above says why; "
                               "it needs the game's own .esm files as the store ships them.")
        s.library.add_folder("Ultimate Edition ESM Fixes", made, id=MOD_ID, source=archive.name, nexus_id=sources.FNV_ESM_FIXES,
                             version=mod_folder.parse_version(archive), enabled=True)
    log("Fixed: " + ", ".join(sorted(Path(d).name for _, d in made)))
    s.deploy(log)


def can_undo(s: Session) -> bool:
    return s.library.get(MOD_ID) is not None


def undo(s: Session, log: Log) -> None:
    remove_mod(s, log, MOD_ID)
