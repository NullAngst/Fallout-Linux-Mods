"""Checks the Forever builds: releases, the engine download, the clone, the lists the engine reads, the sandbox, and taking it out.

No game or network needed: the release is a small archive made here. The
sandbox tests need bubblewrap and are skipped without it, unless
FLM_REQUIRE_SANDBOX=1 (CI sets that).
Run: python3 manager/tests/test_forever.py
"""

from __future__ import annotations

import hashlib
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from test_core import plugin_bytes  # noqa: E402
from test_new_vegas import make_new_vegas  # noqa: E402

from flm_manager import cli, downloads, known_mods, plugins  # noqa: E402
from flm_manager.bethesda_ini import BethesdaIni  # noqa: E402
from flm_manager.finder import Install  # noqa: E402
from flm_manager.forever import clone, controllers, engine, holds, releases, sandbox, shortcuts  # noqa: E402
from flm_manager.forever.build import Build  # noqa: E402
from flm_manager.forever.project import F3FOREVER, NVFOREVER  # noqa: E402
from flm_manager.games import FALLOUT3, NEW_VEGAS  # noqa: E402
from flm_manager.session import Session  # noqa: E402
from flm_manager.settings import Settings  # noqa: E402

SCRIPT = b"#!/bin/sh\necho engine \"$@\"\n"


def quiet(_m: str) -> None:
    pass


def make_release(tag: str, channel: str = "stable", body: bytes = SCRIPT) -> tuple[releases.Release, bytes, str]:
    """(release, its archive, its SHA256SUMS.txt), laid out as the real ones are."""
    top = f"NVForever-{tag}-x86_64-unknown-linux-gnu"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in (("nvforever", body), ("nvforever-launcher", b"x" * 50), ("nvf-viewer", b"x" * 50), ("LICENSE", b"GPL"),
                           ("schemas/fnv/a.json", b"{}"), ("lang/en.txt", b"en"), ("../../evil", b"no"), ("schemas/../../evil2", b"no")):
            info = tarfile.TarInfo(f"{top}/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    raw = buf.getvalue()
    asset = top + ".tar.gz"
    sums = f"{'0' * 64}  something-else.zip\n{hashlib.sha256(raw).hexdigest()}  {asset}\n"
    return releases.Release(tag, channel, "", asset, f"https://x/{asset}", len(raw), "https://x/sums", ""), raw, sums


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        env = {"XDG_DATA_HOME": str(self.root / "xdg"), "XDG_CONFIG_HOME": str(self.root / "cfg")}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)
        self.game, self.steam = make_new_vegas(self.root)
        self.data = self.game / "Data"
        for n in ("Fallout - Meshes.bsa", "Fallout - Meshes2.bsa", "Fallout - Misc.bsa"):
            (self.data / n).write_bytes(b"BSA" + n.encode())
        self.s = Session.open(NEW_VEGAS, Install(self.game, "steam", steam_root=self.steam, steam_app=22380), Settings())
        self.src = self.root / "src"

    def add(self, name: str, files: dict[str, bytes], on: bool = True) -> None:
        out = []
        for rel, data in files.items():
            p = self.src / name / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            out.append((p, rel))
        self.s.library.add_folder(name, out, enabled=on)

    def serve(self, *made):
        """Answers the engine's downloads from these releases instead of the network."""
        by_url = {}
        for release, raw, sums in made:
            by_url[release.url] = raw
        text = "\n".join(sums for _, _, sums in made)

        def fetch(url, dest, progress=None, **_k):
            dest.write_bytes(by_url[url])
            return dest
        for name, fn in (("fetch", fetch), ("get_text", lambda _u, **_k: text)):
            p = mock.patch.object(downloads, name, fn)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(sandbox, "check", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def get(self, *made) -> Build:
        made = made or (make_release("v0.10.1"),)
        self.serve(*made)
        b = Build(self.s)
        b.get(quiet, made[0][0])
        return b

    def tree(self, folder: Path) -> dict[str, str]:
        return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file()}


class ReleaseTest(unittest.TestCase):
    def test_reads_githubs_list(self):
        def r(tag, linux=True, **more):
            names = [f"NVForever-{tag}-x86_64-pc-windows-msvc.zip", "SHA256SUMS.txt"] + ([f"NVForever-{tag}{releases.ASSET_END}"] if linux else [])
            return {"tag_name": tag, "prerelease": True, "assets": [{"name": n, "browser_download_url": f"https://x/{tag}/{n}", "size": 7} for n in names], **more}
        found = releases.parse([r("v0.9.2"), r("v0.10.0"), r("v0.10.1"), r("v0.11.0", draft=True), r("v0.12.0", linux=False)], "stable")
        self.assertEqual([x.tag for x in found], ["v0.10.1", "v0.10.0", "v0.9.2"], "newest first by number, only ones with a Linux build")
        self.assertEqual(found[0].url, f"https://x/v0.10.1/NVForever-v0.10.1{releases.ASSET_END}")
        self.assertEqual(releases.parse({"message": "rate limit"}, "stable"), [])

    def test_labels_and_order(self):
        self.assertEqual(releases.label("v0.10.1"), "0.10.1")
        self.assertEqual(releases.label("nightly-20261223.1"), "nightly, 23 December 2026")
        self.assertEqual(releases.label("nightly-20261223.2"), "nightly, 23 December 2026 (2)")
        newer = make_release("nightly-20261224.1", "nightly")[0]
        self.assertTrue(releases.is_newer(newer, "nightly-20261223.2", "nightly"))
        self.assertFalse(releases.is_newer(newer, "nightly-20261224.1", "nightly"))
        self.assertTrue(releases.is_newer(newer, "v0.10.1", "stable"), "the other channel is a change")


class EngineTest(Base):
    def test_keeps_only_what_is_needed_and_nothing_outside(self):
        made = make_release("v0.10.1")
        self.serve(made)
        folder = self.root / "e/engine"
        engine.install(NVFOREVER, made[0], folder, quiet)
        self.assertEqual(sorted(self.tree(folder)), ["LICENSE", "lang/en.txt", "nvforever", "schemas/fnv/a.json"])
        self.assertTrue(os.access(folder / "nvforever", os.X_OK))
        self.assertEqual(list(self.root.rglob("evil*")), [])
        self.assertEqual([p.name for p in folder.parent.iterdir()], ["engine"], "the download and leftovers are gone")

    def test_a_bad_download_leaves_the_old_one(self):
        good, bad = make_release("v0.10.0"), make_release("v0.10.1", body=b"new")
        folder = self.root / "e/engine"
        self.serve(good, (bad[0], bad[1] + b"tampered", bad[2]))
        engine.install(NVFOREVER, good[0], folder, quiet)
        before = self.tree(folder)
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            engine.install(NVFOREVER, bad[0], folder, quiet)
        self.assertEqual(self.tree(folder), before)
        with self.assertRaisesRegex(RuntimeError, "does not name"):
            engine.install(NVFOREVER, make_release("v0.11.0")[0], folder, quiet)


class CloneTest(Base):
    def test_clone_is_the_game_without_mods(self):
        (self.data / "meshes").mkdir()
        (self.data / "meshes/a.nif").write_bytes(b"the game's")
        plain = self.tree(self.game)
        self.add("Mesh", {"meshes/a.nif": b"the mod's", "meshes/b.nif": b"b"})
        self.s.deploy(quiet)
        self.assertEqual((self.data / "meshes/a.nif").read_bytes(), b"the mod's")
        made = clone.make(self.s.library, "NVForever", self.root / "lib/game", quiet)
        got = self.tree(made.path)
        got.pop(clone.MARK)
        self.assertEqual(got, plain)
        self.assertFalse(clone.stale(self.s.library, made))
        (made.path / "Data/meshes/a.nif").write_bytes(b"changed")
        self.assertEqual((self.data / "meshes/a.nif").read_bytes(), b"the mod's", "the clone is separate from the game")
        (self.data / "Fallout - Meshes.bsa").write_bytes(b"decompressed since")
        self.assertTrue(clone.stale(self.s.library, made))

    def test_only_deletes_what_it_made(self):
        mine = self.root / "lib/game"
        mine.mkdir(parents=True)
        (mine / "precious.txt").write_text("x")
        with self.assertRaisesRegex(RuntimeError, "left alone"):
            clone.make(self.s.library, "NVForever", mine, quiet)
        with self.assertRaisesRegex(RuntimeError, "left alone"):
            clone.remove(clone.Clone(self.game, False))
        self.assertTrue((mine / "precious.txt").is_file())
        self.assertTrue((self.game / "FalloutNV.exe").is_file())

    def test_no_room_copies_nothing(self):
        with mock.patch.object(clone, "can_share", lambda *_a: False), mock.patch.object(clone, "SPARE", 1 << 60):
            with self.assertRaisesRegex(RuntimeError, "Nothing was copied"):
                clone.make(self.s.library, "NVForever", self.root / "xdg/game", quiet)


class BuildTest(Base):
    def _mods(self) -> None:
        self.add("Retexture", {"textures/a.dds": b"t"})
        self.add("Patch", {"patch.esp": plugin_bytes(["FalloutNV.esm"])})
        self.add("Later", {"later.esp": plugin_bytes(["FalloutNV.esm"])}, on=False)
        self.add("Tick Fix", {"NVSE/Plugins/tick.dll": b"d", "NVSE/Plugins/tick.ini": b"i"})
        self.add("Menus", {"NVSE/Plugins/menus.dll": b"d", "menus/x.xml": b"x"})
        self.s.deploy(quiet)

    def lines(self, b: Build, name: str) -> list[str]:
        text = (b.instance / "profiles/FLM-Manager" / name).read_bytes().decode()
        return [ln for ln in text.split("\r\n") if ln and not ln.startswith("#")]

    def test_what_mods_hold(self):
        self._mods()
        lib = self.s.library
        self.assertEqual([holds.of(lib.path(m)).in_forever for m in lib.mods], ["Used", "Used", "Used", "Not used", "All but its DLL"])
        self.assertEqual([holds.of(lib.path(m)).text for m in lib.mods], ["Files", "Plugins", "Plugins", "DLL", "DLL, files"])

    def test_carries_mods_over_and_writes_the_lists(self):
        self._mods()
        ini = BethesdaIni(self.s.folders.my_games / "Fallout.ini")
        ini.set("Archive", "SArchiveList", "FLM - Invalidation.bsa, Fallout - Meshes.bsa, Fallout - Meshes2.bsa, Fallout - Misc.bsa, Gone.bsa")
        ini.save()
        before = self.tree(self.game)
        b = self.get()
        self.assertTrue(b.installed)
        self.assertEqual(self.tree(self.game), before, "the original is only read")
        self.assertEqual(b.on(), {"Retexture", "Patch"})
        self.assertEqual(self.lines(b, "modlist.txt"), ["-Menus", "-Tick Fix", "-Later", "+Patch", "+Retexture"], "highest priority first")
        self.assertEqual(self.lines(b, "archives.txt"), ["Fallout - Meshes.bsa", "Fallout - Meshes2.bsa", "Fallout - Misc.bsa"],
                         "with the split half, without the invalidation archive or one that is not there")
        self.assertEqual(self.lines(b, "plugins.txt"), ["FalloutNV.esm", "DeadMoney.esm", "patch.esp"])
        self.assertIn("Path=/forever/game", (b.home / "NVForever.ini").read_text())

    def test_its_mods_and_order_are_its_own(self):
        self._mods()
        b = self.get()
        b.set_mod("Later", True)
        self.assertEqual(self.lines(b, "plugins.txt")[-2:], ["patch.esp", "later.esp"])
        self.assertFalse(self.s.library.get("Later").enabled, "the original's own choice stays")
        order, active = b.plugin_order()
        order = order[:-2] + [order[-1], order[-2]]
        b.save_plugins(order, [n for n in active if n != "DeadMoney.esm"])
        self.assertEqual(self.lines(b, "plugins.txt"), ["FalloutNV.esm", "DeadMoney.esm", "later.esp", "patch.esp"],
                         "DeadMoney has a .nam file, so it stays on as it does in the original")
        b.set_mod("Patch", False)
        b.set_mod("Patch", True)
        self.assertEqual(self.lines(b, "plugins.txt")[-2:], ["later.esp", "patch.esp"], "a mod turned off and on keeps its place")
        self.assertNotIn("later.esp", [p.name for p in plugins.scan(self.game)])

    def test_update_and_version_choice(self):
        old, new = make_release("v0.10.0"), make_release("v0.10.1", body=b"#!/bin/sh\necho new\n")
        b = self.get(old, new)
        with mock.patch.object(releases, "listing", lambda _p, _c: [new[0], old[0]]):
            b.look_for_update(quiet)
            self.assertEqual(b.update_tag, "", "looked less than an hour ago")
            b.look_for_update(quiet, force=True)
            self.assertEqual(b.update_tag, "v0.10.1")
            made = b.clone.path.stat().st_ino
            b.set_mod("x", True)
            b.get(quiet)
        self.assertEqual((b.tag, b.update_tag), ("v0.10.1", ""))
        self.assertIn(b"new", engine.program(b.engine_dir, NVFOREVER).read_bytes())
        self.assertEqual(b.clone.path.stat().st_ino, made, "an update leaves the clone alone")
        b.get(quiet, old[0])
        self.assertEqual(b.tag, "v0.10.0", "an older version can be picked")

    def test_first_choice_is_stable_then_nightly(self):
        nightly = make_release("nightly-20261223.1", "nightly")[0]
        with mock.patch.object(releases, "listing", lambda _p, c: [nightly] if c == "nightly" else []):
            self.assertEqual(Build(self.s).first_choice().tag, nightly.tag)

    def test_removing_it_leaves_the_original_as_it_was(self):
        self._mods()
        before = self.tree(self.game)
        b = self.get()
        shortcuts.add_menu_entry(NVFOREVER, quiet)
        (b.home / "saves").mkdir()
        (b.home / "saves/mine.nvfsave").write_text("x")
        with mock.patch.object(engine, "running", lambda _p: True), self.assertRaisesRegex(RuntimeError, "running"):
            b.remove(quiet)
        where = b.clone.path
        b.remove(quiet)
        self.assertFalse(where.exists())
        self.assertFalse(b.engine_dir.exists())
        self.assertFalse(b.installed)
        self.assertFalse(shortcuts.has_menu_entry(NVFOREVER))
        self.assertEqual(self.tree(self.game), before)
        self.assertEqual([m.id for m in self.s.library.mods], ["Retexture", "Patch", "Later", "Tick Fix", "Menus"])
        self.assertTrue((b.home / "saves/mine.nvfsave").is_file(), "saves stay unless asked")
        again = self.get()
        self.assertTrue((again.home / "saves/mine.nvfsave").is_file())
        again.remove(quiet, delete_saves=True)
        self.assertFalse(again.dir.exists())

    def test_says_what_becomes_of_old_saves(self):
        b = self.get()
        self.assertIn("No saves", b.old_saves)
        saves = self.s.folders.my_games / "Saves"
        saves.mkdir()
        for n in ("Save 1.fos", "Save 2.FOS", "Save 2.nvse"):
            (saves / n).write_text("x")
        self.assertIn("has 2 saves. NVForever's Load page can import them", b.old_saves)
        b.project = F3FOREVER
        self.assertIn("cannot read", b.old_saves)

    def test_a_note_can_be_about_the_forever_build_only(self):
        patch = ["Fallout3.esm", "Unofficial Fallout 3 Patch.esm"]
        found = [plugins.Plugin(n, self.game / n, True) for n in patch]
        self.assertEqual(known_mods.check(FALLOUT3, self.game, found, patch), [])
        self.assertIn("Command Extender", known_mods.check(FALLOUT3, self.game, found, patch, forever=True)[0])
        self.assertEqual(known_mods.check(FALLOUT3, self.game, found, patch[:1], forever=True), [])

    def test_command_line(self):
        self._mods()
        self.get()
        out = io.StringIO()
        with mock.patch("sys.stdout", out), mock.patch.object(releases, "listing", lambda _p, _c: []):
            where = ["-t", "fnv", "-g", str(self.game)]
            cli.main(["forever", "off", "Patch", *where])
            cli.main(["forever", "network", "on", *where])
            cli.main(["forever", "versions", *where])
        text = out.getvalue()
        self.assertIn("NVForever 0.10.1 (stable)", text)
        self.assertIn("[ ] Patch", text)
        self.assertIn("network  on", text)
        with self.assertRaisesRegex(SystemExit, "only a DLL"), mock.patch("sys.stdout", out):
            cli.main(["forever", "on", "Tick Fix", *where])

    def test_shortcuts(self):
        with mock.patch.dict(os.environ, {"APPIMAGE": "/apps/FLM Manager.AppImage"}):
            option = shortcuts.steam_option(F3FOREVER)
            shortcuts.add_menu_entry(F3FOREVER, quiet)
        self.assertEqual(option, '"/apps/FLM Manager.AppImage" --cli play -t fo3 -b forever --wait -- %command%')
        entry = (self.root / "xdg/applications/flm-f3forever.desktop").read_text()
        self.assertIn('Exec="/apps/FLM Manager.AppImage" --cli play -t fo3 -b forever\n', entry)
        # What Steam puts in place of %command% is taken and ignored
        a = cli._parser().parse_args(["play", "-t", "fo3", "-b", "forever", "--wait", "--", "proton", "waitforexitandrun", "Fallout3.exe", "-x"])
        self.assertEqual((a.build, a.wait), ("forever", True))


class ControllerTest(unittest.TestCase):
    # The line SDL's database has for an 8BitDo controller on the kernel's Xbox driver, apart from its id and name
    KNOWN = ("a:b0,b:b1,back:b6,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,dpup:h0.1,guide:b8,leftshoulder:b4,leftstick:b9,lefttrigger:a2,leftx:a0,"
             "lefty:a1,rightshoulder:b5,rightstick:b10,righttrigger:a5,rightx:a3,righty:a4,start:b7,x:b2,y:b3,platform:Linux,")
    ID = "03000000c82d00002720000014010000"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "class"

    def plug_in(self, event: str, name: str, driver: str = "xpad", key: str = "7cdb000000000000 0 0 0 0", axes: str = "3003f") -> None:
        """A device as sysfs shows it."""
        port = self.root / "devices" / event
        device = port / "input"
        for rel, text in (("id/bustype", "0003"), ("id/vendor", "2dc8"), ("id/product", "2027"), ("id/version", "0114"), ("name", name),
                          ("capabilities/key", key), ("capabilities/abs", axes)):
            (device / rel).parent.mkdir(parents=True, exist_ok=True)
            (device / rel).write_text(text + "\n")
        (self.root / "drivers" / driver).mkdir(parents=True, exist_ok=True)
        (port / "driver").symlink_to(self.root / "drivers" / driver)
        (device / "device").symlink_to(port)
        (self.inputs / event).mkdir(parents=True)
        (self.inputs / event / "device").symlink_to(device)

    def test_an_xbox_pad_gets_the_layout_the_database_has(self):
        self.plug_in("event22", "Generic X-Box pad")
        env, names = controllers.add_to({"LANG": "C"}, self.root, self.inputs)
        self.assertEqual((names, env["LANG"]), (["Generic X-Box pad"], "C"))
        guid, name, *rest = env["SDL_GAMECONTROLLERCONFIG"].split(",")
        self.assertEqual((guid, name), (self.ID, "Generic X-Box pad"))
        self.assertEqual(sorted(rest), sorted(self.KNOWN.split(",")))

    def test_leaves_the_rest_alone(self):
        self.plug_in("event4", "A keyboard", "hid-generic")
        self.plug_in("event5", "A pad on another driver", "playstation")
        self.plug_in("event6", "A dance mat", key="f000000000000 0 0 0 0", axes="0")
        self.assertEqual(controllers.add_to({}, self.root, self.inputs), ({}, []))
        self.assertEqual(controllers.add_to({}, self.root, self.root / "none"), ({}, []))

    def test_your_own_layout_wins(self):
        self.plug_in("event22", "Generic X-Box pad")
        mine = {"SDL_GAMECONTROLLERCONFIG": f"{self.ID},Mine,a:b1,platform:Linux,"}
        self.assertEqual(controllers.add_to(mine, self.root, self.inputs), (mine, []))
        other = {"SDL_GAMECONTROLLERCONFIG": "0300,Other,a:b1,platform:Linux,"}
        self.assertTrue(controllers.add_to(other, self.root, self.inputs)[0]["SDL_GAMECONTROLLERCONFIG"].startswith("0300,Other,"))
        (self.root / "gamecontrollerdb.txt").write_text(f"{self.ID},Mine,a:b1,platform:Linux,\n")
        self.assertEqual(controllers.add_to({}, self.root, self.inputs), ({}, []))


def sandbox_works() -> bool:
    tool = sandbox.bwrap()
    return bool(tool) and subprocess.run([tool, "--ro-bind", "/", "/", "--unshare-all", "true"], capture_output=True).returncode == 0


@unittest.skipUnless(sandbox_works() or os.environ.get("FLM_REQUIRE_SANDBOX") == "1", "bubblewrap is missing or not allowed here")
class SandboxTest(Base):
    def run_inside(self, b: Build, script: str, env: dict[str, str] | None = None) -> dict[str, str]:
        """Runs a shell script in the build's sandbox and returns its key=value lines."""
        r = subprocess.run(b.command(["/bin/sh", "-c", script], env), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return dict(ln.split("=", 1) for ln in r.stdout.splitlines() if "=" in ln)

    def test_what_it_can_and_cannot_do(self):
        self.add("Retexture", {"textures/a.dds": b"t"})
        (self.s.folders.my_games / "Saves").mkdir()
        (self.s.folders.my_games / "Saves/old.fos").write_text("save")
        b = self.get()
        secret = self.root / "secret.txt"
        secret.write_text("key")
        env = {"HOME": str(Path.home()), "LANG": "en_US.UTF-8", "API_TOKEN": "hunter2", "MANGOHUD": "1"}
        self.assertEqual(self.run_inside(b, "printf 'plain=%s\\n' \"$NO_COLOR\"", env)["plain"], "1")
        script = f"""
            try() {{ if "$@" >/dev/null 2>&1; then printf yes; else printf no; fi; }}
            printf 'secret=%s\\n' "$(try cat '{secret}')"
            printf 'real_home=%s\\n' "$(try ls '{Path.home()}')"
            printf 'token=%s\\n' "$API_TOKEN"
            printf 'hud=%s\\n' "$MANGOHUD"
            printf 'reports=%s\\n' "$NVF_REPORTS"
            printf 'home=%s\\n' "$NVFOREVER_HOME"
            printf 'interfaces=%s\\n' "$(tail -n +3 /proc/net/dev | wc -l | tr -d ' ')"
            printf 'write_game=%s\\n' "$(try touch /forever/game/x)"
            printf 'write_engine=%s\\n' "$(try touch /forever/engine/x)"
            printf 'write_mods=%s\\n' "$(try touch /forever/instance/mods/x)"
            printf 'write_saves=%s\\n' "$(try touch '{sandbox.OLD_SAVES}/x')"
            printf 'write_home=%s\\n' "$(try touch /forever/home/x)"
            printf 'mod=%s\\n' "$(cat /forever/instance/mods/Retexture/textures/a.dds)"
            printf 'old_save=%s\\n' "$(cat '{sandbox.OLD_SAVES}/old.fos')"
            printf 'master=%s\\n' "$(try ls /forever/game/Data/FalloutNV.esm)"
            printf 'machine_id=%s\\n' "$(cat /etc/machine-id 2>/dev/null)"
            printf 'bus=%s\\n' "$DBUS_SESSION_BUS_ADDRESS"
        """
        got = self.run_inside(b, script, env)
        self.assertEqual({k: got[k] for k in ("secret", "token", "hud", "reports", "home", "interfaces", "bus")},
                         {"secret": "no", "token": "", "hud": "1", "reports": "0", "home": "/forever/home", "interfaces": "1", "bus": ""})
        if str(Path.home()) != "/":
            self.assertEqual(got["real_home"], "no")
        self.assertEqual([got[k] for k in ("write_game", "write_engine", "write_mods", "write_saves", "write_home")], ["no", "no", "no", "no", "yes"])
        self.assertEqual((got["mod"], got["old_save"], got["master"]), ("t", "save", "yes"))
        if Path("/etc/machine-id").exists():
            self.assertEqual(got["machine_id"], (b.dir / "machine-id").read_text().strip())

    def test_network_only_when_turned_on(self):
        b = self.get()
        self.assertNotIn("--share-net", b.command())
        b.set_network(True)
        self.assertIn("--share-net", b.command())

    def test_play_starts_it_with_the_lists(self):
        b = self.get()
        self.assertEqual(b.play(quiet, wait=True), 0)
        self.assertEqual((self.s.library.dir / "logs/nvforever.log").read_text().strip(),
                         "engine --mo2 /forever/instance --profile FLM-Manager")

    def test_a_failed_start_says_why(self):
        b = self.get(make_release("v0.10.1", body=b"#!/bin/sh\necho no worldspace >&2\nexit 3\n"))
        with self.assertRaisesRegex(RuntimeError, "code 3(.|\n)*no worldspace"):
            b.play(quiet)


class CheckTest(unittest.TestCase):
    def test_says_what_is_missing(self):
        with mock.patch.object(sandbox, "glibc", lambda: (2, 38)):
            self.assertIn("glibc 2.39", sandbox.check())
        with mock.patch.object(sandbox, "glibc", lambda: (2, 41)), mock.patch.object(sandbox, "bwrap", lambda: None):
            self.assertIn("bubblewrap is not installed", sandbox.check())


if __name__ == "__main__":
    unittest.main()
