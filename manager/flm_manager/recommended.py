"""Mods worth installing on top of the base setup, which FLM-Manager cannot download by itself.

These are maintained, closed or permission-restricted mods on Nexus, so they
are fetched with the player's own account: Mod Manager Download on the file
page, or a manual download into the mod folder, from where the Setup page
installs them. Rewriting them would reinvent maintained work.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from flm_manager import mod_folder, sources
from flm_manager.games import exists_ci
from flm_manager.session import Session


@dataclass(frozen=True)
class Recommendation:
    title: str
    why: str
    nexus_id: int | None = None
    search: str = ""                 # when the id is not confirmed, a Nexus search
    plugin_or_file: str = ""         # what shows it is installed (game-relative, case ignored)

    def url(self, game: str) -> str:
        return sources.nexus_mod_page(game, self.nexus_id) if self.nexus_id else sources.nexus_search(game, self.search)

    def installed(self, s: Session) -> bool:
        if self.nexus_id and s.library.by_nexus(self.nexus_id):
            return True
        return bool(self.plugin_or_file) and exists_ci(s.game_dir, self.plugin_or_file)

    def downloads(self, s: Session) -> list[Path]:
        """This mod's files in the player's mod folder, oldest first: a main file and an ini preset, say.

        Of several downloads of the same file only the newest counts.
        """
        if not self.nexus_id:
            return []
        newest: dict[str, Path] = {}
        for e in mod_folder.scan(s.settings.mod_folder(s.game.key)):   # newest first
            if e.nexus_id == self.nexus_id:
                newest.setdefault(e.title.lower(), e.path)
        return list(reversed(newest.values()))


FO3: tuple[Recommendation, ...] = (
    Recommendation("Updated Unofficial Fallout 3 Patch",
                   "Thousands of fixes to quests, dialogue, scripts and the world, including the Tale of Two Wastelands fixes. "
                   "Needs the ESM Patcher step, Command Extender and ButcherPete. Start a new game after adding it.",
                   sources.FO3_UUF3P, plugin_or_file="Data/Unofficial Fallout 3 Patch.esm"),
    Recommendation("lStewieAl's Tweaks",
                   "Engine fixes and quality of life options, its own tick fix and a larger heap. fo3_linux steps aside "
                   "for its tick fix when bTickFix is on.",
                   sources.FO3_STEWIE_TWEAKS, plugin_or_file="Data/fose/plugins/stewie_tweaks.ini"),
    Recommendation("Command Extender", "FOSE plugin the Updated Unofficial Patch needs.", search="Command Extender"),
    Recommendation("ButcherPete FOSE", "FOSE plugin the Updated Unofficial Patch needs.", search="ButcherPete"),
    Recommendation("ActorCause Save Bloat Fix", "Stops a list the game never reads from swelling every save.",
                   sources.FO3_SAVE_BLOAT_FIX, plugin_or_file="Data/fose/plugins/ActorCauseSaveBloatFix.dll"),
    Recommendation("Fellout", "Clears the green haze: new lighting, sky and weather. With Broken Steel it also needs its "
                   "Fellout-BrokenSteel.esp add-on active, which the Load order page checks.",
                   sources.FO3_FELLOUT, plugin_or_file="Data/Fellout-Full.esp"),
)

FNV: tuple[Recommendation, ...] = (
    Recommendation("NVTF - New Vegas Tick Fix",
                   "The stutter fix: a finer game clock, bigger lookup tables, a fast exit, and physics that hold above 60 FPS. "
                   "The page has the plugin and its INI as two files; install both.",
                   sources.FNV_NVTF, plugin_or_file="Data/NVSE/Plugins/NVTF.dll"),
    Recommendation("JIP LN NVSE Plugin", "Script functions and engine fixes a large part of New Vegas mods need. Reads FalloutCustom.ini too.",
                   sources.FNV_JIP_LN, plugin_or_file="Data/NVSE/Plugins/jip_nvse.dll"),
    Recommendation("JohnnyGuitar NVSE", "More script functions and fixes, needed by many newer mods.", sources.FNV_JOHNNYGUITAR),
    Recommendation("ShowOff xNVSE", "The third of the script libraries newer mods ask for.", sources.FNV_SHOWOFF),
    Recommendation("lStewieAl's Tweaks and Engine Fixes", "Engine fixes and quality of life options, set from a menu in the game.",
                   search="lStewieAl's Tweaks and Engine Fixes"),
    Recommendation("Yukichigai Unofficial Patch (YUP)", "The bug fix collection for the game and its DLC. Start a new game after adding it.",
                   sources.FNV_YUP),
    Recommendation("FNV Mod Limit Fix", "Raises how many plugins the game can load.", sources.FNV_MOD_LIMIT_FIX),
    Recommendation("Yvile's Crash Logger", "Writes what crashed and where, which is what mod authors ask for in a bug report.",
                   sources.FNV_CRASH_LOGGER),
    Recommendation("UIO - User Interface Organizer", "Lets several interface mods work together.", sources.FNV_UIO),
)


def for_game(key: str) -> tuple[Recommendation, ...]:
    return {"fo3": FO3, "fnv": FNV}.get(key, ())


def ready(s: Session) -> list[Path]:
    """Every download in the mod folder that belongs to a recommended mod not installed yet."""
    return [p for rec in for_game(s.game.key) if not rec.installed(s) for p in rec.downloads(s)]
