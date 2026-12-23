"""The command line: everything the app does, without the window.

    flm-manager find                     every copy of both games
    flm-manager status
    flm-manager setup   [--steps ini_fixes,fose,...] [--archive STEP=FILE ...]
    flm-manager undo STEP
    flm-manager play [-b forever] [--wait]
    flm-manager forever [ACTION]         NVForever or F3Forever beside the original; see below
    flm-manager mod-folder [PATH]        show or set the folder your downloaded mod archives are kept in
    flm-manager available                what is in that folder, and whether it is installed
    flm-manager recommended [--install]  the mods worth adding, and install the ones in your mod folder
    flm-manager install ARCHIVE_OR_FOLDER [--name NAME] [--disabled]
    flm-manager list
    flm-manager updates                  newer files on Nexus for installed mods
    flm-manager enable|disable|remove MOD_ID
    flm-manager deploy | purge
    flm-manager plugins [--sort]
    flm-manager config  [KEY=VALUE ...]  show or change FOV, display, mouse and startup settings
    flm-manager prefix  [PATH | --clear] show or set the Wine prefix by hand
    flm-manager nxm URL
    flm-manager register-nxm

    flm-manager forever                  what is installed, and which mods it uses
    flm-manager forever get [VERSION]    install it, or update it to the newest version (or the one named)
    flm-manager forever versions [stable|nightly]
    flm-manager forever on|off MOD_ID    a mod in this build only
    flm-manager forever clone            clone the game again, after a setup step changed the original
    flm-manager forever network [on|off] off unless you turn it on, for co-op
    flm-manager forever shortcut         an entry in your application menu
    flm-manager forever remove [--delete-saves]

Every command but find and register-nxm works on one game: Fallout 3 unless
you add "-t fnv" for New Vegas. "-g GAME_FOLDER" picks a copy, and by itself
is enough to say which game.

From the AppImage: ./FLM-Manager-x86_64.AppImage --cli status -t fnv
From source:       cd manager && python3 -m flm_manager --cli status -t fnv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from flm_manager import (
    components, finder, game_config, games, known_mods, launch, mod_folder, nexus, plugins, recommended, updates,
)
from flm_manager.forever import holds, releases, shortcuts
from flm_manager.forever.build import Build
from flm_manager.games import FALLOUT3, GAMES, Game
from flm_manager.mod_install import install_archive
from flm_manager.session import Session
from flm_manager.settings import Settings


def _fail(message: str) -> None:
    sys.exit(f"error: {message}")


def _game(a: argparse.Namespace) -> Game:
    if a.title:
        return games.by_key(a.title)
    if a.game:
        found = games.in_folder(Path(a.game).expanduser())
        if found:
            return found
    return FALLOUT3


def _pick(game: Game, folder: str | None, settings: Settings) -> Session:
    if folder:
        inst = finder.from_folder(game, Path(folder).expanduser())
        if not inst:
            _fail(f"{folder} does not hold {game.exe} and a Data folder")
    else:
        last_opened = settings.of(game.key).last_install
        found = finder.find_with(game, last_opened)
        last = [i for i in found if str(i.game) == last_opened]
        if last:
            inst = last[0]
        elif len(found) == 1:
            inst = found[0]
        elif not found:
            _fail(f"{game.title} was not found. Pass its folder with -g.")
        else:
            listing = "\n".join(f"  {i.game}  ({i.store_name})" for i in found)
            _fail(f"more than one copy found; pick one with -g:\n{listing}")
    return Session.open(game, inst, settings)


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="flm-manager", description="Fallout Linux Mods manager")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name)
        p.add_argument("-t", "--title", choices=[g.key for g in GAMES], help="which game (default: fo3)")
        p.add_argument("-g", "--game", help="the game's folder")
        return p

    sub.add_parser("find")
    sub.add_parser("register-nxm")
    for name in ("status", "list", "deploy", "purge", "available", "updates"):
        add(name)
    p = add("play")
    p.add_argument("-b", "--build", choices=("original", "forever"), default="original")
    p.add_argument("--wait", action="store_true", help="return when the game ends (the Forever build only)")
    p.add_argument("rest", nargs="*", help=argparse.SUPPRESS)      # Steam's %command%, not needed
    p = add("forever")
    p.add_argument("action", nargs="?", default="status",
                   choices=("status", "get", "versions", "on", "off", "clone", "network", "shortcut", "remove"))
    p.add_argument("value", nargs="?")
    p.add_argument("--delete-saves", action="store_true", help="with remove: also its saves and settings")
    p = add("setup")
    p.add_argument("--steps", help="comma separated; default: every step on by default")
    p.add_argument("--archive", action="append", default=[], metavar="STEP=FILE", help="a step's download, when it is not in your mod folder")
    # The names from before New Vegas, still taken
    p.add_argument("--patcher", help=argparse.SUPPRESS)
    p.add_argument("--fose", help=argparse.SUPPRESS)
    p.add_argument("--esm-patcher", help=argparse.SUPPRESS)
    add("undo").add_argument("step")
    p = add("recommended")
    p.add_argument("--install", action="store_true", help="install the ones found in your mod folder")
    p = add("install")
    p.add_argument("archive")
    p.add_argument("--name")
    p.add_argument("--disabled", action="store_true")
    for name in ("enable", "disable", "remove"):
        add(name).add_argument("mod")
    add("plugins").add_argument("--sort", action="store_true")
    add("nxm").add_argument("url")
    add("mod-folder").add_argument("path", nargs="?")
    p = add("prefix")
    p.add_argument("path", nargs="?")
    p.add_argument("--clear", action="store_true", help="go back to the prefix the store uses")
    add("config").add_argument("set", nargs="*", metavar="KEY=VALUE", help="e.g. world_fov=90 skip_intro=on")
    return ap


def _status(s: Session) -> None:
    print(f"Prefix: {s.folders.drive_c or 'not found'}")
    for step in components.steps_for(s.game):
        st = step.status(s)
        mark = {True: "done", False: "todo", None: "?"}[st.done]
        print(f"  [{mark:4}] {step.key:20} {step.title}: {st.text}")
    found = plugins.scan(s.game_dir)
    active = s.active_plugins()
    for prob in plugins.check(plugins.current_order(found), active):
        print(f"  problem: {prob.plugin} {prob.text}")
    for note in known_mods.check(s.game, s.game_dir, found, active):
        print(f"  note: {note}")


def _setup(s: Session, a: argparse.Namespace) -> int:
    steps = components.steps_for(s.game)
    keys = [st.key for st in steps]
    wanted = a.steps.split(",") if a.steps else [st.key for st in steps if st.default]
    archives = {"anniversary_patcher": a.patcher, "fose": a.fose, "esm_patcher": a.esm_patcher}
    for item in a.archive:
        key, eq, file = item.partition("=")
        if not eq or key not in keys:
            _fail(f"--archive takes STEP=FILE, with a step of {s.game.title}: {', '.join(keys)}")
        archives[key] = file
    unknown = [k for k in wanted if k not in keys]
    if unknown:
        _fail(f"no step {', '.join(unknown)}; {s.game.title} has: {', '.join(keys)}")
    for step in steps:
        if step.key not in wanted:
            continue
        print(f"==> {step.title}")
        arc = Path(archives[step.key]).expanduser() if archives.get(step.key) else step.find_archive(s)
        if arc:
            print(f"Using {arc}")
        try:
            step.apply(s, print, arc)
        except Exception as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
    return 0


def _config(s: Session, items: list[str]) -> None:
    if items:
        values: dict[str, float | bool] = {}
        for item in items:
            key, _, text = item.partition("=")
            try:
                st = game_config.by_key(key.strip())
            except KeyError:
                _fail(f"no setting {key}; known: {', '.join(x.key for x in game_config.SETTINGS)}")
            text = text.strip().lower()
            if st.kind == "toggle":
                if text not in ("on", "off", "1", "0", "yes", "no", "true", "false"):
                    _fail(f"{key} takes on or off")
                values[st.key] = text in ("on", "1", "yes", "true")
            else:
                try:
                    values[st.key] = float(text)
                except ValueError:
                    _fail(f"{key} takes a number")
        try:
            game_config.write(s, values, print)
        except (RuntimeError, ValueError) as e:
            _fail(str(e))
    current = game_config.read(s)
    blocked = game_config.missing(s)
    for st in game_config.SETTINGS:
        v = current[st.key]
        shown = "?" if v is None else ("on" if v is True else "off" if v is False else f"{v:g}")
        note = f"  ({blocked[st.file]})" if st.file in blocked else ""
        print(f"  {st.key:16} {shown:6} {st.title}{note}")


def _find_release(b: Build, text: str) -> releases.Release:
    """A version as listed (0.10.1, v0.10.1, nightly-20261223.1), or the newest of a channel."""
    if text in releases.CHANNELS:
        found = b.newest(text)
        if not found:
            _fail(f"{b.title} has no {text} release right now")
        return found
    channel = releases.NIGHTLY if text.startswith("nightly") else releases.STABLE
    for r in releases.listing(b.project, channel):
        if text.lstrip("v") == r.tag.lstrip("v"):
            return r
    _fail(f"no {channel} version {text}; see: flm-manager --cli forever versions {channel} -t {b.s.game.key}")
    raise AssertionError


def _forever(s: Session, a: argparse.Namespace) -> None:
    b = Build(s)
    if a.action == "versions":
        channel = a.value or (b.channel if b.installed else releases.STABLE)
        if channel not in releases.CHANNELS:
            _fail("versions takes stable or nightly")
        for r in releases.listing(b.project, channel):
            print(f"  {'*' if r.tag == b.tag else ' '} {r.tag:22} {r.label}")
        return
    if a.action == "get":
        b.get(print, _find_release(b, a.value) if a.value else None)
        return
    if a.action == "remove":
        b.remove(print, a.delete_saves)
        return
    if a.action != "status" and not b.installed:
        _fail(f"{b.title} is not installed; get it with: flm-manager --cli forever get -t {s.game.key}")
    if a.action in ("on", "off"):
        mod = s.library.get(a.value or "")
        if not mod:
            _fail(f"no mod {a.value}; see: flm-manager --cli list -t {s.game.key}")
        if a.action == "on" and not holds.of(s.library.path(mod)).usable:
            _fail(f"{mod.name} is only a DLL, which {b.title} never loads")
        b.set_mod(mod.id, a.action == "on")
    elif a.action == "clone":
        b.clone_again(print)
        b.write_lists()
    elif a.action == "network":
        if a.value not in (None, "on", "off"):
            _fail("network takes on or off")
        if a.value:
            b.set_network(a.value == "on")
    elif a.action == "shortcut":
        shortcuts.add_menu_entry(b.project, print)
        print(f"To make Steam's Play button start it, set this as the game's launch option in Steam:\n{shortcuts.steam_option(b.project)}")
        return
    if not b.installed:
        print(f"{b.title}: not installed. Get it with: flm-manager --cli forever get -t {s.game.key}")
        return
    clone = b.clone
    assert clone
    try:
        b.look_for_update(lambda _m: None)
    except (OSError, ValueError) as e:
        print(f"  (could not ask GitHub for updates: {e})")
    print(f"{b.title} {releases.label(b.tag)} ({b.channel})" + (f", {releases.label(b.update_tag)} is out" if b.update_tag else ""))
    print(f"  clone    {clone.path}" + ("  (shares its space with the original)" if clone.shared else ""))
    if b.clone_is_stale():
        print("  note     the original's files changed since it was cloned; clone it again to bring that over")
    print(f"  network  {'on' if b.network else 'off'}")
    print(f"  saves    {b.home}")
    print(f"           {b.old_saves}")
    for m in s.library.mods:
        h = holds.of(s.library.path(m))
        print(f"  [{'x' if b.is_on(m) else ' '}] {m.id}  ({h.text}; {h.in_forever.lower()})")


def _nxm(s: Session, url: str) -> None:
    key = s.settings.nexus_api_key
    if not key:
        _fail("no Nexus API key yet. Set one in the app's settings first.")
    link = nexus.parse(url)
    path, info = nexus.download(key, link, s.library.downloads)
    print(f"Downloaded {path.name}")
    step = components.step_for_download(s.game, link.mod_id)
    if step:
        (s.library.downloads / f".nexus-{link.mod_id}").write_text(path.name)
        print(f"Ready for the setup step {step.key}")
        return
    mod = s.library.get(install_archive(s, path, None, True))
    if mod:
        mod.nexus_id, mod.file_id, mod.version = link.mod_id, link.file_id, str(info.get("version") or mod.version)
        s.library.save()
    s.deploy(print)


def _prefix(s: Session, a: argparse.Namespace) -> None:
    from flm_manager.prefix import drive_c_in
    folder = str(s.game_dir)
    if a.clear:
        s.settings.prefixes.pop(folder, None)
        s.settings.save()
    elif a.path:
        path = Path(a.path).expanduser().resolve()
        if not drive_c_in(path):
            _fail(f"{path} is not a Wine prefix: it holds no drive_c")
        s.settings.prefixes[folder] = str(path)
        s.settings.save()
    s = Session.open(s.game, finder.from_folder(s.game, s.game_dir) or s.install, s.settings)
    print(f"{s.folders.drive_c or 'not found'}" + ("  (set by hand)" if folder in s.settings.prefixes else ""))


def main(argv: list[str]) -> int:
    a = _parser().parse_args(argv)
    settings = Settings.load()

    if a.cmd == "find":
        for g in GAMES:
            for inst in finder.find(g):
                print(f"{g.title}: {inst.game}  ({inst.store_name})")
        return 0
    if a.cmd == "register-nxm":
        print(nexus.register_handler())
        return 0

    game = _game(a)
    if a.cmd == "nxm":
        try:
            game = games.by_nexus(nexus.parse(a.url).game) or game
        except nexus.NexusError as e:
            _fail(str(e))
    if a.cmd == "mod-folder":
        if a.path:
            folder = Path(a.path).expanduser().resolve()
            if not folder.is_dir():
                _fail(f"{folder} is not a folder")
            settings.of(game.key).mod_folder = str(folder)
            settings.save()
        print(f"{game.title}: {settings.mod_folder(game.key) or 'not set'}")
        return 0

    s = _pick(game, a.game, settings)
    print(f"{game.title}: {s.game_dir} ({s.install.store_name})")

    if a.cmd == "status":
        _status(s)
    elif a.cmd == "setup":
        return _setup(s, a)
    elif a.cmd == "undo":
        try:
            step = components.by_key(game, a.step)
        except KeyError:
            _fail(f"no step {a.step}; {game.title} has: {', '.join(st.key for st in components.steps_for(game))}")
        if not step.undo or not step.can_undo(s):
            _fail(f"nothing to undo for {step.title}")
        step.undo(s, print)
    elif a.cmd == "forever":
        try:
            _forever(s, a)
        except (RuntimeError, OSError) as e:
            _fail(str(e))
    elif a.cmd == "play":
        try:
            if a.build == "forever":
                Build(s).play(print, a.wait)
            else:
                launch.play(s.install, game, print)
        except RuntimeError as e:
            _fail(str(e))
    elif a.cmd == "install":
        install_archive(s, Path(a.archive).expanduser(), a.name, not a.disabled)
        s.deploy(print)
    elif a.cmd == "available":
        folder = settings.mod_folder(game.key)
        if not folder:
            _fail(f"no mod folder set; use: flm-manager --cli mod-folder -t {game.key} ~/path/to/your/mods")
        installed = {m.source for m in s.library.mods}
        for e in mod_folder.scan(folder):
            mark = "x" if e.path.name in installed else " "
            print(f"[{mark}] {e.path.name}{'/' if e.is_folder else ''}" + (f"  (Nexus {e.nexus_id})" if e.nexus_id else ""))
    elif a.cmd == "recommended":
        for rec in recommended.for_game(game.key):
            state = "installed" if rec.installed(s) else "in your mod folder" if rec.downloads(s) else rec.url(game.nexus_game)
            print(f"  {rec.title}: {state}")
        if a.install:
            for path in recommended.ready(s):
                install_archive(s, path, None, True)
            s.deploy(print)
    elif a.cmd == "updates":
        if not settings.nexus_api_key:
            _fail("no Nexus API key yet. Set one in the app's settings first.")
        updates.check(s.library, settings.nexus_api_key, game.nexus_game, print)
    elif a.cmd == "config":
        _config(s, a.set)
    elif a.cmd == "prefix":
        _prefix(s, a)
    elif a.cmd == "list":
        for i, m in enumerate(s.library.mods):
            print(f"{i:3} [{'x' if m.enabled else ' '}] {m.id}" + (f"  ({m.name})" if m.name != m.id else "")
                  + (f"  {m.version}" if m.version else ""))
    elif a.cmd in ("enable", "disable", "remove"):
        if not s.library.get(a.mod):
            _fail(f"no mod {a.mod}; see: flm-manager --cli list")
        if a.cmd == "remove":
            s.library.remove(a.mod)
        else:
            s.library.set_enabled(a.mod, a.cmd == "enable")
        s.deploy(print)
    elif a.cmd == "deploy":
        s.deploy(print)
    elif a.cmd == "purge":
        s.purge(print)
    elif a.cmd == "plugins":
        if a.sort:
            s.sync_plugins([], [], print)
        order = plugins.current_order(plugins.scan(s.game_dir))
        active = s.active_plugins()
        on = {x.lower() for x in active}
        for i, p in enumerate(order):
            print(f"{i:3} [{'x' if p.name.lower() in on else ' '}] {p.name}{'  (master)' if p.is_master else ''}")
        for prob in plugins.check(order, active):
            print(f"  problem: {prob.plugin} {prob.text}")
    elif a.cmd == "nxm":
        _nxm(s, a.url)
    return 0
