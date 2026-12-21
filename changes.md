# Changes

2026.12.21 - ESM Patcher fixes

* The ESM Patcher runs from a copy inside the game folder instead of /tmp. Flatpak protontricks has its own /tmp, so it could not find the installer and printed "Could not translate the specified Unix filename"
* The step backs up the six master files to the library's esm_originals folder before running, as the patcher's page asks
* The step only counts as done when a master file actually changed. Before, an exit code of 1 still ended with "Setup: done". It now tries the next way to run it, the same as the Anniversary Patcher, and fails with what was tried if none worked
* When Flatpak protontricks cannot see the program's folder, the error gives the flatpak override command for the Steam library
* The output names the Data folder to give the patcher's two folder boxes
* A test for the staged run, the fall-through, the backup and the failure case

Reasons for changes: reported. The ESM Patcher failed under Flatpak protontricks with a path error, and the setup still said done.

2026.12.21 - Decompress fix for the vanilla archives

* Decompressing no longer stops on files Bethesda's tool packed without the end of their zlib stream. They are inflated to their full size the way the game reads them, and listed in the output
* A file that really is damaged stays compressed, byte for byte, marked per file, so the game reads it as before and the rest of the archive is still decompressed
* The archive is written data first and records after, so a file's size can be settled while it is inflated, in one pass over the archive
* A failed or stopped run removes its partial files, and the next run clears any left from an older version
* The step counts as done once the archive as a whole is uncompressed, even if one damaged file stays compressed
* Tests for a stream without its end marker, a damaged file, and a failed write

Reasons for changes: reported. On a Steam copy the step failed partway through Fallout - Meshes.bsa with "incomplete or truncated stream". Some vanilla files are packed incorrectly; BSArch ignores the same error for the same reason. The failed run also left a partial archive next to the original.

2026.12.21 - Mod folder, FOSE from your own download, patcher and download fixes

* A mod folder per game, set on the Settings page or with `--cli mod-folder`. The Mods page lists it at the top (archives as downloaded and extracted folders, Nexus id, installed or not) with Install ticked, Open mod folder and Refresh; `--cli available` lists it in a terminal
* The Mods page gains Install folder and Open library, and an extracted folder installs as it is, with no archive needed
* The Setup page finds the Anniversary Patcher, FOSE and the ESM Patcher in the mod folder by their Nexus id, and says plainly that downloads stay as they came. Pick the archive also takes a file inside an extracted folder
* FOSE comes from your download (Nexus 8606 or fose.silverlock.org); FLM-Manager only downloads it itself when none is picked or found, and says where to get it if that fails. `--cli setup --fose` points at it
* Downloads use the system's CA certificates on any distro (Debian, openSUSE, Fedora and Arch paths, then certifi bundled in the AppImage). This was the cause of CERTIFICATE_VERIFY_FAILED on openSUSE, which also hit Nexus downloads
* The patcher step skips Flatpak protontricks when it is not installed, keeps trying the next runner (protontricks, Proton for either Steam build, Heroic, Bottles, Wine) until the exe is actually patched, shows the `flatpak override` command when protontricks cannot see the Steam library, and hides Wine's chatter and crash dumps from the output while keeping the full log in the library's `logs/` folder
* The mod folder list on the Mods page is taller, so more than two downloads show
* Tests for the mod folder, the CA bundle search, the runner fall-through and log filtering, and FOSE from an extracted folder

Reasons for changes: reported from a first run on openSUSE with Steam. Mods kept in one download folder had to be picked one at a time, nothing said whether to extract them, and there was no quick way to open the folders involved. FOSE's automatic download failed with a certificate error, which turned out to be the AppImage's Python not finding openSUSE's certificate store. The patcher ran on the third try only, after two runners failed without falling through, and buried the result under Wine's output.

2026.12.20 - Fallout 3 base setup, fo3_linux and FLM-Manager

* Repository layout after Silent_Hill_Linux_Mods: a folder per game, shared C++ in common/, MinGW cross build with CMake, the app in manager/, a build workflow that runs checks on pushes and attaches release files only when run by hand on a tag
* fo3_linux, a FOSE plugin written from scratch: a tick fix for the 64 Hz micro stutter (GetTickCount from the performance counter, 1 ms timer), Fallout Stutter Remover's hashtable sizes applied all or nothing per table and checked before writing, fast exit through FOSE's exit messages, and Stutter Remover's renderer lock skip as an experimental option, off. Steps aside for lStewieAl's tick fix and Stutter Remover when they are installed
* FLM-Manager, a PyQt6 app and command line: finds Fallout 3 in Steam (native and Flatpak), Heroic, Lutris, Bottles and ~/Games, and its Wine prefix
* Base setup steps with one Go button: game ini fixes (archive invalidation, mod NPC faces, the multi-core crash fix), the Fallout Anniversary Patcher run through protontricks, Proton, Heroic's Wine, Bottles or Wine, FOSE 1.3 beta 2 from its own site, fo3_linux, the game's archives rewritten uncompressed, a 60 FPS cap through dxvk.conf, and the optional ESM Patcher
* A mod manager: zip, 7z and rar archives, FOMOD installers with a wizard, a library outside the game, deploy by hard link or copy with game files backed up, purge, conflict priority, paths matched without regard to case, edits to deployed ini files kept
* Load order: plugin headers read, plugins.txt written, the order set by file dates as the game reads it, missing, inactive and late masters flagged, a sort that keeps the player's order where it can
* Notes about known mods: the New Vegas build of Fellout, Fellout's Broken Steel add-on, leftover Stutter Remover, ArchiveInvalidation Invalidated and LIVE Disabler files
* Nexus: Mod Manager Download links handled with the player's API key, free accounts included; the patchers' downloads go to the Setup page
* Tests that run without the game: the tick arithmetic and the address table (C++), and the app's core on a fake Steam install and prefix (Python)
* README, SETUP_GAME, PLAN and RE_NOTES for Fallout 3, the app's README, maintenance.md

Reasons for changes: requested. The mods in the original bundle date from 2009 to 2011. The Games for Windows LIVE Disabler and ArchiveInvalidation Invalidated are obsolete or one ini line; Fallout Stutter Remover is known to crash current systems, so its useful parts are rewritten in fo3_linux and the rest dropped. The Anniversary Patcher, FOSE and the Unofficial Patch are maintained, so they are installed from their sources rather than remade. Fellout and Street Lights do not allow redistribution, so they are installed from the player's own downloads through the mod manager.
