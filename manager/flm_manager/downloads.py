"""Plain HTTPS downloads with progress, for FOSE, xNVSE, the Forever engines and Nexus files.

Certificates: the AppImage's Python was built on Ubuntu and looks for the
certificate store where Ubuntu keeps it. Other distros keep it elsewhere
(openSUSE in /etc/ssl/ca-bundle.pem, Fedora in /etc/pki), so every download
failed there with "unable to get local issuer certificate". The system's own
store is found here and used; certifi's copy is the fallback.
"""

from __future__ import annotations

import json
import os
import ssl
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Callable

from flm_manager.version import __version__

USER_AGENT = f"FLM-Manager/{__version__} (+https://github.com/NullAngst/Fallout-Linux-Mods)"

# Where distros keep the CA bundle, most common first
CA_BUNDLES = (
    "/etc/ssl/certs/ca-certificates.crt",   # Debian, Ubuntu, Arch, Gentoo, Alpine
    "/etc/ssl/ca-bundle.pem",               # openSUSE
    "/etc/pki/tls/certs/ca-bundle.crt",     # Fedora, RHEL
    "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
    "/etc/ssl/cert.pem",                    # Void, Alpine, macOS-like layouts
)


def ca_bundle(candidates: tuple[str, ...] = CA_BUNDLES) -> str | None:
    """The certificate bundle to trust: SSL_CERT_FILE if set, else the system's, else certifi's."""
    env = os.environ.get("SSL_CERT_FILE")
    if env and Path(env).is_file():
        return env
    for c in candidates:
        if Path(c).is_file():
            return c
    try:
        import certifi
        return certifi.where()
    except ImportError:
        return None


@lru_cache(maxsize=1)
def ssl_context() -> ssl.SSLContext:
    bundle = ca_bundle()
    ctx = ssl.create_default_context(cafile=bundle) if bundle else ssl.create_default_context()
    return ctx


def request(url: str, headers: dict[str, str] | None = None) -> urllib.request.Request:
    h = {"User-Agent": USER_AGENT}
    h.update(headers or {})
    return urllib.request.Request(url, headers=h)


def get_text(url: str, headers: dict[str, str] | None = None, timeout: float = 20) -> str:
    with urllib.request.urlopen(request(url, headers), timeout=timeout, context=ssl_context()) as r:
        return r.read().decode("utf-8", errors="replace")


def get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 20):
    return json.loads(get_text(url, headers, timeout))


def fetch(url: str, dest: Path, progress: Callable[[int, int], None] | None = None,
          headers: dict[str, str] | None = None, timeout: float = 60) -> Path:
    """Downloads url to dest, through a temporary file so a cut download never looks finished."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(request(url, headers), timeout=timeout, context=ssl_context()) as r, open(tmp, "wb") as out:
        length = r.headers.get("Content-Length")
        total = int(length) if length and length.isdigit() else 0
        done = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    # A connection that closes early reads as a normal end of file
    if total and done < total:
        tmp.unlink(missing_ok=True)
        raise OSError(f"the download stopped at {done} of {total} bytes; try again")
    tmp.replace(dest)
    return dest
