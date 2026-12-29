#!/usr/bin/env bash
# Copy the Deck build and your game files to a Steam Deck over SSH.
#
#   experiments/steamdeck/install-to-deck.sh deck@<deck-address>
#
# On the Deck first (Desktop Mode, Konsole): run "passwd" to set a password,
# then "sudo systemctl enable --now sshd". Find its address with "ip addr".
# Installs to ~/TokyoJungle on the Deck; an existing install keeps its saves
# and settings. The game files (~4.3 GB) are copied once and then only if
# they change. Afterwards, on the Deck in Desktop Mode with Steam running:
#   ~/TokyoJungle/add-to-steam.sh
set -euo pipefail
R="$(cd "$(dirname "$0")/../.." && pwd)"
HOST="${1:?usage: install-to-deck.sh deck@<deck-address>}"
PKG="$R/build/steamrt/TokyoJungle-deck.tar.gz"
[ -f "$PKG" ] || { echo "no $PKG: run ./build.sh --deck first" >&2; exit 1; }
[ -f "$R/game/input/EBOOT.ELF" ] || { echo "no game/: run ./build.sh first" >&2; exit 1; }
echo "== program"
scp -q "$PKG" "$HOST:/tmp/TokyoJungle-deck.tar.gz"
ssh "$HOST" 'tar -xzf /tmp/TokyoJungle-deck.tar.gz -C ~ && rm /tmp/TokyoJungle-deck.tar.gz && mkdir -p ~/TokyoJungle/game'
echo "== game files"
if command -v rsync >/dev/null && ssh "$HOST" 'command -v rsync' >/dev/null; then
  rsync -aL --info=progress2 "$R/game/input" "$R/game/assets" "$HOST:TokyoJungle/game/"
else
  scp -qr "$R/game/input" "$R/game/assets" "$HOST:TokyoJungle/game/"
fi
[ -d "$R/mods" ] && scp -qr "$R/mods" "$HOST:TokyoJungle/"
echo
echo "Installed. On the Deck, in Desktop Mode with Steam running: ~/TokyoJungle/add-to-steam.sh"
