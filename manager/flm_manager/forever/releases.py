"""What NVForever and F3Forever have released: the stable releases and the daily nightlies.

Both come from GitHub's public release list, one request per check, no
account needed. Stable versions are marked as pre-releases there, so GitHub's
own "latest" would find none; the list is read and sorted here instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from flm_manager import downloads, sources
from flm_manager.forever.project import Project

STABLE, NIGHTLY = "stable", "nightly"
CHANNELS = (STABLE, NIGHTLY)
ASSET_END = "-x86_64-unknown-linux-gnu.tar.gz"
SUMS = "SHA256SUMS.txt"


@dataclass(frozen=True)
class Release:
    tag: str
    channel: str
    published: str        # as GitHub gives it, 2026-12-20T12:51:00Z
    asset: str            # the Linux archive's file name
    url: str
    size: int
    sums_url: str
    page: str

    @property
    def label(self) -> str:
        return label(self.tag)


def label(tag: str) -> str:
    """A tag as people say it: v0.10.1 is 0.10.1, nightly-20261223.1 is nightly, 23 December 2026."""
    m = re.fullmatch(r"nightly-(\d{8})\.(\d+)", tag)
    if not m:
        return tag[1:] if re.match(r"v\d", tag) else tag
    try:
        day = datetime.strptime(m.group(1), "%Y%m%d")
    except ValueError:
        return tag
    again = "" if m.group(2) == "1" else f" ({m.group(2)})"
    months = "January February March April May June July August September October November December".split()
    return f"nightly, {day.day} {months[day.month - 1]} {day.year}{again}"


def order(tag: str) -> tuple[int, ...]:
    """Sorts tags of one channel oldest first: 0.9.2 before 0.10.0, whatever the dates say."""
    return tuple(int(n) for n in re.findall(r"\d+", tag))


def parse(listing: object, channel: str) -> list[Release]:
    """The releases in GitHub's answer that have a Linux build, newest first."""
    out = []
    for r in listing if isinstance(listing, list) else []:
        if not isinstance(r, dict) or r.get("draft") or not r.get("tag_name"):
            continue
        assets = {str(a.get("name")): a for a in r.get("assets") or [] if isinstance(a, dict)}
        linux = next((n for n in assets if n.endswith(ASSET_END)), None)
        if not linux or SUMS not in assets:
            continue
        out.append(Release(str(r["tag_name"]), channel, str(r.get("published_at") or ""), linux,
                           str(assets[linux].get("browser_download_url")), int(assets[linux].get("size") or 0),
                           str(assets[SUMS].get("browser_download_url")), str(r.get("html_url") or "")))
    return sorted(out, key=lambda r: order(r.tag), reverse=True)


def listing(project: Project, channel: str) -> list[Release]:
    """Every release of a channel, newest first. Raises OSError when GitHub cannot be reached."""
    return parse(downloads.get_json(sources.github_releases_api(project.repo_for(channel))), channel)


def newest(project: Project, channel: str) -> Release | None:
    found = listing(project, channel)
    return found[0] if found else None


def is_newer(release: Release, tag: str, channel: str) -> bool:
    """Whether release should replace what is installed. Moving to the other channel always counts."""
    return release.channel != channel or order(release.tag) > order(tag)
