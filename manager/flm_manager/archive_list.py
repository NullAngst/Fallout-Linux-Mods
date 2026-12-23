"""SArchiveList in Fallout.ini: which of the game's own archives it loads, in order.

A DLC's or mod's archives load by themselves, by the plugin's name. The base
game's do not: only the ones named in this line load, so a new archive (the
invalidation one, or the second half of one that had to be split) has to be
added here or everything in it goes missing.
"""

from __future__ import annotations

from flm_manager.bethesda_ini import BethesdaIni

SECTION, KEY = "Archive", "SArchiveList"
# The engine reads an ini value into a 256-byte buffer; past that the list is cut off
MAX_LENGTH = 255


class TooLong(Exception):
    pass


def names(ini: BethesdaIni) -> list[str]:
    return [n.strip() for n in (ini.get(SECTION, KEY, "") or "").split(",") if n.strip()]


def has(ini: BethesdaIni, name: str) -> bool:
    return name.lower() in {n.lower() for n in names(ini)}


def write(ini: BethesdaIni, wanted: list[str]) -> bool:
    """Sets the list. Returns True when it changed. Raises TooLong rather than write one the game would cut."""
    text = ", ".join(wanted)
    if len(text) > MAX_LENGTH:
        raise TooLong(f"SArchiveList would be {len(text)} characters; the game reads only the first {MAX_LENGTH}")
    return ini.set(SECTION, KEY, text)


def put_first(ini: BethesdaIni, name: str) -> bool:
    current = names(ini)
    if current and current[0].lower() == name.lower():
        return False
    return write(ini, [name] + [n for n in current if n.lower() != name.lower()])


def add_after(ini: BethesdaIni, anchor: str, new: list[str]) -> bool:
    """Adds new names right after anchor (or at the end), leaving out ones already listed."""
    current = names(ini)
    have = {n.lower() for n in current}
    missing = [n for n in new if n.lower() not in have]
    if not missing:
        return False
    at = next((i + 1 for i, n in enumerate(current) if n.lower() == anchor.lower()), len(current))
    return write(ini, current[:at] + missing + current[at:])


def drop(ini: BethesdaIni, gone: list[str]) -> bool:
    low = {n.lower() for n in gone}
    current = names(ini)
    left = [n for n in current if n.lower() not in low]
    return write(ini, left) if len(left) != len(current) else False
