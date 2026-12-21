"""Plain HTTPS downloads with progress, for FOSE, releases and Nexus files."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Callable

from flm_manager.version import __version__

USER_AGENT = f"FLM-Manager/{__version__} (+https://github.com/NullAngst/Fallout-Linux-Mods)"


def request(url: str, headers: dict[str, str] | None = None) -> urllib.request.Request:
    h = {"User-Agent": USER_AGENT}
    h.update(headers or {})
    return urllib.request.Request(url, headers=h)


def get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 20):
    with urllib.request.urlopen(request(url, headers), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def fetch(url: str, dest: Path, progress: Callable[[int, int], None] | None = None,
          headers: dict[str, str] | None = None, timeout: float = 60) -> Path:
    """Downloads url to dest, through a temporary file so a cut download never looks finished."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(request(url, headers), timeout=timeout) as r, open(tmp, "wb") as out:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    tmp.replace(dest)
    return dest
