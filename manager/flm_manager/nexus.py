"""Nexus Mods: "Mod Manager Download" links (nxm://) and the public API.

Clicking Mod Manager Download on a Nexus file page opens a link like

    nxm://fallout3/mods/19122/files/1000123?key=...&expires=...&user_id=...

The key and expiry come from the click itself, which is what lets accounts
without Premium download through a mod manager. With the user's personal API
key the app asks the API for the real download address, then fetches it.

The API key is the user's own, made on their Nexus account page, and is kept
in ~/.config/flm-manager/settings.json, readable by the user only.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from flm_manager import downloads, sources
from flm_manager.appimage_env import clean_environment
from flm_manager.version import __version__

DESKTOP_FILE = "flm-manager-nxm.desktop"


class NexusError(Exception):
    pass


@dataclass(frozen=True)
class NxmLink:
    game: str
    mod_id: int
    file_id: int
    key: str | None
    expires: str | None
    user_id: str | None


def parse(url: str) -> NxmLink:
    u = urlparse(url)
    if u.scheme != "nxm":
        raise NexusError(f"not an nxm link: {url}")
    m = re.fullmatch(r"/mods/(\d+)/files/(\d+)/?", u.path)
    if not m:
        raise NexusError(f"not a mod file link: {url}")
    q = parse_qs(u.query)
    first = lambda k: q.get(k, [None])[0]
    return NxmLink(u.netloc.lower(), int(m.group(1)), int(m.group(2)), first("key"), first("expires"), first("user_id"))


def _headers(api_key: str) -> dict[str, str]:
    return {"apikey": api_key, "Application-Name": "FLM-Manager", "Application-Version": __version__, "Accept": "application/json"}


def validate(api_key: str) -> dict:
    """The account the key belongs to: name and whether it is Premium."""
    try:
        return downloads.get_json(f"{sources.NEXUS_API}/users/validate.json", _headers(api_key))
    except Exception as e:  # urllib raises several types; all mean the same to the user
        raise NexusError(f"Nexus did not accept the API key: {e}") from e


def describe_account(info: dict) -> str:
    return f"The key works: {info.get('name', '?')}" + (" (Premium)" if info.get("is_premium") else "")


def file_info(api_key: str, link: NxmLink) -> dict:
    return downloads.get_json(f"{sources.NEXUS_API}/games/{link.game}/mods/{link.mod_id}/files/{link.file_id}.json", _headers(api_key))


def mod_info(api_key: str, game: str, mod_id: int) -> dict:
    return downloads.get_json(f"{sources.NEXUS_API}/games/{game}/mods/{mod_id}.json", _headers(api_key))


def download_url(api_key: str, link: NxmLink) -> str:
    url = f"{sources.NEXUS_API}/games/{link.game}/mods/{link.mod_id}/files/{link.file_id}/download_link.json"
    if link.key and link.expires:
        url += f"?key={quote(link.key)}&expires={quote(link.expires)}"
    try:
        servers = downloads.get_json(url, _headers(api_key))
    except Exception as e:
        raise NexusError(f"Nexus refused the download ({e}). Links from Mod Manager Download expire after a while; click it again.") from e
    if not servers:
        raise NexusError("Nexus offered no download server")
    # The address holds the file's name as typed, spaces included, which urllib refuses
    return quote(servers[0]["URI"], safe=":/?#[]@!$&'()*+,;=%~")


def files(api_key: str, game: str, mod_id: int) -> dict:
    """A mod's files and its list of which file replaced which."""
    return downloads.get_json(f"{sources.NEXUS_API}/games/{game}/mods/{mod_id}/files.json", _headers(api_key))


def download(api_key: str, link: NxmLink, folder: Path, progress=None) -> tuple[Path, dict]:
    """Downloads the linked file into folder. Returns the file and its Nexus details."""
    info = file_info(api_key, link)
    name = Path(info.get("file_name") or f"{link.mod_id}-{link.file_id}.7z").name
    dest = folder / name
    downloads.fetch(download_url(api_key, link), dest, progress)
    return dest, info


def handler_command() -> str:
    """How the desktop should start this app for an nxm link."""
    appimage = os.environ.get("APPIMAGE")
    if appimage:
        return f'"{appimage}" --nxm %u'
    return f'"{sys.executable}" -m flm_manager --nxm %u'


def register_handler() -> str:
    """Makes this app the desktop's handler for nxm:// links. Returns what was done, for the log."""
    apps = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    (apps / DESKTOP_FILE).write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=FLM-Manager (Nexus links)\n"
        f"Exec={handler_command()}\n"
        "MimeType=x-scheme-handler/nxm;\n"
        "NoDisplay=true\n"
        "Terminal=false\n"
    )
    done = [f"wrote {apps / DESKTOP_FILE}"]
    if shutil.which("xdg-mime"):
        subprocess.run(["xdg-mime", "default", DESKTOP_FILE, "x-scheme-handler/nxm"], check=False, env=clean_environment())
        done.append("set it as the nxm handler with xdg-mime")
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(apps)], check=False, stderr=subprocess.DEVNULL, env=clean_environment())
    return "; ".join(done)
