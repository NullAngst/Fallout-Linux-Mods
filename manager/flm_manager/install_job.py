"""Installing downloads from the window, one after another: unpack, ask what a FOMOD installer asks, put it in the library.

Installed while the original is open, a mod is on in the original and
deployed. Installed while a Forever build is open, it is on in that build
only. One that replaces an older version keeps whatever both builds had.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from PyQt6.QtCore import QTimer

from flm_manager import fomod_dialog
from flm_manager.forever.build import Build
from flm_manager.library import unpack
from flm_manager.mod_install import file_state, installed_as, stage


def put_in(s, path: Path, folder: Path, installer, choices, for_forever: bool, log) -> None:
    """The part without a window: stage the unpacked mod and turn it on where it was installed for."""
    old = installed_as(s, path)
    mod_id = stage(s, path, folder, installer, choices, None, bool(old) or not for_forever, log)
    if for_forever and not old:
        Build(s).adopt(mod_id, log)
    else:
        s.deploy(log)


def install(window, paths: list[Path]) -> None:
    """Installs the first and, when it is in, goes on with the rest."""
    if not paths:
        return
    s, for_forever = window.session, bool(window.forever and window.forever.installed)
    path, rest = paths[0], paths[1:]
    tmp = tempfile.TemporaryDirectory(prefix="flm-unpack-")
    found: dict = {}

    def unpack_it(log) -> None:
        log(f"Unpacking {path.name}")
        found["folder"], found["installer"] = unpack(path, Path(tmp.name))

    def unpacked(ok: bool) -> None:
        if not ok:
            tmp.cleanup()
            return
        installer, choices = found["installer"], None
        if installer:
            choices = fomod_dialog.choose(installer, file_state(s), window)
            if choices is None:
                window.log(f"Cancelled {path.name}")
                tmp.cleanup()
                install(window, rest)
                return

        def done(_ok: bool) -> None:
            tmp.cleanup()
            install(window, rest)
        QTimer.singleShot(0, lambda: window.job(
            f"Install {path.name}", lambda log: put_in(s, path, found["folder"], installer, choices, for_forever, log), done))

    if not window.job(f"Unpack {path.name}", unpack_it, unpacked):
        tmp.cleanup()
