"""What the left pane says about each build: ready, setup steps left, an update out, or not there yet."""

from __future__ import annotations

from dataclasses import dataclass

from flm_manager import launch
from flm_manager.components import Status, steps_for
from flm_manager.forever import releases
from flm_manager.forever.build import Build
from flm_manager.session import Session

ORIGINAL, FOREVER = "original", "forever"
SHORT = {"fo3": "Fallout 3", "fnv": "New Vegas"}


@dataclass(frozen=True)
class RowState:
    text: str                 # under the name
    status: str = ""          # good, warn or bad colours it
    button: str = "Play"
    enabled: bool = True


def statuses(s: Session) -> dict[str, Status]:
    """Every setup step's state. One that fails to tell is unknown, and does not take the others with it."""
    out = {}
    for step in steps_for(s.game):
        try:
            out[step.key] = step.status(s)
        except Exception as e:
            out[step.key] = Status(None, str(e))
    return out


def steps_left(s: Session, found: dict[str, Status]) -> int:
    return sum(not step.optional and found.get(step.key, Status(None, "")).done is False for step in steps_for(s.game))


def original(s: Session | None, found: dict[str, Status]) -> RowState:
    if not s:
        return RowState("Not found", button="Find it")
    left = steps_left(s, found)
    can_start = launch.command(s.install, s.game) is not None
    if left:
        return RowState(f"{left} setup step{'s' if left > 1 else ''} left", "warn", enabled=can_start)
    return RowState("Ready" if can_start else "Ready, start it from its launcher", enabled=can_start)


def forever(b: Build | None) -> RowState:
    if not b:
        return RowState("Needs the original first", button="Get it", enabled=False)
    if not b.installed:
        return RowState("Not installed", button="Get it")
    if b.update_tag:
        return RowState(f"Update: {releases.label(b.update_tag)}", "warn")
    return RowState(f"{releases.label(b.tag)[:1].upper()}{releases.label(b.tag)[1:]}")
