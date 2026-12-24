# NVForever and F3Forever

[NVForever](https://github.com/LootJunkieAzza/NVForever) and [F3Forever](https://github.com/LootJunkieAzza/F3Forever) are new engines that run New Vegas and Fallout 3 from the games' own files, on Linux, without Wine. FLM-Manager installs them beside the game you already set up, carries your mods over, keeps them up to date, starts them, and takes them out again.

They're young. Expect missing features and bugs, and keep playing the original for anything you care about until you've tried them. This is somebody else's work: bugs in the engines go to their repositories, bugs in installing or starting them come here.

## What you need

- The original game, found by FLM-Manager. The base setup doesn't have to be done first, but it's worth doing: a setup step you run later means cloning again.
- bubblewrap, for the sandbox. `sudo zypper install bubblewrap`, or whichever your package manager is. Most desktops with Flatpak have it already.
- glibc 2.39 or newer, which the engines are built against. Tumbleweed, Fedora 40, Ubuntu 24.04, Debian 13 and later are fine.
- A graphics card with a Vulkan driver.
- 0.7 GB to download and 1.8 GB on disk for each engine, plus the clone.

## Install

1. Open FLM-Manager and press Get it beside NVForever or F3Forever on the left.
2. Pick a version. Stable is the newest release; Nightly is built every day from unfinished work. F3Forever has only nightlies so far, so that one is picked for you.
3. Press Go.
4. Look through its Mods page. What it can use as it is stays on. Mods that come with a DLL are off for you to try.
5. Press Play.

Now you have two builds of the game, each with its own Play button, and the original is as you left it.

## What it does to your game

Nothing. FLM-Manager only reads the original, and the engine never sees it.

- **The clone.** The Forever build gets its own copy of the game's files, without your deployed mods. On btrfs and XFS the copy shares its disk space with the original, so it takes seconds and almost no room. On ext4 it's a full copy, and the space is checked first. It goes in the mod library, or beside the game (`Fallout New Vegas (NVForever)`) when only that folder can share space.
- **The mods.** They aren't copied. Both builds read the one library, in the same order. Which mods are on, and the load order, are each build's own.
- **When the original changes.** Decompress its archives, run the ESM Patcher, or let Steam update it, and the Build page says the clone is out of date. Clone again brings the change over.

## Which mods work

The engines read plugins, archives and loose files the way the game does. They never load a DLL. The Mods page says which is which:

| In this build | Means |
|---|---|
| Used | Plugins, archives and files. Read the way the original reads them |
| All but its DLL | Its files are read, its DLL isn't. Some work without it, some don't. Off until you turn it on |
| Not used | Nothing in it but a DLL: xNVSE, FOSE, New Vegas Tick Fix, JIP LN and the like |

The Updated Unofficial Fallout 3 Patch puts up two messages when a game starts, saying Command Extender and ButcherPete are missing. Press OK on both. F3Forever has their script functions built in, but tells the patch that neither is installed. Turning the two back on here does nothing.

A mod that needs xNVSE, JIP LN or JohnnyGuitar for its scripts can still work, since the engines have many of those script functions built in. How complete that is changes with every version, so check their release notes.

## The sandbox

These are big programs, a lot of their code is new, and I haven't read all of it. So they don't get to touch anything of yours. FLM-Manager starts them with bubblewrap, the tool Flatpak uses, with the same rules as [AppImageContain](https://github.com/NullAngst/shell_functions). AppImageContain itself only takes AppImages, and these ship as plain archives.

A Forever build can see:

- itself, its clone, your installed mods and your old saves, all read only
- its own folder, `forever/home` in the library, the only place it can write: settings, saves and logs
- the system's programs and libraries, the graphics card, the screen, sound and controllers

It can't see your home folder, other drives, other programs, D-Bus, or this computer's machine-id. It has no network. There is no button to run it without the sandbox: with bubblewrap missing or blocked, it doesn't start, and FLM-Manager says why.

Two limits, so you know what you're getting:

- **On an X11 desktop** it can watch the keyboard and screen of your other X11 programs. X11 lets every program do that, and nothing here can stop it. On Wayland it gets no X11 at all.
- **It shares your kernel and graphics driver.** A sandbox like this keeps a nosy or careless program in. It isn't a virtual machine.

Each download is checked against the checksum published with the release. That proves the file arrived as they uploaded it. It says nothing about what they put in it, which is what the sandbox is for.

The network switch on the Build page is for co-op, which goes through the project's own server, asks Google's and Cloudflare's servers for your public address, and can ask your router to open a port when you host. Leave it off to play alone. Crash reports are off either way.

## Updates

FLM-Manager asks GitHub when it starts, at most once an hour. When there's a newer version the left side says so, and the Build page has the Update button. An update replaces the engine and nothing else.

Another version on the same page goes back to an older one, or moves between stable and nightly. Those two keep their saves apart, and an older version may not read a newer one's saves.

## Starting it from Steam

The original stays in Steam, and its Play button keeps starting the original. To make that button start the Forever build:

1. Press Copy beside the launch option on the Build page.
2. In Steam, open the game's Properties and paste it into Launch Options.

Clear the line and Steam starts the original again. Nothing in Steam's folder is replaced, so an update or a file check in Steam can't break it. Two things to know: the line holds the AppImage's path, so copy it again if you move the AppImage, and it doesn't work with the Flatpak Steam, which can't start programs outside its own sandbox.

Add it to the application menu, on the same page, makes an entry that works for everyone.

## Controllers

The engines know most controllers. An Xbox-style one that isn't in their list has X and Y swapped: the kernel's Xbox driver gives the X button the code for "top button", and they believe it. FLM-Manager looks at what is plugged in when you press Play and hands the engine the right layout, so plug the controller in first. The output names the controllers it did this for.

To use a layout of your own, put a line for your controller in `gamecontrollerdb.txt` in the build's saves and settings folder, in SDL's format. FLM-Manager leaves that controller alone then.

## Your saves

The Forever builds keep their own saves, and the original can't read them.

Bringing an old save over depends on the engine:

- **NVForever:** use Import on the game's own Load page. It finds your New Vegas saves by itself.
- **F3Forever:** not yet. Import is there, but says it found no saves. It reads the file the way New Vegas writes it, and Fallout 3's saves are laid out differently at the top, so it drops every one. That has to be fixed in F3Forever. Your saves are untouched and still load in the original.

The Build page says which applies, and how many saves the original has.

## Taking it out

1. Open the build on the left.
2. Press Remove and go back to the original, at the bottom right.
3. Tick the box if its saves should go too. Otherwise they stay, and come back if you reinstall it.

The engine, the clone and the menu entry are deleted. The original was never part of it, so there's nothing to restore. If you set the Steam launch option, clear it in Steam.

## From a terminal

Add `-t fnv` for New Vegas. Without it you get Fallout 3.

```
./FLM-Manager-x86_64.AppImage --cli forever -t fnv
./FLM-Manager-x86_64.AppImage --cli forever get -t fnv
./FLM-Manager-x86_64.AppImage --cli forever versions nightly
./FLM-Manager-x86_64.AppImage --cli forever off "Some Mod" -t fnv
./FLM-Manager-x86_64.AppImage --cli forever clone -t fnv
./FLM-Manager-x86_64.AppImage --cli forever remove -t fnv
./FLM-Manager-x86_64.AppImage --cli play -b forever -t fnv
```

## Troubleshooting

- **"bubblewrap is installed but this system does not let it make a sandbox".** Your distro blocks user namespaces. On Ubuntu 24.04 and later that's AppArmor: `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0` turns the block off until the next restart. On a hardened kernel look at `kernel.unprivileged_userns_clone`.
- **"Could not ask GitHub: ... 403".** GitHub allows 60 unauthenticated questions an hour from one address. Wait an hour.
- **It ends right after starting.** The message shows the end of its output. All of it is in `logs/nvforever.log` or `logs/f3forever.log` in the library (Settings, Folders, Logs).
- **No music or background sound in F3Forever.** That's the engine, so far. See [PLAN.md](PLAN.md).
- **X and Y are swapped.** Plug the controller in before you press Play. If you remapped them in the game's settings earlier, set them back.
- **A mod works in the original and not here.** Turn it off in the Forever build only, and check whether it needs a DLL.
- **It looks wrong or crashes in one place.** Try the nightly, or go back a version. Then report it to the engine's own repository, with its log.

[PLAN.md](PLAN.md) has what's tested and what isn't.
