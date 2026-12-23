"""Checks the mod manager's edges on a fake Fallout 3: drives that cannot link, stopped deploys, updates, load order.

No game, Wine or network needed (one test serves a file to itself on localhost).
Run: python3 manager/tests/test_mods.py
"""

from __future__ import annotations

import http.server
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from test_core import make_game, plugin_bytes  # noqa: E402

from flm_manager import components, deploy, downloads, finder, launch, nexus, plugins, prefix, updates, wine  # noqa: E402
from flm_manager.finder import Install  # noqa: E402
from flm_manager.games import FALLOUT3, NEW_VEGAS  # noqa: E402
from flm_manager.library import Library, UnsafePath  # noqa: E402
from flm_manager.mod_install import install_archive  # noqa: E402
from flm_manager.session import Session  # noqa: E402
from flm_manager.settings import Settings  # noqa: E402


def quiet(_m: str) -> None:
    pass


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.saved = {k: os.environ.get(k) for k in ("XDG_DATA_HOME", "XDG_CONFIG_HOME")}
        os.environ["XDG_DATA_HOME"] = str(self.root / "xdg")
        os.environ["XDG_CONFIG_HOME"] = str(self.root / "cfg")
        self.game, self.steam = make_game(self.root)
        self.data = self.game / "Data"
        self.s = Session.open(FALLOUT3, Install(self.game, "steam", steam_root=self.steam, steam_app=22370), Settings())
        self.src = self.root / "src"
        self.src.mkdir()

    def tearDown(self):
        for k, v in self.saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.tmp.cleanup()

    def plugin(self, name: str, *masters: str) -> Path:
        p = self.src / name
        p.write_bytes(plugin_bytes(["Fallout3.esm", *masters], name.endswith(".esm")))
        return p

    def order(self) -> list[str]:
        return [p.name for p in plugins.current_order(plugins.scan(self.game))]

    def no_links(self):
        """Makes os.link fail, as it does between two drives."""
        real = os.link

        def refuse(*_a, **_k):
            raise OSError(18, "Invalid cross-device link")
        os.link = refuse
        self.addCleanup(setattr, os, "link", real)


class DeployTest(Base):
    def _three_plugins(self):
        for n in ("a.esp", "b.esp", "c.esp"):
            self.s.library.add_folder(n[0].upper(), [(self.plugin(n), n)])
        self.s.deploy(quiet)
        found = {p.name: p for p in plugins.scan(self.game)}
        order = [found[n] for n in ("Fallout3.esm", "Anchorage.esm", "c.esp", "a.esp", "b.esp")]
        self.s.save_plugins(order, [p.name for p in order if p.name != "a.esp"])

    def test_load_order_survives_a_redeploy_across_drives(self):
        self.no_links()
        self._three_plugins()
        want = ["Fallout3.esm", "Anchorage.esm", "c.esp", "a.esp", "b.esp"]
        self.s.library.add_folder("D", [(self.plugin("d.esp"), "d.esp")])
        res = self.s.deploy(quiet)
        self.assertEqual(self.order(), want + ["d.esp"], "the player's order stays, the new one goes last")
        self.assertEqual(res.copied, 1, "only the new file is copied")
        self.assertNotIn("a.esp", plugins.read_active(self.s.folders.plugins_txt), "turned off stays off")

    def test_load_order_survives_purge_and_a_mod_turned_off(self):
        for across in (False, True):
            with self.subTest(across_drives=across):
                if across:
                    self.no_links()
                self._three_plugins()
                want = ["Fallout3.esm", "Anchorage.esm", "c.esp", "a.esp", "b.esp"]
                self.s.purge(quiet)
                self.assertEqual(self.order(), want[:2])
                self.s.deploy(quiet)
                self.assertEqual(self.order(), want)
                self.assertEqual(plugins.read_active(self.s.folders.plugins_txt), ["Fallout3.esm", "Anchorage.esm", "c.esp", "b.esp"])
                self.s.library.set_enabled("C", False)
                self.s.deploy(quiet)
                self.s.library.set_enabled("C", True)
                self.s.deploy(quiet)
                self.assertEqual(self.order(), want)
                self.s.purge(quiet)
                for m in list(self.s.library.mods):
                    self.s.library.remove(m.id)

    def test_changed_mod_is_copied_again_across_drives(self):
        self.no_links()
        f = self.src / "x.nif"
        f.write_bytes(b"one")
        self.s.library.add_folder("X", [(f, "meshes/x.nif")], id="X")
        self.s.deploy(quiet)
        f.write_bytes(b"two!")
        self.s.library.add_folder("X", [(f, "meshes/x.nif")], id="X")
        self.s.deploy(quiet)
        self.assertEqual((self.data / "meshes/x.nif").read_bytes(), b"two!")

    def test_stopped_deploy_can_still_be_purged(self):
        vanilla = self.data / "Textures/Armor/vanilla.dds"
        for n in ("m1.nif", "m2.nif", "m3.nif"):
            (self.src / n).write_bytes(n.encode())
        (self.src / "v.dds").write_bytes(b"mod")
        self.s.library.add_folder("Mod", [(self.src / "v.dds", "textures/armor/vanilla.dds")]
                                  + [(self.src / n, f"meshes/{n}") for n in ("m1.nif", "m2.nif", "m3.nif")])
        real, calls = deploy._place, []

        for stop_at in (1, 2, 3, 4):
            with self.subTest(stop_at=stop_at):
                calls.clear()

                def stop(src, dest, res, at=stop_at):
                    calls.append(dest)
                    if len(calls) == at:
                        raise OSError(28, "No space left on device")
                    real(src, dest, res)
                deploy._place = stop
                try:
                    with self.assertRaises(OSError):
                        self.s.deploy(quiet)
                finally:
                    deploy._place = real
                self.s.purge(quiet)
                self.assertEqual(vanilla.read_bytes(), b"vanilla", "the game's own file is back")
                self.assertFalse((self.data / "meshes").exists(), "nothing of ours is left")
        self.s.deploy(quiet)
        self.assertEqual(vanilla.read_bytes(), b"mod")
        self.s.purge(quiet)
        self.assertEqual(vanilla.read_bytes(), b"vanilla")


class LibraryTest(Base):
    def test_paths_outside_the_mod_are_refused(self):
        f = self.src / "x"
        f.write_bytes(b"x")
        for bad in ("../../escape.txt", "textures/../../escape.txt", "..\\..\\escape.txt", "C:\\escape.txt"):
            with self.assertRaises(UnsafePath, msg=bad):
                self.s.library.add_folder("Bad", [(f, bad)])
        self.assertEqual(list(self.s.library.mods_dir.iterdir()), [], "nothing left behind")
        self.assertFalse(list(self.root.rglob("escape.txt")))

    def test_same_file_in_two_spellings_is_one_file(self):
        base, option = self.src / "base", self.src / "option"
        base.write_bytes(b"base")
        option.write_bytes(b"option")
        self.s.library.add_folder("F", [(base, "Textures/Armor/A.dds"), (option, "textures/armor/a.DDS")], id="F")
        files = [p for p in (self.s.library.mods_dir / "F").rglob("*") if p.is_file()]
        self.assertEqual([p.read_bytes() for p in files], [b"option"], "the installer's later option wins")

    def test_state_from_another_version_still_loads(self):
        f = self.src / "x"
        f.write_bytes(b"x")
        lib = self.s.library
        lib.add_folder("One", [(f, "a/x")])
        lib.add_folder("Two", [(f, "b/x")])
        data = json.loads(lib.state_file.read_text())
        for m in data["mods"]:
            m["added_later"] = 1
        lib.state_file.write_text(json.dumps(data))
        (lib.mods_dir / ".staging-crashed").mkdir()
        again = Library(FALLOUT3, self.s.install)
        self.assertEqual([(m.id, m.enabled) for m in again.mods], [("One", True), ("Two", True)])
        lib.state_file.write_text("{ broken")
        again = Library(FALLOUT3, self.s.install)
        self.assertEqual({m.id for m in again.mods}, {"One", "Two"}, "found again by their folders")
        self.assertTrue(lib.state_file.with_name("state.json.unreadable").is_file())

    def _download(self, name: str, ini: str, dll: bytes) -> Path:
        d = self.src / name
        (d / "fose/plugins").mkdir(parents=True)
        (d / "fose/plugins/mod.ini").write_text(ini)
        (d / "fose/plugins/mod.dll").write_bytes(dll)
        return d

    def test_newer_download_replaces_the_mod_in_place(self):
        s = self.s
        install_archive(s, self._download("Mod-500-1-0-1600000000", "x=1", b"1"), None, True, quiet)
        install_archive(s, self._download("Other-600-1-0-1600000000", "y=1", b"1"), None, True, quiet)
        install_archive(s, self._download("Mod - Patch-500-1-0-1600000001", "z=1", b"1"), None, True, quiet)
        self.assertEqual(len(s.library.mods), 3, "another file from the same page is its own mod")
        (s.library.mods_dir / "Mod/fose/plugins/mod.ini").write_text("x=mine")
        log = []
        install_archive(s, self._download("Mod-500-1-1-1700000000", "x=2", b"2"), None, True, log.append)
        self.assertEqual([(m.name, m.version) for m in s.library.mods], [("Mod", "1.1"), ("Other", "1.0"), ("Mod - Patch", "1.0")])
        self.assertEqual((s.library.mods_dir / "Mod/fose/plugins/mod.dll").read_bytes(), b"2")
        self.assertEqual((s.library.dir / "old_settings/Mod/fose/plugins/mod.ini").read_text(), "x=mine", "old settings are kept aside")
        self.assertIn("Replaced Mod 1.0 with 1.1", log)

    def test_updates_follow_nexus_replacements(self):
        s = self.s
        install_archive(s, self._download("Mod-500-1-0-1600000000", "x=1", b"1"), None, True, quiet)
        mod = s.library.mods[0]
        mod.source = "Mod-500-1-0-1600000000.7z"
        files = [{"file_id": 1, "file_name": "Mod-500-1-0-1600000000.7z", "version": "1.0", "category_name": "OLD_VERSION"},
                 {"file_id": 3, "file_name": "Mod-500-1-2-1700000000.7z", "version": "1.2", "category_name": "MAIN"},
                 {"file_id": 4, "file_name": "Optional-500-9-1700000000.7z", "version": "9", "category_name": "OPTIONAL"}]
        chain = [{"old_file_id": 1, "new_file_id": 2, "old_file_name": files[0]["file_name"]}, {"old_file_id": 2, "new_file_id": 3}]
        self.assertEqual(updates.newer(mod, {"files": files, "file_updates": chain}), "1.2")
        self.assertEqual(updates.newer(mod, {"files": files[1:], "file_updates": chain}), "1.2", "even when the old file was deleted")
        self.assertEqual(updates.newer(mod, {"files": files, "file_updates": []}), "", "only marked old")
        mod.source = files[1]["file_name"]
        self.assertIsNone(updates.newer(mod, {"files": files, "file_updates": chain}), "the newest is not an update")
        mod.source = "by hand.7z"
        self.assertIsNone(updates.newer(mod, {"files": files, "file_updates": chain}))


class StepTest(Base):
    def test_old_fose_is_pointed_out(self):
        step = components.by_key(FALLOUT3, "fose")
        old = self.src / "fose_v1_2_beta2"
        old.mkdir()
        for n in ("fose_loader.exe", "fose_1_7.dll", "fose_1_7ng.dll", "fose_1_6.dll", "fose_1_0.dll"):
            (old / n).write_bytes(b"x")
        step.apply(self.s, quiet, old)
        self.assertFalse(step.status(self.s).done)
        self.assertIn("1.2", step.status(self.s).text)
        new = self.src / "fose_v1_3_beta2"
        new.mkdir()
        for n in ("fose_loader.exe", "fose_1_7.dll", "fose_1_7ng.dll", "fose_editor_1_5.dll"):
            (new / n).write_bytes(b"y")
        step.apply(self.s, quiet, new)
        self.assertTrue(step.status(self.s).done)
        self.assertFalse((self.game / "fose_1_6.dll").exists())

    def test_our_plugin_from_an_older_release_is_pointed_out(self):
        import flm_manager.steps.our_plugin as ours
        built, real = self.src / "built", ours.resource
        built.mkdir()
        ours.resource = lambda rel: built / Path(rel).name
        try:
            dll, ini = built / "fo3_linux.dll", built / "fo3_linux.ini"
            dll.write_bytes(b"old build")
            ini.write_text("[Main]\n")
            ours.run(self.s, quiet, None)
            self.assertTrue(ours.status(self.s).done)
            staged = self.s.library.path(self.s.library.get("fo3_linux")) / FALLOUT3.se_plugins / "fo3_linux.ini"
            staged.write_text("[Main]\nmine=1\n")
            dll.write_bytes(b"new build")
            self.assertFalse(ours.status(self.s).done)
            ours.run(self.s, quiet, None)
            self.assertTrue(ours.status(self.s).done)
            self.assertIn("mine=1", ours.installed_file(self.s, "fo3_linux.ini").read_text())
        finally:
            ours.resource = real

    def test_every_step_reads_without_changing_anything(self):
        before = sorted(p.relative_to(self.root).as_posix() for p in self.game.rglob("*"))
        for step in components.steps_for(FALLOUT3):
            step.status(self.s)
            step.can_undo(self.s)
            self.assertTrue(step.undo_about, step.key)
        self.assertEqual(sorted(p.relative_to(self.root).as_posix() for p in self.game.rglob("*")), before)


class PlacesTest(Base):
    def test_old_settings_move_to_fallout_3(self):
        cfg = self.root / "cfg/flm-manager"
        cfg.mkdir(parents=True)
        (cfg / "settings.json").write_text(json.dumps({
            "nexus_api_key": "k", "theme": "vault", "frame_cap": 72, "keep_bsa_originals": False, "last_install": "/games/fo3",
            "ini_fixes": ["facegen"], "mod_folders": {"fo3": "/mods/fo3"}}))
        st = Settings.load()
        self.assertEqual((st.nexus_api_key, st.theme, st.keep_bsa_originals), ("k", "vault", False))
        mine = st.of("fo3")
        self.assertEqual((mine.frame_cap, mine.last_install, mine.ini_fixes, mine.mod_folder), (72, "/games/fo3", ["facegen"], "/mods/fo3"))
        self.assertEqual(st.of("fnv").frame_cap, 60)
        st.save()
        self.assertEqual(Settings.load(), st)
        (cfg / "settings.json").write_text("{ broken")
        self.assertEqual(Settings.load().nexus_api_key, "")
        self.assertTrue((cfg / "settings.json.unreadable").is_file())

    def test_prefix_set_by_hand(self):
        lost = Install(self.game, "heroic")
        self.assertIsNone(prefix.drive_c(lost), "an unknown Heroic prefix is not taken for ~/.wine")
        pfx = self.steam / "steamapps/compatdata/22370"
        st = Settings(prefixes={str(self.game): str(pfx)})
        s = Session.open(FALLOUT3, lost, st)
        self.assertEqual(s.folders.drive_c, pfx / "pfx/drive_c")

    def test_browsed_copy_is_found_again(self):
        elsewhere = self.root / "mnt/Fallout 3"
        (elsewhere / "Data").mkdir(parents=True)
        (elsewhere / "Fallout3.exe").write_bytes(b"MZ")
        self.assertIn(elsewhere, [i.game for i in finder.find_with(FALLOUT3, str(elsewhere))])
        self.assertNotIn(elsewhere, [i.game for i in finder.find_with(FALLOUT3, "")])

    def test_proton_choice(self):
        common = self.steam / "steamapps/common"
        for n in ("Proton 9.0 (Beta)", "Proton 10.0", "Proton 8.0", "Proton - Experimental"):
            (common / n).mkdir()
            (common / n / "proton").write_text("")
        # Only what is in this Steam: the test must not depend on the machine it runs on
        mine = [p for p in wine._proton_scripts(self.steam) if self.steam in p.parents]
        self.assertEqual(mine[-1].parent.name, "Proton 10.0", "10 is newer than 9")
        drive = prefix.drive_c(self.s.install)
        (drive.parent.parent / "config_info").write_text("9.0-200\n/home/x/.local/share/Steam/steamapps/common/Proton 9.0 (Beta)/files/share/fonts/\n")
        self.assertEqual(wine._made_by(drive), "Proton 9.0 (Beta)")
        self.assertEqual(wine._proton_scripts(self.steam, wine._made_by(drive))[-1].parent.name, "Proton 9.0 (Beta)",
                         "the one the prefix was made with comes first")

    def test_launch_commands(self):
        g = self.game
        self.assertEqual(launch.command(Install(g, "steam", steam_app=22380), NEW_VEGAS), ["steam", "steam://rungameid/22380"])
        self.assertEqual(launch.command(Install(g, "steam-flatpak", steam_app=22370), FALLOUT3),
                         ["flatpak", "run", "com.valvesoftware.Steam", "steam://rungameid/22370"])
        self.assertEqual(launch.command(Install(g, "heroic", heroic_app="1454587428", heroic_runner="gog"), NEW_VEGAS),
                         ["xdg-open", "heroic://launch?appName=1454587428&runner=gog"])
        yml = self.root / "fallout-new-vegas-1700000000.yml"
        yml.write_text("game:\n  exe: x\n")
        self.assertEqual(launch.command(Install(g, "lutris", lutris_config=yml), NEW_VEGAS), ["lutris", "lutris:rungame/fallout-new-vegas"])
        self.assertIsNone(launch.command(Install(g, "other"), FALLOUT3))


class DownloadTest(Base):
    def test_cut_download_is_not_kept(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "1000")
                self.end_headers()
                self.wfile.write(b"x" * (1000 if self.path == "/whole" else 400))

            def log_message(self, *_a):
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        proxies = {k: os.environ.pop(k) for k in list(os.environ) if k.lower() == "http_proxy"}
        try:
            downloads.fetch(base + "/whole", self.root / "whole.7z")
            self.assertEqual((self.root / "whole.7z").stat().st_size, 1000)
            with self.assertRaises(OSError):
                downloads.fetch(base + "/cut", self.root / "cut.7z")
        finally:
            os.environ.update(proxies)
            server.shutdown()
            server.server_close()
        self.assertEqual([p.name for p in self.root.glob("cut*")], [])

    def test_nexus_address_with_spaces(self):
        old = downloads.get_json
        downloads.get_json = lambda *_a, **_k: [{"URI": "https://cdn.example/130/New Vegas Tick Fix-66537.7z?md5=a%2Fb&expires=1"}]
        try:
            url = nexus.download_url("key", nexus.parse("nxm://newvegas/mods/66537/files/1?key=a&expires=1"))
        finally:
            downloads.get_json = old
        self.assertEqual(url, "https://cdn.example/130/New%20Vegas%20Tick%20Fix-66537.7z?md5=a%2Fb&expires=1")


if __name__ == "__main__":
    unittest.main()
