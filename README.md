# Fallout Linux Mods

Tools that turn your store copy of Fallout 3 or New Vegas into a patched, stable, moddable base on Linux, and a mod manager to build on top of it. An easier way into Tale of Two Wastelands comes next.

It also installs [NVForever and F3Forever](Forever_Builds/), new engines that run both games without Wine, beside the original and locked in a sandbox.

Nothing here ships the games or anyone else's mods. You bring your own copy of the game, and mods that do not allow redistribution are downloaded with your own Nexus account.

## What you get

| Game | What it does | Set it up |
|---|---|---|
| **Fallout 3** (Steam native, Steam Flatpak, GOG through Heroic, Lutris or Bottles) | A one-click base setup: the game ini fixes, the Anniversary Patcher run for you, FOSE, our fo3_linux plugin against 60 FPS micro stutter, the game's archives stored uncompressed, a frame cap. Then a mod manager with FOMOD installers, load order and Nexus downloads, and a page for FOV, resolution, mouse acceleration and intro videos | [Fallout_3](Fallout_3/) |
| **Fallout: New Vegas** (the same stores, and Epic through Heroic) | New, and not yet tried on a real copy. The same one-click setup: ini fixes, the 4GB Patcher's Linux build, xNVSE, uncompressed archives, a frame cap, optional ESM Fixes. Then the same mod manager and settings | [Fallout_New_Vegas](Fallout_New_Vegas/) |
| **NVForever and F3Forever** (beside either game) | A second build of the game on a new engine: its own clone of your files, your mods carried over, updates from GitHub, a sandbox with no network, and one button to take it out again | [Forever_Builds](Forever_Builds/) |
| **Tale of Two Wastelands** | Planned: we will not rebuild it, only make installing and running it easier | [Fallout_New_Vegas/PLAN.md](Fallout_New_Vegas/PLAN.md) |

## Getting started

1. Download `FLM-Manager-x86_64.AppImage` from the [releases page](https://github.com/NullAngst/Fallout-Linux-Mods/releases).
2. Make it runnable: `chmod +x FLM-Manager-x86_64.AppImage`, or tick "Allow executing file as program" in its file properties.
3. Start the game once from its store and quit at the main menu, so it writes its ini files.
4. Run FLM-Manager and pick Original under your game on the left. It finds your copy, shows the base setup steps, and Go runs them. [Fallout_3/SETUP_GAME.md](Fallout_3/SETUP_GAME.md) and [Fallout_New_Vegas/SETUP_GAME.md](Fallout_New_Vegas/SETUP_GAME.md) walk through it, including the two downloads each game needs.

Now the game is patched, loads its script extender by itself, and the Mods page is ready for whatever you want on top.

## What you need

- A 64-bit Linux desktop. I use openSUSE Tumbleweed with an AMD card; any distro should do.
- Fallout 3 or New Vegas from Steam (native or Flatpak) or GOG (through Heroic, Lutris or Bottles), with the DLC if you have it.
- Something that can run a Windows program for the patchers: Proton through Steam, protontricks, Wine, Heroic's Wine, or Bottles. Whatever already runs your game is enough. New Vegas's patcher has a Linux build and doesn't need this.
- A free Nexus Mods account for the patchers and the mods you add.
- For NVForever or F3Forever: bubblewrap, a Vulkan driver and glibc 2.39 or newer.

## Something wrong?

[Fallout_3/README.md](Fallout_3/README.md), [Fallout_New_Vegas/README.md](Fallout_New_Vegas/README.md) and [Forever_Builds/README.md](Forever_Builds/README.md) have troubleshooting sections. If that does not sort it, [open an issue](https://github.com/NullAngst/Fallout-Linux-Mods/issues) with the FLM-Manager output attached, and `fo3_linux.log` from the game folder for Fallout 3.

## Credits

- lStewieAl: the Fallout Anniversary Patcher and the New Vegas Epic Games Patcher, which the base setup runs, and lStewieAl's Tweaks, which fo3_linux steps aside for.
- Ian Patterson, Stephen Abel and Paul Connelly: FOSE, installed from your own download.
- SkyRanger-1: Fallout Stutter Remover, whose research (the 64 Hz timer, the hashtable sizes, the renderer lock) fo3_linux rewrites. None of its code is used.
- Timeslip and the ArchiveInvalidation Invalidated author, whose fixes are now ini lines here.
- hairylegs222 and the Tale of Two Wastelands team: the Updated Unofficial Fallout 3 Patch and the ESM Patcher, which FLM-Manager installs from your downloads.
- RoyBatty and LuthienAnarion: the FNV 4GB Patcher, and pandastic4 for its Linux build.
- The xNVSE team: xNVSE, installed from your download or its GitHub releases.
- carxt, lStewieAl and jazzisparis: New Vegas Tick Fix, which is why New Vegas needs no plugin of ours.
- SulfurNitride: the Linux installer for `.mpi` packages, which the ESM Fixes step runs.
- LootJunkieAzza and contributors: NVForever and F3Forever, installed from their own GitHub releases.
- The Viva New Vegas guide, for what a New Vegas base needs today, and the Mod Organizer 2 and LOOT projects, whose source settles how each store's build keeps its files.
- IBM Plex by IBM (SIL Open Font License), the window's typeface, in `manager/fonts`.
- 7-Zip by Igor Pavlov (LGPL), bundled in the AppImage for 7z and rar archives.

## For contributors

### Building

Everything cross-compiles on Linux. No Windows machine or Visual Studio is needed.

1. Install MinGW-w64, CMake, Ninja and Python 3 with PyQt6. On openSUSE: `sudo zypper install mingw32-cross-gcc-c++ cmake ninja python3-qt6`, or whichever your package manager calls them (`sudo apt install mingw-w64 cmake ninja-build` on Debian and Ubuntu, then `pip install PyQt6`).
2. `cmake -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=cmake/mingw-i686.cmake`
3. `cmake --build build`
4. `bash tools/check_exports.sh build`, to confirm the plugin exports what FOSE calls and imports nothing Wine handles badly.
5. `cd manager && python3 -m flm_manager`, to run FLM-Manager from the checkout. It uses the plugin you just built.
6. `bash manager/build_appimage.sh dev dist` builds the AppImage.

The tests run without either game: `python3 -m unittest discover -s manager/tests`, and the two C++ ones in [maintenance.md](maintenance.md). [maintenance.md](maintenance.md) has the regular checks, [CHANGELOG.md](CHANGELOG.md) the history.

### Making a release

GitHub Actions builds the release files. It never builds on a tag push; you start it by hand on a tag you made.

1. In [CHANGELOG.md](CHANGELOG.md), add the version to the newest entry's header: `## 2027.01.05 - v1.2.0 - description`.
2. Go to Releases and click Draft a new release.
2.5. Create a new tag there with that version, like `v1.2.0`. Set the title to the header without the date (`v1.2.0 - description`), paste everything under that header as the notes, plus any entries without a version below it down to the previous version, headers included. Publish the release.
3. Go to Actions and click the build workflow.
4. Click Run workflow, pick that tag under "Use workflow from", and run it.

The workflow builds from that tag and attaches `FLM-Manager-x86_64.AppImage` and `fo3_linux.zip` to the release. Run it on a branch and it stops with an error; run it on a tag with no release and it tells you to make the release first. Rerunning on the same tag replaces the files.

Versions bump the minor number every release: v1.1.0, v1.2.0, v1.3.0. After x.9.0 comes the next major (v1.9.0 to v2.0.0). No patch releases.

## License

GPL-3.0, see [LICENSE](LICENSE). Bethesda's files and other people's mods never go in this repo or its releases.
