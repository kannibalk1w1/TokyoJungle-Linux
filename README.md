# Tokyo Jungle for Linux and Steam Deck

A native Linux build of the PS3 game *Tokyo Jungle*, made by static recompilation: the game's PowerPC and SPU code is
translated to C/C++ and compiled for x86-64, then run on a reimplementation of the PS3 system libraries
([ps3recomp](https://github.com/sp00nznet/ps3recomp)) with a Vulkan renderer. It is not an emulator.

- Plays Survival mode on Linux desktops and on the Steam Deck (Game Mode, controller, Deck A/B/X/Y button prompts).
- Renders at 1x to 4x the PS3 resolution. On the Deck: 60 fps at 1x, also in the busiest Survival
  streets tested, or 30 fps at 2x and 3x.
- Has an in-game menu for graphics settings and cheats (L3 + R3, or F1).
- This repository holds only scripts and tooling. **It contains no game code or data.** You build from your own copy of
  the game, and the result is for you alone: never share `game/`, `build/` or the Deck package, because they contain
  code and data derived from your game.

> Built with a lot of AI help: most of the code and scripts here and in the linked forks were written with
> [Claude Code](https://claude.com/claude-code) and reviewed and play-tested by a human. Expect rough edges.

## What you need

- **The game**, as the **European (NPEA00275)** or **North American (NPUA80523) PSN release**: its `.pkg` (the game
  itself, not the 1.01 update) and the matching `.rap` licence file.
  The Japanese disc version is not supported.
- **A Linux x86-64 PC** to build on, with about 10 GB of free disk space (the game files take 4.3 GB).
  - The desktop build has been tested on Arch-based CachyOS.
  - The package names below for Debian/Ubuntu are a best guess and have not been tested.

  | Distro | Install |
  | --- | --- |
  | Arch / CachyOS | `sudo pacman -S --needed git curl python clang cmake ninja sdl2-compat vulkan-icd-loader glslang spirv-tools binutils` |
  | Debian / Ubuntu (untested) | `sudo apt install git curl python3-venv clang cmake ninja-build libsdl2-dev libvulkan-dev glslang-dev spirv-tools binutils` |

- **For a Steam Deck build**, additionally Docker (or Podman with its `docker` shim) and about 6 GB more for the build
  container. The build runs inside Valve's Steam Runtime SDK container, so the result runs on SteamOS without installing
  anything there.

## The easy way: one file

Download `TokyoJungle-x86_64.AppImage` from [Releases](https://github.com/kannibalk1w1/TokyoJungle-Linux/releases). It
brings its own compiler and builds the game from your copy, on a PC or on the Deck itself; nothing else to install.

```sh
chmod +x TokyoJungle-x86_64.AppImage
./TokyoJungle-x86_64.AppImage --prepare --game=/path/to/game.pkg --rap=/path/to/licence.rap   # once, 2 to 5 minutes
./TokyoJungle-x86_64.AppImage                                                                 # play
```

Everything goes in `~/.local/share/tokyojungle`: put DLC in its `dlc` folder and mods in `mods`. More in
[appimage/README.md](appimage/README.md). The rest of this page is for building from source.

## Build and play on a Linux PC

```sh
git clone https://github.com/kannibalk1w1/TokyoJungle-Linux
cd TokyoJungle-Linux
./setup.sh                                   # fetches the pinned dependencies (no game files)
./build.sh --pkg /path/to/game.pkg --rap /path/to/licence.rap
./play.sh                                    # or: ./play.sh quality --fullscreen
```

`build.sh` takes a while the first time: about 4.3 GB is decrypted and around 40 MB of generated code is compiled. Run it
again after updating and it reuses what is already done.

| Preset (`play.sh <preset>`) | Render scale | Frame rate |
| --- | --- | --- |
| `performance` (default) | 1x (1280×720) + FXAA | 60 |
| `sharp` | 2x (2560×1440) | 60 |
| `balanced` | 2x (2560×1440) | 30 |
| `quality` | 3x (3840×2160) | 30 |
| `battery` | 1x (1280×720) + FXAA | 30, locked |

On a screen of 1080p or more, text and icons are drawn at the screen's sharpness in every preset.

## Steam Deck

The game is built on a PC and copied to the Deck.

1. On the PC: `./build.sh --deck --pkg /path/to/game.pkg --rap /path/to/licence.rap` (the `--pkg`/`--rap` are only needed
   the first time).
2. On the Deck, in Desktop Mode, open Konsole and enable SSH: `passwd` (set a password), then
   `sudo systemctl enable --now sshd`. Find the Deck's address with `ip addr`.
3. On the PC: `experiments/steamdeck/install-to-deck.sh deck@<deck-address>`. This copies the program and your game files
   (about 4.3 GB the first time). It keeps saves and settings when updating.
4. On the Deck, still in Desktop Mode with Steam running: `~/TokyoJungle/add-to-steam.sh`.
5. Switch to Game Mode and start it from **Library > Non-Steam**.

`add-to-steam.sh` adds one entry, **Tokyo Jungle**, which starts at 1x and 60 fps.

To use another preset, change it in the in-game menu, or set the Launch Options to `%command% balanced` (or `sharp`, `quality`, `battery`).
Adding `ps3-buttons` keeps the PS3 button prompts. You can also put one preset word in `~/TokyoJungle/settings.txt`.

Controls use Steam's default "Gamepad" layout for non-Steam games:

| Deck | A | B | X | Y | LB/RB | LT/RT | View | Menu |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PS3 | ✕ | ○ | □ | △ | L1/R1 | L2/R2 | SELECT | START |

The log of the last run is at `~/.local/share/tokyojungle/last-run.log`. The four runs before it are kept as
`last-run.1.log` (the newest) to `last-run.4.log`. Logs include a frame-rate line every two seconds.

## Keyboard (desktop)

| Key | Button |
| --- | --- |
| Space / Z / Enter | ✕ |
| F / X / Esc | ○ |
| E / C | □ |
| V / Q | △ |
| Left Ctrl | L1 |
| Left Shift | R1 |
| 1 | L2 |
| 3 | R2 |
| G | L3 |
| Caps Lock | R3 |
| Tab / P | START |
| Backspace | SELECT |
| Arrow keys | D-pad |
| WASD | left stick |
| IJKL | right stick |

Any SDL-supported game controller also works.

## In-game menu

Press **L3 + R3** (both sticks in) on a controller, or **F1** on a keyboard. The game gets no input while the menu is open.

- **Settings**: change the profile, render scale (1x to 4x), frame rate (30 or 60) and FXAA while playing, or show the
  frame rate. **Fill the screen** removes the black bars on a screen that is not 16:9 (Steam Deck, ultrawide) by showing more
  of the city; menus stay 16:9. It is on by default on a Steam Deck. **Sharper upscaling (FSR)** helps a low render scale on a 1080p or larger screen.
  **HUD position** puts the life, hunger and stamina bars, the time line and the minimap at the edges of the screen (on by
  default on a Steam Deck), and **HUD size** makes them smaller. **HUD** set to "When needed" slides them away until you are
  hurt, hungry or press the D-pad; "Off" hides them.
  **Rumble** can be off, as the game made it, or strong (both motors and longer; the default on a Steam Deck).
  The **Sharp 60** profile is 2x at 60 fps, the **Battery saver** 1x with a locked 30 fps.
  **Blurred background** off keeps the far city sharp. **Photo mode** stops the world, hides the HUD and gives you the
  camera: sticks to move and look, L2/R2 down and up, L1/R1 zoom.
  **Skip the logos** (on by default) goes to the title screen about 50 seconds sooner.
  **Full speed in busy scenes** (Steam Deck only, on by default) raises the graphics clock to 1600 MHz when frames come late,
  and gives it back when the scene gets easier, when it does not help, and when the game ends. It costs about 1 W while it is up.
  A clock you set yourself in Steam's Performance menu is left alone.
- **Buttons**: put the game's actions (jump, attack, clean kill and so on) on other buttons. Only in play; menus keep theirs,
  and the game's own pictures keep showing the original buttons.
- **Cheats**: full life, never hungry, endless stamina, food never runs out, strong, super bite, stealth and jump height;
  walk through walls (R2 up, L2 down), teleport (save a spot and return, or 10 or 50 m ahead), spawn any of 66 animals, and
  give yourself an item. Endless stamina, food never runs out, strong, super bite and stealth are the developers' own
  switches and have not been confirmed in play yet.
- **Developer**: the game's own performance bar and collision boxes, and a few display switches.
- **Trophies**: the game's 13 trophies, with the date you got each one. A pop-up shows when you unlock one.

Graphics settings are saved, and used again whenever you start with the same preset. Cheats are off at every start.
Once you use a cheat or a developer option, Survival scores no longer count until you restart the game: they are not sent
to RecompLauncher and your best scores stay as they were. A run you saved and continue later does not count then either.
Everything else (points to spend, unlocked animals, trophies) is still saved. `TJ_MENU=0` turns the menu off.

Offline, the original game forgets your best scores at every start, and the next run replaces them even if it is worse.
Here they are kept.

## DLC

`./add-dlc.sh <folder>` installs your own DLC: the `.pkg` files with their `.rap` licences, European or North American.
North American DLC works in the European game too. On the Deck, run `install-to-deck.sh` again afterwards.

## Mods

Mods are small text recipes, changed files, or both. Copy an example from [`mod-examples/`](mod-examples) into `mods/`
(on the Deck, `~/TokyoJungle/mods/`): dinosaurs in Tokyo, giant chicks, a green Dogzilla, a red sky. A whole mod can be

    spawn Wolf, Jackal = Deinonychus
    Pomeranian: size x3, life 600

Put `_` in front of a mod's name to turn it off. How to make your own: [docs/MODS.md](docs/MODS.md).

## Known issues

- The European release has been played the most. The North American one has had a short test only (tutorial and Survival).
- The Controls screen (SELECT) still shows PlayStation buttons. The in-game prompts use Deck buttons.
- On a desktop, 3x and 4x need a strong GPU. Use `balanced` or `performance` if the frame rate drops.
- Survival is the tested mode. Expect bugs elsewhere.

## How it fits together

`setup.sh` fetches these, each at a pinned revision:

| Path | What |
| --- | --- |
| `ps3recomp/` | [kannibalk1w1/ps3recomp](https://github.com/kannibalk1w1/ps3recomp) `tokyojungle-linux`: the runtime with the Linux port. The Vulkan presenter is in `vulkan-bridge/`. |
| `tokyojungle/` | [kannibalk1w1/tokyojungle](https://github.com/kannibalk1w1/tokyojungle) `linux-native`: the game project (lifting scripts, hooks, build). |
| `ps3recomp-upstream/` | [sp00nznet/ps3recomp](https://github.com/sp00nznet/ps3recomp) at `e85647a`: the Vulkan draw engine the bridge builds against, plus PKG/EDAT tools. |
| `research/Vulkan-Headers/` | Khronos Vulkan headers. |
| `research/resistance-recomp/` | erikomis/resistance-recomp, whose SELF decryption tool is used to prepare the input. |
| `research/RecompAchievements/` | [elripalda/RecompAchievements](https://github.com/elripalda/RecompAchievements): shows the trophies in RecompLauncher. It does nothing when the game is started any other way. |
| `experiments/key_vault.*` | RPCS3's key-derivation reference (`rpcs3/Crypto/key_vault.*`), read during input preparation. |

`build.sh` then works through four steps:
1. **Prepare.** Decrypt your package into `game/`.
2. **PPU.** Lift the PowerPC code (`tokyojungle/scripts/analyze.py`).
3. **SPU.** Lift the 18 SPU programs (`experiments/spu/`). Each result is checked against
   `evidence/model-fix-spu-generation-manifest.json`, which holds file hashes only.
4. **Build.** Compile the result.

[docs/TECHNICAL.md](docs/TECHNICAL.md) covers the build, renderer options, environment switches and diagnostics.

Parts of this work are offered back upstream:
- [ps3recomp#937](https://github.com/sp00nznet/ps3recomp/pull/937): SDL thread safety.
- [ps3recomp#938](https://github.com/sp00nznet/ps3recomp/pull/938): Vulkan render scale, FXAA and GPU copies.
- [ps3recomp#975](https://github.com/sp00nznet/ps3recomp/pull/975) and
  [ps3recomp#976](https://github.com/sp00nznet/ps3recomp/pull/976): faster `vperm`, and a hook for trophy pop-ups.
- [tokyojungle#2](https://github.com/sp00nznet/tokyojungle/pull/2): the Linux game project.

## Credits

- [sp00nznet](https://github.com/sp00nznet): ps3recomp and the original Tokyo Jungle recompilation project.
- The tokyojungle contributors, including LasVola's Survival-mode work.
- erikomis (resistance-recomp), elripalda (Recomp Achievements), the RPCS3 project, Khronos.
- *Tokyo Jungle* is © Sony Interactive Entertainment. This project is not affiliated with or endorsed by Sony.

## Licence

The scripts and tools in this repository are MIT licensed (see `LICENSE`). Fetched dependencies keep their own licences;
FSR 1 is © Advanced Micro Devices, MIT licensed.
