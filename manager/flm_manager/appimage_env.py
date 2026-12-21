"""The environment for programs FLM-Manager starts (Wine, Proton, xdg-open, 7-Zip).

Inside the AppImage, Python and Qt point library and plugin paths at the
AppImage's own copies. A program started from there inherits them and can
load the wrong libraries, so they are taken out or put back to what the
desktop had before the AppImage started.
"""

from __future__ import annotations

import os
import sys


def clean_environment() -> dict[str, str]:
    env = dict(os.environ)
    for var in ("LD_LIBRARY_PATH", "LD_PRELOAD"):
        original = env.pop(f"{var}_ORIG", None)
        if original is not None:
            env[var] = original
        elif getattr(sys, "frozen", False):
            env.pop(var, None)
    for var in list(env):
        if var.startswith("PYTHON") or var in (
            "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH", "APPDIR", "ARGV0", "OWD",
            "GDK_PIXBUF_MODULE_FILE", "SSL_CERT_FILE", "SSL_CERT_DIR",
        ):
            env.pop(var, None)
    return env
