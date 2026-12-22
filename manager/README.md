# FLM-Manager

A small app that sets Fallout 3 up for modding on Linux and manages the mods afterwards: base setup steps with one Go button, a mod library with FOMOD installers, a load order page, and Nexus Mod Manager Download links. It is meant to replace Nexus Mod Manager, FOMM or Vortex for these games, with no Windows tools needed to run it.

## What you need

- A 64-bit Linux desktop, on Wayland or X11.
- Fallout 3 from Steam or GOG, started once.
- For the patcher steps: something that runs Windows programs (Proton through Steam, protontricks, Heroic's Wine, Bottles, or Wine).
- For 7z and rar mods outside the AppImage: 7-Zip (`7zz` or p7zip) or libarchive's `bsdtar`. The AppImage carries 7-Zip.

## Install

1. Download `FLM-Manager-x86_64.AppImage` from the [releases page](https://github.com/NullAngst/Fallout-Linux-Mods/releases).
2. `chmod +x FLM-Manager-x86_64.AppImage`, or tick "Allow executing file as program" in its file properties.
3. Run it.

If it does not start and says something about FUSE, your system lacks libfuse2. Install it (`sudo zypper install libfuse2` on openSUSE, `sudo apt install libfuse2` on Debian and Ubuntu, or whichever your package manager calls it), or run it with `--appimage-extract-and-run` on the end.

## Using it

At the top, the game copy it found. Find looks again; Browse picks a folder. The line under it names the store, the exe version, the Wine prefix and where the mod library lives.

1. **Setup.** The base setup steps, each with a checkbox and whether it is done. Press Go to run the ticked ones in order. [Fallout_3/README.md](../Fallout_3/README.md) says what each does.
2. **Mods.** At the top, your mod folder (set on Settings): every archive and extracted folder in it, with its Nexus id and whether it is installed. Tick and press Install ticked. Open mod folder opens it in your file manager. Below, the library, lowest priority first. Install archive or Install folder takes one from anywhere (or drop archives on the list), tick to enable, Up and Down to choose who wins a conflict, then Deploy. Open library opens where the installed copies live. Purge takes everything out of the game folder and puts back what mods replaced.
3. **Plugins.** Active plugins and load order. Drag, tick, Sort, Save. Red lines are problems that crash the game at the menu; amber lines are notes about specific mods.
4. **Config.** FOV, resolution, full screen, v-sync, mouse acceleration and the logo videos, written to the game's own `Fallout.ini` and `FalloutPrefs.ini`. Game defaults fills in the copy's own values; Save writes only what you changed. Close the game first.
5. **Settings.** Your mod folder, your Nexus API key, the Mod Manager Download handler, the frame cap, whether to keep the original archives, which ini fixes to apply, and fo3_linux's options.

The output at the bottom shows everything each job does, as the command line would.

### Nexus downloads

1. Make a personal API key on your Nexus account ("Get a key" on the Settings page opens the page), paste it in, press "Check the key", then Save settings.
2. Press "Handle Mod Manager Download links".
3. On any Fallout 3 file page on Nexus, press Mod Manager Download. FLM-Manager downloads the file into the library and installs it; the Anniversary Patcher and ESM Patcher go to the Setup page instead.

Free accounts work. The key is stored in `~/.config/flm-manager/settings.json`, readable only by you.

## The command line

`./FLM-Manager-x86_64.AppImage --cli` followed by `find`, `status`, `setup`, `mod-folder`, `available`, `config`, `install`, `list`, `enable`, `disable`, `remove`, `deploy`, `purge`, `plugins`, `nxm` or `register-nxm`. [Fallout_3/SETUP_GAME.md](../Fallout_3/SETUP_GAME.md) has examples. From source: `cd manager && python3 -m flm_manager --cli status`.

## Where things live

- `~/.local/share/flm-manager/fo3/<game folder> <id>/`: the library for one install. `mods/` holds each mod's files, `downloads/` the archives, `backup/` the game files mods replaced, `bsa_originals/` the archives before decompressing, `logs/` the full output of each patcher run, `state.json` the mod list and `deployed.json` what is in the game.
- Your mod folder: wherever you set it. FLM-Manager only reads it; archives stay where you put them.
- `~/.config/flm-manager/settings.json`: the app's settings.
- In the game's prefix: `Documents/My Games/Fallout3/Fallout.ini` and `FalloutPrefs.ini` (and their `.flm-backup` copies) and `AppData/Local/Fallout3/plugins.txt`.

## Running it from source

With Python 3 and PyQt6 (`pip install PyQt6`): build the plugin (root README, Building), then `cd manager && python3 -m flm_manager`. Tests: `python3 manager/tests/test_core.py` from the repository root.

To build the AppImage yourself: `bash manager/build_appimage.sh v1.0.0 dist`. It installs PyInstaller with pip if needed and fetches 7-Zip and appimagetool from their GitHub releases.

## How it is put together

One feature per file in `flm_manager/`. The core needs only the Python standard library; only the window needs PyQt6.

| File | Does |
|---|---|
| `finder.py`, `prefix.py` | Finds the game in each store, and its prefix folders |
| `components.py` | The base setup steps |
| `ini_fixes.py`, `bethesda_ini.py` | The ini changes, and an ini editor that touches only the lines it changes |
| `game_config.py` | The Config page's settings: what each one writes, the game's defaults, the running-game check |
| `bsa.py`, `decompress.py` | Bethesda archives, read and written; decompressing the game's own |
| `wine.py` | Running the patchers with whatever runs the game |
| `library.py`, `deploy.py` | The mod library; putting mods into the game and taking them out |
| `mod_folder.py` | Your download folder: what is in it, Nexus ids from file names |
| `fomod.py` | FOMOD installers: reading, conditions, choices to files |
| `plugins.py` | Plugin headers, plugins.txt, load order by date, master checks |
| `known_mods.py`, `known_mods.json` | Notes about specific mods |
| `nexus.py`, `downloads.py` | nxm links, the Nexus API, downloads, and finding the system's CA certificates |
| `sources.py` | Every URL and Nexus id the app uses |
| `cli.py`, `app.py` and the `*_page.py` files | The command line and the window |
