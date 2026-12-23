"""Downloads a Forever engine and puts it in place.

The archive is checked against the release's own SHA256SUMS.txt before
anything is unpacked. It is unpacked beside the old engine and swapped in at
the end, so a download that fails leaves the old one working.

Only the engine, the files it reads and the licences are kept. The release
also holds its own launcher, an asset viewer and a developer tool, 1.5 GB
together, which this app stands in for or has no use for.
"""

from __future__ import annotations

import hashlib
import shutil
import tarfile
from pathlib import Path

from flm_manager import downloads
from flm_manager.forever.project import Project
from flm_manager.forever.releases import Release

KEEP_FOLDERS = ("schemas", "lang")
KEEP_FILES = ("LICENSE", "LEGAL.md", "README.md", "README-release.md", "THIRD-PARTY-LICENSES.txt")
# An archive unpacks to about three times its size, and is on disk itself meanwhile
SPACE_PER_BYTE = 4


def program(folder: Path, project: Project) -> Path:
    return folder / project.binary


def wanted_sum(text: str, name: str) -> str | None:
    """The checksum SHA256SUMS.txt gives for a file."""
    for line in text.splitlines():
        digest, _, file = line.strip().partition(" ")
        if file.strip().lstrip("*") == name and len(digest) == 64:
            return digest.lower()
    return None


def _sum(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _unpack(archive: Path, project: Project, target: Path) -> None:
    """Unpacks what is kept from the archive, without its top folder."""
    with tarfile.open(archive, "r|gz") as tar:
        for m in tar:
            parts = [p for p in m.name.split("/") if p not in ("", ".")][1:]
            if not m.isfile() or not parts or ".." in parts:
                continue
            if not (parts[0] in KEEP_FOLDERS or parts == [project.binary] or (len(parts) == 1 and parts[0] in KEEP_FILES)):
                continue
            out = target.joinpath(*parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            source = tar.extractfile(m)
            assert source
            with source, open(out, "wb") as f:
                shutil.copyfileobj(source, f, 1 << 20)
    if not program(target, project).is_file():
        raise RuntimeError(f"{archive.name} has no {project.binary} in it")
    program(target, project).chmod(0o755)


def install(project: Project, release: Release, folder: Path, log) -> None:
    """Downloads release, checks it and makes folder hold it."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder.parent).free
    need = release.size * SPACE_PER_BYTE
    if free < need:
        raise RuntimeError(f"{project.title} needs about {need / 1e9:.1f} GB free in {folder.parent} to install, and there is {free / 1e9:.1f} GB")
    sums = downloads.get_text(release.sums_url)
    expected = wanted_sum(sums, release.asset)
    if not expected:
        raise RuntimeError(f"The release's checksum list does not name {release.asset}, so it cannot be checked. Not installed.")
    archive = folder.parent / release.asset
    fresh, old = folder.with_name(folder.name + ".new"), folder.with_name(folder.name + ".old")
    try:
        log(f"Downloading {project.title} {release.label} ({release.size / 1e9:.1f} GB)")
        shown = [0]

        def progress(done: int, total: int) -> None:
            if total and done * 10 // total > shown[0]:
                shown[0] = done * 10 // total
                log(f"  {shown[0] * 10}%")
        downloads.fetch(release.url, archive, progress)
        if _sum(archive) != expected:
            raise RuntimeError(f"{release.asset} does not match the release's checksum. Not installed; try again.")
        log("The download matches the release's checksum")
        for leftover in (fresh, old):
            shutil.rmtree(leftover, ignore_errors=True)
        log("Unpacking")
        _unpack(archive, project, fresh)
        if folder.exists():
            folder.rename(old)
        fresh.rename(folder)
    finally:
        archive.unlink(missing_ok=True)
        for leftover in (fresh, old):
            shutil.rmtree(leftover, ignore_errors=True)
    log(f"{project.title} {release.label} is in place")


def running(project: Project) -> bool:
    """Whether this engine runs now. Its process name is the same inside the sandbox and out."""
    for comm in Path("/proc").glob("[0-9]*/comm"):
        try:
            if comm.read_text().strip() == project.binary[:15]:
                return True
        except OSError:
            continue
    return False
