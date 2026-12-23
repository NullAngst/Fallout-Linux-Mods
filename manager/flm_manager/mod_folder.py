"""The player's own mod folder: where the archives downloaded from Nexus are kept.

Set once per game on the Settings page (for example ~/Games/Fallout_Mods/Fallout_3).
Archives stay there as downloaded, never extracted; FLM-Manager unpacks a
copy into its library when a mod is installed. Folders are listed too, for
mods someone already extracted by hand.

Nexus names its downloads "<name>-<mod id>-<version>-<timestamp>.<ext>",
so the mod id in the name is how the setup steps find their archives
(the Anniversary Patcher is 24913, FOSE 8606) and how installed mods learn
their Nexus page.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from flm_manager.archives import EXTENSIONS

NEXUS_NAME = re.compile(r"^(?P<name>.+?)-(?P<id>\d{2,7})-(?P<version>[\w.-]*?)-?(?P<stamp>\d{10})$")


@dataclass(frozen=True)
class Entry:
    path: Path
    is_folder: bool
    nexus_id: int | None
    title: str


def parse_name(path: Path) -> tuple[str, int | None]:
    """(readable title, Nexus mod id or None) from a downloaded file's name."""
    stem = path.name
    for ext in EXTENSIONS:
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    m = NEXUS_NAME.match(stem)
    if m:
        return m.group("name").replace("_", " ").strip(), int(m.group("id"))
    return stem, None


def parse_version(path: Path) -> str:
    """The version in a Nexus file name ("...-24913-1-4-1700000000.7z" is 1.4), or ""."""
    stem = path.name
    for ext in EXTENSIONS:
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    m = NEXUS_NAME.match(stem)
    return m.group("version").replace("-", ".") if m else ""


def scan(folder: Path | None) -> list[Entry]:
    """Archives and extracted mod folders directly in folder, newest first."""
    if not folder or not folder.is_dir():
        return []
    out = []
    try:
        items = sorted(folder.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []
    for p in items:
        if p.name.startswith("."):
            continue
        if p.is_file() and p.name.lower().endswith(EXTENSIONS):
            title, nid = parse_name(p)
            out.append(Entry(p, False, nid, title))
        elif p.is_dir():
            title, nid = parse_name(p)
            out.append(Entry(p, True, nid, title))
    return out


def find(folder: Path | None, nexus_id: int | None = None, names: tuple[str, ...] = (), prefer: str = "") -> Path | None:
    """The newest entry for a Nexus mod id, else the newest whose name holds every word of one of names.

    prefer picks among files of the same mod: "linux" takes a page's Linux
    build over its Windows one.
    """
    entries = scan(folder)
    if nexus_id:
        same = [e for e in entries if e.nexus_id == nexus_id]
        for e in same:
            if prefer and prefer in e.path.name.lower():
                return e.path
        if same:
            return same[0].path
    for want in names:
        words = want.lower().split()
        for e in entries:
            low = e.path.name.lower()
            if all(w in low for w in words):
                return e.path
    return None
