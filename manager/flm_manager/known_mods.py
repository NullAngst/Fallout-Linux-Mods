"""Notes about specific mods: obsolete helpers left behind, wrong builds, add-ons a mod needs.

The rules live in known_mods.json beside this file, so adding one needs no code.
"""

from __future__ import annotations

import json
from pathlib import Path

from flm_manager import plugins
from flm_manager.games import resource


def _rules() -> dict:
    try:
        return json.loads(resource("manager/flm_manager/known_mods.json").read_text())
    except (OSError, ValueError):
        return {}


def _exists_ci(root: Path, rel: str) -> bool:
    here = root
    for part in rel.split("/"):
        try:
            nxt = next((p for p in here.iterdir() if p.name.lower() == part.lower()), None)
        except OSError:
            return False
        if nxt is None:
            return False
        here = nxt
    return True


def check(game_folder: Path, found: list[plugins.Plugin], active: list[str]) -> list[str]:
    rules = _rules()
    out = []
    for rule in rules.get("files", []):
        if _exists_ci(game_folder, rule["path"]):
            out.append(rule["message"])
    by_name = {p.name.lower(): p for p in found}
    active_l = {a.lower() for a in active}
    for rule in rules.get("plugins", []):
        p = by_name.get(rule["name"].lower())
        if not p:
            continue
        if "if_master" in rule and rule["if_master"].lower() in {m.lower() for m in p.masters}:
            out.append(rule["message"])
        if "needs" in rule and all(w.lower() in active_l for w in rule.get("when", [])) and rule["needs"].lower() not in active_l:
            out.append(rule["message"])
    return out
