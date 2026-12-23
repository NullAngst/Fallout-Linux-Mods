"""Everyday game settings that live in the game's own ini files: FOV, display, mouse, intro videos.

Both games read these from Fallout.ini and FalloutPrefs.ini in their folder
under Documents/My Games inside the prefix. The old Windows launchers only
cover some of them, and run badly under Proton, so they are set here.

New Vegas can have a third file: JIP LN NVSE reads FalloutCustom.ini, and its
lines win over the other two. A setting found there is shown from there and
changed there as well, so what this page says is what the game uses.

Values the player has not set come from the game's Fallout_default.ini, the
file the game builds Fallout.ini from, so "Game defaults" means this copy's
own defaults rather than numbers written down here. FalloutPrefs.ini has no
such file; its settings fall back to the values below.

The game writes its settings back when it exits (fo3_linux's fast exit does
the same), so edits made while it runs are lost. Saving refuses while the
game is running.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from flm_manager import ini_fixes
from flm_manager.bethesda_ini import BethesdaIni
from flm_manager.games import Game, find_ci
from flm_manager.session import Session

INI = "ini"      # Fallout.ini
PREFS = "prefs"  # FalloutPrefs.ini
CUSTOM = "custom"  # FalloutCustom.ini


@dataclass(frozen=True)
class Setting:
    key: str                              # name on the command line
    group: str
    title: str
    help: str
    file: str                             # INI or PREFS
    lines: tuple[tuple[str, str], ...]    # (section, key) pairs it writes
    kind: str = "number"                  # "number" or "toggle"
    fallback: str | None = None           # value when neither the file nor the default ini has it
    minimum: float = 0
    maximum: float = 0
    integer: bool = False                 # number: whole numbers only
    on: tuple[str, ...] = ("1",)          # toggle: values written for on, one per line
    off: tuple[str, ...] | None = ("0",)  # toggle: values for off; None = the game's defaults
    help_for: tuple[tuple[str, str], ...] = ()  # (game key, text) where one game needs other words

    def help_text(self, game: Game) -> str:
        return dict(self.help_for).get(game.key, self.help)


SETTINGS: tuple[Setting, ...] = (
    Setting("world_fov", "Field of view", "World FOV",
            "How much of the world you see, first and third person. The game's own is 75; around 90 suits a 16:9 screen.",
            INI, (("Display", "fDefaultWorldFOV"),), fallback="75", minimum=50, maximum=120),
    Setting("arms_fov", "Field of view", "Arms and weapon FOV",
            "How your arms and weapon are drawn in first person. Raise it along with the world FOV if a big weapon clips at the screen edge.",
            INI, (("Display", "fDefault1stPersonFOV"),), fallback="55", minimum=30, maximum=110),
    Setting("pipboy_fov", "Field of view", "Pip-Boy FOV",
            "How close the Pip-Boy sits when you raise it. Lower brings it closer, so its screen is bigger.",
            INI, (("Display", "fPipboy1stPersonFOV"),), fallback="47", minimum=20, maximum=90),
    Setting("width", "Display", "Width",
            "Screen width in pixels.", PREFS, (("Display", "iSize W"),), minimum=640, maximum=7680, integer=True),
    Setting("height", "Display", "Height",
            "Screen height in pixels.", PREFS, (("Display", "iSize H"),), minimum=480, maximum=4320, integer=True),
    Setting("fullscreen", "Display", "Full screen",
            "Off runs it in a window, the size above.", PREFS, (("Display", "bFull Screen"),), kind="toggle", fallback="1"),
    Setting("vsync", "Display", "V-sync",
            "Off lets the frame cap from the Setup page set the pace. The game's physics break above 60 FPS, so keep a cap if you turn this off.",
            PREFS, (("Display", "iPresentInterval"),), kind="toggle", fallback="1",
            help_for=(("fnv", "Off lets the frame cap from the Setup page set the pace. The game's physics break above 60 FPS unless "
                              "New Vegas Tick Fix is installed, so keep a cap if you turn this off."),)),
    Setting("mouse_accel_off", "Mouse", "Turn off mouse acceleration",
            "Mouse movement maps straight to camera movement, the same at any speed.",
            INI, (("Controls", "fForegroundMouseAccelBase"), ("Controls", "fForegroundMouseAccelTop"),
                  ("Controls", "fForegroundMouseBase"), ("Controls", "fForegroundMouseMult")),
            kind="toggle", on=("0", "0", "0", "0"), off=None),
    Setting("skip_intro", "Startup", "Skip the logo videos at start",
            "Goes straight to the main menu. The intro of a new game still plays.",
            INI, (("General", "SIntroSequence"), ("General", "SMainMenuMovieIntro")),
            kind="toggle", on=("", ""), off=None),
)

GROUPS: tuple[str, ...] = tuple(dict.fromkeys(st.group for st in SETTINGS))


def by_key(key: str) -> Setting:
    for st in SETTINGS:
        if st.key == key:
            return st
    raise KeyError(key)


# -- files --

def ini_file(s: Session) -> Path | None:
    return ini_fixes.ini_path(s.folders.my_games, s.game) if s.folders.my_games else None


def prefs_file(s: Session) -> Path | None:
    if not s.folders.my_games:
        return None
    return find_ci(s.folders.my_games, s.game.prefs_name) or s.folders.my_games / s.game.prefs_name


def _default_ini(s: Session) -> BethesdaIni:
    path = find_ci(s.game_dir, s.game.default_ini)
    return BethesdaIni(path) if path else BethesdaIni(Path("/nonexistent"))


def custom_file(s: Session) -> Path | None:
    """The ini whose lines win over the others, when this game has one and it exists."""
    if not s.game.custom_ini or not s.folders.my_games:
        return None
    return find_ci(s.folders.my_games, s.game.custom_ini)


def _path(s: Session, which: str) -> Path | None:
    return ini_file(s) if which == INI else prefs_file(s)


def missing(s: Session) -> dict[str, str]:
    """Files that cannot be edited yet, with why: {INI or PREFS: reason}."""
    out = {}
    if not s.folders.my_games:
        out[INI] = out[PREFS] = "the game's prefix was not found"
        return out
    ini = ini_file(s)
    if not (ini and ini.is_file()) and not find_ci(s.game_dir, s.game.default_ini):
        out[INI] = f"{s.game.ini_name} does not exist yet; start the game once"
    prefs = prefs_file(s)
    if not (prefs and prefs.is_file()):
        out[PREFS] = f"{s.game.prefs_name} does not exist yet; start the game once"
    return out


def game_running(game: Game, proc: Path = Path("/proc")) -> bool:
    """Whether the game, its script extender loader or its launcher (which writes the same files) is running, from /proc."""
    names = {game.exe.lower(), game.se_loader.lower(), game.launcher.lower()}
    try:
        entries = list(proc.iterdir())
    except OSError:
        return False
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        for arg in raw.split(b"\0"):
            tail = arg.decode(errors="replace").replace("\\", "/").rsplit("/", 1)[-1].lower()
            if tail in names:
                return True
    return False


# -- reading --

def _raw(s: Session, st: Setting, files: dict[str, BethesdaIni], defaults: BethesdaIni) -> list[str | None]:
    """The current value of each of the setting's lines: the file's, else the game's default, else None."""
    out = []
    for section, key in st.lines:
        value = files[CUSTOM].get(section, key)
        if value is None:
            value = files[st.file].get(section, key)
        if value is None and st.file == INI:
            value = defaults.get(section, key)
        out.append(value)
    return out


def _number(text: str | None, st: Setting) -> float | None:
    try:
        return float(text) if text not in (None, "") else None
    except ValueError:
        return None


def _open(s: Session) -> dict[str, BethesdaIni]:
    out = {}
    for which in (INI, PREFS):
        path = _path(s, which)
        out[which] = BethesdaIni(path) if path else BethesdaIni(Path("/nonexistent"))
    out[CUSTOM] = BethesdaIni(custom_file(s) or Path("/nonexistent"))
    return out


def read(s: Session) -> dict[str, float | bool | None]:
    """Current value of every setting: a number, True/False for toggles, None when unknown."""
    files, defaults = _open(s), _default_ini(s)
    out: dict[str, float | bool | None] = {}
    for st in SETTINGS:
        raw = _raw(s, st, files, defaults)
        if st.kind == "toggle":
            vals = [v if v is not None else st.fallback for v in raw]
            if all(v is None for v in vals):
                out[st.key] = None
            else:
                out[st.key] = all(_same(v, on) for v, on in zip(vals, st.on))
        else:
            out[st.key] = _number(raw[0] if raw[0] is not None else st.fallback, st)
    return out


def game_defaults(s: Session) -> dict[str, float | bool | None]:
    """What each setting is in this copy of the game before anyone changed it. None: no default to go back to."""
    defaults = _default_ini(s)
    out: dict[str, float | bool | None] = {}
    for st in SETTINGS:
        if st.file == INI:
            raw = [defaults.get(section, key) for section, key in st.lines]
        else:
            raw = [st.fallback]
        if st.kind == "toggle":
            if st.off is None:
                out[st.key] = all(_same(v or "", on) for v, on in zip(raw, st.on))
            else:
                out[st.key] = None if raw[0] is None else _same(raw[0], st.on[0])
        else:
            out[st.key] = _number(raw[0] if raw[0] is not None else st.fallback, st)
    return out


def _same(a: str | None, b: str) -> bool:
    if a is None:
        return False
    if a == b:
        return True
    try:
        return float(a) == float(b)
    except ValueError:
        return a.strip().lower() == b.strip().lower()


def _format(value: float, st: Setting) -> str:
    if st.integer:
        return str(int(round(value)))
    # Bethesda writes floats with four decimals
    return f"{value:.4f}"


# -- writing --

def write(s: Session, values: dict[str, float | bool], log) -> list[str]:
    """Writes the given settings. Returns what changed, as "file: section/key = value" lines.

    Raises RuntimeError while the game runs, ValueError for a value out of range.
    """
    if game_running(s.game):
        raise RuntimeError(f"{s.game.title} or its launcher is running. It writes its settings back when it exits, so close it first.")
    for key, value in values.items():
        st = by_key(key)
        if st.kind == "number" and not (st.minimum <= float(value) <= st.maximum):
            raise ValueError(f"{st.title} must be from {st.minimum:g} to {st.maximum:g}")
    blocked = missing(s)
    defaults = _default_ini(s)
    files: dict[str, BethesdaIni] = {}
    custom = BethesdaIni(custom_file(s) or Path("/nonexistent"))
    changes: list[str] = []
    for key, value in values.items():
        st = by_key(key)
        if st.file in blocked:
            log(f"{st.title}: not changed, {blocked[st.file]}")
            continue
        if st.file not in files:
            if st.file == INI:
                path, created = ini_fixes.ensure_ini(s.game_dir, s.folders.my_games, s.game)
                if created:
                    log(f"Created {path.name} from {s.game.default_ini}")
            else:
                path = prefs_file(s)
            files[st.file] = BethesdaIni(path)
        ini = files[st.file]
        if st.kind == "number":
            targets: list[str | None] = [_format(float(value), st)]
        elif value:
            targets = list(st.on)
        elif st.off is not None:
            targets = list(st.off)
        else:
            # Back to the game's own values; a line the default ini lacks is removed
            targets = [defaults.get(section, k) for section, k in st.lines]
        for (section, k), target in zip(st.lines, targets):
            if target is None:
                if ini.remove(section, k):
                    changes.append(f"{ini.path.name}: removed {section}/{k}")
            elif ini.set(section, k, target):
                changes.append(f"{ini.path.name}: {section}/{k}={target}")
            # A line in the winning file has to agree, or the change does nothing
            if custom.get(section, k) is not None:
                if target is None:
                    custom.remove(section, k)
                    changes.append(f"{custom.path.name}: removed {section}/{k}")
                elif custom.set(section, k, target):
                    changes.append(f"{custom.path.name}: {section}/{k}={target}")
    for ini in (*files.values(), custom):
        if any(c.startswith(ini.path.name + ":") for c in changes):
            ini_fixes.keep_original(ini.path, log)
            ini.save()
    for c in changes:
        log(c)
    if not changes:
        log("Game settings: nothing to change")
    return changes

