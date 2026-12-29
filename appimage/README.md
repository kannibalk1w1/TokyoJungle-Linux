# One-file version (AppImage)

`TokyoJungle-x86_64.AppImage` does what `setup.sh`, `build.sh` and `play.sh` do, without anything to install: it brings
its own compiler and Python. It contains nothing from the game. Its layout follows what
[RecompLauncher](https://recomplauncher.com) asks of Linux ports (`recomplauncher.json`).

Download it from [Releases](https://github.com/kannibalk1w1/TokyoJungle-Linux/releases). The one-time build takes about
5 minutes on a Steam Deck and 1.5 minutes on a fast PC.

```sh
./TokyoJungle-x86_64.AppImage --prepare --game=/path/to/game.pkg --rap=/path/to/licence.rap   # once
./TokyoJungle-x86_64.AppImage                                                                 # play
```

DLC: put your `.pkg` files and their `.rap` files in the `dlc` folder of the folder below. The next start installs them.

Everything it makes goes in `~/.local/share/tokyojungle`, or in the folder named by `TJ_HOME`. About 7 GB is needed
while building. `--prepare` needs the internet: the source files that hold console keys are not included, so it downloads
them from their own projects and checks them.

## Making it

    ./setup.sh && ./build.sh --deck --pkg ... --rap ...
    appimage/build-appimage.sh <version>

| File | What |
| --- | --- |
| `build-appimage.sh` | Fetches the pinned tools and puts the AppImage together. |
| `package.py` | Picks the objects that can be ready-made: those that, by the compiler's own records, never read a file made from the game. Refuses to package a known console key. |
| `AppRun` | Starts the game, or `prepare.py` with `--prepare`. |
| `prepare.py` | Decrypts, recompiles, compiles and links on the player's machine. |
| `recomplauncher.json` | Inputs, settings and folders for RecompLauncher. |

The AppImage holds objects compiled in your own build, so make it from a clean checkout.
