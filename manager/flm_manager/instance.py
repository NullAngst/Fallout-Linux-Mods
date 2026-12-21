"""One window at a time: a second start (a Mod Manager Download click) hands its link to the first."""

from __future__ import annotations

import os

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

NAME = f"flm-manager-{os.getuid()}"


def send_to_running(message: str) -> bool:
    """Gives message to a running window. False when none is running."""
    sock = QLocalSocket()
    sock.connectToServer(NAME)
    if not sock.waitForConnected(500):
        return False
    sock.write(message.encode("utf-8"))
    sock.flush()
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


class Listener(QObject):
    received = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.server = QLocalServer(self)
        QLocalServer.removeServer(NAME)
        self.server.listen(NAME)
        self.server.newConnection.connect(self._accept)

    def _accept(self) -> None:
        sock = self.server.nextPendingConnection()
        if not sock:
            return

        def read() -> None:
            data = bytes(sock.readAll()).decode("utf-8", errors="replace").strip()
            if data:
                self.received.emit(data)
        sock.readyRead.connect(read)
        sock.disconnected.connect(sock.deleteLater)
