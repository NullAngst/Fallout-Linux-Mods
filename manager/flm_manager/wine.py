"""Runs a Windows program (a patcher or installer some mods ship) for an install.

The program runs with what already runs the game, so it sees the same files:

    Steam (native or Flatpak)  protontricks-launch, else that Steam's Proton
    Heroic                     the Wine or Proton build Heroic set for the game
    Lutris                     the prefix's Wine, through the system wine
    Bottles                    bottles-cli run
    anything else              the system wine, in a scratch prefix

The patchers Fallout mods ship only change files in the game folder, so the
prefix they run in matters little; what matters is that something can run
them. Each runner is tried in turn.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from flm_manager import prefix as prefix_mod
from flm_manager.appimage_env import clean_environment
from flm_manager.finder import Install
from flm_manager.games import Game


@dataclass
class Runner:
    name: str
    argv: list[str]          # the exe path is appended
    env: dict[str, str]


def _proton_scripts(steam_root: Path) -> list[Path]:
    found = []
    for folder in (steam_root / "steamapps/common", steam_root / "compatibilitytools.d", Path.home() / ".steam/root/compatibilitytools.d"):
        try:
            for d in folder.iterdir():
                if (d / "proton").is_file() and "proton" in d.name.lower():
                    found.append(d / "proton")
        except OSError:
            continue
    # Newest last by name: "Proton 9.0" > "Proton 8.0"; Experimental and GE sort high
    return sorted(found, key=lambda p: p.parent.name.lower())


def runners(inst: Install, game: Game, scratch: Path) -> list[Runner]:
    """Every way this system could run a Windows program for this install, best first."""
    out: list[Runner] = []
    base_env = clean_environment()

    if inst.store in ("steam", "steam-flatpak") and inst.steam_app:
        if shutil.which("protontricks-launch"):
            out.append(Runner("protontricks", ["protontricks-launch", "--appid", str(inst.steam_app)], base_env))
        if shutil.which("flatpak"):
            out.append(Runner("protontricks (Flatpak)",
                              ["flatpak", "run", "--command=protontricks-launch", "com.github.Matoking.protontricks", "--appid", str(inst.steam_app)],
                              base_env))
        if inst.store == "steam" and inst.steam_root:
            drive = prefix_mod.drive_c(inst)
            for script in reversed(_proton_scripts(inst.steam_root)):
                env = dict(base_env)
                env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = str(inst.steam_root)
                if drive:
                    env["STEAM_COMPAT_DATA_PATH"] = str(drive.parent.parent)
                out.append(Runner(script.parent.name, [str(script), "run"], env))
                break

    if inst.store in ("heroic", "heroic-flatpak"):
        settings = prefix_mod.heroic_settings(inst)
        version = settings.get("wineVersion") if isinstance(settings.get("wineVersion"), dict) else {}
        binary = version.get("bin") if isinstance(version, dict) else None
        prefix = settings.get("winePrefix")
        if isinstance(binary, str) and Path(binary).is_file() and isinstance(prefix, str):
            env = dict(base_env)
            if version.get("type") == "proton":
                env["STEAM_COMPAT_DATA_PATH"] = os.path.expanduser(prefix)
                env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = str(Path.home() / ".steam/steam")
                out.append(Runner(f"Heroic's {version.get('name', 'Proton')}", [binary, "run"], env))
            else:
                env["WINEPREFIX"] = os.path.expanduser(prefix)
                out.append(Runner(f"Heroic's {version.get('name', 'Wine')}", [binary], env))

    if inst.bottle:
        bottle_name = inst.bottle.name
        cli = ["bottles-cli"] if shutil.which("bottles-cli") else (
            ["flatpak", "run", "--command=bottles-cli", "com.usebottles.bottles"] if inst.store == "bottles-flatpak" and shutil.which("flatpak") else None)
        if cli:
            out.append(Runner("Bottles", [*cli, "run", "-b", bottle_name, "-e"], base_env))

    wine = shutil.which("wine")
    if wine:
        drive = prefix_mod.drive_c(inst)
        env = dict(base_env)
        if inst.store == "lutris" and drive:
            env["WINEPREFIX"] = str(drive.parent)
            out.append(Runner("system wine (Lutris prefix)", [wine], env))
        env = dict(base_env)
        scratch.mkdir(parents=True, exist_ok=True)
        env["WINEPREFIX"] = str(scratch)
        env.setdefault("WINEDEBUG", "-all")
        out.append(Runner("system wine (scratch prefix)", [wine], env))
    return out


def run(inst: Install, game: Game, exe: Path, scratch: Path, log, args: list[str] | None = None) -> int:
    """Runs exe with the first runner that starts it. Output goes to log. Returns its exit code."""
    tried = []
    for r in runners(inst, game, scratch):
        cmd = [*r.argv, str(exe), *(args or [])]
        log(f"Running {exe.name} with {r.name}")
        try:
            proc = subprocess.Popen(cmd, cwd=str(exe.parent), env=r.env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        except OSError as e:
            tried.append(f"{r.name}: {e}")
            continue
        assert proc.stdout
        for line in proc.stdout:
            line = line.rstrip()
            if line and not line.startswith(("fixme:", "err:", "wine: ", "Proton: ")):
                log(f"  {line}")
        code = proc.wait()
        log(f"{exe.name} finished with code {code}")
        return code
    raise RuntimeError("Nothing here can run Windows programs. Install protontricks, Wine, or run this through Bottles. "
                       + ("Tried: " + "; ".join(tried) if tried else ""))
