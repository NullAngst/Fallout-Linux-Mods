"""Runs a Forever engine locked in, with bubblewrap: the tool Flatpak and AppImageContain use, with AppImageContain's rules.

What the engine gets:

    /forever/engine      itself, read only
    /forever/game        its clone of the game, read only
    /forever/instance    the mod library and lists, read only
    /forever/home        its settings, saves and logs, the only place it can write
    your old saves       read only, where its Import looks for them
    the system's programs and libraries, the GPU, the screen, sound, controllers

What it does not get: the network (unless turned on, for co-op), your home
folder, other drives, D-Bus, your environment, other programs' processes, and
this computer's machine-id. On Wayland it gets no X11 either, since an X11
program can watch the keyboard of every other one; on an X11 desktop there
is no way around that.

There is no way to run it without the sandbox. When bubblewrap is missing or
the system forbids it, check() says so and nothing starts.
"""

from __future__ import annotations

import os
import pwd
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

from flm_manager.appimage_env import clean_environment
from flm_manager.forever.project import Project

GLIBC_NEEDED = (2, 39)
# Flatpak carries a copy under its own name on some systems
OTHER_BWRAP = ("/usr/libexec/flatpak-bwrap", "/usr/lib/flatpak-bwrap", "/usr/lib/flatpak/flatpak-bwrap")
HOME = "/home/player"
ENGINE, GAME, INSTANCE, DATA = "/forever/engine", "/forever/game", "/forever/instance", "/forever/home"
PATH = "/usr/local/bin:/usr/bin:/bin"
# Where both engines look for the original game's saves on Linux, under the home folder
OLD_SAVES = f"{HOME}/Documents/My Games/FalloutNV/Saves"

KEEP_ENV = ("LANG", "LANGUAGE", "TZ", "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "XCURSOR_THEME", "XCURSOR_SIZE", "DRI_PRIME")
# Settings people give games: language, SDL, and the Vulkan drivers' and MangoHud's own
KEEP_ENV_STARTS = ("LC_", "SDL_", "MANGOHUD", "MESA_", "RADV_", "AMD_", "VK_", "__GL", "__NV", "__VK")


@dataclass(frozen=True)
class Mounts:
    engine: Path
    game: Path
    instance: Path      # ModOrganizer.ini and the profile, with an empty mods folder to mount on
    mods: Path
    home: Path
    old_saves: Path | None = None


def bwrap() -> str | None:
    return shutil.which("bwrap") or next((p for p in OTHER_BWRAP if os.access(p, os.X_OK)), None)


def glibc() -> tuple[int, ...]:
    """The system's C library version, or () when it is not glibc."""
    try:
        name, _, version = (os.confstr("CS_GNU_LIBC_VERSION") or "").partition(" ")
        return tuple(int(n) for n in version.split(".")) if name == "glibc" else ()
    except (ValueError, OSError):
        return ()


def check() -> str | None:
    """Why a Forever engine cannot run here, or None when it can."""
    version = glibc()
    if version < GLIBC_NEEDED:
        have = "glibc " + ".".join(map(str, version)) if version else "another C library"
        return f"The Forever engines need glibc {'.'.join(map(str, GLIBC_NEEDED))} or newer, and this system has {have}."
    tool = bwrap()
    if not tool:
        return ("bubblewrap is not installed, and a Forever build only runs inside its sandbox. Install the package bubblewrap "
                "(sudo zypper install bubblewrap, or whichever your package manager is) and try again.")
    try:
        r = subprocess.run([tool, "--ro-bind", "/", "/", "--unshare-all", "true"], capture_output=True, text=True,
                           timeout=20, env=clean_environment())
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"bubblewrap did not run: {e}"
    if r.returncode:
        return ("bubblewrap is installed but this system does not let it make a sandbox, so the Forever build will not start: "
                + (r.stderr.strip() or f"code {r.returncode}"))
    return None


def _environment(env: dict[str, str]) -> list[str]:
    out = []
    for k in sorted(env):
        if k in KEEP_ENV or k.startswith(KEEP_ENV_STARTS):
            out += ["--setenv", k, env[k]]
    return out


def _system() -> list[str]:
    args = ["--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc"]
    for d in ("bin", "sbin", "lib", "lib32", "lib64", "libx32"):
        here = Path("/") / d
        if here.is_symlink():
            args += ["--symlink", os.readlink(here), str(here)]
        elif here.is_dir():
            args += ["--ro-bind", str(here), str(here)]
    return args


def _dns() -> list[str]:
    """/etc/resolv.conf is often a link into /run, which is empty inside."""
    conf = Path("/etc/resolv.conf")
    if not conf.is_symlink():
        return []
    target = os.path.normpath(os.path.join("/etc", os.readlink(conf)))
    return ["--ro-bind-try", target, target]


def _screen(env: dict[str, str], runtime: str) -> list[str]:
    name = env.get("WAYLAND_DISPLAY")
    if name:
        socket = name if name.startswith("/") else f"{runtime}/{name}"
        if Path(socket).is_socket():
            return ["--ro-bind", socket, f"{runtime}/wayland-0", "--setenv", "WAYLAND_DISPLAY", "wayland-0"]
    if not env.get("DISPLAY"):
        return []
    args = ["--setenv", "DISPLAY", env["DISPLAY"]]
    if Path("/tmp/.X11-unix").is_dir():
        args += ["--ro-bind", "/tmp/.X11-unix", "/tmp/.X11-unix"]
    auth = env.get("XAUTHORITY") or str(Path.home() / ".Xauthority")
    if Path(auth).is_file():
        args += ["--ro-bind", auth, f"{runtime}/Xauthority", "--setenv", "XAUTHORITY", f"{runtime}/Xauthority"]
    return args


def _devices(runtime: str) -> list[str]:
    args: list[str] = []
    if Path("/dev/dri").is_dir():
        args += ["--dev-bind", "/dev/dri", "/dev/dri"]
    for n in sorted(Path("/dev").glob("nvidia*")):
        args += ["--dev-bind", str(n), str(n)]
    # Either sound socket also lets a program record. With the network off, what it records goes nowhere.
    for socket in (f"{runtime}/pipewire-0", f"{runtime}/pulse/native"):
        if Path(socket).is_socket():
            args += ["--ro-bind", socket, socket]
    # Controllers. Users can open joysticks here, not keyboards.
    if Path("/dev/input").is_dir():
        args += ["--dev-bind", "/dev/input", "/dev/input"]
    for n in sorted(Path("/dev").glob("hidraw*")):
        args += ["--dev-bind", str(n), str(n)]
    return [*args, "--ro-bind-try", "/run/udev", "/run/udev"]


def machine_id(folder: Path) -> Path:
    """A machine-id of the build's own, so this computer's is not there to read."""
    file = folder / "machine-id"
    if not file.is_file() or file.is_symlink():
        file.unlink(missing_ok=True)
        file.write_text(uuid.uuid4().hex + "\n")
    return file


def command(project: Project, m: Mounts, identity: Path, network: bool, program: list[str],
            env: dict[str, str] | None = None) -> list[str]:
    """The bwrap command that runs program inside. env is the desktop's environment, of which little is passed on."""
    tool = bwrap()
    if not tool:
        raise RuntimeError(check() or "bubblewrap is not installed")
    env = clean_environment() if env is None else env
    runtime = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    user = pwd.getpwuid(os.getuid()).pw_name
    # --clearenv first: bwrap applies these in order
    args = [tool, "--clearenv", "--setenv", "HOME", HOME, "--setenv", "USER", user, "--setenv", "LOGNAME", user,
            "--setenv", "PATH", PATH, "--setenv", "XDG_RUNTIME_DIR", runtime, *_environment(env),
            "--setenv", project.home_env, DATA,
            # Their crash and usage reports: off, and not asked about
            "--setenv", "NVF_REPORTS", "0",
            # Its output goes to a file, where colour codes are only noise
            "--setenv", "NO_COLOR", "1",
            "--unshare-all", "--new-session"]
    if network:
        args.append("--share-net")
    args += _system()
    args += ["--ro-bind", "/sys", "/sys", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/dev/shm",
             "--tmpfs", "/tmp", "--tmpfs", "/run", "--dir", "/var", "--tmpfs", "/var/tmp",
             "--ro-bind-try", "/var/cache/fontconfig", "/var/cache/fontconfig",
             "--perms", "0700", "--dir", runtime, "--tmpfs", HOME,
             "--ro-bind", str(m.engine), ENGINE, "--ro-bind", str(m.game), GAME,
             "--ro-bind", str(m.instance), INSTANCE, "--ro-bind", str(m.mods), f"{INSTANCE}/mods",
             "--bind", str(m.home), DATA]
    if m.old_saves and m.old_saves.is_dir():
        args += ["--ro-bind", str(m.old_saves), OLD_SAVES]
    args += ["--dir", "/var/lib/dbus", "--ro-bind", str(identity), "/var/lib/dbus/machine-id"]
    if Path("/etc/machine-id").exists():
        args += ["--ro-bind", str(identity), "/etc/machine-id"]
    if network:
        args += _dns()
    args += _screen(env, runtime)
    args += _devices(runtime)
    return [*args, "--chdir", DATA, "--", *program]
