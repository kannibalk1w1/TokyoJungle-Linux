#!/usr/bin/env bash
# Package the Steam Deck build: build/steamrt/TokyoJungle-deck.tar.gz with
#   TokyoJungle/{run.sh, add-to-steam.sh, drive.sh, README.txt, bin/tokyojungle}
# No game data. PRIVATE: the binary holds code recompiled from the game, so the
# archive is for the owner's own devices only, never for upload or sharing.
# Run build-steamrt.sh first.
set -euo pipefail
R="$(cd "$(dirname "$0")/../.." && pwd)"
BIN="$R/build/steamrt/tokyojungle"
[ -x "$BIN" ] || { echo "no $BIN: run experiments/steamdeck/build-steamrt.sh" >&2; exit 1; }
S=$(mktemp -d); trap 'rm -rf "$S"' EXIT
D="$S/TokyoJungle"; mkdir -p "$D/bin"
cp "$BIN" "$D/bin/tokyojungle"
cp "$R/experiments/steamdeck/run-deck.sh" "$D/run.sh"
cp "$R/experiments/steamdeck/add-to-steam.sh" "$R/experiments/steamdeck/drive.sh" "$D/"
cat >"$D/README.txt" <<'TXT'
Tokyo Jungle (PS3 recompilation) for the Steam Deck

PRIVATE: bin/tokyojungle is recompiled from your own copy of the game.
Keep it on your own devices; do not share or upload it.

Updating an existing install: extract over ~/TokyoJungle. Only the program
files are replaced; game/ (your game data) and your saves are untouched.

New install: experiments/steamdeck/install-to-deck.sh copies this and your
game files over SSH. By hand:
1. Extract to your home folder (~/TokyoJungle).
2. Copy game/input and game/assets from the PC build folder into
   ~/TokyoJungle/game/ (about 4.3 GB).
3. In Desktop Mode with Steam running: ~/TokyoJungle/add-to-steam.sh
4. Play from Game Mode: Library > Non-Steam > Tokyo Jungle.

Two entries are added: "Tokyo Jungle" (quality) and "Tokyo Jungle (60 fps)".
Presets, as Launch Options after %command% (e.g. "%command% balanced") or
as one word in ~/TokyoJungle/settings.txt:
  quality       3x render scale, steady 30 fps (default)
  balanced      2x render scale, steady 30 fps
  performance   1x, 60 fps
  ps3-buttons   keep the PS3 button prompts (add after a preset)
Log: ~/.local/share/tokyojungle/last-run.log
TXT
chmod +x "$D/run.sh" "$D/add-to-steam.sh" "$D/drive.sh" "$D/bin/tokyojungle"
OUT="$R/build/steamrt/TokyoJungle-deck.tar.gz"
tar -C "$S" -czf "$OUT" TokyoJungle
echo "$OUT ($(du -h "$OUT" | cut -f1))"
