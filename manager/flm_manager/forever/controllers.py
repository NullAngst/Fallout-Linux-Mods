"""Tells the engines the button layout of Xbox-style controllers they do not know, which would have X and Y swapped.

The kernel's Xbox driver (xpad) reports the X button with a code that also
means "the top button", and Y with the one for "the left button". An Xbox
controller has them the other way round. The engines get this right for the
controllers in their database, and take the codes at their word for the rest.

SDL_GAMECONTROLLERCONFIG is the usual way to hand a game a layout, and both
engines read it. The layout made here is the one the database has for every
controller on this driver. Nothing is said about a controller that lacks a
part of it, or that you have given a layout of your own.
"""

from __future__ import annotations

from pathlib import Path

INPUTS = Path("/sys/class/input")
DRIVER = "xpad"
VARIABLE = "SDL_GAMECONTROLLERCONFIG"
OWN_FILE = "gamecontrollerdb.txt"      # read by the engines from their home folder

# linux/input-event-codes.h, by the name printed on the button
BUTTONS = {"a": 0x130, "b": 0x131, "x": 0x133, "y": 0x134, "leftshoulder": 0x136, "rightshoulder": 0x137, "back": 0x13a, "start": 0x13b,
           "guide": 0x13c, "leftstick": 0x13d, "rightstick": 0x13e}
AXES = {"leftx": 0, "lefty": 1, "lefttrigger": 2, "rightx": 3, "righty": 4, "righttrigger": 5}
HAT = (0x10, 0x11)
DPAD = "dpup:h0.1,dpright:h0.2,dpdown:h0.4,dpleft:h0.8"
MISC, MOUSE, JOYSTICK = 0x100, 0x110, 0x120


def _read(file: Path) -> str:
    try:
        return file.read_text(errors="replace").strip()
    except OSError:
        return ""


def _bits(text: str) -> list[int]:
    """The codes in one of sysfs's capability files: 64 bit words in hex, the highest first."""
    words = [int(w, 16) for w in reversed(text.split())]
    return [i * 64 + b for i, w in enumerate(words) for b in range(64) if w >> b & 1]


def _guid(device: Path) -> str:
    """SDL's name for a kind of controller: bus, vendor, product and version, each low byte first and padded."""
    parts = [int(_read(device / "id" / n) or "0", 16) for n in ("bustype", "vendor", "product", "version")]
    return "".join(p.to_bytes(4, "little").hex() for p in parts)


def _layout(device: Path) -> str:
    """The controller's line, or "" when it is not laid out like an Xbox one."""
    keys, axes = _bits(_read(device / "capabilities/key")), _bits(_read(device / "capabilities/abs"))
    # SDL numbers buttons in this order, and axes by their code
    numbered = [k for k in keys if MISC <= k < MOUSE] + [k for k in keys if k >= JOYSTICK]
    if not set(BUTTONS.values()) <= set(numbered) or not {*AXES.values(), *HAT} <= set(axes):
        return ""
    # Kept as the kernel has it: the engines pick Xbox or PlayStation button pictures by this name
    name = _read(device / "name").replace(",", " ") or "Xbox controller"
    parts = [f"{n}:b{numbered.index(code)}" for n, code in BUTTONS.items()] + [f"{n}:a{axes.index(code)}" for n, code in AXES.items()]
    return ",".join([_guid(device), name, *parts, DPAD, "platform:Linux", ""])


def layouts(known: str = "", inputs: Path = INPUTS) -> dict[str, str]:
    """{name: line} for the controllers plugged in now on the Xbox driver, apart from those known already has."""
    out = {}
    for event in sorted(inputs.glob("event*")):
        device = event / "device"
        try:
            driver = (device / "device/driver").resolve(strict=True).name
            line = _layout(device) if driver == DRIVER else ""
        except (OSError, ValueError):
            continue
        if line and line.split(",")[0] not in known.lower():
            out[line.split(",")[1]] = line
    return out


def add_to(env: dict[str, str], home: Path, inputs: Path = INPUTS) -> tuple[dict[str, str], list[str]]:
    """(env with the layouts added, the names of the controllers they are for)."""
    given = env.get(VARIABLE, "")
    found = layouts(given + _read(home / OWN_FILE), inputs)
    if not found:
        return env, []
    return {**env, VARIABLE: "\n".join(filter(None, [given, *found.values()]))}, list(found)
