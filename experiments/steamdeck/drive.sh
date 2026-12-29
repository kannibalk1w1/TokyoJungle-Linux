#!/usr/bin/env bash
# Drive Tokyo Jungle with scripted input and save frames, for tests without
# a player (headless desktop runs, the Deck over ssh).
#   drive.sh <out-dir> <launch command...> -- <step>...
# Steps, in order:
#   w:<sec>           wait
#   p:<button>[:ms]   press (cross circle square triangle l1 r1 l2 r2 l3 r3
#                     start select up down left right)
#   m:<x>:<y>[:ms]    left stick, x/y in -1..1
#   s:<name>          save the current frame as <out-dir>/<name>.ppm
# The game gets TJ_PAD_CMD (cellPad's remote input file) and
# PS3RECOMP_VK_DUMP / PS3RECOMP_VK_DUMP_EVERY=${DUMP_EVERY:-30} (a frame every 30 flips).
# The log is <out-dir>/run.log. The game is stopped after the last step.
set -uo pipefail
OUT="$1"; shift
mkdir -p "$OUT"
CMD=(); while [ $# -gt 0 ] && [ "$1" != -- ]; do CMD+=("$1"); shift; done; shift
export TJ_PAD_CMD="$OUT/pad.cmd" PS3RECOMP_VK_DUMP="$OUT/frame.ppm" PS3RECOMP_VK_DUMP_EVERY=${DUMP_EVERY:-30} TJ_LOG="$OUT/run.log"
rm -f "$TJ_PAD_CMD" "$PS3RECOMP_VK_DUMP"
# Own process group, so the stop below reaches the game and not only a wrapper
# (run.sh with TJ_DECK_GPU_PIN=1 waits for the game, then restores the clock).
setsid "${CMD[@]}" >>"$OUT/run.log" 2>&1 &
PID=$!
send() { echo "$1" > "$TJ_PAD_CMD.tmp" && mv "$TJ_PAD_CMD.tmp" "$TJ_PAD_CMD"; }
for step in "$@"; do
  kill -0 $PID 2>/dev/null || { echo "game exited before step $step" >&2; break; }
  IFS=: read -r op a b c <<<"$step"
  case "$op" in
    w) sleep "$a" ;;
    p) send "$a ${b:-150}"; sleep 0.4 ;;
    m) send "lstick $a $b ${c:-500}"; sleep 0.2 ;;
    s) sleep 1.2; cp "$PS3RECOMP_VK_DUMP" "$OUT/$a.ppm" 2>/dev/null || echo "no frame for $a" >&2 ;;
    *) echo "unknown step $step" >&2 ;;
  esac
done
kill -INT -- -$PID 2>/dev/null
for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 $PID 2>/dev/null || break; sleep 1; done
kill -9 -- -$PID 2>/dev/null; wait $PID 2>/dev/null
exit 0
