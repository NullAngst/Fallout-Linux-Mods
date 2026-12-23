"""Checks FLM-Manager's core on a fake game and prefix in a temporary folder.

No game, Wine or network needed. Run: python3 manager/tests/test_core.py
"""

from __future__ import annotations

import os
import struct
import sys
import tempfile
import time
import unittest
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flm_manager import (  # noqa: E402
    game_config,
    bsa, components, deploy, downloads, fomod, ini_fixes, known_mods, mod_folder, nexus, pe_info, plugins, prefix, wine,
)
from flm_manager.bethesda_ini import BethesdaIni  # noqa: E402
from flm_manager.finder import Install, _steam  # noqa: E402
from flm_manager.games import FALLOUT3  # noqa: E402
from flm_manager.library import plan_plain  # noqa: E402
from flm_manager.steps import download, fo3_esm_patcher  # noqa: E402
from flm_manager.mod_install import install_archive  # noqa: E402
from flm_manager.session import Session  # noqa: E402
from flm_manager.settings import Settings  # noqa: E402


def plugin_bytes(masters: list[str], master_flag: bool = False, author: str = "tester") -> bytes:
    """A minimal TES4 header, as the game and xEdit write it."""
    sub = b""
    sub += b"HEDR" + struct.pack("<H", 12) + struct.pack("<fII", 0.94, 3, 0x800)
    sub += b"CNAM" + struct.pack("<H", len(author) + 1) + author.encode() + b"\x00"
    for m in masters:
        raw = m.encode() + b"\x00"
        sub += b"MAST" + struct.pack("<H", len(raw)) + raw
        sub += b"DATA" + struct.pack("<H", 8) + b"\x00" * 8
    head = b"TES4" + struct.pack("<II", len(sub), 1 if master_flag else 0) + b"\x00" * 12
    return head + sub


def make_game(root: Path) -> tuple[Path, Path]:
    """A fake Steam library with Fallout 3 and its Proton prefix. Returns (game folder, steam root)."""
    steam = root / "Steam"
    common = steam / "steamapps/common/Fallout 3 goty"
    data = common / "Data"
    (data / "Textures/Armor").mkdir(parents=True)
    (common / "Fallout3.exe").write_bytes(b"MZ")
    (common / "Fallout_default.ini").write_bytes(b"[General]\r\nsLanguage=ENGLISH\r\n[Archive]\r\nSArchiveList=Fallout - Textures.bsa, Fallout - Meshes.bsa\r\n")
    (data / "Textures/Armor/vanilla.dds").write_bytes(b"vanilla")
    (data / "Fallout3.esm").write_bytes(plugin_bytes([], True))
    (data / "Anchorage.esm").write_bytes(plugin_bytes(["Fallout3.esm"], True))
    (steam / "steamapps/appmanifest_22370.acf").write_text('"AppState"\n{\n "appid" "22370"\n "installdir" "Fallout 3 goty"\n}\n')
    pfx_user = steam / "steamapps/compatdata/22370/pfx/drive_c/users/steamuser"
    (pfx_user / "Documents/My Games").mkdir(parents=True)
    (pfx_user / "AppData/Local").mkdir(parents=True)
    (steam / "steamapps/compatdata/22370/pfx/drive_c/windows").mkdir(parents=True)
    return common, steam


class IniTest(unittest.TestCase):
    def test_edits_keep_layout(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "Fallout.ini"
            p.write_bytes(b"; top\r\n[General]\r\nbUseThreadedAI=0\r\n\r\n[Archive]\r\nSArchiveList=a.bsa\r\n")
            ini = BethesdaIni(p)
            self.assertEqual(ini.get("general", "BUSETHREADEDAI"), "0")
            self.assertTrue(ini.set("General", "bUseThreadedAI", "1"))
            self.assertFalse(ini.set("General", "bUseThreadedAI", "1"))
            ini.set("General", "iNumHWThreads", "2")
            ini.set("Display", "iPresentInterval", "1")
            ini.save()
            text = p.read_bytes().decode()
            self.assertIn("; top\r\n[General]\r\nbUseThreadedAI=1\r\niNumHWThreads=2\r\n\r\n[Archive]", text)
            self.assertTrue(text.endswith("[Display]\r\niPresentInterval=1\r\n"))


class BsaTest(unittest.TestCase):
    def test_hash_matches_a_real_archive(self):
        # ArchiveInvalidation Invalidated's archive stores file "a" with this hash
        self.assertEqual(bsa.name_hash("a"), 0x61010061)
        self.assertEqual(bsa.name_hash("", True), 0)

    def test_round_trip_and_decompress(self):
        files = {
            "textures\\armor\\a.dds": os.urandom(5000) + b"x" * 20000,
            "meshes\\b.nif": b"nif" * 1000,
            "sound\\fx\\c.wav": b"",
            "meshes\\deep\\deeper\\d.kf": b"kf data",
        }
        for embed in (False, True):
            with tempfile.TemporaryDirectory() as t:
                src = Path(t) / "test.bsa"
                bsa.build(src, files, compress=True, embed_names=embed)
                a = bsa.read(src)
                self.assertTrue(a.any_compressed())
                with open(src, "rb") as f:
                    got = {f"{fo.name}\\{e.name}": bsa.read_file(a, f, e) for fo, e in a.entries()}
                self.assertEqual(got, files)
                out = Path(t) / "out.bsa"
                n = bsa.decompress(src, out)
                self.assertEqual(n.inflated, len(files))
                self.assertEqual(n.kept, [])
                b = bsa.read(out)
                self.assertFalse(b.any_compressed())
                self.assertEqual([(fo.hash, [e.hash for e in fo.files]) for fo in a.folders],
                                 [(fo.hash, [e.hash for e in fo.files]) for fo in b.folders], "order and hashes kept")
                with open(out, "rb") as f:
                    got = {f"{fo.name}\\{e.name}": bsa.read_file(b, f, e) for fo, e in b.entries()}
                self.assertEqual(got, files)
                # In place works too
                bsa.decompress(src, src)
                self.assertFalse(bsa.read(src).any_compressed())

    def test_badly_packed_and_damaged_files(self):
        # Like the vanilla archives: one stream lacks its end marker (the game
        # reads it fine), and here one is cut short and cannot be inflated
        good, short, broken = b"good" * 3000, b"no end marker" * 900, b"broken" * 2000
        def stored(data, cut):
            z = zlib.compress(data)
            return struct.pack("<I", len(data)) + z[: len(z) - cut]
        items = sorted([("a.nif", stored(good, 0)), ("b.nif", stored(short, 4)), ("c.nif", stored(broken, 200))],
                       key=lambda it: bsa.name_hash(it[0]))
        fo = bsa.Folder("meshes", bsa.name_hash("meshes", True),
                        [bsa.Entry(n, bsa.name_hash(n), len(b), 0) for n, b in items])
        flags = bsa.FLAG_DIR_NAMES | bsa.FLAG_FILE_NAMES | bsa.FLAG_COMPRESSED
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "vanilla.bsa"
            bsa._write(src, 104, flags, bsa.CONTENT_MESHES, [fo], lambda fi, ei: (items[ei][1], len(items[ei][1])))
            self.assertTrue(bsa.read(src).needs_decompress())
            r = bsa.decompress(src, src)
            self.assertEqual((r.inflated, r.no_end_marker, r.kept), (2, ["meshes\\b.nif"], ["meshes\\c.nif"]))
            self.assertFalse(list(Path(t).glob("*.flm-*")), "no partial files left")
            b = bsa.read(src)
            self.assertFalse(b.needs_decompress(), "done, though one file stays compressed")
            with open(src, "rb") as f:
                byname = {e.name: e for _, e in b.entries()}
                self.assertEqual(bsa.read_file(b, f, byname["a.nif"]), good)
                self.assertEqual(bsa.read_file(b, f, byname["b.nif"]), short)
                self.assertTrue(b.compressed(byname["c.nif"]))
                f.seek(byname["c.nif"].offset)
                self.assertEqual(f.read(byname["c.nif"].stored_size), dict(items)["c.nif"], "kept byte for byte")
                with self.assertRaises(bsa.BsaError):
                    bsa.read_file(b, f, byname["c.nif"])

    def test_failed_write_leaves_nothing(self):
        fo = bsa.Folder("meshes", bsa.name_hash("meshes", True), [bsa.Entry("a.nif", bsa.name_hash("a.nif"), 4, 0)])
        def boom(fi, ei):
            raise RuntimeError("stopped")
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(RuntimeError):
                bsa._write(Path(t) / "x.bsa", 104, bsa.FLAG_DIR_NAMES | bsa.FLAG_FILE_NAMES, 0, [fo], boom)
            self.assertEqual(list(Path(t).iterdir()), [])

    def test_invalidation_archive_reads_back(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.bsa"
            bsa.write_invalidation_archive(p)
            a = bsa.read(p)
            self.assertEqual(a.content, bsa.CONTENT_TEXTURES)
            self.assertEqual(len(list(a.entries())), 1)


FOMOD_XML = """<?xml version="1.0" encoding="UTF-16"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <moduleName>Test Mod</moduleName>
  <requiredInstallFiles><folder source="Core" destination="" /></requiredInstallFiles>
  <installSteps order="Explicit">
    <installStep name="Main">
      <optionalFileGroups order="Explicit">
        <group name="Look" type="SelectExactlyOne">
          <plugins order="Explicit">
            <plugin name="Bright">
              <description>bright</description>
              <files><file source="options\\BRIGHT\\look.esp" destination="look.esp" /></files>
              <conditionFlags><flag name="look">bright</flag></conditionFlags>
              <typeDescriptor><type name="Optional"/></typeDescriptor>
            </plugin>
            <plugin name="Dark">
              <files><file source="Options\\Dark\\look.esp" destination="look.esp" /></files>
              <conditionFlags><flag name="look">dark</flag></conditionFlags>
              <typeDescriptor><type name="Recommended"/></typeDescriptor>
            </plugin>
          </plugins>
        </group>
        <group name="DLC" type="SelectAny">
          <plugins order="Explicit">
            <plugin name="Broken Steel patch">
              <files><file source="Options\\bs.esp" /></files>
              <typeDescriptor><dependencyType><defaultType name="NotUsable"/>
                <patterns><pattern><dependencies><fileDependency file="BrokenSteel.esm" state="Active"/></dependencies><type name="Recommended"/></pattern></patterns>
              </dependencyType></typeDescriptor>
            </plugin>
          </plugins>
        </group>
      </optionalFileGroups>
    </installStep>
    <installStep name="Dark extras">
      <visible><flagDependency flag="look" value="dark"/></visible>
      <optionalFileGroups order="Explicit">
        <group name="Extras" type="SelectAll">
          <plugins order="Explicit">
            <plugin name="Extra"><files><file source="Options\\extra.txt" destination="docs\\extra.txt" /></files>
              <typeDescriptor><type name="Required"/></typeDescriptor></plugin>
          </plugins>
        </group>
      </optionalFileGroups>
    </installStep>
  </installSteps>
  <conditionalFileInstalls><patterns>
    <pattern><dependencies operator="And"><flagDependency flag="look" value="dark"/></dependencies>
      <files><file source="Options\\dark_textures.dds" destination="textures\\dark.dds" priority="5"/></files></pattern>
  </patterns></conditionalFileInstalls>
</config>
"""


def write_fomod(root: Path) -> None:
    (root / "fomod").mkdir(parents=True)
    (root / "fomod/ModuleConfig.xml").write_bytes(FOMOD_XML.encode("utf-16"))
    (root / "Core/meshes").mkdir(parents=True)
    (root / "Core/meshes/core.nif").write_bytes(b"core")
    (root / "options/bright").mkdir(parents=True)
    (root / "options/bright/look.esp").write_bytes(plugin_bytes(["Fallout3.esm"]))
    (root / "options/dark").mkdir(parents=True)
    (root / "options/dark/look.esp").write_bytes(plugin_bytes(["Fallout3.esm"], author="dark"))
    (root / "options/bs.esp").write_bytes(plugin_bytes(["Fallout3.esm", "BrokenSteel.esm"]))
    (root / "options/extra.txt").write_text("extra")
    (root / "options/dark_textures.dds").write_bytes(b"dds")


class FomodTest(unittest.TestCase):
    def test_parse_and_plan(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "Wrapper"
            write_fomod(root)
            found = fomod.find_root(Path(t))
            self.assertEqual(found, root)
            inst = fomod.load(found)
            self.assertEqual(inst.name, "Test Mod")
            self.assertEqual(len(inst.steps), 2)
            no_bs = lambda name: "Missing"
            with_bs = lambda name: "Active" if name.lower() == "brokensteel.esm" else "Missing"
            look, dlc = inst.steps[0].groups
            self.assertEqual(fomod.default_choice(look, {}, no_bs), [1], "Recommended Dark is the default")
            self.assertEqual(fomod.option_type(dlc.options[0], {}, no_bs), "NotUsable")
            self.assertEqual(fomod.option_type(dlc.options[0], {}, with_bs), "Recommended")

            choices = fomod.default_choices(inst, with_bs)
            self.assertEqual(fomod.visible_steps(inst, choices, with_bs), [0, 1])
            dests = [d for _, d in fomod.files_to_copy(inst, fomod.plan(inst, choices, with_bs))]
            self.assertIn("meshes/core.nif", dests)
            self.assertIn("look.esp", dests)
            self.assertIn("Options/bs.esp", dests, "a file with no destination goes where its source path says")
            self.assertIn("docs/extra.txt", dests)
            self.assertEqual(dests[-1], "textures/dark.dds", "the higher priority install comes last")

            # Picking Bright hides the second step and drops the conditional file
            choices[(0, 0)] = [0]
            self.assertEqual(fomod.visible_steps(inst, choices, no_bs), [0])
            pairs = fomod.files_to_copy(inst, fomod.plan(inst, choices, no_bs))
            dests = [d for _, d in pairs]
            self.assertNotIn("docs/extra.txt", dests)
            self.assertNotIn("textures/dark.dds", dests)
            look_src = [s for s, d in pairs if d == "look.esp"][0]
            self.assertIn("bright", str(look_src).lower())
            self.assertEqual(fomod.validate(look, []), "Pick exactly one in Look")


class SetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        os.environ["XDG_DATA_HOME"] = str(self.root / "xdg")
        self.game_dir, self.steam = make_game(self.root)
        self.inst = Install(self.game_dir, "steam", steam_root=self.steam, steam_app=22370)
        self.session = Session.open(FALLOUT3, self.inst, Settings())

    def tearDown(self):
        self.tmp.cleanup()

    def test_finder_and_prefix(self):
        import flm_manager.finder as f
        old = f.STEAM_NATIVE
        f.STEAM_NATIVE = (self.steam,)
        try:
            found = _steam(FALLOUT3)
        finally:
            f.STEAM_NATIVE = old
        self.assertEqual([i.game for i in found], [self.game_dir])
        folders = prefix.folders(found[0], FALLOUT3)
        self.assertEqual(folders.user.name, "steamuser")
        self.assertTrue(str(folders.my_games).endswith("Documents/My Games/Fallout3"))
        self.assertTrue(str(folders.plugins_txt).endswith("AppData/Local/Fallout3/plugins.txt"))

    def test_ini_fixes(self):
        s = self.session
        log = []
        ini_fixes.apply(s.game_dir, s.folders.my_games, FALLOUT3, ("archive_invalidation", "facegen", "multicore"), log.append)
        ini = BethesdaIni(s.folders.my_games / "Fallout.ini")
        self.assertEqual(ini.get("General", "sLanguage"), "ENGLISH", "made from Fallout_default.ini")
        self.assertEqual(ini.get("Archive", "bInvalidateOlderFiles"), "1")
        self.assertEqual(ini.get("General", "iNumHWThreads"), "2")
        self.assertTrue(ini.get("Archive", "SArchiveList").startswith(ini_fixes.INVALIDATION_BSA + ", Fallout - Textures.bsa"))
        self.assertTrue((s.game_dir / "Data" / ini_fixes.INVALIDATION_BSA).is_file())
        st = ini_fixes.status(s.folders.my_games, FALLOUT3, ("archive_invalidation", "facegen", "multicore"))
        self.assertTrue(all(st.values()))
        # Running again changes nothing and does not add the archive twice
        ini_fixes.apply(s.game_dir, s.folders.my_games, FALLOUT3, ("archive_invalidation",), log.append)
        self.assertEqual(BethesdaIni(s.folders.my_games / "Fallout.ini").get("Archive", "SArchiveList").count(ini_fixes.INVALIDATION_BSA), 1)
        ini_fixes.undo(s.game_dir, s.folders.my_games, FALLOUT3, log.append)
        self.assertIsNone(BethesdaIni(s.folders.my_games / "Fallout.ini").get("Archive", "bInvalidateOlderFiles"))

    def test_mods_deploy_and_purge(self):
        s = self.session
        lib = s.library
        src = self.root / "src"
        (src / "a/textures/ARMOR").mkdir(parents=True)
        (src / "a/textures/ARMOR/Vanilla.DDS").write_bytes(b"from mod a")
        (src / "a/fose/plugins").mkdir(parents=True)
        (src / "a/fose/plugins/a.ini").write_text("x=1")
        (src / "b").mkdir()
        (src / "b/b.esp").write_bytes(plugin_bytes(["Fallout3.esm"]))
        (src / "b/root.dll").write_bytes(b"dll")
        lib.add_folder("Mod A", [(src / "a/textures/ARMOR/Vanilla.DDS", "textures/ARMOR/Vanilla.DDS"), (src / "a/fose/plugins/a.ini", "fose/plugins/a.ini")])
        lib.add_folder("Mod B", [(src / "b/b.esp", "b.esp"), (src / "b/root.dll", "Root/root.dll")])

        res = s.deploy(lambda m: None)
        data = self.game_dir / "Data"
        self.assertEqual((data / "Textures/Armor/vanilla.dds").read_bytes(), b"from mod a", "merged into the existing folders, case ignored")
        self.assertFalse((data / "textures").exists(), "no second folder in another case")
        self.assertEqual((lib.backup / "Data/Textures/Armor/vanilla.dds").read_bytes(), b"vanilla")
        self.assertTrue((self.game_dir / "root.dll").is_file())
        self.assertEqual(res.plugins_added, ["b.esp"])
        active = plugins.read_active(s.folders.plugins_txt)
        self.assertEqual(active, ["Fallout3.esm", "Anchorage.esm", "b.esp"])

        # An edit to a deployed ini survives a redeploy
        ini = data / "fose/plugins/a.ini"
        ini.unlink()
        ini.write_text("x=2")
        later = time.time() + 5
        os.utime(ini, (later, later))
        s.deploy(lambda m: None)
        self.assertEqual((data / "fose/plugins/a.ini").read_text(), "x=2")

        # Disabling A puts the game's own texture back and removes A's folders
        lib.set_enabled(lib.mods[0].id, False)
        s.deploy(lambda m: None)
        self.assertEqual((data / "Textures/Armor/vanilla.dds").read_bytes(), b"vanilla")
        self.assertFalse((data / "fose").exists())

        s.purge(lambda m: None)
        self.assertFalse((data / "b.esp").exists())
        self.assertFalse((self.game_dir / "root.dll").exists())
        self.assertEqual(plugins.read_active(s.folders.plugins_txt), ["Fallout3.esm", "Anchorage.esm"])
        self.assertEqual(sorted(p.name for p in data.iterdir()), ["Anchorage.esm", "Fallout3.esm", "Textures"])

    def test_conflict_priority(self):
        lib = self.session.library
        f1 = self.root / "one.txt"
        f2 = self.root / "two.txt"
        f1.write_text("one")
        f2.write_text("two")
        lib.add_folder("First", [(f1, "menus/x.xml")])
        lib.add_folder("Second", [(f2, "Menus/X.xml")])
        self.session.deploy(lambda m: None)
        cmap = deploy.CaseMap(self.game_dir)
        self.assertEqual(cmap.real("Data/menus/x.xml").read_text(), "two", "the lower mod in the list wins")
        c = deploy.conflicts(lib)
        self.assertEqual(c["Second"]["wins"], ["data/menus/x.xml"])
        lib.move("Second", -1)
        self.session.deploy(lambda m: None)
        self.assertEqual(deploy.CaseMap(self.game_dir).real("Data/menus/x.xml").read_text(), "one")

    def test_install_archives(self):
        s = self.session
        # A plain zip in a wrapper folder with a Data folder and a loader beside it
        z = self.root / "Plain Mod.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("Plain Mod v1\\Data\\plain.esp", plugin_bytes(["Fallout3.esm"]))
            zf.writestr("Plain Mod v1\\Data\\Readme.txt", "docs")
            zf.writestr("Plain Mod v1\\loader.dll", "dll")
            zf.writestr("Plain Mod v1\\readme.txt", "docs")
        mod_id = install_archive(s, z, None, True, log=lambda m: None)
        staged = sorted(p.relative_to(s.library.mods_dir / mod_id).as_posix() for p in (s.library.mods_dir / mod_id).rglob("*") if p.is_file())
        self.assertEqual(staged, ["Root/loader.dll", "plain.esp"])
        # A FOMOD zip installs with the defaults
        fz = self.root / "Fomod Mod.zip"
        with tempfile.TemporaryDirectory() as t:
            write_fomod(Path(t) / "x")
            with zipfile.ZipFile(fz, "w") as zf:
                for p in (Path(t) / "x").rglob("*"):
                    if p.is_file():
                        zf.write(p, p.relative_to(Path(t) / "x").as_posix())
        mod_id = install_archive(s, fz, None, True, log=lambda m: None)
        self.assertEqual(s.library.get(mod_id).name, "Test Mod")
        self.assertTrue((s.library.mods_dir / mod_id / "textures/dark.dds").is_file())
        s.deploy(lambda m: None)
        self.assertIn("look.esp", plugins.read_active(s.folders.plugins_txt))

    def test_fose_from_extracted_folder_and_folder_mods(self):
        s = self.session
        fose = self.root / "Fallout Script Extender (FOSE)-8606-1-3-2-newloader-1666407520"
        (fose / "src").mkdir(parents=True)
        for name in ("fose_1_7.dll", "fose_1_7ng.dll", "fose_loader.exe", "fose_editor_1_5.dll"):
            (fose / name).write_bytes(b"x")
        (fose / "fose_readme.txt").write_text("r")
        components.by_key(FALLOUT3, "fose").apply(s, lambda m: None, fose)
        self.assertTrue((self.game_dir / "fose_loader.exe").is_file())
        self.assertFalse((self.game_dir / "fose_readme.txt").exists())
        self.assertTrue(components.by_key(FALLOUT3, "fose").status(s).done)
        # A mod extracted by hand installs from its folder, which is left untouched
        mod = self.root / "Street Lights-8069-2-0-1250000000"
        (mod / "Data").mkdir(parents=True)
        (mod / "Data/StreetLights.esm").write_bytes(plugin_bytes(["Fallout3.esm"], True))
        mod_id = install_archive(s, mod, None, True, log=lambda m: None)
        self.assertEqual(s.library.get(mod_id).nexus_id, 8069)
        self.assertEqual(s.library.get(mod_id).name, "Street Lights")
        self.assertTrue((mod / "Data/StreetLights.esm").is_file())
        # The setup steps find their archives in the mod folder by Nexus id
        s.settings.of("fo3").mod_folder = str(self.root)
        self.assertEqual(components.by_key(FALLOUT3, "fose").find_archive(s), fose)

    def test_esm_patcher_staged_in_game_and_checked(self):
        s = self.session
        pkg = self.root / "Unofficial Fallout 3 ESM Patcher-25717-1-8-1"
        pkg.mkdir()
        (pkg / "Unofficial Fallout 3 ESM Patcher.exe").write_bytes(b"MZ")
        esm = self.game_dir / "Data/Fallout3.esm"
        original = esm.read_bytes()
        seen = []
        fail = wine.Runner("protontricks (Flatpak)", ["sh", "-c",
                           "echo 'Could not translate the specified Unix filename to a DOS filename.'; exit 1", "sh"], dict(os.environ))
        work = wine.Runner("Proton", ["sh", "-c", f"pwd >> '{self.root}/cwd'; printf patched >> '{esm}'", "sh"], dict(os.environ))
        old = wine.runners
        wine.runners = lambda *a: [fail, work]
        try:
            components.by_key(FALLOUT3, "esm_patcher").apply(s, seen.append, pkg)
        finally:
            wine.runners = old
        self.assertTrue((self.root / "cwd").read_text().strip().startswith(str(self.game_dir / download.TOOLS_FOLDER)),
                        "run from inside the game folder, where Flatpak protontricks can see it")
        self.assertFalse((self.game_dir / download.TOOLS_FOLDER).exists(), "staged copy removed")
        self.assertEqual((s.library.dir / "esm_originals/Fallout3.esm").read_bytes(), original)
        self.assertIn("Patched: Fallout3.esm", seen)
        self.assertTrue(components.by_key(FALLOUT3, "esm_patcher").status(s).done)
        # When nothing changes the masters, the step fails instead of reporting done
        fo3_esm_patcher._stamp(s).unlink()
        wine.runners = lambda *a: [fail]
        try:
            with self.assertRaises(RuntimeError) as ctx:
                components.by_key(FALLOUT3, "esm_patcher").apply(s, lambda m: None, pkg)
        finally:
            wine.runners = old
        self.assertIn("flatpak override --user --filesystem=", str(ctx.exception))
        self.assertFalse(components.by_key(FALLOUT3, "esm_patcher").status(s).done)

    def test_game_config(self):
        s = self.session
        default = self.game_dir / "Fallout_default.ini"
        default.write_bytes(default.read_bytes() + b"[Display]\r\nfDefault1stPersonFOV=55.0000\r\nfPipboy1stPersonFOV=47.0000\r\n"
                            b"[Controls]\r\nfForegroundMouseAccelBase=0\r\nfForegroundMouseAccelTop=0\r\n"
                            b"fForegroundMouseBase=0.0000\r\nfForegroundMouseMult=1.0000\r\n")
        default.write_bytes(default.read_bytes().replace(b"sLanguage=ENGLISH", b"sLanguage=ENGLISH\r\nSIntroSequence=Bethesda ESRB Logo.bik"))
        # Before the game ever ran: Fallout.ini can be made from the default, FalloutPrefs.ini cannot
        self.assertEqual(set(game_config.missing(s)), {game_config.PREFS})
        now = game_config.read(s)
        self.assertEqual((now["world_fov"], now["arms_fov"], now["pipboy_fov"]), (75.0, 55.0, 47.0))
        self.assertEqual((now["mouse_accel_off"], now["skip_intro"], now["width"]), (False, False, None))
        logged = []
        changes = game_config.write(s, {"world_fov": 90, "arms_fov": 85, "mouse_accel_off": True, "skip_intro": True,
                                        "width": 1920}, logged.append)
        self.assertIn("Width: not changed, FalloutPrefs.ini does not exist yet; start the game once", logged)
        ini = BethesdaIni(game_config.ini_file(s))
        self.assertEqual(ini.get("Display", "fDefaultWorldFOV"), "90.0000")
        self.assertEqual(ini.get("Controls", "fForegroundMouseMult"), "0")
        self.assertEqual(ini.get("General", "SIntroSequence"), "")
        self.assertEqual(ini.get("General", "SMainMenuMovieIntro"), "")
        self.assertEqual(len(changes), 6, "two mouse lines were already 0")
        after = game_config.read(s)
        self.assertEqual((after["world_fov"], after["mouse_accel_off"], after["skip_intro"]), (90.0, True, True))
        # Turning a toggle off restores the game's own values; a line the default lacks goes away
        game_config.write(s, {"mouse_accel_off": False, "skip_intro": False}, logged.append)
        ini = BethesdaIni(game_config.ini_file(s))
        self.assertEqual(ini.get("Controls", "fForegroundMouseMult"), "1.0000")
        self.assertEqual(ini.get("General", "SIntroSequence"), "Bethesda ESRB Logo.bik")
        self.assertIsNone(ini.get("General", "SMainMenuMovieIntro"))
        self.assertEqual(game_config.game_defaults(s)["arms_fov"], 55.0)
        # FalloutPrefs.ini once the game made it
        prefs = game_config.prefs_file(s)
        prefs.write_bytes(b"[Display]\r\niSize W=1280\r\niSize H=720\r\nbFull Screen=1\r\niPresentInterval=1\r\n")
        game_config.write(s, {"width": 2560, "height": 1440, "fullscreen": False, "vsync": False}, logged.append)
        self.assertEqual(prefs.read_bytes(), b"[Display]\r\niSize W=2560\r\niSize H=1440\r\nbFull Screen=0\r\niPresentInterval=0\r\n")
        self.assertTrue(prefs.with_name("FalloutPrefs.ini.flm-backup").is_file())
        with self.assertRaises(ValueError):
            game_config.write(s, {"world_fov": 200}, logged.append)

    def test_game_running_from_proc(self):
        proc = self.root / "proc"
        (proc / "123").mkdir(parents=True)
        (proc / "123/cmdline").write_bytes(b"/usr/bin/wine\0Z:\\games\\Fallout 3 goty\\Fallout3.exe\0")
        (proc / "self").mkdir()
        self.assertTrue(game_config.game_running(FALLOUT3, proc))
        (proc / "123/cmdline").write_bytes(b"/usr/bin/kate\0Fallout.ini\0")
        self.assertFalse(game_config.game_running(FALLOUT3, proc))

    def test_plugin_order_and_checks(self):
        data = self.game_dir / "Data"
        (data / "child.esp").write_bytes(plugin_bytes(["Fallout3.esm", "parent.esm"]))
        (data / "parent.esm").write_bytes(plugin_bytes(["Fallout3.esm"], True))
        (data / "lonely.esp").write_bytes(plugin_bytes(["Missing.esm"]))
        found = plugins.scan(self.game_dir)
        order = plugins.sort(plugins.current_order(found), FALLOUT3)
        names = [p.name for p in order]
        self.assertEqual(names[:2], ["Fallout3.esm", "Anchorage.esm"])
        self.assertLess(names.index("parent.esm"), names.index("child.esp"))
        plugins.apply_order(order)
        self.assertEqual([p.name for p in plugins.current_order(plugins.scan(self.game_dir))], names)
        probs = plugins.check(order, ["Fallout3.esm", "child.esp", "lonely.esp"])
        texts = sorted(f"{p.plugin}: {p.text}" for p in probs)
        self.assertEqual(texts, ["child.esp: needs parent.esm, which is not active", "lonely.esp: needs Missing.esm, which is not installed"])

    def test_known_mod_notes(self):
        data = self.game_dir / "Data"
        (data / "Fellout-Full.esp").write_bytes(plugin_bytes(["FalloutNV.esm", "Fallout3.esm", "TaleOfTwoWastelands.esm"]))
        (data / "BrokenSteel.esm").write_bytes(plugin_bytes(["Fallout3.esm"], True))
        found = plugins.scan(self.game_dir)
        notes = known_mods.check(FALLOUT3, self.game_dir, found, ["Fallout3.esm", "BrokenSteel.esm", "Fellout-Full.esp"])
        self.assertTrue(any("New Vegas" in n for n in notes))
        self.assertTrue(any("Fellout-BrokenSteel.esp" in n for n in notes))


class ModFolderTest(unittest.TestCase):
    def test_nexus_names(self):
        self.assertEqual(mod_folder.parse_name(Path("Fallout Anniversary Patcher-24913-1-4-1700000000.7z")),
                         ("Fallout Anniversary Patcher", 24913))
        self.assertEqual(mod_folder.parse_name(Path("Fallout Script Extender (FOSE)-8606-1-3-2-newloader-1666407520.zip")),
                         ("Fallout Script Extender (FOSE)", 8606))
        self.assertEqual(mod_folder.parse_name(Path("fose_v1_3_beta2.7z")), ("fose_v1_3_beta2", None))

    def test_find(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "Fellout 1_21R2-2672-1-21R2-1300000000.zip").write_bytes(b"")
            (d / "fose_v1_3_beta2.7z").write_bytes(b"")
            (d / "notes.txt").write_text("x")
            (d / "Street Lights").mkdir()
            names = sorted(e.path.name for e in mod_folder.scan(d))
            self.assertEqual(names, ["Fellout 1_21R2-2672-1-21R2-1300000000.zip", "Street Lights", "fose_v1_3_beta2.7z"])
            self.assertEqual(mod_folder.find(d, 2672).name, "Fellout 1_21R2-2672-1-21R2-1300000000.zip")
            self.assertEqual(mod_folder.find(d, 8606, ("script extender", "fose_v1")).name, "fose_v1_3_beta2.7z")
            self.assertIsNone(mod_folder.find(d, 24913, ("anniversary patcher",)))

    def test_ca_bundle(self):
        with tempfile.TemporaryDirectory() as t:
            bundle = Path(t) / "ca-bundle.pem"
            bundle.write_text("x")
            old = os.environ.pop("SSL_CERT_FILE", None)
            try:
                self.assertEqual(downloads.ca_bundle(("/nonexistent/a.crt", str(bundle))), str(bundle))
            finally:
                if old is not None:
                    os.environ["SSL_CERT_FILE"] = old


class RunnerTest(unittest.TestCase):
    def test_falls_through_until_done(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            exe = d / "Patcher.exe"
            exe.write_bytes(b"MZ")
            marker = d / "patched"
            fake = [
                wine.Runner("first", ["sh", "-c", "echo 0034:err:service:noise; echo Invalid executable; exit 1", "sh"], dict(os.environ)),
                wine.Runner("second", ["sh", "-c", f"touch '{marker}'", "sh"], dict(os.environ)),
            ]
            old = wine.runners
            wine.runners = lambda *a: fake
            lines = []
            try:
                code = wine.run(None, FALLOUT3, exe, d / "pfx", lines.append, done=marker.exists, log_file=d / "run.log")
            finally:
                wine.runners = old
            self.assertEqual(code, 0)
            self.assertIn("  Invalid executable", lines)
            self.assertFalse(any("noise" in l for l in lines), "Wine chatter stays out of the window")
            self.assertIn("noise", (d / "run.log").read_text(), "and goes to the full log")

    def test_reports_the_flatpak_fix(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            exe = d / "Patcher.exe"
            exe.write_bytes(b"MZ")
            cmd = "flatpak override --user --filesystem=/mnt/games/SteamLibrary com.github.Matoking.protontricks"
            fake = [wine.Runner("protontricks (Flatpak)", ["sh", "-c", f"echo '  {cmd}'; exit 1", "sh"], dict(os.environ))]
            old = wine.runners
            wine.runners = lambda *a: fake
            try:
                with self.assertRaises(RuntimeError) as ctx:
                    wine.run(None, FALLOUT3, exe, d / "pfx", lambda m: None, done=lambda: False)
            finally:
                wine.runners = old
            self.assertIn(cmd, str(ctx.exception))


class SmallTests(unittest.TestCase):
    def test_nxm(self):
        link = nexus.parse("nxm://fallout3/mods/19122/files/1000123?key=abc&expires=1700000000&user_id=42")
        self.assertEqual((link.game, link.mod_id, link.file_id, link.key, link.expires), ("fallout3", 19122, 1000123, "abc", "1700000000"))
        with self.assertRaises(nexus.NexusError):
            nexus.parse("https://example.com")

    def test_pe_info(self):
        head = bytearray(0x200)
        head[0:2] = b"MZ"
        struct.pack_into("<I", head, 0x3C, 0x80)
        head[0x80:0x84] = b"PE\x00\x00"
        struct.pack_into("<H", head, 0x80 + 22, 0x0102 | pe_info.LARGE_ADDRESS_AWARE)
        info = pe_info.FIXED_FILE_INFO_SIGNATURE + struct.pack("<III", 0x10000, (1 << 16) | 7, (0 << 16) | 3)
        head[0x100:0x100 + len(info)] = info
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "Fallout3.exe"
            p.write_bytes(bytes(head))
            got = pe_info.read(p)
        self.assertEqual(got.version, "1.7.0.3")
        self.assertTrue(got.large_address_aware)

    def test_plain_root_detection(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "wrap/textures").mkdir(parents=True)
            (root / "wrap/textures/x.dds").write_bytes(b"x")
            (root / "wrap/readme.txt").write_text("r")
            self.assertEqual([d for _, d in plan_plain(root)], ["textures/x.dds"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
