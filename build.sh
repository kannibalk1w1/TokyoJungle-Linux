#!/usr/bin/env bash
# Build Tokyo Jungle for Linux (and optionally the Steam Deck) from your own
# copy of the game: the EU PSN release NPEA00275 (.pkg) and its licence (.rap).
# The US release NPUA80523 is accepted too, but untested.
#
#   ./build.sh --pkg <game.pkg> --rap <licence.rap> [--deck] [--jobs N]
#
# Steps (each is skipped when its output is already there and verified):
#   1. prepare  decrypt the package into game/ (assets, EBOOT.ELF, PARAM.SFO)
#   2. ppu      recompile the game's PowerPC code to C++ (tokyojungle/generated)
#   3. spu      recompile the 18 SPU programs (experiments/spu/out → generated)
#   4. build    native build (build/linux/tokyojungle), or with --deck the
#               Steam Runtime build plus build/steamrt/TokyoJungle-deck.tar.gz
# Everything made here comes from your game: keep it on your own machines.
set -euo pipefail
R="$(cd "$(dirname "$0")" && pwd)"
cd "$R"
PY="$R/experiments/game-tools-venv/bin/python"
PKG=""; RAP=""; DECK=0; JOBS="$(( $(nproc) > 2 ? $(nproc) / 2 : 1 ))"
GAME="$R/game"
while [ $# -gt 0 ]; do
  case "$1" in
    --pkg) PKG="$2"; shift 2 ;;
    --rap) RAP="$2"; shift 2 ;;
    --deck) DECK=1; shift ;;
    --jobs) JOBS="$2"; shift 2 ;;
    -h|--help) sed -n 2,14p "$0"; exit 0 ;;
    *) echo "unknown argument: $1 (see --help)" >&2; exit 1 ;;
  esac
done
[ -x "$PY" ] && [ -d ps3recomp ] && [ -d tokyojungle ] || { echo "run ./setup.sh first" >&2; exit 1; }
step() { printf '\n==== %s\n' "$*"; }

step "1/4 prepare game files -> game/"
if [ -f "$GAME/input/EBOOT.ELF" ] && [ -d "$GAME/assets" ]; then
  echo "game/ exists; reusing it (delete it to prepare again)"
else
  [ -n "$PKG" ] && [ -n "$RAP" ] || { echo "first run needs --pkg and --rap" >&2; exit 1; }
  "$PY" tokyojungle/scripts/prepare_native_inputs.py \
    --pkg "$(realpath "$PKG")" --rap "$(realpath "$RAP")" --output "$GAME"
fi
mkdir -p tokyojungle/input
cmp -s "$GAME/input/EBOOT.ELF" tokyojungle/input/EBOOT.ELF || cp "$GAME/input/EBOOT.ELF" tokyojungle/input/EBOOT.ELF

step "2/4 recompile PPU code"
# Generated again when the game file or the recompiler's PPU scripts changed.
PPU_SUM="$(cat tokyojungle/input/EBOOT.ELF ps3recomp/tools/*.py tokyojungle/scripts/*.py | sha256sum | cut -d' ' -f1)"
if [ -f tokyojungle/generated/ppu_recomp.h ] && [ "$(cat tokyojungle/generated/.ppu-sum 2>/dev/null)" = "$PPU_SUM" ]; then
  echo "already generated"
else
  (cd tokyojungle && "$PY" scripts/analyze.py --jobs 1)
  echo "$PPU_SUM" > tokyojungle/generated/.ppu-sum
fi

step "3/4 recompile SPU programs"
SPU_OUT="$R/experiments/spu/out/generated"
if [ -f "$SPU_OUT/.complete" ]; then
  echo "already generated"
else
  rm -rf "$R/experiments/spu/out"
  "$PY" -I experiments/spu/prepare_spu_workloads.py --compile --jobs "$JOBS" \
    --report "$R/experiments/spu/out/prepare_report.json"
  touch "$SPU_OUT/.complete"
fi
for d in spu_images spu_lifted; do
  rm -rf "tokyojungle/generated/$d"; cp -r "$SPU_OUT/$d" "tokyojungle/generated/$d"
done

step "4/4 build"
if [ "$DECK" = 1 ]; then
  experiments/steamdeck/build-steamrt.sh "$JOBS"
  experiments/steamdeck/package.sh
  echo
  echo "Steam Deck package: build/steamrt/TokyoJungle-deck.tar.gz"
  echo "Install it with experiments/steamdeck/install-to-deck.sh (see README.md)."
else
  python3 tokyojungle/scripts/build_linux.py --prepared "$GAME" --build-dir "$R/build/linux" --jobs "$JOBS"
  echo
  echo "Play: ./play.sh            (options: ./play.sh --help)"
fi
