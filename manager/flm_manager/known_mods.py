"""Notes about specific mods: obsolete helpers left behind, wrong builds, add-ons a mod needs.

The rules live in known_mods.json beside this file, so adding one needs no code.
"""

from __future__ import annotations

import json
from pathlib import Path

from flm_manager import plugins
from flm_manager.games import Game, exists_ci, resource


def _rules() -> dict:
    try:
        return json.loads(resource("manager/flm_manager/known_mods.json").read_text())
    except (OSError, ValueError):
        return {}


def check(game: Game, game_folder: Path, found: list[plugins.Plugin], active: list[str], forever: bool = False) -> list[str]:
    """The notes that apply. forever: for the game's Forever build, which some rules are only about."""
    rules = _rules()
    out = []
    for rule in rules.get("files", []):
        if game.key in rule["games"] and exists_ci(game_folder, rule["path"]):
            out.append(rule["message"])
    by_name = {p.name.lower(): p for p in found}
    active_l = {a.lower() for a in active}
    for rule in rules.get("plugins", []):
        p = by_name.get(rule["name"].lower())
        if not p or game.key not in rule["games"] or (rule.get("build") == "forever" and not forever):
            continue
        if rule.get("active") and rule["name"].lower() in active_l:
            out.append(rule["message"])
        if "if_master" in rule and rule["if_master"].lower() in {m.lower() for m in p.masters}:
            out.append(rule["message"])
        if "needs" in rule and all(w.lower() in active_l for w in rule.get("when", [])) and rule["needs"].lower() not in active_l:
            out.append(rule["message"])
    return out
