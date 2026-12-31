#!/usr/bin/env bash
# Launch Tokyo Jungle on the Steam Deck.
#
#   run.sh [preset] [ps3-buttons]
#
# Presets (or put one in ~/TokyoJungle/settings.txt, e.g. "quality"):
#   performance  1x, 60 fps, FXAA (default)
#   balanced     2x render scale, 30 fps
#   quality      3x render scale, 30 fps
#   battery      1x, locked 30 fps, FXAA
#   sharp        2x, 60 fps; uses the most power
# ps3-buttons    keep the PS3 button prompts (default: Deck A/B/X/Y)
# From Steam, words go in Launch Options after %command%, e.g. "%command% balanced".
#
# Advanced (environment, override the preset): TJ_DECK_SCALE=1..4,
# TJ_DECK_FPS=30|60, TJ_DECK_AA=fxaa|off|mlaa, TJ_DECK_PROMPTS=deck|ps3,
# TJ_DECK_GPU_PIN=1, TJ_LOG=<file>. Details:
# - 60 fps holds at 1x; at 2x it dips to 52-55 in the densest scenes, 3x reaches 40-42 there.
# - The game switches itself between a 60 and a 30 fps mode; 30 holds the 30
#   mode (no switching), 60 keeps the 60 mode unless nine frames in a row miss.
# - fxaa is host FXAA on the GPU in place of the game's SPU MLAA, which halves
#   the Deck's frame rate; above 1x the supersampling replaces it.
# Layout: ~/TokyoJungle/{run.sh, bin/tokyojungle, game/{assets,input}, mods/<mod>/data/...}
# Without a terminal (Steam) the log goes to ~/.local/share/tokyojungle/last-run.log
# (older runs: last-run.1.log .. last-run.4.log), with fps lines (TJ_VKB_PERF=1).
set -euo pipefail
# TJ_HOME: one folder for everything (the AppImage sets it, with TJ_LIBS for its SDL).
HERE="${TJ_HOME:-$(cd "$(dirname "$0")" && pwd)}"
PRESET=""; PS3_BUTTONS=0
WORDS=("$@")
[ ${#WORDS[@]} -eq 0 ] && [ -f "$HERE/settings.txt" ] && { read -r -a WORDS < <(grep -v '^#' "$HERE/settings.txt" | tr '\n' ' ') || true; }
for w in "${WORDS[@]}"; do
  case "$w" in
    quality|balanced|sharp|performance|battery) PRESET="$w" ;;
    ps3-buttons) PS3_BUTTONS=1 ;;
    *) echo "unknown option '$w' (presets: quality, balanced, sharp, performance, battery; ps3-buttons)" >&2 ;;
  esac
done
case "${PRESET:=performance}" in
  quality)     : "${TJ_DECK_SCALE:=3}" "${TJ_DECK_FPS:=30}" ;;
  balanced)    : "${TJ_DECK_SCALE:=2}" "${TJ_DECK_FPS:=30}" ;;
  sharp)       : "${TJ_DECK_SCALE:=2}" "${TJ_DECK_FPS:=60}" ;;
  performance) : "${TJ_DECK_SCALE:=1}" "${TJ_DECK_FPS:=60}" ;;
  battery)     : "${TJ_DECK_SCALE:=1}" "${TJ_DECK_FPS:=30}" ;;
esac
[ "$PS3_BUTTONS" = 1 ] && : "${TJ_DECK_PROMPTS:=ps3}"
echo "Tokyo Jungle: ${PRESET} (scale ${TJ_DECK_SCALE}x, ${TJ_DECK_FPS} fps, prompts ${TJ_DECK_PROMPTS:-deck})" >&2
GAME="$HERE/game"; BIN="$HERE/bin/tokyojungle"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/tokyojungle"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/tokyojungle"
[ -n "${TJ_HOME:-}" ] && { DATA="$TJ_HOME"; CACHE="$TJ_HOME/cache"; }
mkdir -p "$DATA/savedata" "$CACHE/spirv" "$HERE/mods"
export PS3_VFS_ROOT="$GAME/assets" PS3_SAVEDATA_ROOT="$DATA/savedata" PS3_MODS_ROOT="$HERE/mods"
export TJ_RENDERER=vulkan PS3RECOMP_VK_WINDOW=${PS3RECOMP_VK_WINDOW-1} PS3RECOMP_SPIRV_CACHE="$CACHE/spirv"
export PS3RECOMP_VKB_POLICY=development-gpu-depth TJ_AUTO_START=1
export VK_DRAW_BATCH=1
# Hand draw batches to the GPU early and do not wait for it at texture-read
# releases (0 = off).
export PS3RECOMP_VK_KICK="${PS3RECOMP_VK_KICK:-1}"
# On a Deck: the UI follows the screen's sharpness, but at most 2x (3x on a 4K TV costs frames), and play fills
# the 16:10 screen instead of leaving black bars ("Fill the screen" in the menu; a saved choice there wins).
if grep -qs Valve /sys/class/dmi/id/board_vendor; then
  export PS3RECOMP_VK_UI_MAX="${PS3RECOMP_VK_UI_MAX:-2}" PS3RECOMP_VK_WIDE="${PS3RECOMP_VK_WIDE:-1}"
  # The bars, time line and minimap sit at the edges of the screen ("HUD position" in the menu; a saved choice wins).
  export PS3RECOMP_VK_HUD_EDGES="${PS3RECOMP_VK_HUD_EDGES:-1}"
  # The game asks for a weak rumble, hard to feel on a Deck ("Rumble" in the menu; a saved choice wins).
  export PS3RECOMP_PAD_RUMBLE="${PS3RECOMP_PAD_RUMBLE:-180}"
  # Full graphics clock in busy scenes only ("Full speed in busy scenes" in the menu; a saved choice there wins).
  export TJ_GPU_CLOCK="${TJ_GPU_CLOCK:-1}"
  # The game's sentences are one pixel wide here: even out and thicken their strokes (0 = as on the PS3).
  export TJ_TEXT_BOOST="${TJ_TEXT_BOOST:-60}"
fi
# In Steam's Game Mode ask for the whole screen: a 1280x720 window gets its black bars from Steam itself there.
if [ "${XDG_CURRENT_DESKTOP:-}" = gamescope ] || [ -n "${GAMESCOPE_WAYLAND_DISPLAY:-}" ]; then
  export PS3RECOMP_FULLSCREEN="${PS3RECOMP_FULLSCREEN:-1}"
fi
export PS3RECOMP_VKB_LAZY_TEXTURE_RELEASE="${PS3RECOMP_VKB_LAZY_TEXTURE_RELEASE:-1}"
# Clear only what the last SPU job used of its local store; keep the job threads,
# and poll briefly for the next job or its end before sleeping (0 = off each).
export TJ_SPU_CTX_REUSE="${TJ_SPU_CTX_REUSE:-1}" TJ_JC_POOL="${TJ_JC_POOL:-1}"
export TJ_JC_POOL_SPIN_US="${TJ_JC_POOL_SPIN_US:-500}" TJ_EF_SPIN_US="${TJ_EF_SPIN_US:-1000}"
case "${TJ_DECK_PROMPTS:-deck}" in deck) export TJ_PROMPTS=deck ;; ps3) ;;
  *) echo "TJ_DECK_PROMPTS must be deck or ps3" >&2; exit 2 ;; esac
if [ -z "${TJ_LOG:-}" ] && [ ! -t 1 ]; then
  # Keep the last five runs (last-run.log is the newest, last-run.4.log the oldest),
  # with the fps report on, so a session that went wrong can still be read later.
  TJ_LOG="$DATA/last-run.log"
  for i in 3 2 1; do [ -f "$DATA/last-run.$i.log" ] && mv -f "$DATA/last-run.$i.log" "$DATA/last-run.$((i+1)).log"; done
  [ -f "$TJ_LOG" ] && mv -f "$TJ_LOG" "$DATA/last-run.1.log"
  : "${TJ_VKB_PERF:=1}"; export TJ_VKB_PERF
fi
case "${TJ_DECK_FPS:-30}" in 30) export TJ_FLIP_HOLD30=1 ;; 60) export TJ_FLIP_PROMOTE=1 TJ_FLIP30_LIMIT=9 ;;
  *) echo "TJ_DECK_FPS must be 30 or 60" >&2; exit 2 ;; esac
SCALE="${TJ_DECK_SCALE:-1}"
case "$SCALE" in 1) ;; 2|3|4) export PS3RECOMP_VK_RENDER_SCALE="$SCALE" ;;
  *) echo "TJ_DECK_SCALE must be 1, 2, 3 or 4" >&2; exit 2 ;; esac
AA="${TJ_DECK_AA:-fxaa}"; [ "$SCALE" != 1 ] && [ -z "${TJ_DECK_AA:-}" ] && AA=off
case "$AA" in
  fxaa) export TJ_DISABLE_MLAA=1 PS3RECOMP_VK_POST_AA=fxaa ;;
  off)  export TJ_DISABLE_MLAA=1 ;;
  mlaa) ;;
  *) echo "TJ_DECK_AA must be fxaa, mlaa or off" >&2; exit 2 ;;
esac
cd "$GAME"
[ -n "${TJ_LIBS:-}" ] && export LD_LIBRARY_PATH="$TJ_LIBS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# TJ_DECK_GPU_PIN=1 pins the GPU clock at its 1600 MHz maximum while the game
# runs (Steam's own "Manual GPU clock" helper), then puts back what was there.
# Since the GPU-side depth and frame copies no setting needs it; it is kept for
# heavy scenes the scripted tests do not reach.
PIN="${TJ_DECK_GPU_PIN:-0}"
PRIV=/usr/bin/steamos-polkit-helpers/steamos-priv-write
GPU=$(ls -d /sys/class/drm/card*/device 2>/dev/null | while read d; do
  [ -e "$d/pp_od_clk_voltage" ] && echo "$d" && break; done || true)
if [ "$PIN" = 1 ] && [ -x "$PRIV" ] && [ -n "$GPU" ]; then
  LEVEL=$(cat "$GPU/power_dpm_force_performance_level")
  if [ "$LEVEL" = auto ]; then
    restore() { "$PRIV" "$GPU/pp_od_clk_voltage" r; "$PRIV" "$GPU/pp_od_clk_voltage" c
                "$PRIV" "$GPU/power_dpm_force_performance_level" auto; } >/dev/null 2>&1
    trap restore EXIT
    trap 'exit 130' INT TERM HUP
    { "$PRIV" "$GPU/power_dpm_force_performance_level" manual &&
      "$PRIV" "$GPU/pp_od_clk_voltage" "s 0 1600" && "$PRIV" "$GPU/pp_od_clk_voltage" "s 1 1600" &&
      "$PRIV" "$GPU/pp_od_clk_voltage" c; } >/dev/null 2>&1 || echo "GPU clock pin failed" >&2
  else
    echo "GPU clock already set to '$LEVEL' (Steam's performance menu?); leaving it" >&2
  fi
  if [ -n "${TJ_LOG:-}" ]; then "$BIN" input/EBOOT.ELF >"$TJ_LOG" 2>&1; else "$BIN" input/EBOOT.ELF; fi
  exit $?
fi
if [ -n "${TJ_LOG:-}" ]; then exec "$BIN" input/EBOOT.ELF >"$TJ_LOG" 2>&1
else exec "$BIN" input/EBOOT.ELF; fi
