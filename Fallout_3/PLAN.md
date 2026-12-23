# Fallout 3: plan and status

## Status

Built and checked without the game: the plugin compiles clean with MinGW and exports what FOSE calls; FLM-Manager's tests run every step on a fake Steam install and prefix (ini fixes, archives, FOMOD, deploy and purge, load order). The base setup has been run on real Steam copies, native and Flatpak, down to the ESM Patcher, and the game plays. The checks below that have not been reported back yet are still open: fo3_linux's log, the comparisons with and without it, GOG, and purge.

## In-game checks

Steam native first, then Steam Flatpak and GOG through Heroic.

1. FLM-Manager finds the game and its prefix; the line under the folder names the right store and exe version (1.7.0.4 before patching).
2. Game ini fixes: `Fallout.ini` in the prefix has the five lines, `Fallout.ini.flm-backup` exists, `FLM - Invalidation.bsa` is first in `SArchiveList`. A texture replacer shows up in game.
3. Anniversary Patcher: runs through protontricks (Steam), Heroic's Wine (GOG) and the system Wine; afterwards the Setup page says 1.7.0.3 and 4GB aware. Record which runner each store used.
4. FOSE: `GetFOSEVersion` in the console answers. `fose.log` lists fo3_linux as loaded.
5. fo3_linux: `fo3_linux.log` says the tick fix is on, 7 of 7 code sizes changed and 4 of 4 live tables resized, fast exit on. If any table says "not created yet" or "skipped", note the line: the plugin may load earlier or later than Stutter Remover did, and RE_NOTES.md says what to look at.
6. Tick fix: walk around Megaton at a steady 60 FPS with and without it ([TickFix] Enabled = 0) and compare. With lStewieAl's Tweaks installed and bTickFix = 1, the log says it stepped aside.
7. Fast exit: quit from the main menu and from in game, and with `qqq` in the console. The game closes at once, `Fallout.ini` keeps changed settings (change the brightness first), and the log ends with "Fast exit: ending the process".
8. Decompressed archives: the game loads, the original archives are in the library, and Undo restores them byte for byte (`cmp`).
9. Frame cap: with `dxvk.conf` in place the game holds 60 FPS on a fast machine (DXVK_HUD=fps to see it).
10. Mods: install the Updated Unofficial Fallout 3 Patch (FOMOD) with Command Extender and ButcherPete, deploy, and check `GetQuestRunning UUF3PGenericHandlerQuest` returns 1 on a new game. Then Fellout and the two Street Lights mods: Fellout's Broken Steel note appears until its add-on is active.
11. Purge: the game folder matches a fresh verify in Steam (apart from the patched exe and decompressed archives).
12. Renderer lock (experimental): turn it on, play an hour, note crashes and whether stutter changes.

## Next for Fallout 3

- Hook the hashtables before the game builds them, if step 5 shows any live table already full when FOSE loads us.
- Sort with LOOT's masterlist (github.com/loot/fallout3) or the LOOT Flatpak when it is installed, beside our own sort.
- Profiles: separate mod lists and plugin orders per profile.
- A banner for the READMEs, drawn the same way as the icon.

## New Vegas and Tale of Two Wastelands

New Vegas is in the app now. Its status, checks and the plan for Tale of Two Wastelands are in [Fallout_New_Vegas/PLAN.md](../Fallout_New_Vegas/PLAN.md).
