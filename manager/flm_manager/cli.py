"""The command line: everything the app does, without the window.

    flm-manager find
    flm-manager status  [-g GAME_FOLDER]
    flm-manager mod-folder [PATH]       show or set the folder your downloaded mod archives are kept in
    flm-manager available [-g GAME_FOLDER]   what is in that folder, and whether it is installed
    flm-manager setup   [-g GAME_FOLDER] [--steps ini_fixes,fose,...] [--patcher ARCHIVE] [--fose ARCHIVE] [--esm-patcher ARCHIVE]
    flm-manager install ARCHIVE_OR_FOLDER [-g GAME_FOLDER] [--name NAME] [--disabled]
    flm-manager list    [-g GAME_FOLDER]
    flm-manager enable|disable|remove MOD_ID [-g GAME_FOLDER]
    flm-manager deploy | purge [-g GAME_FOLDER]
    flm-manager plugins [-g GAME_FOLDER] [--sort]
    flm-manager nxm URL [-g GAME_FOLDER]
    flm-manager register-nxm
    flm-manager config  [-g GAME_FOLDER] [KEY=VALUE ...]   show or change FOV, display, mouse and startup settings

From the AppImage: ./FLM-Manager-x86_64.AppImage --cli status
From source:       cd manager && python3 -m flm_manager --cli status
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from flm_manager import components, finder, game_config, known_mods, mod_folder, nexus, plugins
from flm_manager.games import FALLOUT3, Game
from flm_manager.mod_install import install_archive
from flm_manager.session import Session
from flm_manager.settings import Settings


def _pick(game: Game, folder: str | None, settings: Settings) -> Session:
    if folder:
        inst = finder.from_folder(game, Path(folder).expanduser())
        if not inst:
            sys.exit(f"error: {folder} does not hold {game.exe} and a Data folder")
    else:
        found = finder.find(game)
        last = [i for i in found if str(i.game) == settings.last_install]
        if last:
            inst = last[0]
        elif len(found) == 1:
            inst = found[0]
        elif not found:
            sys.exit(f"error: {game.title} was not found. Pass its folder with -g.")
        else:
            listing = "\n".join(f"  {i.game}  ({i.store_name})" for i in found)
            sys.exit(f"error: more than one copy found; pick one with -g:\n{listing}")
    return Session.open(game, inst, settings)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="flm-manager", description="Fallout Linux Mods manager")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "list", "deploy", "purge"):
        p = sub.add_parser(name)
        p.add_argument("-g", "--game")
    sub.add_parser("find")
    p = sub.add_parser("setup")
    p.add_argument("-g", "--game")
    p.add_argument("--steps", help="comma separated; default: every step on by default")
    p.add_argument("--patcher", help="Fallout Anniversary Patcher archive")
    p.add_argument("--fose", help="FOSE archive")
    p.add_argument("--esm-patcher", help="ESM Patcher archive")
    p = sub.add_parser("install")
    p.add_argument("archive")
    p.add_argument("-g", "--game")
    p.add_argument("--name")
    p.add_argument("--disabled", action="store_true")
    for name in ("enable", "disable", "remove"):
        p = sub.add_parser(name)
        p.add_argument("mod")
        p.add_argument("-g", "--game")
    p = sub.add_parser("plugins")
    p.add_argument("-g", "--game")
    p.add_argument("--sort", action="store_true")
    p = sub.add_parser("nxm")
    p.add_argument("url")
    p.add_argument("-g", "--game")
    sub.add_parser("register-nxm")
    p = sub.add_parser("mod-folder")
    p.add_argument("path", nargs="?")
    p = sub.add_parser("available")
    p.add_argument("-g", "--game")
    p = sub.add_parser("config")
    p.add_argument("-g", "--game")
    p.add_argument("set", nargs="*", metavar="KEY=VALUE", help="e.g. world_fov=90 skip_intro=on")
    a = ap.parse_args(argv)

    settings = Settings.load()
    game = FALLOUT3

    if a.cmd == "find":
        for inst in finder.find(game):
            print(f"{inst.game}  ({inst.store_name})")
        return 0
    if a.cmd == "register-nxm":
        print(nexus.register_handler())
        return 0
    if a.cmd == "mod-folder":
        if a.path:
            folder = Path(a.path).expanduser().resolve()
            if not folder.is_dir():
                sys.exit(f"error: {folder} is not a folder")
            settings.mod_folders[game.key] = str(folder)
            settings.save()
        print(settings.mod_folder(game.key) or "not set")
        return 0

    s = _pick(game, getattr(a, "game", None), settings)
    print(f"{game.title}: {s.game_dir} ({s.install.store_name})")

    if a.cmd == "status":
        print(f"Prefix: {s.folders.drive_c or 'not found'}")
        for step in components.STEPS:
            st = step.status(s)
            mark = {True: "done", False: "todo", None: "?"}[st.done]
            print(f"  [{mark:4}] {step.title}: {st.text}")
        found = plugins.scan(s.game_dir)
        active = plugins.read_active(s.folders.plugins_txt)
        for prob in plugins.check(plugins.current_order(found), active):
            print(f"  problem: {prob.plugin} {prob.text}")
        for note in known_mods.check(s.game_dir, found, active):
            print(f"  note: {note}")
        return 0
    if a.cmd == "setup":
        wanted = a.steps.split(",") if a.steps else [st.key for st in components.STEPS if st.default]
        archives_for = {"anniversary_patcher": a.patcher, "fose": a.fose, "esm_patcher": a.esm_patcher}
        for step in components.STEPS:
            if step.key not in wanted:
                continue
            print(f"==> {step.title}")
            arc = Path(archives_for[step.key]).expanduser() if archives_for.get(step.key) else step.find_archive(s)
            if arc:
                print(f"Using {arc}")
            try:
                step.apply(s, print, arc)
            except Exception as e:
                print(f"error: {e}", file=sys.stderr)
                return 1
        return 0
    if a.cmd == "install":
        install_archive(s, Path(a.archive).expanduser(), a.name, not a.disabled)
        s.deploy(print)
        return 0
    if a.cmd == "available":
        folder = settings.mod_folder(game.key)
        if not folder:
            sys.exit("error: no mod folder set; use: flm-manager --cli mod-folder ~/path/to/your/mods")
        installed = {m.source for m in s.library.mods}
        for e in mod_folder.scan(folder):
            mark = "x" if e.path.name in installed else " "
            print(f"[{mark}] {e.path.name}{'/' if e.is_folder else ''}" + (f"  (Nexus {e.nexus_id})" if e.nexus_id else ""))
        return 0
    if a.cmd == "config":
        if a.set:
            values: dict[str, float | bool] = {}
            for item in a.set:
                key, _, text = item.partition("=")
                try:
                    st = game_config.by_key(key.strip())
                except KeyError:
                    sys.exit(f"error: no setting {key}; known: {', '.join(x.key for x in game_config.SETTINGS)}")
                text = text.strip().lower()
                if st.kind == "toggle":
                    if text not in ("on", "off", "1", "0", "yes", "no", "true", "false"):
                        sys.exit(f"error: {key} takes on or off")
                    values[st.key] = text in ("on", "1", "yes", "true")
                else:
                    try:
                        values[st.key] = float(text)
                    except ValueError:
                        sys.exit(f"error: {key} takes a number")
            try:
                game_config.write(s, values, print)
            except (RuntimeError, ValueError) as e:
                sys.exit(f"error: {e}")
        current = game_config.read(s)
        blocked = game_config.missing(s)
        for st in game_config.SETTINGS:
            v = current[st.key]
            shown = "?" if v is None else ("on" if v is True else "off" if v is False else f"{v:g}")
            note = f"  ({blocked[st.file]})" if st.file in blocked else ""
            print(f"  {st.key:16} {shown:6} {st.title}{note}")
        return 0
    if a.cmd == "list":
        for i, m in enumerate(s.library.mods):
            print(f"{i:3} [{'x' if m.enabled else ' '}] {m.id}" + (f"  ({m.name})" if m.name != m.id else ""))
        return 0
    if a.cmd in ("enable", "disable"):
        s.library.set_enabled(a.mod, a.cmd == "enable")
        s.deploy(print)
        return 0
    if a.cmd == "remove":
        s.library.remove(a.mod)
        s.deploy(print)
        return 0
    if a.cmd == "deploy":
        s.deploy(print)
        return 0
    if a.cmd == "purge":
        s.purge(print)
        return 0
    if a.cmd == "plugins":
        found = plugins.scan(s.game_dir)
        if a.sort:
            s.sync_plugins([], [], print)
        order = plugins.current_order(found)
        active = {x.lower() for x in plugins.read_active(s.folders.plugins_txt)}
        for i, p in enumerate(order):
            print(f"{i:3} [{'x' if p.name.lower() in active else ' '}] {p.name}{'  (master)' if p.is_master else ''}")
        for prob in plugins.check(order, list(active)):
            print(f"  problem: {prob.plugin} {prob.text}")
        return 0
    if a.cmd == "nxm":
        if not settings.nexus_api_key:
            sys.exit("error: no Nexus API key yet. Set one in the app's settings first.")
        link = nexus.parse(a.url)
        path, info = nexus.download(settings.nexus_api_key, link, s.library.downloads)
        print(f"Downloaded {path.name}")
        mod_id = install_archive(s, path, None, True)
        mod = s.library.get(mod_id)
        if mod:
            mod.nexus_id, mod.file_id, mod.version = link.mod_id, link.file_id, str(info.get("version") or "")
            s.library.save()
        s.deploy(print)
        return 0
    return 1
