# Fallout: New Vegas

A patched, stable base for New Vegas on Linux, set up by FLM-Manager, for anyone who wants to mod it without running Windows mod managers.

This is the first version of it. The setup steps are tested on a fake copy of the game. Nobody has run them on a real one yet, so expect rough edges, and see [PLAN.md](PLAN.md) for what still has to be checked in the game.

## Install

1. Start the game once from Steam, Heroic, Lutris or Bottles and quit at the main menu, so it writes its ini files.
2. Run FLM-Manager and pick Original under New Vegas on the left.
3. Download the 4GB Patcher and xNVSE from Nexus (the Setup page links both) into one folder, and set that folder on the Settings page. Leave the archives as they came. For the patcher, take the Linux file: it needs no Wine.
4. Press Go.

Now New Vegas can use 4 GB of memory, loads xNVSE by itself, and is ready for the recommended mods under the setup steps. [SETUP_GAME.md](SETUP_GAME.md) goes through it in detail and covers the command line.

## What the base setup does

| Step | What it is | Replaces |
|---|---|---|
| Game ini fixes | Ours. `bInvalidateOlderFiles=1` and a blank `SInvalidationFile`, with a tiny archive first in `SArchiveList`, so loose mod files win; `iNumHWThreads=3`, the value Viva New Vegas uses. `bLoadFaceGenHeadEGTFiles=1` is there too but off by default: turn it on in Settings if a mod's NPCs have heads that don't match their bodies | ArchiveInvalidation Invalidated |
| 4GB Patcher | RoyBatty and LuthienAnarion's patcher. The Linux build runs directly; the Windows one runs under whatever runs your game. It makes FalloutNV.exe 4GB aware and makes it load xNVSE. The exe as it was is kept in the library, and Undo puts it back. GOG's exe is 4GB aware already but still needs this to load xNVSE. The Epic Games build needs lStewieAl's Epic Games Patcher, and the button opens that page instead | |
| xNVSE | The script extender most New Vegas mods need. From the archive you downloaded, or the newest GitHub release when there is none. Your `nvse_config.ini` is kept when you update | NVSE |
| Decompress archives | Ours. The game's own `.bsa` files stored uncompressed, so new areas stream in without inflating on the fly. See below for the ones that get too big | FNV BSA Decompressor, apart from its re-encoded sound effects |
| Frame cap | `d3d9.maxFrameRate` in `dxvk.conf`, 60 by default. The physics misbehave above that until New Vegas Tick Fix is in; with it, raise the cap in Settings. Viva New Vegas advises staying around 120 or below | |
| ESM Fixes | Optional. Ultimate Edition ESM Fixes, put in as a mod. It ships as an `.mpi` package, the format SulfurNitride's Linux installer reads, so you need that download too. A button on the right opens its page. Its author has tested it with Tale of Two Wastelands and the FNV BSA Decompressor, not with this package, so treat it as an experiment | |

Select a step that's done and there's an Undo button on the right.

### Archives that get too big

The game can't read an archive much past 2 GB. Fallout 3's stay under that when they're uncompressed. New Vegas has some that don't, so those are written as two: `Fallout - Meshes.bsa` and `Fallout - Meshes2.bsa`, for example.

The base game only loads the archives named in `SArchiveList`, so the new one is added there, in your `Fallout.ini` and in `Fallout_default.ini`. The second one matters because the game's launcher rebuilds `Fallout.ini` from it. If a new archive ever goes missing from the list, the step says so, and running it again adds it back.

## Why there is no plugin of ours here

fo3_linux exists because Fallout 3 had no maintained replacement for Stutter Remover's fixes in one place. New Vegas does. New Vegas Tick Fix (NVTF) already has the tick fix, the bigger lookup tables and the fast exit, it's open source, and it's kept up to date. Rewriting it would add nothing, so it's first on the recommended list.

## Recommended mods

The Setup page lists them under the steps, with their Nexus pages: NVTF, JIP LN NVSE, JohnnyGuitar NVSE, ShowOff xNVSE, lStewieAl's Tweaks, YUP, FNV Mod Limit Fix, Yvile's Crash Logger and UIO. Download the ones you want into your mod folder and press "Install the ... in your mod folder".

NVTF has two files on its page, the plugin and its INI. You want both.

Two old ones to stay away from: New Vegas Stutter Remover, which Viva New Vegas lists as a cause of periodic crashes, and NVAC, which hides errors that can damage saves. FLM-Manager says so if it finds either.

## Plugins and load order

New Vegas takes its load order from the files' dates, masters first, the same as Fallout 3. One thing differs: a `.nam` file beside a plugin makes the game load it whatever the list says. The DLCs ship with one each, so they show as always on.

There is no LOOT here. Viva New Vegas advises against it for this game, and Mod Organizer 2 leaves it off for New Vegas unless you turn it on. Sort only moves a plugin after the masters it needs.

## Game settings

The Game settings page works as it does for Fallout 3: FOV, resolution, full screen, v-sync, mouse acceleration and the logo videos, in `Fallout.ini` and `FalloutPrefs.ini`.

If you use JIP LN NVSE's `FalloutCustom.ini`, its lines win over the other two. The page shows what is in effect, and changes a line there as well when that file has it.

## NVForever

A new engine that runs New Vegas without Wine can sit beside this one, with your mods. [Forever_Builds/README.md](../Forever_Builds/README.md) covers it.

## Troubleshooting

- **The 4GB Patcher step ran but the exe is not patched.** Verify the game files in Steam or GOG and run it again. Its output is in the library's `logs/` folder (Settings, Folders, Logs). The Epic build needs the Epic Games Patcher.
- **xNVSE is installed but the game doesn't load it.** Check that the 4GB Patcher step says Done. Without it you would have to start `nvse_loader.exe` instead of the game.
- **Red triangles with exclamation marks everywhere.** Those are missing meshes. If the decompress step says an archive is missing from `SArchiveList`, run it again.
- **The game crashes at the main menu after adding mods.** Look at the Load order page. A red line there is a missing or late master.
- **"Wine prefix: Not found".** Start the game once from its launcher. If it still says that, set the Wine prefix by hand on the Settings page.
- **It did not find my game.** Use Browse and pick the folder holding `FalloutNV.exe` and `Data`. It's remembered from then on.

When none of that helps, [open an issue](https://github.com/NullAngst/Fallout-Linux-Mods/issues) with the FLM-Manager output attached.
