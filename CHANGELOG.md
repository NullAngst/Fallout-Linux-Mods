# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
Each release raises the minor version (0.4.0 to 0.5.0); after x.9.0 comes the next major (0.9.0 to 1.0.0). There are no patch releases.

## [Unreleased]

### Added

- A Config page and `--cli config` for settings the game keeps in its own ini files, so the old Windows launcher is not needed for them:
  - Field of view: world FOV, arms and weapon FOV, Pip-Boy FOV (Fallout.ini).
  - Display: resolution with a button for the current screen's size, full screen, v-sync (FalloutPrefs.ini).
  - Mouse: turn off mouse acceleration (Fallout.ini).
  - Startup: skip the logo videos at start (Fallout.ini).
- Game defaults fills in the copy's own values from its Fallout_default.ini. Turning a toggle off puts back the game's own lines.
- Saving refuses while the game runs, since the game writes its settings back when it exits.
- The page only writes settings that were changed, so a value missing from a file is never replaced by a placeholder.
- The first change to FalloutPrefs.ini keeps the original as FalloutPrefs.ini.flm-backup, the same as Fallout.ini.
- Tests for reading, writing, restoring and range checks of game settings, and for spotting the running game.

### Changed

- The history moved from changes.md to this file, in the Keep a Changelog format.

## [0.4.0] - 2026-12-21

### Changed

- The ESM Patcher step backs up the six master files to the library's esm_originals folder before running, as the patcher's page asks.
- The output names the Data folder to give the ESM Patcher's two folder boxes.

### Fixed

- The ESM Patcher runs from a copy inside the game folder instead of /tmp. Flatpak protontricks has its own /tmp, so it could not find the installer and printed "Could not translate the specified Unix filename".
- The ESM Patcher step only counts as done when a master file actually changed. An exit code of 1 used to end with "Setup: done". It now tries the next way to run it, the same as the Anniversary Patcher, and fails with what was tried if none worked.
- When Flatpak protontricks cannot see a program's folder, the error gives the `flatpak override` command for the Steam library.

## [0.3.0] - 2026-12-21

### Changed

- Archives are written data first and records after, so a file's size is settled while it is inflated, in one pass.
- The decompress step counts as done once the archive as a whole is uncompressed, even if one damaged file stays compressed.

### Fixed

- Decompressing no longer stops on files Bethesda's tool packed without the end of their zlib stream ("incomplete or truncated stream" in Fallout - Meshes.bsa). They are inflated to their full size the way the game reads them, and listed in the output.
- A file that really is damaged stays compressed, byte for byte, marked per file, and the rest of the archive is still decompressed.
- A failed or stopped decompress removes its partial files, and the next run clears any left from an older version.

## [0.2.0] - 2026-12-21

### Added

- A mod folder per game, set on the Settings page or with `--cli mod-folder`. The Mods page lists it (archives as downloaded and extracted folders, Nexus id, installed or not) with Install ticked, Open mod folder and Refresh. `--cli available` lists it in a terminal.
- Install folder and Open library on the Mods page. An extracted folder installs as it is.
- The Setup page finds the Anniversary Patcher, FOSE and the ESM Patcher in the mod folder by their Nexus id. Pick the archive also takes a file inside an extracted folder.
- `--cli setup --fose ARCHIVE`.
- The full output of each patcher run goes to the library's logs folder.

### Changed

- FOSE comes from the player's own download (Nexus 8606 or fose.silverlock.org). FLM-Manager only downloads it when none is picked or found.
- Wine's chatter and crash dumps stay out of the output window.
- The mod folder list on the Mods page is taller.

### Fixed

- Downloads use the system's CA certificates on any distro (Debian, openSUSE, Fedora and Arch paths, then certifi bundled in the AppImage). This was the cause of CERTIFICATE_VERIFY_FAILED on openSUSE, for FOSE and Nexus downloads alike.
- The patcher step skips Flatpak protontricks when it is not installed, and keeps trying the next runner until the exe is actually patched.
- When protontricks cannot see the Steam library, the step shows the `flatpak override` command it printed.

## [0.1.0] - 2026-12-21

### Added

- Repository layout after Silent_Hill_Linux_Mods: a folder per game, shared C++ in common/, a MinGW cross build with CMake, the app in manager/, and a build workflow that runs checks on pushes and attaches release files only when run by hand on a tag.
- fo3_linux, a FOSE plugin written from scratch:
  - A tick fix for the 64 Hz micro stutter (GetTickCount from the performance counter, 1 ms timer).
  - Fallout Stutter Remover's hashtable sizes, applied all or nothing per table and checked before writing.
  - Fast exit through FOSE's exit messages.
  - Stutter Remover's renderer lock skip as an experimental option, off by default.
  - It steps aside for lStewieAl's tick fix and Stutter Remover when they are installed.
- FLM-Manager, a PyQt6 app and command line that finds Fallout 3 in Steam (native and Flatpak), Heroic, Lutris, Bottles and ~/Games, and its Wine prefix.
- Base setup steps behind one Go button:
  - Game ini fixes: archive invalidation, mod NPC faces, the multi-core crash fix.
  - The Fallout Anniversary Patcher, run through protontricks, Proton, Heroic's Wine, Bottles or Wine.
  - FOSE 1.3 beta 2, fo3_linux, the game's archives rewritten uncompressed, and a 60 FPS cap through dxvk.conf.
  - The optional ESM Patcher.
- A mod manager: zip, 7z and rar archives, FOMOD installers with a wizard, a library outside the game, deploy by hard link or copy with game files backed up, purge, conflict priority, paths matched without regard to case, and edits to deployed ini files kept.
- Load order: plugin headers read, plugins.txt written, the order set by file dates as the game reads it, missing, inactive and late masters flagged, and a sort that keeps the player's order where it can.
- Notes about known mods: the New Vegas build of Fellout, Fellout's Broken Steel add-on, and leftover Stutter Remover, ArchiveInvalidation Invalidated and LIVE Disabler files.
- Nexus Mod Manager Download links handled with the player's API key, free accounts included.
- Tests that run without the game: the tick arithmetic and the address table (C++), and the app's core on a fake Steam install and prefix (Python).
- README, SETUP_GAME, PLAN and RE_NOTES for Fallout 3, the app's README, and maintenance.md.

[unreleased]: https://github.com/NullAngst/Fallout-Linux-Mods/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/NullAngst/Fallout-Linux-Mods/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/NullAngst/Fallout-Linux-Mods/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/NullAngst/Fallout-Linux-Mods/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/NullAngst/Fallout-Linux-Mods/releases/tag/v0.1.0
