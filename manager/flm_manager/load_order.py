"""Remembers where each plugin was in the load order, and which were turned off.

The game's only record of the order is the files' dates, and those go with
the files: purge a mod, or turn it off and on again, and its plugin would
come back at the end of the list and active. This keeps the last order seen,
plugins that are currently out included, in the library's plugins.json.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from flm_manager.plugins import Plugin


@dataclass
class Memory:
    file: Path
    order: list[str] = field(default_factory=list)   # lowercase names
    off: set[str] = field(default_factory=set)

    def saw(self, order: list[str], active: list[str]) -> None:
        """Takes in the order and active list as they are now; plugins not in it keep their old neighbours."""
        now = [n.lower() for n in order]
        if not now:
            return
        self.order = _merge(now, self.order)
        on = {a.lower() for a in active}
        self.off = {n for n in self.off if n not in now} | {n for n in now if n not in on}

    def was_off(self, name: str) -> bool:
        return name.lower() in self.off

    def arrange(self, found: list[Plugin], before: list[str] | None) -> list[Plugin]:
        """found in the order from before the change, returning plugins back where they were, new ones last."""
        if before is None:
            return found
        by_name = {p.name.lower(): p for p in found}
        order = _merge([n.lower() for n in before], self.order)
        known = [by_name[n] for n in order if n in by_name]
        seen = {p.name.lower() for p in known}
        return known + [p for p in found if p.name.lower() not in seen]

    def save(self) -> None:
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"order": self.order, "off": sorted(self.off)}, indent=1))
        tmp.replace(self.file)


def _merge(now: list[str], old: list[str]) -> list[str]:
    """now, with the names only old has put back after the neighbour they followed there."""
    out = list(now)
    have = set(now)
    previous = None
    for name in old:
        if name not in have:
            out.insert(out.index(previous) + 1 if previous is not None else 0, name)
            have.add(name)
        previous = name
    return out


def load(library_dir: Path) -> Memory:
    file = library_dir / "plugins.json"
    try:
        data = json.loads(file.read_text())
        return Memory(file, [str(n) for n in data.get("order", [])], {str(n) for n in data.get("off", [])})
    except (OSError, ValueError, AttributeError):
        return Memory(file)
