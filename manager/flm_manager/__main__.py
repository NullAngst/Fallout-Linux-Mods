"""Starts FLM-Manager.

    flm-manager                  the window
    flm-manager --nxm URL        a Nexus Mod Manager Download link; handed to a running window if there is one
    flm-manager --cli ARGS...    the command line (see cli.py)
    flm-manager ARCHIVE...       the window, installing these archives
"""

from __future__ import annotations

import sys


def run() -> int:
    args = sys.argv[1:]
    if args and args[0] == "--cli":
        from flm_manager import cli
        return cli.main(args[1:])
    nxm = None
    if len(args) >= 2 and args[0] == "--nxm":
        nxm = args[1]
        args = args[2:]
    from PyQt6.QtWidgets import QApplication
    from flm_manager import app, instance
    qapp = QApplication(sys.argv[:1])
    if (nxm or args) and instance.send_to_running(nxm or args[0]):
        return 0
    return app.main(qapp, nxm, args)


if __name__ == "__main__":
    sys.exit(run())
