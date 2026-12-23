# New Vegas: plan and status

## Status

Built, with every step tested on a fake game and prefix (`manager/tests/test_new_vegas.py`). Nothing here has touched a real copy of the game yet. The checks below are what is left before it counts as working.

## In-game checks

Steam native first, then Steam Flatpak and GOG through Heroic. Epic if someone has it.

1. FLM-Manager finds the game and its prefix, and the exe reads 1.4.0.525.
2. 4GB Patcher, Linux build: runs, and the step says "4GB aware and loads xNVSE". Note the file name of the program in the archive and whether it waits for a key at the end. Then the Windows build the same way.
3. Undo on the patcher step: the exe matches a fresh verify, byte for byte (`cmp`).
4. xNVSE with no archive picked: downloads from GitHub. `GetNVSEVersion` in the console answers 6, and `nvse.log` is in the game folder.
5. Decompress: note which archives get split and into what. Walk around Goodsprings and Freeside: no red markers, no missing textures.
6. Open the game's own launcher, let it reset the video settings, and check the split archives are still in `SArchiveList`.
7. Undo on decompress: the archives match a fresh verify, and the extra ones are gone.
8. Install NVTF and its INI, and compare frame times with and without it at 60 FPS.
9. Raise the frame cap to 120 with NVTF in, and check the physics (throw something, walk into cans).
10. ESM Fixes through the MPI installer: note what is in the installer's archive (command line, window or both), and that the fixed masters load.
11. YUP and Unofficial Patch NVSE Plus from archives, deploy, and a new game starts.
12. Game settings page: set the world FOV to 90, load a save, and check it holds. The same with JIP LN's `FalloutCustom.ini` in place.
13. Purge: the game folder matches a fresh verify, apart from the patched exe and the archives.

## Next for New Vegas

- The sound effects. FNV BSA Decompressor re-encodes some that the game fails to play. Find out if the Ogg library mods for xNVSE fix that at the source; if they do, recommend one of those. If not, FNV BSA Decompressor ships as an `.mpi` too, and SulfurNitride's installer has been tested with it, so the step could offer to run that in place of ours.
- lStewieAl's Tweaks: confirm its Nexus id and link the page directly, not a search.
- Profiles: separate mod lists and load orders.
- NVForever's checks are in [Forever_Builds/PLAN.md](../Forever_Builds/PLAN.md).

## Tale of Two Wastelands

We won't rebuild it. The goal is making it easy to install here, and the hard part already exists: SulfurNitride's [TTW_Linux_Installer](https://github.com/SulfurNitride/TTW_Linux_Installer) reads TTW's `.mpi` package natively, no Wine needed. The ESM Fixes step already runs the same program.

1. Take both games from this app, Fallout 3 and New Vegas, and check they are fit for it. The installer needs the stores' own files, so the ESM patches and maybe the decompressed archives have to be undone first. Both have an Undo now.
2. Run `mpi_installer install --mpi TTW.mpi --fo3 ... --fnv ... --dest ...` into a folder in New Vegas's library.
3. Add the result as a mod at the top of New Vegas's list.
4. The New Vegas / TTW build of Fellout in the original zip (`Fellout-Full.esp`, masters FalloutNV.esm through TaleOfTwoWastelands.esm) belongs here. The manager already flags it in Fallout 3.
