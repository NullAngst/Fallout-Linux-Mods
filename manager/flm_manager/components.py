"""The base setup: which steps each game gets, in the order they run.

These are the steps the Setup page lists with a checkbox each and runs in
order when you press Go. Each step's work is in its own file under steps/.

The Games for Windows LIVE Disabler and ArchiveInvalidation Invalidated are
gone: the store builds no longer use LIVE, the Anniversary Patcher removes
what is left, and archive invalidation is an ini change here. Fallout Stutter
Remover is replaced by fo3_linux in Fallout 3 (its README says why) and by
New Vegas Tick Fix in New Vegas, which is on the recommended list.
"""

from __future__ import annotations

from flm_manager import sources
from flm_manager.games import FALLOUT3, NEW_VEGAS, Game
from flm_manager.steps import (
    exe_patcher, fnv_esm_fixes, fo3_esm_patcher, frame_cap, ini, our_plugin, script_extender, unpack_archives,
)
from flm_manager.steps.base import Status, Step

__all__ = ["Status", "Step", "steps_for", "by_key", "step_for_download"]


def _ini(about: str) -> Step:
    return Step("ini_fixes", "Game ini fixes", about, True, ini.status, ini.run, ini.undo, ini.can_undo,
                "Put these ini lines back to the game's own values and remove the invalidation archive?")


def _decompress(about: str) -> Step:
    return Step("decompress", "Decompress the game's archives", about, True, unpack_archives.status, unpack_archives.run,
                unpack_archives.undo, unpack_archives.can_undo, "Put the original compressed archives back from the library?")


def _frame_cap(about: str) -> Step:
    return Step("frame_cap", "Frame cap (dxvk.conf)", about, True, frame_cap.status, frame_cap.run, frame_cap.undo,
                frame_cap.can_undo, "Remove the frame cap from dxvk.conf?")


FO3_STEPS: tuple[Step, ...] = (
    _ini("Archive invalidation so loose mod files win, mod NPC faces, and the multi-core crash fix. "
         "Replaces ArchiveInvalidation Invalidated."),
    Step("anniversary_patcher", "Fallout Anniversary Patcher",
         "lStewieAl's patcher turns the store's 1.7.0.4 exe back into 1.7.0.3 so FOSE works, makes it 4GB aware, "
         "fixes the mod limit and removes what is left of Games for Windows LIVE. Download it from Nexus, then pick the archive.",
         True, exe_patcher.fo3_status, exe_patcher.fo3_run, exe_patcher.undo, exe_patcher.can_undo,
         "Put the exe back as it was before the patcher? FOSE and its plugins stop working.",
         nexus_id=sources.FO3_ANNIVERSARY_PATCHER, names=("anniversary patcher",)),
    Step("fose", "FOSE 1.3",
         "The Fallout Script Extender. Download it from its Nexus page (or fose.silverlock.org) and pick the archive; "
         "with none picked, FLM-Manager tries fose.silverlock.org itself. After the patcher, Fallout3.exe loads it by itself.",
         True, script_extender.status, script_extender.run, script_extender.undo, script_extender.can_undo,
         "Take FOSE out of the game? Mods that need it stop working.",
         nexus_id=sources.FO3_FOSE_NEXUS, names=("script extender", "fose_v1"), archive_optional=True),
    Step("fo3_linux", "fo3_linux plugin",
         "Ours: the tick fix for 60 FPS micro stutter, bigger lookup tables, and a quick, clean exit. "
         "Replaces Fallout Stutter Remover; steps aside for lStewieAl's tick fix if you use it.",
         True, our_plugin.status, our_plugin.run, our_plugin.undo, our_plugin.can_undo, "Take fo3_linux out of the game?"),
    _decompress("Stores the game's archives uncompressed so areas stream in with less hitching. Needs a few GB of space; "
                "the originals are kept unless you turn that off. Replaces FO3 BSA Decompressor."),
    _frame_cap("Caps the frame rate with DXVK's own limiter. Fallout 3's physics misbehave above 60 FPS unless a physics fix is installed."),
    Step("esm_patcher", "Unofficial Fallout 3 ESM Patcher",
         "Optional, needed by the Updated Unofficial Fallout 3 Patch: patches the game's own .esm files with fixes. "
         "Download it from Nexus, then pick the archive.",
         False, fo3_esm_patcher.status, fo3_esm_patcher.run, fo3_esm_patcher.undo, fo3_esm_patcher.can_undo,
         "Put the original .esm files back from the library?",
         nexus_id=sources.FO3_ESM_PATCHER, optional=True, names=("esm patcher",)),
)

FNV_STEPS: tuple[Step, ...] = (
    _ini("Archive invalidation so loose mod files win over the game's archives, and the thread count Viva New Vegas uses. "
         "Replaces ArchiveInvalidation Invalidated."),
    Step("fnv_patcher", "4GB Patcher",
         "Lets the game use 4 GB of memory and load xNVSE by itself. The Nexus page has a Linux build, which needs no Wine; "
         "the Windows one works too. The Epic Games build needs lStewieAl's Epic Games Patcher instead, and the button opens the right page.",
         True, exe_patcher.fnv_status, exe_patcher.fnv_run, exe_patcher.undo, exe_patcher.can_undo,
         "Put the exe back as it was before the patcher? xNVSE no longer loads by itself.",
         nexus_id=sources.FNV_4GB_PATCHER, epic_nexus_id=sources.FNV_EPIC_PATCHER,
         names=("fnv4gb", "4gb patcher", "epic patcher", "epic games patcher"), prefer="linux"),
    Step("xnvse", "xNVSE",
         "The New Vegas Script Extender most New Vegas mods need. With no archive picked, FLM-Manager gets the newest release "
         "from GitHub. After the patcher, FalloutNV.exe loads it by itself.",
         True, script_extender.status, script_extender.run, script_extender.undo, script_extender.can_undo,
         "Take xNVSE out of the game? Mods that need it stop working.",
         nexus_id=sources.FNV_XNVSE_NEXUS, names=("xnvse", "nvse_"), archive_optional=True),
    _decompress("Stores the game's archives uncompressed so areas stream in with less hitching. Needs several GB of space, which it checks first. "
                "An archive that would get too big for the game is split, and the new part is added to Fallout.ini. "
                "Replaces FNV BSA Decompressor, apart from its re-encoded sound effects."),
    _frame_cap("Caps the frame rate with DXVK's own limiter. The physics misbehave above 60 FPS until New Vegas Tick Fix is installed; "
               "with it, raise the cap on the Settings page. Viva New Vegas advises staying around 120 or below."),
    Step("esm_fixes", "Ultimate Edition ESM Fixes",
         "Optional: fixed copies of the game's own .esm files, put in as a mod. Needs two downloads in your mod folder: the ESM Fixes "
         "archive, and SulfurNitride's Linux installer for .mpi packages.",
         False, fnv_esm_fixes.status, fnv_esm_fixes.run, fnv_esm_fixes.undo, fnv_esm_fixes.can_undo,
         "Take the fixed .esm files out and put the game's own back?",
         nexus_id=sources.FNV_ESM_FIXES, optional=True, names=("esm fixes",),
         also=(("Get the MPI installer", sources.nexus_files_page(sources.NEXUS_SITE, sources.MPI_INSTALLER)),)),
)

_STEPS = {FALLOUT3.key: FO3_STEPS, NEW_VEGAS.key: FNV_STEPS}


def steps_for(game: Game) -> tuple[Step, ...]:
    return _STEPS[game.key]


def by_key(game: Game, key: str) -> Step:
    for step in steps_for(game):
        if step.key == key:
            return step
    raise KeyError(key)


def step_for_download(game: Game, nexus_id: int) -> Step | None:
    """The step a Nexus download belongs to, or None when it is an ordinary mod."""
    return next((st for st in steps_for(game) if nexus_id in (st.nexus_id, st.epic_nexus_id)), None)
