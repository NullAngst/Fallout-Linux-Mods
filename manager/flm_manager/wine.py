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
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from flm_manager import prefix as prefix_mod
from flm_manager.appimage_env import clean_environment
from flm_manager.finder import Install
from flm_manager.games import Game


@dataclass
class Runner:
    name: str
    argv: list[str]          # the exe path is appended
    env: dict[str, str]


def _natural(name: str) -> list:
    """Sorts "Proton 10.0" after "Proton 9.0", which plain text does not."""
    return [(1, int(part), "") if part.isdigit() else (0, 0, part) for part in re.split(r"(\d+)", name.lower()) if part]


def _made_by(drive_c: Path | None) -> str:
    """The folder name of the Proton a prefix was made with ("Proton 9.0 (Beta)"), from Proton's own config_info."""
    if not drive_c:
        return ""
    try:
        text = (drive_c.parent.parent / "config_info").read_text(errors="replace")
    except OSError:
        return ""
    m = re.search(r"/([^/\n]+)/(?:files|dist)/", text)
    return m.group(1) if m else ""


def _proton_scripts(steam_root: Path, made_by: str = "") -> list[Path]:
    """Every Proton in this Steam, best last: the one the prefix was made with, else the newest by version.

    Running a prefix through an older Proton than its own can break it.
    """
    found = []
    for folder in (steam_root / "steamapps/common", steam_root / "compatibilitytools.d", Path.home() / ".steam/root/compatibilitytools.d"):
        try:
            for d in folder.iterdir():
                if (d / "proton").is_file() and "proton" in d.name.lower():
                    found.append(d / "proton")
        except OSError:
            continue
    def rank(p: Path):
        name = p.parent.name
        # Experimental and Hotfix carry no number to compare, and are not meant as a default
        return name == made_by, not any(w in name.lower() for w in ("experimental", "hotfix")), _natural(name)
    return sorted(found, key=rank)


def runners(inst: Install, game: Game, scratch: Path) -> list[Runner]:
    """Every way this system could run a Windows program for this install, best first."""
    out: list[Runner] = []
    base_env = clean_environment()

    if inst.store in ("steam", "steam-flatpak") and inst.steam_app:
        if shutil.which("protontricks-launch"):
            out.append(Runner("protontricks", ["protontricks-launch", "--appid", str(inst.steam_app)], base_env))
        if flatpak_installed(PROTONTRICKS_FLATPAK):
            out.append(Runner("protontricks (Flatpak)",
                              ["flatpak", "run", "--command=protontricks-launch", PROTONTRICKS_FLATPAK, "--appid", str(inst.steam_app)],
                              base_env))
        # Proton's own script runs on the host for both Steam builds
        if inst.steam_root:
            drive = prefix_mod.drive_c(inst)
            for script in reversed(_proton_scripts(inst.steam_root, _made_by(drive))):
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


PROTONTRICKS_FLATPAK = "com.github.Matoking.protontricks"
# Wine's own chatter: "0034:err:service:..." lines, crash dumps of Wine's
# helper processes, and the Steam runtime's notices. Kept in the full log,
# left out of the window.
NOISE = re.compile(
    r"^(\s*[0-9a-f]{4}:(err|fixme|warn|trace):|fixme:|err:|wine: |Proton: |fsync|esync|steam-runtime|pressure-vessel"
    r"|\s+(rip|rax|rsi|r8|r11|r14|eip|eax|esi):|\s*0x[0-9a-f]+[: ]|\s*=?>?\s*\d+ 0x[0-9a-f]+ in |\s*(PE-Wine|ELF)\s"
    r"|\s*Register dump|\s*Stack dump|\s*Backtrace|\s*Modules:|\s*Module\s+Address|\s*Threads:|\s*process\s+tid"
    r"|\s*System information|\s*(Wine build|Platform|Version|Host system|Host version):|\s*[0-9a-f]{8}(\s|$))",
    re.I)
FLATPAK_FIX = re.compile(r"flatpak override --user --filesystem=\S+ \S+")
# protontricks-launch printing this means the program's own path is outside
# what the Flatpak sandbox can see
CANT_SEE = "Could not translate the specified Unix filename"


def _library_root(path: Path) -> Path:
    """The Steam library holding path (the folder above steamapps), else path's folder."""
    for parent in path.parents:
        if parent.name.lower() == "steamapps":
            return parent.parent
    return path.parent


def flatpak_installed(app: str) -> bool:
    if not shutil.which("flatpak"):
        return False
    return subprocess.run(["flatpak", "info", app], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          env=clean_environment()).returncode == 0


def run(inst: Install, game: Game, exe: Path, scratch: Path, log, args: list[str] | None = None,
        done: Callable[[], bool] | None = None, log_file: Path | None = None) -> int:
    """Runs exe, trying each runner in turn. Returns the exit code of the last one tried.

    With done, a runner counts only when done() is true afterwards (a patcher
    that left the exe unpatched did not work, whatever its exit code), and the
    next runner is tried. Without it, the first runner that starts is the
    answer, so an installer the player cancels is not opened again.
    The full output, Wine's chatter included, goes to log_file.
    """
    tried: list[str] = []
    fixes: list[str] = []
    code = -1
    sink = open(log_file, "a", encoding="utf-8", errors="replace") if log_file else None
    try:
        for r in runners(inst, game, scratch):
            cmd = [*r.argv, str(exe), *(args or [])]
            log(f"Running {exe.name} with {r.name}")
            if sink:
                sink.write(f"\n===== {exe.name} with {r.name}: {shlex.join(cmd)}\n")
            try:
                proc = subprocess.Popen(cmd, cwd=str(exe.parent), env=r.env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            except OSError as e:
                tried.append(f"{r.name}: {e}")
                continue
            assert proc.stdout
            hidden = 0
            for line in proc.stdout:
                line = line.rstrip()
                if sink:
                    sink.write(line + "\n")
                found = FLATPAK_FIX.findall(line)
                if CANT_SEE in line and "Flatpak" in r.name:
                    found.append(f"flatpak override --user --filesystem={shlex.quote(str(_library_root(exe)))} {PROTONTRICKS_FLATPAK}")
                for fix in found:
                    if fix not in fixes:
                        fixes.append(fix)
                if not line.strip():
                    continue
                if NOISE.match(line) or "flatpak override" in line:
                    hidden += 1
                    continue
                log(f"  {line}")
            code = proc.wait()
            log(f"{exe.name} finished with code {code}" + (f" ({hidden} lines of Wine output left out; full output in {log_file})" if hidden and log_file else ""))
            if done is None or done():
                return code
            tried.append(f"{r.name}: exit code {code}, job not done")
            log(f"{r.name} did not get the job done; trying the next way")
    finally:
        if sink:
            sink.close()
    if not tried:
        raise RuntimeError("Nothing here can run Windows programs. Install protontricks, Wine, or run this through Bottles.")
    message = "None of the ways to run it worked. Tried: " + "; ".join(tried) + "."
    if fixes:
        message += ("\n\nprotontricks (Flatpak) cannot see your game library. Give it access with this command in a terminal, "
                    "then press Go again:\n\n" + "\n".join(fixes))
    raise RuntimeError(message)
