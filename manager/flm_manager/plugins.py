"""Plugins (.esm and .esp): their headers, which are active, and the load order.

Fallout 3 and New Vegas keep the active list in AppData/Local/<game>/plugins.txt
but take the load order from the files' modification times: every master
(ESM flag) first, then the rest, each group oldest first. So setting the
order means setting dates, which is what this does.

A plugin whose masters are missing or load after it crashes the game at the
main menu with no message, so check() finds those before the game does.
"""

from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from pathlib import Path

from flm_manager.games import Game, find_ci

ENCODING = "cp1252"
FLAG_MASTER = 0x1
# Fallout 3's own release date, used for both games; the first plugin gets this date and each
# later one a minute more, the way FOMM did it
ORDER_BASE = 1226534400
ORDER_STEP = 60


@dataclass
class Plugin:
    name: str
    path: Path
    is_master: bool
    masters: list[str] = field(default_factory=list)
    author: str = ""
    description: str = ""
    records: int = 0
    error: str = ""


def read_header(path: Path) -> Plugin:
    """The TES4 record at the top of a plugin: master flag, masters, author."""
    p = Plugin(path.name, path, path.suffix.lower() == ".esm")
    try:
        with open(path, "rb") as f:
            head = f.read(24)
            if len(head) < 24 or head[:4] != b"TES4":
                p.error = "not a plugin (no TES4 header)"
                return p
            size, flags = struct.unpack("<II", head[4:12])
            body = f.read(size)
    except OSError as e:
        p.error = str(e)
        return p
    p.is_master = bool(flags & FLAG_MASTER)
    i = 0
    while i + 6 <= len(body):
        tag = body[i:i + 4]
        (length,) = struct.unpack("<H", body[i + 4:i + 6])
        value = body[i + 6:i + 6 + length]
        i += 6 + length
        text = value.rstrip(b"\x00").decode(ENCODING, errors="replace")
        if tag == b"MAST":
            p.masters.append(text)
        elif tag == b"CNAM":
            p.author = text
        elif tag == b"SNAM":
            p.description = text
        elif tag == b"HEDR" and length >= 8:
            p.records = struct.unpack("<I", value[4:8])[0]
    return p


def data_dir(game_folder: Path) -> Path:
    return find_ci(game_folder, "Data") or game_folder / "Data"


def scan(game_folder: Path) -> list[Plugin]:
    data = data_dir(game_folder)
    try:
        files = [p for p in data.iterdir() if p.is_file() and p.suffix.lower() in (".esm", ".esp")]
    except OSError:
        return []
    return [read_header(p) for p in files]


def current_order(plugins: list[Plugin]) -> list[Plugin]:
    """The order the game will load them in: masters first, then by date, then by name."""
    def key(p: Plugin):
        try:
            mtime = p.path.stat().st_mtime
        except OSError:
            mtime = 0
        return (0 if p.is_master else 1, mtime, p.name.lower())
    return sorted(plugins, key=key)


def forced_active(game_folder: Path, game: Game) -> set[str]:
    """Lowercase names of plugins the game loads whatever plugins.txt says.

    Always the base game's master. In New Vegas also any plugin with a
    <plugin>.nam file beside it in Data; the DLCs ship with one.
    """
    base = {game.masters[0].lower()}
    if not game.nam_activates:
        return base
    try:
        stems = {p.stem.lower() for p in data_dir(game_folder).iterdir() if p.suffix.lower() == ".nam"}
    except OSError:
        return base
    return base | {stem + ext for stem in stems for ext in (".esm", ".esp")}


def read_active(plugins_txt: Path | None) -> list[str]:
    if not plugins_txt or not plugins_txt.is_file():
        return []
    out = []
    for line in plugins_txt.read_bytes().decode(ENCODING, errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def write_active(plugins_txt: Path, names: list[str]) -> None:
    plugins_txt.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(f"{n}\r\n" for n in names)
    plugins_txt.write_bytes(text.encode(ENCODING, errors="replace"))


def apply_order(order: list[Plugin]) -> None:
    """Sets the files' dates so the game loads them in this order. Masters still load first."""
    masters = [p for p in order if p.is_master]
    rest = [p for p in order if not p.is_master]
    for i, p in enumerate(masters + rest):
        t = ORDER_BASE + i * ORDER_STEP
        os.utime(p.path, (t, t))


def sort(order: list[Plugin], game: Game) -> list[Plugin]:
    """A safe order: the game's own masters in release order, then other masters, then the rest.

    Inside each group the current order is kept, except that a plugin moves
    after anything it lists as a master.
    """
    vanilla = {n.lower(): i for i, n in enumerate(game.masters)}
    base = sorted([p for p in order if p.name.lower() in vanilla], key=lambda p: vanilla[p.name.lower()])
    others = [p for p in order if p.name.lower() not in vanilla]
    result: list[Plugin] = list(base)
    placed = {p.name.lower() for p in result}
    for group in ([p for p in others if p.is_master], [p for p in others if not p.is_master]):
        pending = list(group)
        names_in_group = {p.name.lower() for p in group}
        while pending:
            progressed = False
            for p in list(pending):
                needs = [m.lower() for m in p.masters if m.lower() in names_in_group]
                if all(m in placed for m in needs):
                    result.append(p)
                    placed.add(p.name.lower())
                    pending.remove(p)
                    progressed = True
            if not progressed:
                # A loop between plugins: keep the rest as they were
                result += pending
                break
    return result


@dataclass
class Problem:
    plugin: str
    text: str


def check(order: list[Plugin], active: list[str]) -> list[Problem]:
    """Missing, inactive or late masters for every active plugin."""
    active_l = {a.lower() for a in active}
    position = {p.name.lower(): i for i, p in enumerate(order) if p.name.lower() in active_l}
    present = {p.name.lower() for p in order}
    problems = []
    for p in order:
        if p.name.lower() not in active_l:
            continue
        if p.error:
            problems.append(Problem(p.name, p.error))
            continue
        for m in p.masters:
            ml = m.lower()
            if ml not in present:
                problems.append(Problem(p.name, f"needs {m}, which is not installed"))
            elif ml not in active_l:
                problems.append(Problem(p.name, f"needs {m}, which is not active"))
            elif position[ml] > position[p.name.lower()]:
                problems.append(Problem(p.name, f"loads before its master {m}"))
    return problems
