# Setting up Fallout 3

This takes a store copy of Fallout 3 to the modded base: patched to 1.7.0.3, FOSE, fo3_linux and the fixes. It works the same for every store; the differences are noted where they matter.

## Prerequisites

- Fallout 3 installed from Steam (native or Flatpak) or GOG (through Heroic, Lutris or Bottles). The Game of the Year edition has the DLC; the plain edition works too.
- FLM-Manager: `FLM-Manager-x86_64.AppImage` from the releases page, made runnable with `chmod +x`.
- A free Nexus Mods account.
- A few GB of free space on the game's drive, for decompressing the archives with the originals kept.
- Something that runs Windows programs. Whatever already runs your game counts: Proton through Steam (protontricks makes this smoother), Heroic's Wine or Proton, Bottles, or Wine itself.

## Steps

1. Start Fallout 3 once from Steam, Heroic, Lutris or Bottles, let the launcher pick its video settings, start the game, and quit at the main menu. This creates `Fallout.ini` and the other files inside the game's Wine prefix.
2. Run FLM-Manager. It looks in Steam, Steam Flatpak, Heroic, Lutris, Bottles and `~/Games`, and fills in the copy it finds. If it found none or the wrong one, press Browse and pick the folder holding `Fallout3.exe`.
3. Check the line under the folder: it names the store, the exe version and the prefix it found. "prefix: not found" means step 1 has not happened yet.
4. Pick a folder for your Fallout 3 downloads and set it on the Settings page, under "Your mod folder". I use `~/Games/Fallout_Mods/Fallout_3`; any folder works.
4.5. On the Setup page, press "Open the Nexus page" beside Fallout Anniversary Patcher and beside FOSE 1.3, and download the main file of each into that folder. Leave them as they came: zip, 7z and rar all work, no need to extract. The Setup page finds them by the Nexus id in the file name and shows the name beside the step. If you keep them elsewhere, or already extracted them, press "Pick the archive" and choose the archive, or any file inside the extracted folder. With the Nexus handler set up (Settings page), Mod Manager Download on those pages works too.
5. Leave the ticked steps as they are and press Go. The output shows each step. The patcher runs in the background; it takes a few seconds.
5.5. If you plan to use the Updated Unofficial Fallout 3 Patch, tick the ESM Patcher step too, download it the same way from its Nexus page, pick the archive and press Go again. It opens its own window; both of its folders should be the game's `Data` folder, which the output names. FLM-Manager backs up the six master files to the library's `esm_originals` folder first and checks they changed afterwards.
6. Press "Check again". Every step you ran should say Done.
7. Start the game from Steam, Heroic, Lutris or Bottles as usual. After the patcher, Fallout3.exe loads FOSE by itself, so nothing about how you start it changes. To confirm, open the console with the key under Esc and type `GetFOSEVersion`.

Now Fallout 3 is on 1.7.0.3 with FOSE, fo3_linux is smoothing the frame timing, the archives stream faster, and the game is ready for mods.

## Adding mods

1. On the Mods page, the top list is your mod folder. Tick what you want and press Install ticked. "Install archive" and "Install folder" take one from anywhere else, and you can drop archives on the list. Archives with a FOMOD installer open its wizard. "Open mod folder" opens your download folder, "Open library" the copies FLM-Manager installed.
2. Tick or untick mods, and use Up and Down to decide which one wins when two ship the same file: lower wins.
3. Press Deploy.
4. On the Plugins page, check for red lines (missing masters), press Sort if you are unsure of the order, then Save.

The Setup page lists a few mods worth adding first, with their Nexus pages. The Updated Unofficial Fallout 3 Patch also needs Command Extender and ButcherPete's FOSE plugin, and a new game once it is in.

## The same from a terminal

Everything the window does, the command line does too:

```
./FLM-Manager-x86_64.AppImage --cli find
./FLM-Manager-x86_64.AppImage --cli mod-folder ~/Games/Fallout_Mods/Fallout_3
./FLM-Manager-x86_64.AppImage --cli available
./FLM-Manager-x86_64.AppImage --cli setup
./FLM-Manager-x86_64.AppImage --cli setup --archive anniversary_patcher=~/Downloads/patcher.7z --archive fose=~/Downloads/fose_v1_3_beta2.7z
./FLM-Manager-x86_64.AppImage --cli status
./FLM-Manager-x86_64.AppImage --cli install ~/Downloads/SomeMod.7z
./FLM-Manager-x86_64.AppImage --cli plugins --sort
./FLM-Manager-x86_64.AppImage --cli updates
./FLM-Manager-x86_64.AppImage --cli play
```

`setup` finds the patcher and FOSE in the mod folder by itself; `--archive STEP=FILE` points at them anywhere else. Every command also works for New Vegas with `-t fnv`. Add `-g "/path/to/Fallout 3 goty"` when more than one copy is installed. `setup --steps ini_fixes,fose,fo3_linux` runs only the steps named; the keys are `ini_fixes`, `anniversary_patcher`, `fose`, `fo3_linux`, `decompress`, `frame_cap` and `esm_patcher`.

## Undoing it

Every step has an Undo button once it's done, or `--cli undo STEP`. By hand:

- Mods and FOSE and fo3_linux: Purge on the Mods page takes every deployed file out and puts back what they replaced.
- The ini: `Fallout.ini.flm-backup` beside `Fallout.ini` is the file as it was before the first change.
- The archives: the originals are in the library's `bsa_originals` folder (Settings, Folders, Mod library) unless you turned that off. Verifying the game files in Steam or GOG also restores them.
- The exe: the library's `exe_original` folder has it as it was before the patcher, if FLM-Manager 0.6 or later ran it. Verifying the game files restores the store build too.
- The masters, after the ESM Patcher: copy them back from the library's `esm_originals` folder, or verify the game files.

## Store notes

- **Steam, native.** The prefix is `steamapps/compatdata/22370/pfx` (22300 for the plain edition), in the library the game is installed in. The patchers run through protontricks when it is installed, else the newest Proton in your Steam folders.
- **Steam, Flatpak.** The same, under `~/.var/app/com.valvesoftware.Steam`. Install protontricks from Flathub (`com.github.Matoking.protontricks`) for the patcher step; give it access to your Steam library if the library is outside your home folder. When it cannot see the library, the output shows the exact `flatpak override --user --filesystem=...` command to run; Flatseal does the same. Without that, FLM-Manager falls back to Proton.
- **GOG through Heroic.** The prefix and Wine build are the ones set in the game's settings in Heroic. The patcher runs with that same Wine.
- **GOG through Lutris or Bottles.** The prefix is the game's own; the patcher runs with the system Wine on that prefix, or through bottles-cli.
