"""Clicks through the window without a screen: setup, mods, both builds of a game, an update, taking a Forever build out.

Needs PyQt6 and is skipped without it, unless FLM_REQUIRE_WINDOW=1 (CI sets
that). No game or network: the games are made here, and GitHub's answers too.
Run: python3 manager/tests/test_window.py
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from test_core import make_game, plugin_bytes  # noqa: E402
from test_forever import make_release  # noqa: E402
from test_new_vegas import make_new_vegas  # noqa: E402

from flm_manager import downloads, finder, nexus  # noqa: E402
from flm_manager.finder import Install  # noqa: E402
from flm_manager.forever import releases, sandbox  # noqa: E402
from flm_manager.settings import Settings  # noqa: E402

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QMessageBox, QToolButton
    HAVE_QT = True
except ImportError:
    HAVE_QT = False
    if os.environ.get("FLM_REQUIRE_WINDOW") == "1":
        raise

YES = 0x4000          # QMessageBox.StandardButton.Yes


@unittest.skipUnless(HAVE_QT, "needs PyQt6")
class WindowTest(unittest.TestCase):
    def setUp(self):
        from flm_manager import theme
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self._patch(mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(self.root / "xdg"), "XDG_CONFIG_HOME": str(self.root / "cfg")}))
        fo3, steam3 = make_game(self.root / "a")
        fnv, steam = make_new_vegas(self.root / "b")
        self.fo3, self.fnv = fo3, fnv
        copies = {"fo3": [Install(fo3, "steam", steam_root=steam3, steam_app=22370)], "fnv": [Install(fnv, "steam", steam_root=steam, steam_app=22380)]}
        self._patch(mock.patch.object(finder, "find_with", lambda game, _last: list(copies[game.key])))

        self.listed = {"stable": [make_release("v0.10.1")], "nightly": [make_release("nightly-20261223.1", "nightly")]}
        self._patch(mock.patch.object(releases, "listing", lambda _p, c: [r for r, _, _ in self.listed[c]]))
        self._patch(mock.patch.object(downloads, "get_text", lambda _u, **_k: "\n".join(x[2] for c in self.listed.values() for x in c)))
        self._patch(mock.patch.object(downloads, "fetch", self._fetch))
        self._patch(mock.patch.object(sandbox, "check", lambda: None))

        self.boxes: list[str] = []
        self._patch(mock.patch.object(QMessageBox, "question", lambda *_a, **_k: QMessageBox.StandardButton(YES)))
        for name in ("warning", "information"):
            self._patch(mock.patch.object(QMessageBox, name, lambda *a, **_k: self.boxes.append(a[2])))

        self.mods = self.root / "mods"
        self.mods.mkdir()
        self.app = QApplication.instance() or QApplication(["test"])
        theme.load_fonts()
        self.settings = Settings(nexus_api_key="k", game="fnv")
        self.settings.of("fnv").mod_folder = str(self.mods)
        self.settings.save()

    def _patch(self, p) -> None:
        p.start()
        self.addCleanup(p.stop)

    def _fetch(self, url, dest, progress=None, **_k):
        dest.write_bytes(next(raw for c in self.listed.values() for r, raw, _ in c if r.url == url))
        return dest

    def open(self):
        from flm_manager import theme
        from flm_manager.window import MainWindow
        settings = Settings.load()
        theme.apply(self.app, settings.look)
        self.w = MainWindow(settings)
        self.w.show()
        self.addCleanup(self.w.close)
        self.addCleanup(self.w.listener.deleteLater)
        self.settle()
        return self.w

    def settle(self) -> None:
        """Until every job is done, and those that they started."""
        end, quiet = time.time() + 30, 0
        while quiet < 10 and time.time() < end:
            self.app.processEvents()
            busy = self.w.worker.job or self.w.forever_jobs.asking.job or self.w.forever_jobs.waiting
            quiet = 0 if busy else quiet + 1
            time.sleep(0.002)

    def tick(self, table, key: str, on: bool) -> None:
        for i in range(table.topLevelItemCount()):
            item = table.topLevelItem(i)
            if item.data(0, Qt.ItemDataRole.UserRole) == key:
                item.setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self.app.processEvents()

    def cells(self, table, column: int) -> dict[str, str]:
        return {table.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole): table.topLevelItem(i).text(column) for i in range(table.topLevelItemCount())}

    def action(self, label: str) -> None:
        next(b for b in self.w.inspector.buttons if b.text() == label).click()
        self.settle()

    def zip(self, name: str, files: dict[str, bytes]) -> Path:
        path = self.mods / name
        with zipfile.ZipFile(path, "w") as z:
            for rel, data in files.items():
                z.writestr(rel, data)
        return path

    def tabs(self) -> list[str]:
        return [self.w.tabs.tabText(i) for i in range(self.w.tabs.count())]

    def names(self) -> dict[str, str]:
        return {k: self.w.nav.rows[k].state.text() for k in self.w.nav.rows}

    # -- the original --

    def test_setup_runs_ticked_steps_and_undoes(self):
        w = self.open()
        self.assertEqual((w.game.key, w.pages.currentWidget()), ("fnv", w.setup_page))
        self.assertIn("setup steps left", self.names()[("fnv", "original")])
        for key in w.setup_page.steps.keys():
            self.tick(w.setup_page.steps, key, key == "ini_fixes")
        w.refresh()
        self.assertEqual([st.key for st, _ in w.setup_page.picked()], ["ini_fixes"], "ticks lost by a refresh")
        w.setup_page.go_button.click()
        self.settle()
        self.assertTrue(self.cells(w.setup_page.steps, 2)["ini_fixes"].startswith("Done"), w.output.toPlainText())
        self.assertNotIn("ini_fixes", w.setup_page.steps.checked())
        w.setup_page.steps.select("ini_fixes")
        self.action("Undo")
        self.assertTrue(self.cells(w.setup_page.steps, 2)["ini_fixes"].startswith("To do"))
        self.assertEqual(self.boxes, [])

    def test_a_step_without_its_download_says_so(self):
        w = self.open()
        self.assertIn("Needs its download", self.cells(w.setup_page.steps, 2)["fnv_patcher"])
        w.setup_page.go_button.click()
        self.settle()
        self.assertIn("4GB Patcher", self.boxes[0])
        self.assertIsNone(w.worker.job)

    def test_mods_install_deploy_and_order(self):
        self.zip("NVTF-66537-10-3-1770000000.zip", {"NVSE/Plugins/NVTF.dll": b"x"})
        w = self.open()
        self.assertEqual(w.setup_page.install_ready.text(), "Install the 1 in your mod folder")
        w.setup_page.install_ready.click()
        self.settle()
        self.assertTrue((self.fnv / "Data/NVSE/Plugins/NVTF.dll").is_file(), w.output.toPlainText())
        for name, data in (("Low", b"low"), ("High", b"high")):
            w.install([self.zip(f"{name}-10{len(name)}-1-0-1600000000.zip", {"textures/a.dds": data, f"{name}.esp": plugin_bytes(["FalloutNV.esm"])})])
            self.settle()
        w.show_page(w.mods_page)
        state = self.cells(w.mods_page.table, 3)
        self.assertEqual(set(state.values()), {"In the game"})
        self.assertEqual((self.fnv / "Data/textures/a.dds").read_bytes(), b"high")
        w.mods_page.table.select("Low")
        w.mods_page._move(1)
        self.assertIn("Press Deploy", w.mods_page.notice.text())
        w.mods_page.deploy_button.click()
        self.settle()
        self.assertEqual((self.fnv / "Data/textures/a.dds").read_bytes(), b"low")
        self.assertEqual(w.mods_page.notice.text(), "")

    def test_a_long_list_stays_where_it_was(self):
        w = self.open()
        src = self.root / "a.dds"
        src.write_bytes(b"x")
        for i in range(60):
            w.session.library.add_folder(f"Mod {i:02}", [(src, f"textures/{i}.dds")])
        w.refresh()
        w.show_page(w.mods_page)
        self.settle()
        table = w.mods_page.table
        table.select("Mod 40")
        table.verticalScrollBar().setValue(700)
        self.tick(table, "Mod 30", False)
        self.settle()
        self.assertEqual(table.place(), ("Mod 40", 700))
        self.assertFalse(w.session.library.get("Mod 30").enabled)

    def test_nexus_link_for_the_other_game(self):
        made = self.zip("Fellout-2672-1-21-1300000000.zip", {"Fellout-Full.esp": plugin_bytes(["Fallout3.esm"])})

        def fake(_key, _link, folder, _progress=None):
            shutil.copy(made, folder / made.name)
            return folder / made.name, {}
        w = self.open()
        with mock.patch.object(nexus, "download", fake):
            w.handle_message("nxm://fallout3/mods/2672/files/1?key=a&expires=2")
            self.settle()
        self.assertEqual((w.game.key, w.build_name), ("fo3", "original"))
        self.assertTrue((self.fo3 / "Data/Fellout-Full.esp").is_file(), w.output.toPlainText())
        w.handle_message("nxm://skyrim/mods/1/files/1?key=a&expires=2")
        self.assertIn("skyrim", self.boxes[-1])

    # -- a Forever build --

    def test_forever_from_getting_it_to_taking_it_out(self):
        self.zip("Tick-1001-1-0-1600000000.zip", {"NVSE/Plugins/tick.dll": b"MZ"})
        w = self.open()
        w.install([self.mods / "Tick-1001-1-0-1600000000.zip"])
        self.settle()
        w.install([self.zip("Quest-1002-1-0-1600000000.zip", {"Quest.esp": plugin_bytes(["FalloutNV.esm"])})])
        self.settle()
        before = {p.relative_to(self.fnv): p.read_bytes() for p in self.fnv.rglob("*") if p.is_file()}

        w.nav.rows[("fnv", "forever")].button.click()          # Get it
        self.settle()
        self.assertEqual(self.tabs(), ["Build"])
        self.assertTrue(w.forever_page.choice["stable"].isChecked())
        self.assertIn("0.10.1", w.forever_page.choice["stable"].text())
        self.assertIn("Work as they are: 1.", w.forever_page.what[2].text())
        w.forever_page.get_button.click()
        self.settle()
        self.assertTrue(w.forever and w.forever.installed, w.output.toPlainText())
        self.assertEqual((self.tabs(), w.pages.currentWidget()), (["Mods", "Load order", "Build"], w.mods_page))
        self.assertEqual(self.cells(w.mods_page.table, 3), {"Tick": "Not used", "Quest": "Used"})
        self.assertEqual(w.mods_page.table.checked(), ["Quest"])

        # A mod installed here is on here only, and does not touch the original
        w.install([self.zip("Extra-1003-1-0-1600000000.zip", {"Extra.esp": plugin_bytes(["FalloutNV.esm"])})])
        self.settle()
        self.assertEqual(w.mods_page.table.checked(), ["Quest", "Extra"])
        self.assertFalse(w.session.library.get("Extra").enabled)
        self.tick(w.mods_page.table, "Quest", False)
        self.assertTrue(w.session.library.get("Quest").enabled)
        self.assertEqual(w.forever.on(), {"Extra"})
        self.assertEqual(before, {p.relative_to(self.fnv): p.read_bytes() for p in self.fnv.rglob("*") if p.is_file()})

        w.show_page(w.plugins_page)
        self.assertEqual(w.plugins_page.table.keys()[-1], "Extra.esp")
        self.tick(w.plugins_page.table, "Extra.esp", False)
        self.assertNotIn("Extra.esp", w.forever.plugin_order()[1])

        self.listed["stable"].insert(0, make_release("v0.10.2"))
        w.show_page(w.forever_page)
        w.forever_page.check_requested.emit()
        self.settle()
        self.assertEqual(self.names()[("fnv", "forever")], "Update: 0.10.2")
        w.forever_page.update_button.click()
        self.settle()
        self.assertEqual((w.forever.tag, self.names()[("fnv", "forever")]), ("v0.10.2", "0.10.2"))

        from flm_manager import forever_jobs
        with mock.patch.object(forever_jobs, "confirm_remove", lambda *_a: (True, True)):
            w.inspector.back.click()
            self.settle()
        self.assertEqual((w.build_name, self.names()[("fnv", "forever")]), ("original", "Not installed"), w.output.toPlainText())
        self.assertFalse((w.session.library.dir / "forever").exists())
        self.assertEqual(before, {p.relative_to(self.fnv): p.read_bytes() for p in self.fnv.rglob("*") if p.is_file()})

    def test_every_tab_fits_whichever_is_selected(self):
        w = self.open()
        w.show_build("fnv", "forever")
        self.settle()
        w.forever_page.get_button.click()
        self.settle()
        for width in (1100, 1900):
            w.resize(width, 860)
            for build in ("forever", "original"):
                w.show_build("fnv", build)
                self.settle()
                for i in range(w.tabs.count()):
                    w.tabs.setCurrentIndex(i)          # what a click on it does
                    self.settle()
                    ends = max(w.tabs.tabRect(j).right() for j in range(w.tabs.count()))
                    self.assertLess(ends, w.tabs.width(), f"{build}, {w.tabs.tabText(i)}, window {width} wide")
                    self.assertFalse([b for b in w.tabs.findChildren(QToolButton) if b.isVisible()])

    def test_only_nightlies_and_no_github(self):
        self.listed["stable"] = []
        w = self.open()
        w.show_build("fo3", "forever")
        self.settle()
        self.assertFalse(w.forever_page.choice["stable"].isEnabled())
        self.assertTrue(w.forever_page.choice["nightly"].isChecked())
        self.assertTrue(w.forever_page.get_button.isEnabled())
        with mock.patch.object(releases, "listing", side_effect=OSError("no route")):
            w.show_build("fnv", "forever")
            self.settle()
        self.assertFalse(w.forever_page.get_button.isEnabled())
        self.assertIn("no route", w.forever_page.choice_text["stable"].text())
        w.forever_page.look_again.click()
        self.settle()
        self.assertTrue(w.forever_page.get_button.isEnabled())

    # -- the rest --

    def test_nothing_is_clickable_during_a_job(self):
        w = self.open()
        w._busy(True, "Test")
        self.assertFalse(w.pages.isEnabled() or w.nav.rows[("fo3", "original")].isEnabled() or w.tabs.isEnabled())
        w._busy(False)
        self.assertTrue(w.pages.isEnabled() and w.nav.rows[("fo3", "original")].isEnabled() and w.tabs.isEnabled())

    def test_looks_and_old_settings(self):
        w = self.open()
        w.show_settings()
        for i in range(w.settings_page.look.count()):
            w.settings_page.look.setCurrentIndex(i)
            self.settle()
        self.assertEqual(Settings.load().look, "vault")
        file = Path(os.environ["XDG_CONFIG_HOME"]) / "flm-manager/settings.json"
        file.write_text('{"theme": "wasteland", "games": {}}')
        self.assertEqual(Settings.load().look, "slate")
        file.write_text('{"theme": "vault", "games": {}}')
        self.assertEqual(Settings.load().look, "vault")

    def test_without_the_games(self):
        with mock.patch.object(finder, "find_with", lambda *_a: []):
            w = self.open()
            for game in ("fo3", "fnv"):
                for build in ("original", "forever"):
                    w.show_build(game, build)
                    self.settle()
                    for i in range(w.tabs.count()):
                        w.tabs.setCurrentIndex(i)
            w.show_settings()
            self.assertEqual(self.names()[("fo3", "original")], "Not found")


if __name__ == "__main__":
    unittest.main()
