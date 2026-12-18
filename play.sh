#!/usr/bin/env bash
# Play the desktop build made by ./build.sh.
#
#   ./play.sh [preset] [--fullscreen] [more run_linux.py options]
#
# Presets:  quality      3x render scale, steady 30 fps (default)
#           balanced     2x render scale, steady 30 fps
#           performance  1x, 60 fps
# Saves and settings live under ~/.local/share/tokyojungle and ~/.config.
# Controls: any SDL game controller; keyboard Tab = START.
set -euo pipefail
R="$(cd "$(dirname "$0")" && pwd)"
SCALE=3; FPS=30
case "${1:-}" in
  quality) shift ;;
  balanced) SCALE=2; shift ;;
  performance) SCALE=1; FPS=60; shift ;;
  -h|--help) sed -n 2,11p "$0"; exit 0 ;;
esac
exec python3 "$R/tokyojungle/scripts/run_linux.py" --prepared "$R/game" --build-dir "$R/build/linux" \
  --profile development --disable-mlaa --render-scale "$SCALE" --fps "$FPS" "$@"
