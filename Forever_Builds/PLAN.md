# Forever builds: plan and status

## Status

Built and tested with the real NVForever 0.10.1 and F3Forever nightly-20261223.1, on a made-up copy of each game. Both download, pass their checksum, start inside the sandbox, and read the profile, plugin list and archive list FLM-Manager gives them. Then they stop, since a made-up game has no world in it.

F3Forever nightly-20261223.1 has also run on a real copy: Fallout 3 GOTY from the Flatpak Steam, with 16 mods on, on openSUSE Tumbleweed with an RX 6600. Its log shows the clone sharing space with the original, all the mods' plugins and archives loaded, the main menu drawn by the graphics card in a Wayland window, sound, a controller, settings kept, and a clean exit. No game was started in it yet. NVForever hasn't run on a real copy.

The checks below are what's left.

## Checks on a real copy

1. Get NVForever over New Vegas on btrfs: the clone takes seconds, and `df` hardly moves.
2. Press Play: the main menu comes up, on the graphics card and not on the software renderer (its log names the device).
3. Start a new game, walk out of Doc Mitchell's house, save, quit, load.
4. NVForever: import an old save from its Load page. F3Forever can't yet, see below.
5. A texture replacer and an `.esp` mod that are on show up. A mod turned off here stays on in the original.
6. A controller works, and sound does.
7. Wayland and X11, both.
8. Decompress the original's archives with a build installed: the Build page says the clone is out of date, and Clone again fixes it.
9. The Steam launch option: Steam's Play starts it, Steam shows the game as running until it closes, and clearing the option brings the original back.
10. An update from one nightly to the next, then back to the older one.
11. Remove it: the original's folder is as it was before (`find . -type f -printf '%s %T@ %p\n' | sort` before and after, then `diff`).
12. All of it again for F3Forever over Fallout 3.

## Next

- F3Forever and old saves. `parse_header` in its `crates/fnv-save/src/fos.rs` always skips the 64-byte language field that New Vegas writes. Fallout 3 has none, so every header fails with "expected |" and the scan leaves the file out without saying so. Mod Organizer 2's two save readers show the difference. Run on both layouts, the parser takes the New Vegas one and rejects the Fallout 3 one. Its source says no real Fallout 3 save has been seen, so what comes after the header may need work too. Report it there; when it's fixed, set `reads_old_saves` in `forever/project.py`.
- Offer F3Forever's stable channel as the first choice the day it has one. The code does this by itself; the README's line about nightlies has to go.
- Tale of Two Wastelands on NVForever, if their engine ever supports it.
