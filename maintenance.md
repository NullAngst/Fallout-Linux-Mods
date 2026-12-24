# Maintenance

A checklist for every couple of months, so the tools keep working as FOSE, xNVSE, the patchers, Proton, Wine and Nexus move on. It takes about an evening with both games installed.

## Prerequisites

- The repo cloned, and the build tools from the README's Building section.
- Fallout 3 and New Vegas installed through Steam, set up with FLM-Manager once (Fallout_3/SETUP_GAME.md, Fallout_New_Vegas/SETUP_GAME.md).
- `shellcheck` and `pyflakes` installed (`pip install pyflakes`).

## Checklist

1. Pull the latest main and build: `cmake -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=cmake/mingw-i686.cmake && cmake --build build`.
2. Run `bash tools/check_exports.sh build`. It fails if the plugin lost an export or picked up an import Wine handles badly.
3. Run the tests, the same ones the check job runs:
   `g++ -std=c++20 -O2 -Wall -Wextra -I Fallout_3/src Fallout_3/tests/tick_math_test.cpp -o tick_math_test && ./tick_math_test`,
   then `g++ -std=c++20 -O2 -Wall -Wextra -I Fallout_3/src Fallout_3/tests/addresses_test.cpp Fallout_3/src/addresses.cpp -o addresses_test && ./addresses_test`,
   then `FLM_REQUIRE_SANDBOX=1 FLM_REQUIRE_WINDOW=1 python3 -m unittest discover -s manager/tests`. The two variables make the sandbox and window tests fail, not skip, when bubblewrap or PyQt6 is missing.
4. Run `find . -name '*.sh' -not -path './build/*' -exec shellcheck {} +` and `python3 -m pyflakes manager`, and fix anything they flag.
5. FOSE: check its Nexus page (`FO3_FOSE_NEXUS` in `sources.py`) still holds the 1.3 build and the file name still carries the id, which is how the Setup page finds it in the mod folder. Check `FOSE_URL` in `manager/flm_manager/sources.py` still downloads (`curl -fIL` it) and that fose.silverlock.org has no newer beta. A newer FOSE that supports 1.7.0.4 directly would make the Anniversary Patcher step optional: change its default in `components.py` and say so in the READMEs.
5.5. xNVSE: check `XNVSE_RELEASE_API` in `sources.py` still answers and the release's archive still holds `nvse_loader.exe` and `nvse_1_4.dll` (`--cli setup -t fnv --steps xnvse` with no archive in the mod folder does both).
6. Anniversary Patcher: read its Nexus page (`sources.FO3_ANNIVERSARY_PATCHER`) for a new version. If Steam, GOG or Epic shipped a new exe, the patcher may need an update first; the Setup page shows the exe version it sees.
6.5. New Vegas 4GB Patcher and Epic Games Patcher: read their Nexus pages for a new version, and check the Linux build is still offered. `steps/exe_patcher.py` picks the program out of the archive by its kind, not its name, but looks for "linux" in the download's name when there are several.
6.6. MPI installer (`MPI_INSTALLER`): check its command line is still `install --mpi X --fnv G --dest D` in its README, which `steps/fnv_esm_fixes.py` uses.
7. Nexus ids: open every page in `sources.py` and `recommended.py` and check it is still the mod named. For the two linked by search (Command Extender, ButcherPete), if the id is now certain, move it to `sources.py`.
8. Nexus API: run `flm-manager --cli nxm` with a fresh Mod Manager Download link (or use the button in the window) and confirm the download starts. Changes to the download link endpoint show up here first.
9. lStewieAl's Tweaks: check its ini still names the tick fix `bTickFix`, which `Fallout_3/src/coexist.cpp` looks for. If it moved or renamed it, update the scan.
9.5. New Vegas Tick Fix: check it is still maintained. It is the reason there is no New Vegas plugin here; if it dies, that decision needs another look.
10. Proton and protontricks: check `protontricks-launch --appid 22370` (22380 for New Vegas) still runs a program, and that Proton still ships its `proton` script at the top of each version folder, which `wine.py` falls back to.
11. Heroic: check `GamesConfig/<app>.json` still holds `winePrefix` and `wineVersion` with `bin` and `type`, which `prefix.py` and `wine.py` read, that Epic installs are still listed in `legendaryConfig/legendary/installed.json`, which `finder.py` reads, and that `heroic://launch?appName=...&runner=...` still starts a game, which `launch.py` uses. Lutris: check games are still `.yml` files with `exe:` and `prefix:`.
12. Run FLM-Manager on the Steam install, press Check again, play ten minutes, quit to the desktop, and read `fo3_linux.log`: the tick fix on (or left to Stewie's), 7 of 7 code sizes and 4 of 4 live tables, and "Fast exit: ending the process" at the end.
12.5. The same for New Vegas: Check again, start it with Play, and type `GetNVSEVersion` in the console.
13. Install one FOMOD mod and one plain mod, deploy, purge, and check the game folder is as it was.
13.1. Game settings page: set the world FOV to 90 and skip intro on, start the game, load a save, and check the FOV holds after loading and the logos are gone. If a setting stopped working (a Fallout 3 update, or lStewieAl's Tweaks taking it over), fix its line in `game_config.py` and the table in `Fallout_3/README.md`.
13.5. Certificates: the AppImage's Python was built on Ubuntu and does not know other distros' CA paths. `CA_BUNDLES` in `downloads.py` lists the known ones, with certifi (bundled by `build_appimage.sh`) as the fallback. Run `./FLM-Manager-x86_64.AppImage --cli nxm` or a FOSE fallback download on a non-Debian distro; a CERTIFICATE_VERIFY_FAILED means a path is missing from the list.
13.7. NVForever and F3Forever: `--cli forever versions -t fnv` and `--cli forever versions nightly` should list releases. If one comes back empty, their asset names changed (`ASSET_END` and `SUMS` in `forever/releases.py`) or a repository moved (`sources.py`). F3Forever getting a stable release needs no change here, only in `Forever_Builds/README.md`, which says it has none.
13.8. Get both, start both, and check the log in the library's `logs/` says it read the Mod Organizer 2 profile and the archive list, and that reports are off (`NVF_REPORTS=0`). Those are `--mo2` and `--profile`, passed in `forever/build.py`. Then read their release notes since last time for new options, new places they write to, and new uses of the network. If F3Forever's say it imports Fallout 3 saves, try one, then set `reads_old_saves` in `forever/project.py` and change "Your saves" in `Forever_Builds/README.md`.
13.8.5. Go through "To report to F3Forever" in `Forever_Builds/PLAN.md`, and take out what a new version fixed. For the controllers: start a build with an Xbox-style pad plugged in and check its log has no "No mapping found" for it.
13.9. The sandbox: compare `forever/sandbox.py` with `add_base_fs`, `add_dns` and `build_sandbox` in AppImageContain (NullAngst/shell_functions), and bring over anything fixed there. Check `GLIBC_NEEDED` against what the engine asks for: `objdump -T forever/engine/nvforever | grep -o 'GLIBC_2[.0-9]*' | sort -Vu | tail -1`.
14. The AppImage: the build workflow builds it on ubuntu-22.04 so it runs on older systems too. If GitHub retires that image, move to the oldest one left and note it here. Start the newest test build on a current distro and an older one.

## Files to keep in step

- `manager/flm_manager/games.py` names the plugin's build path and ini; `CMakeLists.txt` and `Fallout_3/CMakeLists.txt` decide where it is built. Change both together.
- `manager/flm_manager/known_mods.json` holds the mod notes; both games' READMEs list what it knows about.
- `manager/flm_manager/components.py` holds each game's setup steps; both games' READMEs have the same list as a table, and their SETUP_GAME.md the step keys.
- `tools/package.sh` and the workflow's release step name the release files; the root README lists them.
- `manager/flm_manager/forever/sandbox.py` decides what a Forever build can reach; the list in `Forever_Builds/README.md` says the same in words. Change both together.
- `manager/flm_manager/games.py`'s `bundled()` lists every file the AppImage carries besides the code: fonts, icons, the plugin. A new one has to be added there.
- `manager/flm_manager/game_config.py` holds the Game settings page's settings; `Fallout_3/README.md` has the same list as a table.
- `CHANGELOG.md` follows Better Changelogs (https://github.com/NullAngst/Better_Changelogs): every update gets its own dated entry, newest first, with a flat list and a `Why:` line. Only an update that is a build gets a version in its header, the same as its git tag.
