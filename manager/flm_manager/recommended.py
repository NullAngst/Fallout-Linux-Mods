"""Mods worth installing on top of the base setup, which FLM-Manager cannot download by itself.

These are maintained, closed or permission-restricted mods on Nexus, so they
are fetched with the player's own account: Mod Manager Download on the file
page, or a manual download dropped on the Mods page. Rewriting them would
reinvent maintained work.
"""

from __future__ import annotations

from dataclasses import dataclass

from flm_manager import sources


@dataclass(frozen=True)
class Recommendation:
    title: str
    why: str
    nexus_id: int | None = None
    search: str = ""                 # when the id is not confirmed, a Nexus search
    plugin_or_file: str = ""         # what shows it is installed (game-relative, case ignored)

    def url(self, game: str) -> str:
        return sources.nexus_mod_page(game, self.nexus_id) if self.nexus_id else sources.nexus_search(game, self.search)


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
)


def for_game(key: str) -> tuple[Recommendation, ...]:
    return FO3 if key == "fo3" else ()
