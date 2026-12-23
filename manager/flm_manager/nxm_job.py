"""A Mod Manager Download link clicked on Nexus: switches to its game, downloads the file, and installs it.

A download that belongs to a setup step is put ready on the Setup page instead.
"""

from __future__ import annotations

from PyQt6.QtWidgets import QMessageBox

from flm_manager import components, games, nexus
from flm_manager.build_states import ORIGINAL
from flm_manager.games import GAMES


def handle(window, url: str) -> None:
    try:
        link = nexus.parse(url)
    except nexus.NexusError as e:
        QMessageBox.warning(window, "Nexus link", str(e))
        return
    game = games.by_nexus(link.game)
    if not game:
        QMessageBox.information(window, "Another game", f"That link is for {link.game}. FLM-Manager handles "
                                + " and ".join(g.title for g in GAMES) + ".")
        return
    if window.worker.busy():
        QMessageBox.information(window, "Busy", "Something is still running; wait for it to finish, then click the link again.")
        return
    if game.key != window.game.key:
        window.show_build(game.key, ORIGINAL)
    s = window.session
    if not s:
        QMessageBox.information(window, "No game", f"Pick your {game.title} folder first, then click the link again.")
        return
    key = window.settings.nexus_api_key
    if not key:
        QMessageBox.information(window, "Nexus API key needed", "Add your Nexus API key on the Settings page, then click Mod Manager Download again.")
        window.show_settings()
        return
    step = components.step_for_download(game, link.mod_id)
    got: dict = {}

    def download(log) -> None:
        def progress(done, total):
            if total and (done == total or done % (8 << 20) < (1 << 20)):
                log(f"  {done >> 20} of {total >> 20} MiB")
        got["path"], _info = nexus.download(key, link, s.library.downloads, progress)
        log(f"Downloaded {got['path'].name}")
        if step:
            (s.library.downloads / f".nexus-{link.mod_id}").write_text(got["path"].name)

    def downloaded(ok: bool) -> None:
        if not ok:
            return
        if step:
            window.show_build(game.key, ORIGINAL)
            window.show_page(window.setup_page)
            window.log(f"{got['path'].name} is ready on the Setup page; press Go")
        else:
            window.install([got["path"]])
    window.job(f"Download from Nexus ({link.mod_id})", download, downloaded)
