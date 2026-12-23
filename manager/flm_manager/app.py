"""Starts the window: name, fonts, look, and whatever it was started with (a Nexus link, archives)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from flm_manager import nxm_job, theme
from flm_manager.settings import Settings
from flm_manager.window import MainWindow


def main(app: QApplication, nxm: str | None = None, archives: list[str] | None = None) -> int:
    app.setApplicationName("FLM-Manager")
    app.setDesktopFileName("flm-manager")
    settings = Settings.load()
    theme.load_fonts()
    theme.apply(app, settings.look)
    window = MainWindow(settings)
    window.pending += [Path(a) for a in archives or []]
    window.show()
    if nxm:
        QTimer.singleShot(300, lambda: nxm_job.handle(window, nxm))
    code = app.exec()
    if window.working_still():
        # A thread waiting on the network would keep the closed app alive, and Qt aborts when one is torn down running
        sys.stdout.flush()
        os._exit(code)
    return code
