"""Step: a frame cap through DXVK's own limiter, in a dxvk.conf beside the exe."""

from __future__ import annotations

from pathlib import Path

from flm_manager.games import find_ci
from flm_manager.session import Session
from flm_manager.steps.base import Log, Status

KEY = "d3d9.maxFrameRate"


def _conf(s: Session) -> Path:
    return find_ci(s.game_dir, "dxvk.conf") or s.game_dir / "dxvk.conf"


def _lines(conf: Path) -> list[str]:
    try:
        return conf.read_text(errors="replace").splitlines()
    except OSError:
        return []


def _is_ours(line: str) -> bool:
    return line.split("=", 1)[0].strip() == KEY


def current(s: Session) -> int:
    """The cap in place, 0 for none."""
    for line in _lines(_conf(s)):
        if _is_ours(line):
            value = line.partition("=")[2].strip()
            return int(value) if value.isdigit() else 0
    return 0


def status(s: Session) -> Status:
    want, have = s.settings.of(s.game.key).frame_cap, current(s)
    if want == have:
        return Status(True, f"Capped at {have} FPS" if have else "No cap, as set on the Settings page")
    return Status(False, (f"Capped at {have} FPS" if have else "No cap") + f"; the Settings page says {want or 'no cap'}")


def _write(s: Session, cap: int) -> None:
    conf = _conf(s)
    lines = [line for line in _lines(conf) if not _is_ours(line)] or ["# DXVK settings for this game, read from the game folder"]
    if cap > 0:
        lines.append(f"{KEY} = {cap}")
    conf.write_text("\n".join(lines) + "\n")


def run(s: Session, log: Log, _archive: Path | None) -> None:
    cap = s.settings.of(s.game.key).frame_cap
    _write(s, cap)
    log(f"dxvk.conf: {KEY} = {cap}" if cap else "dxvk.conf: frame cap removed")


def can_undo(s: Session) -> bool:
    return current(s) > 0


def undo(s: Session, log: Log) -> None:
    _write(s, 0)
    log("dxvk.conf: frame cap removed")
