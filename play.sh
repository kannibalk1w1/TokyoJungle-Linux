#!/usr/bin/env bash
# Play the desktop build made by ./build.sh.
#
#   ./play.sh [preset] [--fullscreen] [more run_linux.py options]
#
# Presets:  performance  1x, 60 fps (default)
#           balanced     2x render scale, 30 fps
#           quality      3x render scale, 30 fps
#           battery      1x, locked 30 fps
#           sharp        2x render scale, 60 fps
# Saves and settings live under ~/.local/share/tokyojungle and ~/.config.
# Controls: any SDL game controller; keyboard Tab = START.
set -euo pipefail
R="$(cd "$(dirname "$0")" && pwd)"
SCALE=1; FPS=60
case "${1:-}" in
  quality) SCALE=3; FPS=30; shift ;;
  balanced) SCALE=2; FPS=30; shift ;;
  sharp) SCALE=2; shift ;;
  performance) shift ;;
  battery) FPS=30; shift ;;
  -h|--help) sed -n 2,12p "$0"; exit 0 ;;
esac
mkdir -p "$R/mods"; export PS3_MODS_ROOT="$R/mods"
exec python3 "$R/tokyojungle/scripts/run_linux.py" --prepared "$R/game" --build-dir "$R/build/linux" \
  --profile development --disable-mlaa --render-scale "$SCALE" --fps "$FPS" "$@"
