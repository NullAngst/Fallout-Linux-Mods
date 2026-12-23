"""Every outside address FLM-Manager uses: download links, Nexus ids, the API.

Nothing else in the app holds a URL or a Nexus id, so a moved file or a new
mod page is a one-line change here (maintenance.md lists the checks).
"""

from __future__ import annotations

REPO = "NullAngst/Fallout-Linux-Mods"
REPO_URL = f"https://github.com/{REPO}"
LATEST_RELEASE_API = f"https://api.github.com/repos/{REPO}/releases/latest"
ISSUES_URL = f"{REPO_URL}/issues"

# FOSE 1.3 beta 2 from its own site. The FOSE team asks that mods link here
# rather than ship FOSE, so it is downloaded at install time, never bundled.
FOSE_URL = "https://fose.silverlock.org/beta/fose_v1_3_beta2.7z"
FOSE_HOME = "https://fose.silverlock.org/"

# xNVSE's newest release. Its files are the same on GitHub and Nexus.
XNVSE_RELEASE_API = "https://api.github.com/repos/xNVSE/NVSE/releases/latest"
XNVSE_HOME = "https://github.com/xNVSE/NVSE/releases"

NEXUS_GAME_FO3 = "fallout3"
NEXUS_GAME_FNV = "newvegas"
NEXUS_SITE = "site"               # Nexus's section for tools that belong to no one game
NEXUS_API = "https://api.nexusmods.com/v1"
NEXUS_API_KEY_PAGE = "https://next.nexusmods.com/settings/api-keys"


def nexus_mod_page(game: str, mod_id: int) -> str:
    return f"https://www.nexusmods.com/{game}/mods/{mod_id}"


def nexus_files_page(game: str, mod_id: int) -> str:
    return f"https://www.nexusmods.com/{game}/mods/{mod_id}?tab=files"


def nexus_search(game: str, text: str) -> str:
    from urllib.parse import quote
    return f"https://www.nexusmods.com/{game}/search/?gsearch={quote(text)}"


# Nexus mod ids for Fallout 3 that the app names. Checked against the mod
# pages; a mod whose id we could not confirm is linked by search instead.
FO3_ANNIVERSARY_PATCHER = 24913   # lStewieAl: 1.7.0.4 back to 1.7.0.3, 4GB, mod limit, GFWL removal
FO3_FOSE_NEXUS = 8606
FO3_UUF3P = 19122                 # Updated Unofficial Fallout 3 Patch
FO3_ESM_PATCHER = 25717           # Unofficial Fallout 3 ESM Patcher
FO3_STEWIE_TWEAKS = 23561         # lStewieAl's Tweaks (includes the tick fix and heap increase)
FO3_TICK_FIX = 23542              # Fallout 3 Tick Fix, the standalone version
FO3_SAVE_BLOAT_FIX = 25601        # ActorCause Save Bloat Fix
FO3_ONETWEAK = 21337              # borderless window
FO3_STUTTER_REMOVER = 8886
FO3_GFWL_DISABLER = 1086
FO3_ARCHIVE_INVALIDATION_INVALIDATED = 944
FO3_FELLOUT = 2672
FO3_STREET_LIGHTS = 8069
FO3_STREET_LIGHTS_WASTELAND = 10045

# Nexus mod ids for New Vegas. The ones Viva New Vegas lists were checked
# against its Utilities page; YUP's against its own page.
FNV_4GB_PATCHER = 62552           # RoyBatty and LuthienAnarion; Steam and GOG; has a native Linux build
FNV_EPIC_PATCHER = 81281          # lStewieAl's, for the Epic build
FNV_XNVSE_NEXUS = 67883
FNV_ESM_FIXES = 92289             # Ultimate Edition ESM Fixes Remastered, an .mpi package
FNV_JIP_LN = 58277
FNV_JOHNNYGUITAR = 66927
FNV_SHOWOFF = 72541
FNV_NVTF = 66537                  # New Vegas Tick Fix
FNV_MOD_LIMIT_FIX = 68714
FNV_CRASH_LOGGER = 82540          # Yvile's
FNV_YUP = 51664                   # Yukichigai Unofficial Patch
FNV_UIO = 57174                   # User Interface Organizer

# SulfurNitride's native Linux installer for .mpi packages (GPL-3): ESM Fixes
# now, Tale of Two Wastelands later. On Nexus's "site" section.
MPI_INSTALLER = 1657
MPI_INSTALLER_HOME = "https://github.com/SulfurNitride/TTW_Linux_Installer"

# NVForever and F3Forever, the engines the Forever builds run (GPL-3). Stable
# releases come from the project's own repository, the daily nightlies from a
# second one that holds nothing else.
NVFOREVER_REPO = "LootJunkieAzza/NVForever"
NVFOREVER_NIGHTLY_REPO = "LootJunkieAzza/NVForever-Nightly"
F3FOREVER_REPO = "LootJunkieAzza/F3Forever"
F3FOREVER_NIGHTLY_REPO = "LootJunkieAzza/F3Forever-Nightly"


def github_releases_api(repo: str) -> str:
    return f"https://api.github.com/repos/{repo}/releases?per_page=30"


def github_releases_page(repo: str) -> str:
    return f"https://github.com/{repo}/releases"


def github_download(repo: str, tag: str, name: str) -> str:
    return f"https://github.com/{repo}/releases/download/{tag}/{name}"


# 7-Zip's own Linux build, bundled into the AppImage at build time
SEVEN_ZIP_RELEASES_API = "https://api.github.com/repos/ip7z/7zip/releases/latest"

# Steam app ids
STEAM_FO3 = 22300
STEAM_FO3_GOTY = 22370
STEAM_FNV = 22380
STEAM_FNV_EAST = 22490            # the separate Polish, Czech and Russian build
