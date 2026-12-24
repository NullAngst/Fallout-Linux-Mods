# Forever builds: plan and status

## Status

Built and tested with the real NVForever 0.10.1 and F3Forever nightly-20261223.1, on a made-up copy of each game. Both download, pass their checksum, start inside the sandbox, and read the profile, plugin list and archive list FLM-Manager gives them. Then they stop, since a made-up game has no world in it.

F3Forever nightly-20261223.1 has also run on a real copy: Fallout 3 GOTY from the Flatpak Steam, with 16 mods on, on openSUSE Tumbleweed with an RX 6600. The clone shares space with the original, all the mods' plugins and archives load, and it draws on the graphics card in a Wayland window. A new game went from the birth scene well into Vault 101 in ten minutes, with voices, a controller, autosaves and one save by hand, and a clean exit. Loading a save hasn't been tried. NVForever hasn't run on a real copy.

The checks below are what's left.

## Checks on a real copy

1. Get NVForever over New Vegas on btrfs: the clone takes seconds, and `df` hardly moves.
2. Press Play: the main menu comes up, on the graphics card and not on the software renderer (its log names the device).
3. Start a new game, walk out of Doc Mitchell's house, save, quit, load.
4. NVForever: import an old save from its Load page. F3Forever can't yet, see the end.
5. A texture replacer and an `.esp` mod that are on show up. A mod turned off here stays on in the original.
6. A controller works, with X and Y the right way round, and sound does.
7. Wayland and X11, both.
8. Decompress the original's archives with a build installed: the Build page says the clone is out of date, and Clone again fixes it.
9. The Steam launch option: Steam's Play starts it, Steam shows the game as running until it closes, and clearing the option brings the original back.
10. An update from one nightly to the next, then back to the older one.
11. Remove it: the original's folder is as it was before (`find . -type f -printf '%s %T@ %p\n' | sort` before and after, then `diff`).
12. All of it again for F3Forever over Fallout 3.

## Next

- Offer F3Forever's stable channel as the first choice the day it has one. The code does this by itself; the README's line about nightlies has to go.
- Tale of Two Wastelands on NVForever, if their engine ever supports it.

## To report to F3Forever

These are in the engine, so they can't be fixed here. All seen with nightly-20261223.1.

1. **No music, no room background sound.** In that ten minute session its own summary counts 0 music tracks and 0 background loops started, and no missing file. The main menu's music, from the same folder of the clone, plays. Its music code is written around New Vegas's media sets, which Fallout 3 doesn't have ("0 media sets, 0 controllers" in its log), and none of the cells visited started a track the other way it knows, by music type.
2. **`GetCommandExtenderVersion` and `GetButcherPeteVersion` answer 0** (`crates/fnv-game/src/nvse_small.rs`), with a comment that these aren't New Vegas plugins. In Fallout 3 that makes the Updated Unofficial Fallout 3 Patch say both are missing, although their functions are built in. When it's fixed, take the note out of `known_mods.json`.
3. **Old saves can't be imported.** `parse_header` in `crates/fnv-save/src/fos.rs` always skips the 64-byte language field that New Vegas writes. Fallout 3 has none, so every header fails with "expected |" and the scan leaves the file out without saying so. Mod Organizer 2's two save readers show the difference. Run on both layouts, the parser takes the New Vegas one and rejects the Fallout 3 one. Its source says no real Fallout 3 save has been seen, so what comes after the header may need work too. When it's fixed, set `reads_old_saves` in `forever/project.py`.
4. **X and Y swapped on controllers missing from the database** (this one: 8BitDo 2dc8:2027, `03000000c82d00002720000014010000`). The default layout in `engine/vendor/gilrs` reads `BTN_NORTH` as Y, and the kernel's `xpad` driver sends it for X. `forever/controllers.py` works around it.
5. **"9 mod archive(s) are not ticked in the profile's archive list, so not mounted"** is wrong: all 9 are in its list of mounted archives further down.
