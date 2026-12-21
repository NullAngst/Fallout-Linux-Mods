"""Unpacks mod archives with the tools that already do it well.

Zip is handled by Python itself. 7z and rar go to 7-Zip (the 7zz the AppImage
bundles, or the system's 7zz, 7z or 7za), then bsdtar from libarchive, then
unrar for rar. Nothing is reimplemented here.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from flm_manager.appimage_env import clean_environment
from flm_manager.games import resource

EXTENSIONS = (".zip", ".7z", ".rar", ".fomod")


class ArchiveError(Exception):
    pass


def _bundled_7zz() -> str | None:
    if getattr(sys, "frozen", False):
        p = resource("tools/7zz")
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def tool_for(path: Path) -> list[str] | None:
    """The command prefix that can unpack path, or None when nothing on this system can."""
    suffix = path.suffix.lower()
    if suffix in (".zip", ".fomod"):
        return ["python-zipfile"]
    seven = _bundled_7zz() or shutil.which("7zz") or shutil.which("7z") or shutil.which("7za")
    if seven:
        return [seven, "x", "-y", "-bd"]
    if shutil.which("bsdtar"):
        return ["bsdtar", "-xf"]
    if suffix == ".rar" and shutil.which("unrar"):
        return ["unrar", "x", "-o+", "-idq"]
    return None


def _safe_target(dest: Path, name: str) -> Path:
    target = (dest / name).resolve()
    if not str(target).startswith(str(dest.resolve()) + os.sep) and target != dest.resolve():
        raise ArchiveError(f"refusing {name}: it points outside the folder it unpacks into")
    return target


def extract(path: Path, dest: Path) -> None:
    """Unpacks path into dest (created if needed)."""
    dest.mkdir(parents=True, exist_ok=True)
    tool = tool_for(path)
    if tool is None:
        raise ArchiveError(f"nothing here can unpack {path.suffix} files. Install 7-Zip (7zz or p7zip) or libarchive's bsdtar.")
    if tool == ["python-zipfile"]:
        try:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    # Zips made on Windows use backslashes
                    name = info.filename.replace("\\", "/")
                    target = _safe_target(dest, name)
                    if name.endswith("/"):
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(info) as src, open(target, "wb") as out:
                        shutil.copyfileobj(src, out)
        except zipfile.BadZipFile as e:
            raise ArchiveError(f"{path.name} is not a readable zip: {e}") from e
        return
    if tool[0].endswith(("7zz", "7z", "7za")):
        cmd = [*tool, f"-o{dest}", "--", str(path)]
    elif tool[0] == "bsdtar":
        cmd = [*tool, str(path), "-C", str(dest)]
    else:
        cmd = [*tool, str(path), str(dest) + os.sep]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=clean_environment())
    if result.returncode != 0:
        raise ArchiveError(f"{Path(tool[0]).name} could not unpack {path.name}:\n{result.stdout.strip()[-800:]}")
    # 7-Zip and bsdtar both refuse paths outside dest; check anyway
    for root, _, files in os.walk(dest):
        for f in files:
            _safe_target(dest, os.path.relpath(os.path.join(root, f), dest))
