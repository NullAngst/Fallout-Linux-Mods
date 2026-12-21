"""The base setup: each step that turns a store copy into a stable, moddable game.

These are the steps the setup page lists with a checkbox each and runs in
order when you press Go. Each one can say whether it is already done.

    Game ini fixes           ours: archive invalidation, mod NPC faces, multi-core fix
    Anniversary Patcher      lStewieAl's: back to 1.7.0.3, 4GB aware, mod limit fix (Nexus download)
    FOSE                     the script extender, from the player's download (or its own site)
    fo3_linux                ours: tick fix, bigger hashtables, fast exit
    Decompress archives      ours: the game's archives stored uncompressed
    Frame cap                DXVK's own limiter, at 60 so the physics stay sane
    ESM Patcher              hairylegs222's fixes to the game's masters (Nexus download, optional)

The Games for Windows LIVE Disabler and ArchiveInvalidation Invalidated are
gone: the store builds no longer use LIVE, the patcher removes what is left,
and archive invalidation is an ini change here. Fallout Stutter Remover is
replaced by fo3_linux (README.md says why).
"""

from __future__ import annotations

import datetime
import hashlib
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from flm_manager import archives, decompress, downloads, ini_fixes, mod_folder, pe_info, sources, wine
from flm_manager.games import find_ci, resource
from flm_manager.library import ROOT_FOLDER
from flm_manager.session import Session

Log = Callable[[str], None]

FOSE_MOD = "FOSE"
OUR_MOD = "fo3_linux"
DXVK_KEY = "d3d9.maxFrameRate"


@dataclass(frozen=True)
class Status:
    done: bool | None      # None: cannot tell
    text: str


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    about: str
    default: bool
    nexus_id: int | None = None   # needs an archive the user downloads from this Nexus page
    optional: bool = False
    names: tuple[str, ...] = ()   # words in the archive's name, when it was not downloaded from Nexus
    archive_optional: bool = False  # runs without a picked archive (FOSE falls back to its own site)

    def find_archive(self, s: Session) -> Path | None:
        """This step's archive in the player's mod folder, or a Mod Manager Download that landed in the library."""
        if not self.nexus_id:
            return None
        found = mod_folder.find(s.settings.mod_folder(s.game.key), self.nexus_id, self.names)
        if found:
            return found
        marker = s.library.downloads / f".nexus-{self.nexus_id}"
        if marker.is_file():
            p = s.library.downloads / marker.read_text().strip()
            if p.exists():
                return p
        return None

    def status(self, s: Session) -> Status:
        return STATUS[self.key](s)

    def apply(self, s: Session, log: Log, archive: Path | None = None) -> None:
        APPLY[self.key](s, log, archive)


STEPS: tuple[Step, ...] = (
    Step("ini_fixes", "Game ini fixes",
         "Archive invalidation so loose mod files win, mod NPC faces, and the multi-core crash fix. "
         "Replaces ArchiveInvalidation Invalidated.", True),
    Step("anniversary_patcher", "Fallout Anniversary Patcher",
         "lStewieAl's patcher turns the store's 1.7.0.4 exe back into 1.7.0.3 so FOSE works, makes it 4GB aware, "
         "fixes the mod limit and removes what is left of Games for Windows LIVE. Download it from Nexus, then pick the archive.",
         True, nexus_id=sources.FO3_ANNIVERSARY_PATCHER, names=("anniversary patcher",)),
    Step("fose", "FOSE 1.3",
         "The Fallout Script Extender. Download it from its Nexus page (or fose.silverlock.org) and pick the archive; "
         "with none picked, FLM-Manager tries fose.silverlock.org itself. After the patcher, Fallout3.exe loads it by itself.",
         True, nexus_id=sources.FO3_FOSE_NEXUS, names=("script extender", "fose_v1"), archive_optional=True),
    Step("fo3_linux", "fo3_linux plugin",
         "Ours: the tick fix for 60 FPS micro stutter, bigger lookup tables, and a quick, clean exit. "
         "Replaces Fallout Stutter Remover; steps aside for lStewieAl's tick fix if you use it.", True),
    Step("decompress", "Decompress the game's archives",
         "Stores the game's archives uncompressed so areas stream in with less hitching. Needs a few GB of space; "
         "the originals are kept unless you turn that off. Replaces FO3 BSA Decompressor.", True),
    Step("frame_cap", "Frame cap (dxvk.conf)",
         "Caps the frame rate with DXVK's own limiter. Fallout 3's physics misbehave above 60 FPS unless a physics fix is installed.", True),
    Step("esm_patcher", "Unofficial Fallout 3 ESM Patcher",
         "Optional, needed by the Updated Unofficial Fallout 3 Patch: patches the game's own .esm files with fixes. "
         "Download it from Nexus, then pick the archive.", False, nexus_id=sources.FO3_ESM_PATCHER, optional=True,
         names=("esm patcher",)),
)


def by_key(key: str) -> Step:
    return next(s for s in STEPS if s.key == key)


# -- ini fixes --

def _ini_status(s: Session) -> Status:
    if not s.folders.my_games:
        return Status(None, "Could not find the game's Wine prefix")
    st = ini_fixes.status(s.folders.my_games, s.game, tuple(s.settings.ini_fixes))
    missing = [f.title for f in ini_fixes.FIXES if f.key in st and not st[f.key]]
    return Status(not missing, "All set" if not missing else "Not set: " + ", ".join(missing))


def _ini_apply(s: Session, log: Log, _archive) -> None:
    if not s.folders.my_games:
        raise RuntimeError("Could not find the game's Wine prefix. Start the game once from its launcher, then try again.")
    ini_fixes.apply(s.game_dir, s.folders.my_games, s.game, tuple(s.settings.ini_fixes), log)


# -- Anniversary Patcher --

def _exe_info(s: Session):
    exe = s.game.find_exe(s.game_dir)
    return pe_info.read(exe) if exe else None


def _patcher_status(s: Session) -> Status:
    info = _exe_info(s)
    if not info:
        return Status(None, f"No readable {s.game.exe}")
    if info.version == s.game.known_runtime and info.large_address_aware:
        return Status(True, f"{s.game.exe} is {info.version} and 4GB aware")
    return Status(False, f"{s.game.exe} is {info.version or 'an unknown version'}"
                  + ("" if info.large_address_aware else ", not 4GB aware"))


def _unpack(source: Path, tmp: Path) -> Path:
    """The folder to read a download from: the folder itself if it was extracted by hand, else a fresh unpack."""
    if source.is_dir():
        return source
    archives.extract(source, tmp)
    return tmp


def _log_file(s: Session, name: str) -> Path:
    logs = s.library.dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    return logs / name


def _find(folder: Path, name: str) -> Path | None:
    for p in folder.rglob("*"):
        if p.is_file() and p.name.lower() == name.lower():
            return p
    return None


def _patcher_apply(s: Session, log: Log, archive: Path | None) -> None:
    if _patcher_status(s).done:
        log("Already patched")
        return
    if not archive:
        raise RuntimeError(f"Download the Fallout Anniversary Patcher from {sources.nexus_files_page(s.game.nexus_game, sources.FO3_ANNIVERSARY_PATCHER)} and pick the archive.")
    with tempfile.TemporaryDirectory(prefix="flm-patcher-") as tmp:
        patcher = _find(_unpack(archive, Path(tmp)), "Patcher.exe")
        if not patcher:
            raise RuntimeError(f"{archive.name} has no Patcher.exe; is it the Fallout Anniversary Patcher?")
        # The patcher works on the game folder it sits in, so its files go there
        copied = []
        for p in patcher.parent.rglob("*"):
            if p.is_file():
                dest = s.game_dir / p.relative_to(patcher.parent)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
                copied.append(dest.relative_to(s.game_dir).as_posix())
        log(f"Copied the patcher into the game folder: {', '.join(copied)}")
        wine.run(s.install, s.game, s.game_dir / "Patcher.exe", s.scratch_prefix, log,
                 done=lambda: _patcher_status(s).done is True, log_file=_log_file(s, "anniversary_patcher.log"))
    st = _patcher_status(s)
    log(st.text)
    if not st.done:
        raise RuntimeError("The patcher ran but the exe is not patched. Its output above says why; "
                           "if it says invalid executable, verify the game files in Steam or GOG and try again.")


# -- FOSE --

def _fose_status(s: Session) -> Status:
    needed = ("fose_loader.exe", "fose_1_7.dll")
    missing = [n for n in needed if not find_ci(s.game_dir, n)]
    if missing:
        return Status(False, "Not installed")
    return Status(True, "Installed" + ("" if s.library.get(FOSE_MOD) else " (by hand, not by FLM-Manager)"))


def _fose_apply(s: Session, log: Log, archive: Path | None) -> None:
    if not archive:
        archive = s.library.downloads / Path(sources.FOSE_URL).name
        if not archive.is_file():
            log(f"No FOSE archive picked; trying {sources.FOSE_URL}")
            try:
                downloads.fetch(sources.FOSE_URL, archive)
            except OSError as e:
                raise RuntimeError(f"Could not download FOSE ({e}). Download it yourself from "
                                   f"{sources.nexus_files_page(s.game.nexus_game, sources.FO3_FOSE_NEXUS)} or {sources.FOSE_HOME}, "
                                   "then pick the archive (or put it in your mod folder) and press Go again.") from e
    with tempfile.TemporaryDirectory(prefix="flm-fose-") as tmp:
        folder = _unpack(archive, Path(tmp))
        files = [(p, f"{ROOT_FOLDER}/{p.name}") for p in folder.rglob("*")
                 if p.is_file() and p.name.lower().startswith("fose_") and p.suffix.lower() in (".dll", ".exe")]
        if not any(d.lower().endswith("fose_1_7.dll") for _, d in files):
            raise RuntimeError(f"{archive.name} does not hold fose_1_7.dll. Is it FOSE 1.2 or 1.3? A damaged download can cause this too.")
        s.library.add_folder("FOSE (script extender)", files, id=FOSE_MOD, source=archive.name)
    log(f"Staged FOSE from {archive.name}: {', '.join(Path(d).name for _, d in files)}")
    s.deploy(log)


# -- fo3_linux --

def _ours_status(s: Session) -> Status:
    plugins = find_ci(s.game_dir, "Data")
    dll = None
    if plugins:
        fose = find_ci(plugins, "fose")
        pl = find_ci(fose, "plugins") if fose else None
        dll = find_ci(pl, s.game.our_plugin) if pl else None
    if not dll:
        return Status(False, "Not installed")
    return Status(True, "Installed")


def _ours_apply(s: Session, log: Log, _archive) -> None:
    built = resource(s.game.our_plugin_build)
    ini = resource(s.game.our_plugin_default_ini)
    if not built.is_file():
        raise RuntimeError(f"{s.game.our_plugin} is not in this build of FLM-Manager ({built}). Build it with CMake, or use the AppImage from the releases page.")
    plugin_dir = s.game.se_plugins
    files = [(built, f"{plugin_dir}/{s.game.our_plugin}")]
    # Keep the player's settings on updates
    existing = s.library.get(OUR_MOD)
    staged_ini = s.library.path(existing) / plugin_dir / s.game.our_plugin_ini if existing else None
    keep = None
    if staged_ini and staged_ini.is_file():
        keep = Path(tempfile.mkdtemp(prefix="flm-ini-")) / s.game.our_plugin_ini
        shutil.copy2(staged_ini, keep)
    files.append((keep or ini, f"{plugin_dir}/{s.game.our_plugin_ini}"))
    s.library.add_folder("fo3_linux (this repo's plugin)", files, id=OUR_MOD, source=f"component:{OUR_MOD}")
    log(f"Staged {s.game.our_plugin}" + (" (kept your settings)" if keep else ""))
    if keep:
        shutil.rmtree(keep.parent, ignore_errors=True)
    s.deploy(log)


# -- archives --

def _bsa_backup(s: Session) -> Path:
    return s.library.dir / "bsa_originals"


def _decompress_status(s: Session) -> Status:
    states = decompress.scan(s.game_dir, s.game, _bsa_backup(s))
    present = [x for x in states if x.path]
    if not present:
        return Status(None, "No game archives found")
    todo = [x.name for x in present if x.compressed]
    return Status(not todo, "All uncompressed" if not todo else f"{len(todo)} compressed")


def _decompress_apply(s: Session, log: Log, _archive) -> None:
    def progress(name, done, total):
        if done == total or done % 2000 == 0:
            log(f"  {name}: {done}/{total}")
    decompress.apply(s.game_dir, s.game, _bsa_backup(s), s.settings.keep_bsa_originals, log, progress)


# -- frame cap --

def _dxvk_conf(s: Session) -> Path:
    return find_ci(s.game_dir, "dxvk.conf") or s.game_dir / "dxvk.conf"


def _frame_status(s: Session) -> Status:
    conf = _dxvk_conf(s)
    want = f"{DXVK_KEY} = {s.settings.frame_cap}"
    try:
        lines = [l.strip() for l in conf.read_text(errors="replace").splitlines()]
    except OSError:
        return Status(False, "No dxvk.conf")
    return Status(want in lines, "Set to " + str(s.settings.frame_cap) if want in lines else "Not set")


def _frame_apply(s: Session, log: Log, _archive) -> None:
    conf = _dxvk_conf(s)
    try:
        lines = conf.read_text(errors="replace").splitlines()
    except OSError:
        lines = ["# DXVK settings for this game, read from the game folder"]
    lines = [l for l in lines if not l.strip().startswith(DXVK_KEY)]
    if s.settings.frame_cap > 0:
        lines.append(f"{DXVK_KEY} = {s.settings.frame_cap}")
    conf.write_text("\n".join(lines) + "\n")
    log(f"dxvk.conf: {DXVK_KEY} = {s.settings.frame_cap}" if s.settings.frame_cap else "dxvk.conf: frame cap removed")


# -- ESM patcher --
#
# hairylegs222's Unofficial Fallout 3 ESM Patcher is an installer that rewrites
# the six vanilla masters in Data in place. Its page asks players to back them
# up first, so we do, and we only call it done when a master actually changed.

ESM_STAMP = "esm_patcher.done"
TOOLS_FOLDER = "_flm-tools"


def _esm_backup(s: Session) -> Path:
    return s.library.dir / "esm_originals"


def _masters(s: Session) -> dict[str, Path]:
    data = find_ci(s.game_dir, "Data") or s.game_dir / "Data"
    found = {}
    for name in s.game.masters:
        p = find_ci(data, name)
        if p:
            found[name] = p
    return found


def _fingerprint(paths: dict[str, Path]) -> dict[str, str]:
    out = {}
    for name, p in paths.items():
        h = hashlib.sha1()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        out[name] = h.hexdigest()
    return out


def _esm_status(s: Session) -> Status:
    stamp = s.library.dir / ESM_STAMP
    return Status(True, "Ran " + stamp.read_text().strip()) if stamp.is_file() else Status(None, "Not run by FLM-Manager")


def _stage_in_game(s: Session, source: Path, name: str) -> Path:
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


def _esm_apply(s: Session, log: Log, archive: Path | None) -> None:
    if not archive:
        raise RuntimeError(f"Download the ESM Patcher from {sources.nexus_files_page(s.game.nexus_game, sources.FO3_ESM_PATCHER)} and pick the archive.")
    masters = _masters(s)
    if "Fallout3.esm" not in masters:
        raise RuntimeError("Fallout3.esm is not in the game's Data folder")
    backup = _esm_backup(s)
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

    with tempfile.TemporaryDirectory(prefix="flm-esm-") as tmp:
        unpacked = _unpack(archive, Path(tmp))
        if not any(unpacked.rglob("*.exe")):
            raise RuntimeError(f"{archive.name} has no installer exe")
        staged = _stage_in_game(s, unpacked, "esm_patcher")
    try:
        exe = sorted(staged.rglob("*.exe"))[0]
        log("The ESM Patcher opens its own window. Both of its folders should be the game's Data folder: "
            f"{find_ci(s.game_dir, 'Data') or s.game_dir / 'Data'}")
        wine.run(s.install, s.game, exe, s.scratch_prefix, log, done=patched, log_file=_log_file(s, "esm_patcher.log"))
    finally:
        shutil.rmtree(s.game_dir / TOOLS_FOLDER, ignore_errors=True)
    log("Patched: " + ", ".join(changed))
    (s.library.dir / ESM_STAMP).write_text(f"{datetime.date.today().isoformat()} ({len(changed)} masters patched)")


STATUS = {
    "ini_fixes": _ini_status, "anniversary_patcher": _patcher_status, "fose": _fose_status,
    "fo3_linux": _ours_status, "decompress": _decompress_status, "frame_cap": _frame_status, "esm_patcher": _esm_status,
}
APPLY = {
    "ini_fixes": _ini_apply, "anniversary_patcher": _patcher_apply, "fose": _fose_apply,
    "fo3_linux": _ours_apply, "decompress": _decompress_apply, "frame_cap": _frame_apply, "esm_patcher": _esm_apply,
}
