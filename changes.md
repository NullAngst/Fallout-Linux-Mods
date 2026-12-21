# Changes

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
