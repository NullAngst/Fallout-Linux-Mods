"""Checks Nexus for newer files of installed mods.

Nexus lists, per mod, every file and which file replaced which. The archive a
mod was installed from is found in that list by its file name, and the
replacements are followed to the newest. That is the author's own "this
updates that", so a mod page whose version number was never raised, or an
optional file beside a main one, does not show up as an update.

Uses the player's own API key, one request per mod.
"""

from __future__ import annotations

from dataclasses import dataclass

from flm_manager import nexus, sources
from flm_manager.library import Library, Mod

OLD = ("OLD_VERSION", "ARCHIVED")


@dataclass(frozen=True)
class Update:
    mod_id: str           # library id
    name: str
    installed: str
    newest: str           # version of the newer file, or "" when the file is only marked old
    page: str


def newer(mod: Mod, listing: dict) -> str | None:
    """The version of the file that replaced this mod's, "" when it is only marked as old, None when current or unknown."""
    entries = [f for f in listing.get("files", []) if isinstance(f, dict)]
    by_id = {f.get("file_id"): f for f in entries}
    mine = by_id.get(mod.file_id) if mod.file_id else None
    if mine is None:
        mine = next((f for f in entries if f.get("file_name", "").lower() == mod.source.lower()), None)
    replaced = {u.get("old_file_id"): u.get("new_file_id") for u in listing.get("file_updates", []) if isinstance(u, dict)}
    # A deleted file is gone from the list but still in the replacements
    start = mine.get("file_id") if mine else next(
        (u.get("old_file_id") for u in listing.get("file_updates", [])
         if isinstance(u, dict) and str(u.get("old_file_name", "")).lower() == mod.source.lower()), None)
    if start is None:
        return None
    last, seen = start, {start}
    while replaced.get(last) and replaced[last] not in seen:
        last = replaced[last]
        seen.add(last)
    if last != start:
        f = by_id.get(last, {})
        return str(f.get("version") or f.get("file_name") or "newer file")
    if mine and mine.get("category_name") in OLD:
        return ""
    return None


def check(library: Library, api_key: str, nexus_game: str, log) -> list[Update]:
    out = []
    mods = [m for m in library.mods if m.nexus_id and m.source]
    log(f"Checking {len(mods)} mods that came from Nexus")
    listings: dict[int, dict] = {}
    for m in mods:
        assert m.nexus_id
        try:
            if m.nexus_id not in listings:
                listings[m.nexus_id] = nexus.files(api_key, nexus_game, m.nexus_id)
        except Exception as e:  # one mod taken down or a timeout should not stop the rest
            log(f"  {m.name}: could not check ({e})")
            continue
        found = newer(m, listings[m.nexus_id])
        if found is not None:
            out.append(Update(m.id, m.name, m.version, found, sources.nexus_files_page(nexus_game, m.nexus_id)))
            log(f"  {m.name}: {m.version or 'installed'} -> {found or 'marked as an old version on Nexus'}")
    if not out:
        log("  No newer files")
    return out
