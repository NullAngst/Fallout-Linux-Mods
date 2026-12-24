# Changelog

Format: [Better Changelogs](https://github.com/NullAngst/Better_Changelogs)

## 2026.12.23 - v0.8.0 - Fixes from the first real runs of F3Forever

* Added the right button layout for Xbox-style controllers the Forever engines do not know. X was read as Y, and Y as X.
* Added a section to the Build page, and a line in the output when a Forever build starts, saying how many saves the original has and whether that engine can import them.
* Added a note on the Load order page about the two messages the Updated Unofficial Fallout 3 Patch shows in F3Forever. They are expected.
* Changed the Forever builds' log files to plain text, without colour codes.
* Fixed the last tab being cut off by scroll arrows with plenty of room beside it.
* Fixed the README saying both Forever engines import the original's saves. NVForever does. F3Forever cannot read Fallout 3's saves yet, and its Import page says none were found.

Why: F3Forever ran on a real copy for the first time, with 16 mods, and these are what turned up on this side. What has to be fixed in the engine itself, like its missing music, is listed in Forever_Builds/PLAN.md.

## 2026.12.23 - v0.7.0 - NVForever and F3Forever, and a new window

* Added NVForever for New Vegas and F3Forever for Fallout 3: new engines that run the games without Wine, as a second build beside the original. The left side has a Play button for each. They have been started with their real releases, but not yet played on a real copy of either game.
* Added a clone of the game for each Forever build, so the original is never changed. On btrfs and XFS it shares its disk space with the original.
* Added carrying your mods over: both builds read the same installed mods. Which ones are on, and the load order, are each build's own. Mods that are only a DLL are marked as not used, since the engines never load one.
* Added update checks for the Forever builds, stable or nightly, and a way back to any older version.
* Added a sandbox for them with bubblewrap: no network unless you turn it on for co-op, no access to your files, and one folder to write in. They do not start without it.
* Added "Remove and go back to the original", which deletes the Forever build and leaves the original as it was.
* Added a Steam launch option and an application menu entry that start a Forever build. The launch option does not work with the Flatpak Steam.
* Added `--cli forever` and `--cli play -b forever`.
* Added dragging mods into order, and what a mod holds and which files it wins or loses when you select it.
* Added a third look, Slate, which is the new default. Wasteland and Vault are still on the Settings page. If you had picked Vault, you keep it.
* Changed the window to three panes: the builds on the left, the open one in the middle, details of what you select on the right.
* Changed the Plugins page to Load order, and the Config page to Game settings.
* Changed the Mods page to list your mod folder behind Install, with a line at the top when it holds something not installed yet.
* Changed the Setup page to say in the list when a step still needs its download.
* Changed the Mods page to say per mod whether it is in the game yet. One whose files are all overwritten by other mods says so.
* Removed the Open library button. The library is under Settings, Folders, and each mod has Open its files.

Why: NVForever and F3Forever run these games without Wine, and trying one should not cost you the setup you already have. Two builds of two games did not fit in the old tabs, so the window changed with it.

## 2026.12.23 - v0.6.0 - Fallout: New Vegas, and a review of everything else

* SECURITY: Fixed a mod's installer being able to write outside the mod library with a path like `../../`. Such a mod is refused now.
* Added Fallout: New Vegas, picked at the top left: base setup, mods, load order, Config page and Nexus links, with its own library, mod folder, frame cap and ini fixes. It has not been run on a real copy yet.
* Added New Vegas setup steps: ini fixes, the 4GB Patcher (its Linux build runs without Wine), xNVSE from your download or GitHub, uncompressed archives, a frame cap, and optional ESM Fixes through SulfurNitride's MPI installer.
* Added splitting for New Vegas archives that get too big for the game once uncompressed. The extra part is added to `SArchiveList` in Fallout.ini and Fallout_default.ini.
* Added Play, which starts the game through Steam, Heroic, Lutris or Bottles.
* Added Undo to the setup steps, and `--cli undo STEP`. The exe is kept in the library before a patcher changes it.
* Added "Install the ... in your mod folder" for the recommended mods, with a New Vegas list and Fellout on the Fallout 3 one.
* Added Check for updates on the Mods page, using your Nexus API key.
* Added a Wine prefix setting, for a copy whose prefix is not found or is the wrong one.
* Added detection of Epic Games copies installed through Heroic.
* Added warnings for New Vegas Stutter Remover and NVAC.
* Changed installing a newer download of a mod to replace the old one in its place. Settings files that differ are kept in the library's `old_settings` folder.
* Changed the patchers to run with the Proton version that made the game's prefix, when it is still installed.
* Changed `--patcher`, `--fose` and `--esm-patcher` to `--archive STEP=FILE`. The old ones still work.
* Changed the setup step for FOSE to say when 1.2 is installed instead of 1.3 beta 2.
* Changed the fo3_linux step to say when the installed plugin is not the one this version comes with, so an update does not leave the old one in the game.
* Fixed the load order being scrambled by every Deploy when the library and the game are on different drives.
* Fixed Purge, and turning a mod off and on, losing the place of its plugin in the load order.
* Fixed Deploy losing track of files if it was interrupted.
* Fixed downloads that were cut off being treated as complete.
* Fixed Nexus downloads failing when the file name has a space in it.
* Fixed one file spelled two ways in a mod, like `Textures/A.dds` and `textures/a.dds`, going in twice.
* Fixed Proton 10 being treated as older than Proton 9.
* Fixed a copy of the game picked with Browse being forgotten on restart.
* Fixed an unknown Heroic prefix quietly using `~/.wine`.
* Fixed the Config page being able to write a rounded value for a setting you did not touch.
* Fixed the frame cap step never showing as done with the cap turned off.
* Fixed the decompress step not checking free space on the drive the originals are kept on.
* Fixed the Version column on the Mods page being empty.
* Fixed the window freezing while a Nexus API key is checked.
* Fixed fo3_linux giving up its tick fix to any plugin with "stick" in its name, such as a joystick mod, and not seeing `bTickFix` written in another case.
* Fixed fo3_linux leaving a lookup table half resized if one of its writes failed. It is put back whole now.
* Fixed fo3_linux calling into Windows' timer library while the game is closing.

Why: Fallout 3's base is working in the game, so New Vegas is next. Reading all the code first turned up the bugs above, and fixing them before a second game was built on top was cheaper than after.

## 2026.12.22 - Changelog in the Better Changelogs format

* Changed this file from the Keep a Changelog format to Better Changelogs: one dated entry per update, a flat list, and a reason for each.
* Changed the release steps in the README and the changelog notes in maintenance.md to match.

Why: The project follows the Better Changelogs standard now.

## 2026.12.22 - v0.5.0 - Config page

* Added a Config page and `--cli config` for settings the game keeps in its own ini files, so the old Windows launcher is not needed for them.
* Added field of view settings: world FOV, arms and weapon FOV, and Pip-Boy FOV, in Fallout.ini.
* Added display settings: resolution with a button for the current screen's size, full screen and v-sync, in FalloutPrefs.ini.
* Added a setting to turn off mouse acceleration, in Fallout.ini.
* Added a setting to skip the logo videos at start, in Fallout.ini.
* Added Game defaults, which fills in the copy's own values from its Fallout_default.ini. Turning a toggle off puts back the game's own lines.
* Added a check that refuses to save while the game runs, since the game writes its settings back when it exits.
* Added a FalloutPrefs.ini.flm-backup copy on the first change to that file, the same as Fallout.ini.
* Changed the page to write only settings that were changed, so a value missing from a file is never replaced by a placeholder.
* Changed the history from changes.md to CHANGELOG.md.

Why: FOV and the other everyday settings had no place in the app, and the game's own launcher runs badly under Proton.

## 2026.12.21 - v0.4.0 - ESM Patcher fixes

* Fixed the ESM Patcher not starting under Flatpak protontricks. It runs from a copy inside the game folder now, since the Flatpak has its own /tmp and printed "Could not translate the specified Unix filename".
* Fixed the ESM Patcher step ending with "Setup: done" after an exit code of 1. It only counts as done when a master file changed, tries the next way to run it like the Anniversary Patcher does, and fails with what was tried if none worked.
* Added a backup of the six master files to the library's esm_originals folder before the ESM Patcher runs, as the patcher's page asks.
* Added the `flatpak override` command for the Steam library to the error when Flatpak protontricks cannot see a program's folder.
* Changed the output to name the Data folder to give the ESM Patcher's two folder boxes.

Why: The ESM Patcher failed under Flatpak protontricks with a path error, and setup still said it was done.

## 2026.12.21 - v0.3.0 - Decompress fix for the vanilla archives

* Fixed decompressing stopping with "incomplete or truncated stream" in Fallout - Meshes.bsa. Files Bethesda's tool packed without the end of their zlib stream are inflated to their full size the way the game reads them, and listed in the output.
* Fixed a damaged file stopping the whole archive. It stays compressed, byte for byte, marked per file, and the rest of the archive is still decompressed.
* Fixed partial files being left behind when a decompress fails or is stopped. The next run also clears any left by an older version.
* Changed archives to be written data first and records after, so each file's size is settled while it is inflated, in one pass.
* Changed the decompress step to count as done once the archive as a whole is uncompressed, even if one damaged file stays compressed.

Why: Some files in the vanilla archives are packed incorrectly, and the step failed partway through on a Steam copy.

## 2026.12.21 - v0.2.0 - Mod folder, FOSE from your own download, patcher and download fixes

* Added a mod folder per game, set on the Settings page or with `--cli mod-folder`. The Mods page lists it, archives as downloaded and extracted folders, with the Nexus id and whether each is installed, plus Install ticked, Open mod folder and Refresh. `--cli available` lists it in a terminal.
* Added Install folder and Open library to the Mods page. An extracted folder installs as it is.
* Added finding the Anniversary Patcher, FOSE and the ESM Patcher in the mod folder by their Nexus id. Pick the archive also takes a file inside an extracted folder.
* Added `--cli setup --fose ARCHIVE`.
* Added the full output of each patcher run to the library's logs folder.
* Changed FOSE to come from the player's own download (Nexus 8606 or fose.silverlock.org). FLM-Manager only downloads it when none is picked or found.
* Changed the output window to leave out Wine's chatter and crash dumps.
* Changed the mod folder list on the Mods page to be taller.
* Fixed CERTIFICATE_VERIFY_FAILED on openSUSE, for FOSE and Nexus downloads alike. Downloads use the system's CA certificates on any distro (Debian, openSUSE, Fedora and Arch paths, then certifi bundled in the AppImage).
* Fixed the patcher step stopping at Flatpak protontricks when it is not installed. It keeps trying the next runner until the exe is actually patched.
* Fixed the protontricks `flatpak override` hint being buried. The step shows the command when protontricks cannot see the Steam library.

Why: Mods kept in one download folder had to be picked one at a time, FOSE's download failed with a certificate error, and the patcher only ran on the third try.

## 2026.12.21 - v0.1.0 - Fallout 3 base setup, fo3_linux and FLM-Manager

* Added the repository layout after Silent_Hill_Linux_Mods: a folder per game, shared C++ in common/, a MinGW cross build with CMake, the app in manager/, and a build workflow that runs checks on pushes and attaches release files only when run by hand on a tag.
* Added fo3_linux, a FOSE plugin written from scratch: a tick fix for the 64 Hz micro stutter, Fallout Stutter Remover's hashtable sizes applied all or nothing per table, fast exit through FOSE's exit messages, and Stutter Remover's renderer lock skip as an experimental option, off by default. It steps aside for lStewieAl's tick fix and Stutter Remover when they are installed.
* Added FLM-Manager, a PyQt6 app and command line that finds Fallout 3 in Steam (native and Flatpak), Heroic, Lutris, Bottles and ~/Games, and its Wine prefix.
* Added the base setup steps behind one Go button: the game ini fixes (archive invalidation, mod NPC faces, the multi-core crash fix), the Fallout Anniversary Patcher, FOSE 1.3 beta 2, fo3_linux, the game's archives rewritten uncompressed, a 60 FPS cap through dxvk.conf, and the optional ESM Patcher.
* Added running the patchers through protontricks, Proton, Heroic's Wine, Bottles or Wine.
* Added a mod manager: zip, 7z and rar archives, FOMOD installers with a wizard, a library outside the game, deploy by hard link or copy with game files backed up, purge, conflict priority, paths matched without regard to case, and edits to deployed ini files kept.
* Added load order handling: plugin headers read, plugins.txt written, the order set by file dates as the game reads it, missing, inactive and late masters flagged, and a sort that keeps the player's order where it can.
* Added notes about known mods: the New Vegas build of Fellout, Fellout's Broken Steel add-on, and leftover Stutter Remover, ArchiveInvalidation Invalidated and LIVE Disabler files.
* Added Nexus Mod Manager Download links, handled with the player's API key, free accounts included.
* Added tests that run without the game: the tick arithmetic and the address table (C++), and the app's core on a fake Steam install and prefix (Python).
* Added the README, SETUP_GAME, PLAN and RE_NOTES for Fallout 3, the app's README, and maintenance.md.

Why: The mods in the original bundle date from 2009 to 2011. Some are obsolete, Fallout Stutter Remover crashes current systems, and the maintained ones are installed from their sources rather than remade.
