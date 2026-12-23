"""Checks New Vegas in FLM-Manager on a fake game and prefix: finding it, every setup step, its config and plugins.

No game, Wine or network needed. Run: python3 manager/tests/test_new_vegas.py
"""

from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from test_core import plugin_bytes  # noqa: E402

from flm_manager import (  # noqa: E402
    archive_list, bsa, components, decompress, downloads, finder, game_config, games, ini_fixes, known_mods, native, pe_info,
    plugins, prefix, recommended,
)
from flm_manager.bethesda_ini import BethesdaIni  # noqa: E402
from flm_manager.games import FALLOUT3, NEW_VEGAS  # noqa: E402
from flm_manager.finder import Install  # noqa: E402
from flm_manager.session import Session  # noqa: E402
from flm_manager.settings import Settings  # noqa: E402

DEFAULT_LIST = ("Fallout - Textures.bsa, Fallout - Textures2.bsa, Fallout - Meshes.bsa, Fallout - Voices1.bsa, "
                "Fallout - Sound.bsa, Fallout - Misc.bsa")


def exe_bytes(version: tuple[int, int, int, int], aware: bool, extra: bytes = b"") -> bytes:
    """A PE header with a version stamp and the 4GB flag, as pe_info reads them."""
    head = bytearray(0x200)
    head[0:2] = b"MZ"
    struct.pack_into("<I", head, 0x3C, 0x80)
    head[0x80:0x84] = b"PE\x00\x00"
    struct.pack_into("<H", head, 0x80 + 22, 0x0102 | (pe_info.LARGE_ADDRESS_AWARE if aware else 0))
    a, b, c, d = version
    info = pe_info.FIXED_FILE_INFO_SIGNATURE + struct.pack("<III", 0x10000, (a << 16) | b, (c << 16) | d)
    head[0x100:0x100 + len(info)] = info
    return bytes(head) + extra


def make_new_vegas(root: Path) -> tuple[Path, Path]:
    """A fake Steam library with New Vegas and its Proton prefix. Returns (game folder, steam root)."""
    steam = root / "Steam"
    game = steam / "steamapps/common/Fallout New Vegas"
    data = game / "Data"
    data.mkdir(parents=True)
    (game / "FalloutNV.exe").write_bytes(exe_bytes((1, 4, 0, 525), False))
    (game / "Fallout_default.ini").write_bytes(
        f"[General]\r\nSIntroSequence=Bethesda Softworks HD720p.bik\r\n[Archive]\r\nSArchiveList={DEFAULT_LIST}\r\n".encode())
    (data / "FalloutNV.esm").write_bytes(plugin_bytes([], True))
    (data / "DeadMoney.esm").write_bytes(plugin_bytes(["FalloutNV.esm"], True))
    (data / "DeadMoney.nam").write_bytes(b"")
    (steam / "steamapps/appmanifest_22380.acf").write_text('"AppState"\n{\n "appid" "22380"\n "installdir" "Fallout New Vegas"\n}\n')
    drive = steam / "steamapps/compatdata/22380/pfx/drive_c"
    (drive / "users/steamuser/Documents/My Games/FalloutNV").mkdir(parents=True)
    (drive / "users/steamuser/AppData/Local").mkdir(parents=True)
    (drive / "windows").mkdir(parents=True)
    return game, steam


class NewVegasTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old_env = os.environ.get("XDG_DATA_HOME")
        os.environ["XDG_DATA_HOME"] = str(self.root / "xdg")
        self.game, self.steam = make_new_vegas(self.root)
        self.data = self.game / "Data"
        self.s = Session.open(NEW_VEGAS, Install(self.game, "steam", steam_root=self.steam, steam_app=22380), Settings())
        self.log: list[str] = []

    def tearDown(self):
        if self.old_env is None:
            os.environ.pop("XDG_DATA_HOME", None)
        else:
            os.environ["XDG_DATA_HOME"] = self.old_env
        self.tmp.cleanup()

    def step(self, key: str) -> components.Step:
        return components.by_key(NEW_VEGAS, key)

    def ini(self) -> BethesdaIni:
        return BethesdaIni(self.s.folders.my_games / "Fallout.ini")

    # -- finding it --

    def test_finder_and_folders(self):
        old = finder.STEAM_NATIVE
        finder.STEAM_NATIVE = (self.steam,)
        try:
            self.assertEqual([(i.game, i.steam_app) for i in finder._steam(NEW_VEGAS)], [(self.game, 22380)])
            self.assertEqual(finder._steam(FALLOUT3), [])
        finally:
            finder.STEAM_NATIVE = old
        self.assertEqual(self.s.folders.my_games.name, "FalloutNV")
        self.assertEqual(self.s.folders.plugins_txt.parent.name, "FalloutNV")
        self.assertIs(games.in_folder(self.game), NEW_VEGAS)
        self.assertIs(games.by_nexus("newvegas"), NEW_VEGAS)

    def test_epic_build(self):
        # Epic through Heroic: a language copy inside the game's folder, its own My Games folder, defaults for the prefix
        heroic = self.root / "heroic"
        outer = self.root / "Epic/FalloutNewVegas"
        inner = outer / "Fallout New Vegas English"
        (inner / "Data").mkdir(parents=True)
        (inner / "FalloutNV.exe").write_bytes(exe_bytes((1, 4, 0, 525), False))
        (inner / games.EPIC_DLL).write_bytes(b"")
        pfx = self.root / "pfx"
        (pfx / "drive_c/users/deck/Documents").mkdir(parents=True)
        (heroic / "legendaryConfig/legendary").mkdir(parents=True)
        (heroic / "legendaryConfig/legendary/installed.json").write_text(json.dumps({"abc": {"app_name": "abc", "install_path": str(outer)}}))
        (heroic / "config.json").write_text(json.dumps({"defaultSettings": {"winePrefix": str(pfx)}}))
        old = finder.HEROIC_CONFIGS
        finder.HEROIC_CONFIGS = ((heroic, "heroic"),)
        try:
            found = finder._heroic(NEW_VEGAS)
        finally:
            finder.HEROIC_CONFIGS = old
        self.assertEqual([(i.game, i.heroic_runner) for i in found], [(inner, "legendary")])
        f = prefix.folders(found[0], NEW_VEGAS)
        self.assertEqual((f.my_games.name, f.local_appdata.name), ("FalloutNV_Epic", "FalloutNV_Epic"))
        self.assertEqual(f.drive_c, pfx / "drive_c")
        s = Session.open(NEW_VEGAS, found[0], Settings())
        self.assertIn("/81281", self.step("fnv_patcher").page(s), "the Epic exe has its own patcher")
        self.assertIn("/62552", self.step("fnv_patcher").page(self.s))

    # -- setup steps --

    def test_ini_fixes(self):
        self.assertFalse(self.step("ini_fixes").status(self.s).done)
        self.step("ini_fixes").apply(self.s, self.log.append)
        ini = self.ini()
        self.assertEqual(ini.get("Archive", "bInvalidateOlderFiles"), "1")
        self.assertEqual(ini.get("General", "iNumHWThreads"), "3")
        self.assertIsNone(ini.get("General", "bUseThreadedAI"), "Fallout 3's crash fix is not applied here")
        self.assertIsNone(ini.get("General", "bLoadFaceGenHeadEGTFiles"), "off by default in New Vegas")
        self.assertTrue(self.step("ini_fixes").status(self.s).done)
        # A launcher reset puts the default list back; the status has to notice
        ini.set("Archive", "SArchiveList", DEFAULT_LIST)
        ini.save()
        self.assertFalse(self.step("ini_fixes").status(self.s).done)
        self.step("ini_fixes").apply(self.s, self.log.append)
        ini = self.ini()
        ini.set("Display", "fDefaultWorldFOV", "90")
        ini.save()
        self.assertTrue(self.step("ini_fixes").can_undo(self.s))
        self.step("ini_fixes").undo(self.s, self.log.append)
        ini = self.ini()
        self.assertEqual(ini.get("Archive", "SArchiveList"), DEFAULT_LIST)
        self.assertIsNone(ini.get("General", "iNumHWThreads"))
        self.assertEqual(ini.get("Display", "fDefaultWorldFOV"), "90", "undo leaves other settings alone")
        self.assertFalse((self.data / ini_fixes.INVALIDATION_BSA).exists())

    def _patcher_folder(self, body: str) -> Path:
        d = self.root / "FNV4GB for Linux-62552-1-5-1700000000"
        d.mkdir()
        (d / "FalloutNVPatcher").write_text("#!/bin/sh\n" + body)
        return d

    def test_linux_4gb_patcher(self):
        exe = self.game / "FalloutNV.exe"
        original = exe.read_bytes()
        patched = self.root / "patched.exe"
        patched.write_bytes(exe_bytes((1, 4, 0, 525), True, b"loads xNVSE"))
        self.assertIn("not 4GB aware", self.step("fnv_patcher").status(self.s).text)
        d = self._patcher_folder(f"cp FalloutNV.exe FalloutNV_backup.exe; cp '{patched}' FalloutNV.exe; echo FalloutNV.exe patched\\!; read x\n")
        old = native.is_elf
        native.is_elf = lambda p: p.name == "FalloutNVPatcher"
        try:
            self.step("fnv_patcher").apply(self.s, self.log.append, d)
        finally:
            native.is_elf = old
        self.assertTrue(self.step("fnv_patcher").status(self.s).done)
        self.assertFalse((self.game / "FalloutNVPatcher").exists(), "the patcher is taken out again")
        self.assertTrue((d / "FalloutNVPatcher").is_file(), "the download is left alone")
        self.assertTrue(self.step("fnv_patcher").can_undo(self.s))
        self.step("fnv_patcher").undo(self.s, self.log.append)
        self.assertEqual(exe.read_bytes(), original)
        self.assertFalse(self.step("fnv_patcher").can_undo(self.s))

    def test_patcher_that_does_nothing_is_not_done(self):
        d = self._patcher_folder("echo Unknown exe; exit 0\n")
        old = native.is_elf
        native.is_elf = lambda p: p.name == "FalloutNVPatcher"
        try:
            with self.assertRaises(RuntimeError):
                self.step("fnv_patcher").apply(self.s, self.log.append, d)
        finally:
            native.is_elf = old

    def test_gog_exe_is_4gb_aware_but_still_needs_the_patcher(self):
        (self.game / "FalloutNV.exe").write_bytes(exe_bytes((1, 4, 0, 525), True))
        st = self.step("fnv_patcher").status(self.s)
        self.assertFalse(st.done)
        self.assertIn("not patched to load xNVSE", st.text)

    def _xnvse_folder(self, name: str, version: int) -> Path:
        d = self.root / name
        (d / "Data/NVSE").mkdir(parents=True)
        (d / "nvse_1_4.dll").write_bytes(exe_bytes((0, 6, 4, version), False))
        for n in ("nvse_loader.exe", "nvse_steam_loader.dll", "nvse_editor_1_4.dll", "nvse_1_4.pdb"):
            (d / n).write_bytes(b"x")
        (d / "Data/NVSE/nvse_config.ini").write_text("[Release]\nbWarnScriptErrors = 0\n")
        return d

    def test_xnvse(self):
        self.step("xnvse").apply(self.s, self.log.append, self._xnvse_folder("xNVSE-67883-6-4-8-1700000000", 8))
        self.assertEqual(self.step("xnvse").status(self.s).text, "Installed 6.4.8")
        for n in ("nvse_loader.exe", "nvse_steam_loader.dll", "nvse_1_4.pdb"):
            self.assertTrue((self.game / n).is_file(), n)
        cfg = self.data / "NVSE/nvse_config.ini"
        cfg.write_text("[Release]\nbWarnScriptErrors = 1\n")
        self.step("xnvse").apply(self.s, self.log.append, self._xnvse_folder("xNVSE-67883-6-4-9-1700000001", 9))
        self.assertEqual(self.step("xnvse").status(self.s).text, "Installed 6.4.9")
        self.assertIn("bWarnScriptErrors = 1", cfg.read_text(), "the player's settings survive an update")
        self.step("xnvse").undo(self.s, self.log.append)
        self.assertFalse((self.game / "nvse_loader.exe").exists())
        self.assertFalse((self.data / "NVSE").exists())

    def test_xnvse_from_github(self):
        folder = self._xnvse_folder("src", 9)
        import zipfile
        archive = self.root / "nvse_6_4_9.zip"
        with zipfile.ZipFile(archive, "w") as z:
            for p in folder.rglob("*"):
                if p.is_file():
                    z.write(p, p.relative_to(folder).as_posix())
        old = downloads.get_json, downloads.fetch
        downloads.get_json = lambda url, *a, **k: {"tag_name": "6.4.9", "assets": [
            {"name": "notes.txt", "browser_download_url": "x"}, {"name": archive.name, "browser_download_url": "https://example/x"}]}

        def fetch(url, dest, *a, **k):
            dest.write_bytes(archive.read_bytes())
        downloads.fetch = fetch
        try:
            self.step("xnvse").apply(self.s, self.log.append, None)
        finally:
            downloads.get_json, downloads.fetch = old
        self.assertTrue(self.step("xnvse").status(self.s).done)

    # -- archives --

    def _build_archives(self) -> dict[str, bytes]:
        files = {f"meshes\\f{i}\\m{j}.nif": bytes([i, j]) * 5000 for i in range(4) for j in range(3)}
        bsa.build(self.data / "Fallout - Meshes.bsa", files, compress=True)
        for name in ("Fallout - Textures.bsa", "Fallout - Textures2.bsa"):
            bsa.build(self.data / name, {"textures\\a.dds": b"t" * 500}, compress=True)
        bsa.build(self.data / "DeadMoney - Main.bsa", {f"meshes\\dm{i}\\x.nif": bytes([i]) * 9000 for i in range(4)}, compress=True)
        return files

    def _contents(self, *names: str) -> dict[str, bytes]:
        out = {}
        for n in names:
            a = bsa.read(self.data / n)
            with open(a.path, "rb") as f:
                for fo, e in a.entries():
                    key = f"{fo.name}\\{e.name}"
                    self.assertNotIn(key, out, "no file is in two parts")
                    out[key] = bsa.read_file(a, f, e)
        return out

    def test_archives_too_big_are_split(self):
        files = self._build_archives()
        originals = {p.name: p.read_bytes() for p in self.data.glob("*.bsa")}
        step = self.step("decompress")
        self.assertIn("4 compressed", step.status(self.s).text)
        limit = 70_000
        import flm_manager.steps.unpack_archives as ua
        real = decompress.apply
        ua.decompress.apply = lambda *a, **k: real(*a, **k, limit=limit)
        try:
            step.apply(self.s, self.log.append)
        finally:
            ua.decompress.apply = real
        self.assertTrue(step.status(self.s).done)
        for p in self.data.glob("*.bsa"):
            self.assertLessEqual(p.stat().st_size, limit, p.name)
            self.assertFalse(bsa.is_compressed(p))
            hashes = [fo.hash for fo in bsa.read(p).folders]
            self.assertEqual(hashes, sorted(hashes), "folders stay in hash order")
        self.assertEqual(self._contents("Fallout - Meshes.bsa", "Fallout - Meshes2.bsa"), files)
        # The base game's extra part has to be listed, in the player's ini and the one the launcher resets from
        for ini in (self.ini(), BethesdaIni(self.game / "Fallout_default.ini")):
            names = archive_list.names(ini)
            self.assertEqual(names.index("Fallout - Meshes2.bsa"), names.index("Fallout - Meshes.bsa") + 1)
            self.assertLessEqual(len(ini.get("Archive", "SArchiveList")), archive_list.MAX_LENGTH)
        # Forgetting it (a reset ini) shows, and running the step again repairs it
        ini = self.ini()
        ini.set("Archive", "SArchiveList", DEFAULT_LIST)
        ini.save()
        self.assertIn("missing from SArchiveList", step.status(self.s).text)
        step.apply(self.s, self.log.append)
        self.assertTrue(step.status(self.s).done)
        # Undo gives back the store's files, byte for byte, and the list as it was
        step.undo(self.s, self.log.append)
        self.assertEqual({p.name: p.read_bytes() for p in self.data.glob("*.bsa")}, originals)
        self.assertEqual(self.ini().get("Archive", "SArchiveList"), DEFAULT_LIST)

    def test_dlc_parts_need_no_ini_line(self):
        self._build_archives()
        a = bsa.read(self.data / "DeadMoney - Main.bsa")
        parts = bsa.plan_parts(a, bsa.uncompressed_sizes(a), 20_000)
        self.assertEqual(len(parts), 2)
        import flm_manager.steps.unpack_archives as ua
        ua._list_parts(self.s, self.log.append, "DeadMoney - Main.bsa", ["DeadMoney - Main2.bsa"])
        self.assertNotIn("DeadMoney", self.ini().get("Archive", "SArchiveList"))

    def test_part_names_skip_taken_ones(self):
        self.assertEqual(decompress.part_names(self.data, "Fallout - Textures.bsa", 2, [], NEW_VEGAS),
                         ["Fallout - Textures3.bsa", "Fallout - Textures4.bsa"])
        self.assertEqual(decompress.part_names(self.data, "Fallout - Textures2.bsa", 1, [], NEW_VEGAS), ["Fallout - Textures3.bsa"])

    def test_one_folder_bigger_than_an_archive(self):
        files = {f"meshes\\big\\m{j:02}.nif": bytes([j]) * 9000 for j in range(10)}
        bsa.build(self.data / "x.bsa", files, compress=True)
        a = bsa.read(self.data / "x.bsa")
        parts = bsa.plan_parts(a, bsa.uncompressed_sizes(a), 30_000)
        self.assertGreater(len(parts), 3)
        dests = [self.data / f"x{i}.bsa" for i in range(len(parts))]
        bsa.decompress_parts(a, parts, dests)
        self.assertEqual(self._contents(*[d.name for d in dests]), files)
        self.assertTrue(all(d.stat().st_size <= 30_000 for d in dests))

    def test_archive_list_never_gets_cut(self):
        ini = BethesdaIni(self.game / "Fallout_default.ini")
        with self.assertRaises(archive_list.TooLong):
            archive_list.add_after(ini, "Fallout - Meshes.bsa", [f"Fallout - Meshes{i}.bsa" for i in range(2, 9)])

    # -- ESM fixes --

    def test_esm_fixes_through_the_mpi_installer(self):
        mods = self.root / "mods"
        fixes = mods / "ESM Fixes Remastered-92289-1-0-1700000000"
        fixes.mkdir(parents=True)
        (fixes / "ESM Fixes.mpi").write_bytes(b"mpi")
        tool = mods / "TTW Linux Installer-1657-0-1-1700000000"
        tool.mkdir()
        fixed = self.root / "fixed.esm"
        fixed.write_bytes(plugin_bytes([], True, author="fixed"))
        # Stands in for the installer: checks it was given the game's own master, writes a fixed one
        (tool / "mpi_installer").write_text(
            "#!/bin/sh\n[ \"$1\" = install ] || exit 9\nwhile [ $# -gt 0 ]; do case $1 in --mpi) mpi=$2;; --fnv) fnv=$2;; --dest) dest=$2;; esac; shift; done\n"
            "[ -f \"$mpi\" ] || exit 8\ngrep -q fixed \"$fnv/Data/FalloutNV.esm\" && exit 7\n"
            f"cp '{fixed}' \"$dest/FalloutNV.esm\"\n")
        original = (self.data / "FalloutNV.esm").read_bytes()
        self.s.settings.of("fnv").mod_folder = str(mods)
        step = self.step("esm_fixes")
        old = native.is_elf
        native.is_elf = lambda p: p.name == "mpi_installer"
        try:
            step.apply(self.s, self.log.append, step.find_archive(self.s))
            self.assertEqual((self.data / "FalloutNV.esm").read_bytes(), fixed.read_bytes())
            self.assertTrue(step.status(self.s).done)
            # Running it again reads the original masters, not the fixed ones in their place
            step.apply(self.s, self.log.append, step.find_archive(self.s))
            self.assertEqual((self.data / "FalloutNV.esm").read_bytes(), fixed.read_bytes())
        finally:
            native.is_elf = old
        self.assertEqual(plugins.read_active(self.s.folders.plugins_txt)[0], "FalloutNV.esm")
        step.undo(self.s, self.log.append)
        self.assertEqual((self.data / "FalloutNV.esm").read_bytes(), original)
        self.assertIn("FalloutNV.esm", plugins.read_active(self.s.folders.plugins_txt), "the game's own copy is back, so it stays active")

    # -- plugins, notes, config --

    def test_nam_files_force_a_plugin_on(self):
        self.assertEqual(plugins.forced_active(self.game, NEW_VEGAS), {"falloutnv.esm", "deadmoney.esm", "deadmoney.esp"})
        self.assertEqual(plugins.forced_active(self.game, FALLOUT3), {"fallout3.esm"})
        (self.data / "patch.esp").write_bytes(plugin_bytes(["FalloutNV.esm", "DeadMoney.esm"]))
        self.assertEqual(plugins.check(plugins.current_order(plugins.scan(self.game)), self.s.active_plugins()), [],
                         "a game never started has no plugins.txt, and that is not a problem")
        plugins.write_active(self.s.folders.plugins_txt, ["patch.esp"])
        active = self.s.active_plugins()
        self.assertIn("DeadMoney.esm", active)
        self.assertEqual(plugins.check(plugins.current_order(plugins.scan(self.game)), active), [])

    def test_notes_are_per_game(self):
        (self.data / "NVSE/Plugins").mkdir(parents=True)
        (self.data / "NVSE/Plugins/sr_New_Vegas_Stutter_Remover.dll").write_bytes(b"x")
        self.assertTrue(any("Tick Fix" in n for n in known_mods.check(NEW_VEGAS, self.game, [], [])))
        self.assertEqual(known_mods.check(FALLOUT3, self.game, [], []), [])

    def test_custom_ini_wins_and_is_kept_in_step(self):
        self.step("ini_fixes").apply(self.s, self.log.append)
        custom = self.s.folders.my_games / "FalloutCustom.ini"
        custom.write_bytes(b"[Display]\r\nfDefaultWorldFOV=75.0000\r\n")
        game_config.write(self.s, {"world_fov": 95, "arms_fov": 70}, self.log.append)
        self.assertEqual(BethesdaIni(custom).get("Display", "fDefaultWorldFOV"), "95.0000")
        self.assertIsNone(BethesdaIni(custom).get("Display", "fDefault1stPersonFOV"), "only lines it already has")
        self.assertEqual(self.ini().get("Display", "fDefault1stPersonFOV"), "70.0000")
        custom.write_bytes(b"[Display]\r\nfDefaultWorldFOV=100\r\n")
        self.assertEqual(game_config.read(self.s)["world_fov"], 100)

    def test_recommended_from_the_mod_folder(self):
        mods = self.root / "mods"
        (mods / "NVTF-66537-10-1-1700000000/NVSE/Plugins").mkdir(parents=True)
        (mods / "NVTF-66537-10-1-1700000000/NVSE/Plugins/NVTF.dll").write_bytes(b"x")
        (mods / "NVTF-66537-10-0-1600000000").mkdir()
        (mods / "NVTF - INI-66537-10-1-1700000001").mkdir()
        for i, n in enumerate(("NVTF-66537-10-0-1600000000", "NVTF-66537-10-1-1700000000", "NVTF - INI-66537-10-1-1700000001")):
            os.utime(mods / n, (1000 + i, 1000 + i))
        self.s.settings.of("fnv").mod_folder = str(mods)
        self.assertEqual([p.name for p in recommended.ready(self.s)], ["NVTF-66537-10-1-1700000000", "NVTF - INI-66537-10-1-1700000001"],
                         "the newest of each file, plugin and ini both")

    def test_frame_cap_is_per_game(self):
        self.s.settings.of("fnv").frame_cap = 120
        step = self.step("frame_cap")
        self.assertFalse(step.status(self.s).done)
        step.apply(self.s, self.log.append)
        self.assertIn("d3d9.maxFrameRate = 120", (self.game / "dxvk.conf").read_text())
        self.assertTrue(step.status(self.s).done)
        self.assertEqual(self.s.settings.of("fo3").frame_cap, 60)
        self.s.settings.of("fnv").frame_cap = 0
        self.assertFalse(step.status(self.s).done)
        step.apply(self.s, self.log.append)
        self.assertTrue(step.status(self.s).done, "no cap wanted and none set counts as done")


if __name__ == "__main__":
    unittest.main()
