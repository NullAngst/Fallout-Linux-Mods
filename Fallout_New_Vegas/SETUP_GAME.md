# Setting up Fallout: New Vegas

This takes a store copy of New Vegas to a moddable base: 4GB aware, xNVSE loading by itself, archive invalidation and uncompressed archives.

## Prerequisites

- New Vegas installed from Steam (native or Flatpak), GOG or Epic (through Heroic, Lutris or Bottles). The Ultimate Edition has all the DLC, which most mods expect.
- `FLM-Manager-x86_64.AppImage` from the [releases page](https://github.com/NullAngst/Fallout-Linux-Mods/releases), made runnable with `chmod +x`.
- A free Nexus Mods account.
- Several GB of free space on the game's drive for decompressing the archives. The step checks first and says how much it needs.

The Xbox Game Pass build and the German No Gore edition don't work with xNVSE, so they don't work here either.

## Steps

1. Start New Vegas once from its store, let the launcher pick the video settings, start the game, and quit at the main menu. This creates `Fallout.ini` inside the game's Wine prefix.
2. Run FLM-Manager and pick Original under New Vegas on the left. The right side should name the store, exe version 1.4.0.525 and a Wine prefix.
3. On the Settings page, set your New Vegas mod folder. I use `~/Games/Fallout_Mods/New_Vegas`; any folder works. Keep it apart from your Fallout 3 one.
4. On the Setup page, select 4GB Patcher, press "Open the Nexus page" on the right, and download the Linux file into that folder.
4.5. Do the same for xNVSE. You can skip this one: with no archive there, FLM-Manager gets the newest release from GitHub.
5. Leave the ticked steps as they are and press Go. Decompressing takes a few minutes.
6. Press "Check again". Every step you ran should say Done.
7. Download the recommended mods you want into the mod folder, press "Check again", then "Install the ... in your mod folder". NVTF is the one to start with, since it is the stutter fix.
8. Press Play, or start the game from its store as usual.
8.5. In the main menu, open the console with the key under Esc and type `GetNVSEVersion`. It should answer 6.

Now New Vegas runs with xNVSE and your mods, and starts the same way it always did.

## ESM Fixes, if you want them

1. Download Ultimate Edition ESM Fixes from its Nexus page into your mod folder.
2. Select the ESM Fixes step, press "Get the MPI installer" and download that into the same folder.
3. Tick the ESM Fixes step and press Go. If the installer opens a window, the output says what to put in its three boxes.

The fixed files go in as a mod, so your game's own `.esm` files come back when you press Undo.

## The same from a terminal

Every command takes `-t fnv` for New Vegas. Without it you get Fallout 3.

```
./FLM-Manager-x86_64.AppImage --cli find
./FLM-Manager-x86_64.AppImage --cli mod-folder -t fnv ~/Games/Fallout_Mods/New_Vegas
./FLM-Manager-x86_64.AppImage --cli setup -t fnv
./FLM-Manager-x86_64.AppImage --cli status -t fnv
./FLM-Manager-x86_64.AppImage --cli recommended -t fnv --install
./FLM-Manager-x86_64.AppImage --cli play -t fnv
./FLM-Manager-x86_64.AppImage --cli undo -t fnv decompress
```

`setup --steps fnv_patcher,xnvse` runs only the steps named. The keys are `ini_fixes`, `fnv_patcher`, `xnvse`, `decompress`, `frame_cap` and `esm_fixes`. `--archive fnv_patcher=~/Downloads/file.zip` points a step at a download that isn't in your mod folder.

## Undoing it

Select a step that's done and press Undo on the right, or `--cli undo -t fnv STEP`. Purge on the Mods page takes every mod out of the game and puts back what they replaced. Verifying the game files in the store restores anything else.

## Store notes

- **Steam.** The prefix is `steamapps/compatdata/22380/pfx`. The separate Polish, Czech and Russian build is app 22490 and is found too.
- **GOG through Heroic, Lutris or Bottles.** The exe is 4GB aware as shipped, so before the patcher the step says it is "not patched to load xNVSE".
- **Epic through Heroic.** Epic puts one folder per language inside the game's folder. Pick yours in the list on the Setup page. This build keeps its ini files and saves in `FalloutNV_Epic`, not `FalloutNV`, and FLM-Manager follows that. This is the least certain of the stores: I don't have it to test on.
