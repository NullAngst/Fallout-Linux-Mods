# Fallout 3

A patched, stable base for Fallout 3 on Linux, set up in one go by FLM-Manager, plus fo3_linux, our own FOSE plugin against stutter and hangs.

The idea is a framework: a store copy of the game brought up to the state mod authors expect (1.7.0.3, 4GB aware, FOSE, archive invalidation), with the old helper programs from 2009 to 2011 replaced by current tools and our own code. Other mods go on top through the Mods page.

## Install

1. Start the game once from Steam or GOG and quit at the main menu, so it writes its ini files.
2. Run FLM-Manager and let it find the game.
3. Download the Fallout Anniversary Patcher and FOSE from Nexus (the Setup page links both) into one folder, and set that folder on the Settings page. Leave the archives as they came, no need to extract them.
4. Press Go.

[SETUP_GAME.md](SETUP_GAME.md) goes through it in detail for Steam, Steam Flatpak and GOG, and covers the command line too.

## What the base setup does

| Step | What it is | Replaces |
|---|---|---|
| Game ini fixes | Ours. `bInvalidateOlderFiles=1` and a blank `SInvalidationFile`, with a tiny archive first in `SArchiveList`, so loose mod files win; `bLoadFaceGenHeadEGTFiles=1` so mod NPCs get the right faces; `bUseThreadedAI=1` and `iNumHWThreads=2`, the fix for crashing at start on CPUs with many cores. Your original ini is kept as `Fallout.ini.flm-backup` | ArchiveInvalidation Invalidated |
| Fallout Anniversary Patcher | lStewieAl's patcher, run under whatever runs your game. The Steam, GOG and Epic builds are 1.7.0.4, which FOSE does not support; the patcher takes the exe back to 1.7.0.3, makes it 4GB aware, fixes the mod limit, removes what is left of Games for Windows LIVE, and makes Fallout3.exe load FOSE by itself | Games for Windows LIVE Disabler |
| FOSE 1.3 beta 2 | The script extender, from the archive you downloaded (Nexus 8606 or fose.silverlock.org). With none picked or found, FLM-Manager tries fose.silverlock.org itself | |
| fo3_linux | Ours, see below | Fallout Stutter Remover |
| Decompress archives | Ours. Rewrites the game's own `.bsa` files with every file stored uncompressed, keeping their order, names and flags, so streaming in new areas is a plain read instead of inflating on the fly. A few files Bethesda's tool packed wrong are inflated the way the game reads them; one that cannot be is left compressed as it was. The originals are kept in the library unless you turn that off | FO3 BSA Decompressor |
| Frame cap | Writes `d3d9.maxFrameRate = 60` to `dxvk.conf` in the game folder, using DXVK's own limiter. The engine's physics misbehave above 60 FPS | Stutter Remover's frame limiter |
| ESM Patcher | Optional. hairylegs222's patcher for the game's own `.esm` files, needed by the Updated Unofficial Fallout 3 Patch, run the same way as the Anniversary Patcher. The six masters are backed up to the library's `esm_originals` folder first, and the step only counts as done when they actually changed | |

Steps that can be taken back have an Undo button on the Setup page once they're done: the exe, the archives, the `.esm` files, the ini lines, FOSE and fo3_linux.

Games for Windows LIVE Disabler is gone because current store builds no longer use LIVE (Bethesda removed it from the Steam build in update 1.7.0.4 in 2021; GOG never had it) and the Anniversary Patcher removes the rest. Its DLC mover is not needed either: the DLC already sits in Data.

## fo3_linux

A FOSE plugin, written from scratch in C++20 and built with MinGW on Linux. It takes the parts of Fallout Stutter Remover that still help and leaves out the parts known to crash current systems.

- **Tick fix.** The game measures frame time with `GetTickCount`, which moves in steps of about 15.6 ms, on Windows and on current Wine alike. At 60 FPS that makes every few frames measure 31 ms instead of 16, a steady micro stutter. fo3_linux answers the game's `GetTickCount` in single milliseconds from the high resolution counter, and sets the system timer to 1 ms so the game's sleeps wake on time. It finds the import by reading the exe's own tables, so it needs no game addresses. If lStewieAl's Tweaks has its tick fix on, or Stutter Remover or another tick fix plugin is installed, fo3_linux leaves the tick to them.
- **Bigger lookup tables.** The game sizes many of its hashtables for a far smaller game than it ships and never grows them. fo3_linux gives the tables Stutter Remover tuned more buckets. Every address is checked first and nothing is written if it holds something else; all the sizes that belong to one table change together or not at all; and live tables get their new bucket array from the game's own heap. Only on 1.7.0.3.
- **Fast exit.** Quitting to the desktop saves the game's ini the way the game would, then ends the process instead of running the game's own teardown, where Fallout 3 often hangs or crashes on the way out. It listens to FOSE's own exit messages.
- **Renderer lock (experimental, off).** Stutter Remover found most of its gain on Fallout 3 from skipping one lock in the renderer. That is also the part reported to crash some Windows 10 systems, and it is untested under Wine, so it is off unless you turn it on.

What it does not do, and why: no frame limiter (DXVK's is better and is set up by the frame cap step), no heap replacement (Stutter Remover's never worked on Fallout 3; lStewieAl's Tweaks raises the heap if you want that), no general lock tuning (the part that crashes).

The log is `fo3_linux.log` in the game folder. The last run's log is kept as `fo3_linux.previous.log`.

### Settings

`Data/fose/plugins/fo3_linux.ini`, or the fo3_linux part of FLM-Manager's Settings page. Changes take effect the next time the game starts.

| Setting | Default | What it does |
|---|---|---|
| `[TickFix] Enabled` | 1 | The tick fix |
| `[TickFix] TimerResolutionMs` | 1 | System timer resolution to ask for, 0 to 5 (0 leaves it alone) |
| `[Hashtables] Enabled` | 1 | Bigger lookup tables |
| `[Exit] FastExit` | 1 | Fast exit |
| `[Experimental] SuppressRendererLock` | 0 | Skip the renderer lock |
| `[Log] Debug` | 0 | More detail in the log |

## The mod manager

Set the folder you keep your downloads in on the Settings page (mine is `~/Games/Fallout_Mods/Fallout_3`) and the Mods page says how many downloads in it aren't installed yet. Look and install lists them: archives as downloaded and folders already extracted. Tick and press Install ticked. Open mod folder, at the bottom left, opens the folder in your file manager.

The Mods page installs archives (zip, 7z, rar) and extracted folders, runs FOMOD installers with their pictures and options, and keeps every mod in its own folder in a library outside the game. Deploy links the enabled ones into the game (copies them when the library sits on another drive), lower in the list winning conflicts. Drag a mod to move it. Any game file a mod replaces is backed up first. Purge puts the game folder back exactly as it was. Edits you make to a mod's ini in the game folder are kept on the next deploy.

Installing a newer download of a mod you already have replaces it where it is in the list. Its old settings files are kept in the library's `old_settings/` folder when the new ones differ. Check for updates asks Nexus whether a newer file replaced the one you installed, using your API key. Select a mod to see its version, what it holds and which files it wins or loses to others; its Nexus page and its files open from there.

Paths are matched without regard to case, so a mod's `Textures/` lands in the game's `textures/` instead of making a second folder Wine would never see.

The Load order page sets the active plugins and the load order. Fallout 3 takes the order from the files' dates, masters first, so Save sets the dates and writes `plugins.txt`. The order is remembered, so a purge, or turning a mod off and on, puts its plugin back where it was. It flags a plugin whose masters are missing, inactive or load after it, which otherwise crashes the game at the menu with no message, and it knows a few mods by name (the New Vegas build of Fellout, which crashes Fallout 3; Fellout's Broken Steel add-on, which Fellout says is required with Broken Steel; leftover Stutter Remover and ArchiveInvalidation Invalidated files).

Mod Manager Download on Nexus works once you add your API key and press "Handle Mod Manager Download links" on the Settings page. Free accounts work: the key and expiry in the link are what let a mod manager download without Premium.

## Game settings

The Game settings page sets what Fallout 3 keeps in its own ini files, so you do not need the old Windows launcher for them:

| Setting | File and line | Notes |
|---|---|---|
| World FOV | `Fallout.ini` `[Display] fDefaultWorldFOV` | 75 is the game's own; around 90 suits 16:9 |
| Arms and weapon FOV | `Fallout.ini` `[Display] fDefault1stPersonFOV` | Raise it with the world FOV if a big weapon clips at the edge |
| Pip-Boy FOV | `Fallout.ini` `[Display] fPipboy1stPersonFOV` | Lower is closer, so a bigger screen |
| Resolution, full screen, v-sync | `FalloutPrefs.ini` `[Display] iSize W`, `iSize H`, `bFull Screen`, `iPresentInterval` | The game makes this file on its first start |
| Mouse acceleration off | `Fallout.ini` `[Controls] fForegroundMouse*` | All four set to 0 |
| Skip the logo videos | `Fallout.ini` `[General] SIntroSequence`, `SMainMenuMovieIntro` | The new game intro still plays |

Close the game before you save: it writes its settings back when it exits, and so does fo3_linux's fast exit. The page refuses to save while it sees the game running. Game defaults fills in this copy's own values from `Fallout_default.ini`; turning a toggle off puts back the game's own lines. The first change to each file keeps the original as `.flm-backup` beside it.

The FOV lines are the ones players report working in Fallout 3. Some report the FOV going back to 75 after loading a save in Bethesda games; if that happens here, say so and fo3_linux can set it on load instead.

From a terminal: `--cli config` lists them, `--cli config world_fov=90 arms_fov=80 skip_intro=on` sets them.

## F3Forever

A new engine that runs Fallout 3 without Wine can sit beside this one, with your mods. [Forever_Builds/README.md](../Forever_Builds/README.md) covers it.

## Troubleshooting

- **The Anniversary Patcher says invalid executable.** The exe is not the current store build. Verify the game files in Steam (Properties, Installed Files) or GOG, then run the step again.
- **The patcher step says nothing can run Windows programs.** Install protontricks (`flatpak install flathub com.github.Matoking.protontricks` works for both Steam builds), or Wine, then try again.
- **The patcher step prints a `flatpak override` command.** Flatpak protontricks cannot see the Steam library the game is in. Run the command it printed (or give it that folder in Flatseal), then press Go again. If Proton is installed, FLM-Manager has already tried that next.
- **The output says "Could not translate the specified Unix filename".** Flatpak protontricks could not see the program's folder. FLM-Manager now runs the patchers from inside the game folder, which protontricks can see once it can see the game; if this still shows, run the `flatpak override` command the step prints.
- **A step failed and the output says little.** The full output of each patcher run, Wine's chatter included, is in the library's `logs/` folder (Settings, Folders, Logs).
- **FOSE is installed but the game does not load it.** FOSE only works on 1.7.0.3. Check the Setup page says the exe is 1.7.0.3 and 4GB aware; if not, run the Anniversary Patcher step. Start the game with Fallout3.exe as usual: after the patcher it loads FOSE by itself.
- **The game crashes at the main menu after adding mods.** Look at the Load order page: a red line there is a missing or late master, the usual cause.
- **Textures from a mod do not show.** Run the game ini fixes step; archive invalidation is what lets loose files win.
- **fo3_linux.log says the fixes at fixed addresses stay off.** The game is not 1.7.0.3. The tick fix and fast exit still work; run the Anniversary Patcher for the rest.
- **"prefix: not found" although the game has been started.** Set the Wine prefix by hand on the Settings page.
- **It did not find my game.** Use Browse and pick the folder holding `Fallout3.exe` and `Data`. It's remembered from then on.

When none of that helps, [open an issue](https://github.com/NullAngst/Fallout-Linux-Mods/issues) with the FLM-Manager output and `fo3_linux.log`.
