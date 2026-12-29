# Making mods

A mod is a folder in `mods/` (on the Deck `~/TokyoJungle/mods/`, with the AppImage `~/.local/share/tokyojungle/mods/`).
It can hold a recipe, `mod.txt`, or changed game files, or both. The game's own files are never changed.

Try one: copy a folder from [`mod-examples/`](../mod-examples) into `mods/` and start the game.
The AppImage puts them in `mods/_examples`.

| Example | What it does | Scores count? |
| --- | --- | --- |
| `jurassic-tokyo` | Dinosaurs replace the hunters and the birds | no |
| `giant-chicks` | Only chicks and rabbits, four times their size | no |
| `dogzilla` | A huge green Pomeranian that is hard to beat | no |
| `neon-pets` | Loud colours for the small animals | yes |
| `red-sky` | A red sky at every hour | yes |
| `battle-music` | Boss music in place of three normal tracks | yes |

## Recipes

One rule a line in `mod.txt`; lines that start with `#` are notes. A recipe holds nothing of the game, so you can share it.

    # which animals live in the city (Survival)
    spawn Wolf, Jackal = Deinonychus
    spawn all = Chick, Rabbit
    spawn Crow size 3

    # an animal's stats: a new value, or x2 for twice the old one
    Pomeranian: size x3, life 600, attack x5
    all: hunger x2

    # colours of animals (data/edge/*.tex) and of skies and other pictures (.gtf)
    colour data/edge/em_wolf.tex hue 120 saturation 1.5 brightness 1.2
    colour data/map/sky/*sky*.gtf tint #ff3a20

    # texts: the whole text, and the new one must fit in the old one's space
    text "Pomeranian" = "Dogzilla"

    # another of the game's files in place of one
    replace data/snd/04_tj_stage01.sgd = data/snd/15_tj_battle01.sgd

- Stats: `life`, `stamina`, `hunger`, `attack`, `defence`, `speed`, `size`, `food` (how much there is to eat).
  They apply to you and to every other animal of that kind.
- `spawn … = A, B` shares the places out between A and B. Story events and missions keep their animals.
- Animals: Wolf, Jackal, Lycaon, Gazelle, Blackbuck, Axis deer, Goat, Sheep, Hyena, Lion, Lioness, Tiger, Sabre-Toothed
  tiger, Crow, Pigeon, Archaeopteryx, Ostrich, Giant moa, Alley Cat, Fat Cat, Lion cub, Pomeranian, Silky terrier,
  Rabbit, Beagle, Golden retriever, Boar, Pig, Deinonychus, Dilophosaurus, Porcupine, Elephant, Mammoth, Chicken, Sika
  deer, Chick, Tosa, Thoroughbred, Zebra, Cheetah, Black panther, Crocodile, Hippopotamus, Bear, Polar bear, Panda,
  Dairy cow, Buffalo, Giraffe, Kangaroo, ERC-003, ERC-2000, ERC-X, Chimpanzee, Pteranodon, Crane, Homo Erectus.
- A mistake never stops the game: the line is skipped, and the game's output (start it from a terminal) says what is
  wrong with it, as `[mods] my-mod/mod.txt line 3: …`.

## Changed files

Lay them out like the game's `USRDIR`: `mods/blue-pomeranian/data/edge/em_pome1.tex`. Animal textures are DXT5 with all
their mipmaps and no header. Changed files hold parts of the game, so don't share them; share a recipe if one will do.
Replacing one animal's model with another's has not worked yet.

## Good to know

- Mods load in alphabetical order. A later recipe works on the result of the earlier ones; for whole files the later
  mod wins. Put `_` in front of a mod's name to turn it off.
- Changes are read when the game starts.
- Mods that change how the game plays (stats, spawns) turn off new high scores and achievements, like the cheats do.
  Colours, sounds and texts don't.
- `mods/.built` is made again at every start; don't put anything there.
