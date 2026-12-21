"""Runs one long job at a time off the window's thread, with its log lines sent back.

Patching, downloading, decompressing and deploying can take minutes; the
window stays responsive and shows every line as it comes.
"""

from __future__ import annotations

import traceback
from typing import Callable

from PyQt6.QtCore import QObject, QThread, pyqtSignal


class _Job(QThread):
    line = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, fn: Callable[[Callable[[str], None]], None]):
        super().__init__()
        self.fn = fn

    def run(self) -> None:
        try:
            self.fn(self.line.emit)
        except Exception as e:  # every failure ends up in the log, never as a dead window
            self.line.emit(traceback.format_exc().rstrip())
            self.failed.emit(str(e))


class Worker(QObject):
    line = pyqtSignal(str)
    started = pyqtSignal(str)
    done = pyqtSignal(str, bool)       # title, success

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.job: _Job | None = None
        self.title = ""
        self.error = ""

    def busy(self) -> bool:
        return self.job is not None and self.job.isRunning()

    def run(self, title: str, fn: Callable[[Callable[[str], None]], None], after: Callable[[bool], None] | None = None) -> bool:
        if self.busy():
            return False
        self.title, self.error = title, ""
        job = _Job(fn)
        job.line.connect(self.line)
        job.failed.connect(self._failed)

        def finished() -> None:
            ok = not self.error
            self.done.emit(self.title, ok)
            self.job = None
            if after:
                after(ok)
        job.finished.connect(finished)
        self.job = job
        self.started.emit(title)
        job.start()
        return True

    def _failed(self, message: str) -> None:
        self.error = message
