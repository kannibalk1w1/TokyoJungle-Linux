#!/usr/bin/env bash
# Install your own Tokyo Jungle DLC (European or North American) after ./build.sh.
#
#   ./add-dlc.sh <folder with the .pkg and .rap files>
#
# Each paid package needs its .rap. For the Deck, run install-to-deck.sh again
# afterwards; it copies only what is new.
set -euo pipefail
R="$(cd "$(dirname "$0")" && pwd)"
case "${1:-}" in ""|-h|--help) sed -n 2,7p "$0"; exit 0 ;; esac
[ -d "$R/game/assets" ] || { echo "no game/: run ./build.sh first" >&2; exit 1; }
exec "$R/experiments/game-tools-venv/bin/python" "$R/tokyojungle/scripts/add_dlc.py" --game "$R/game" "$@"
