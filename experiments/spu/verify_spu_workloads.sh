#!/usr/bin/env bash
# Verify a prepared SPU set (experiments/spu/prepare_spu_workloads.py --compile).
# Read-only towards tokyojungle/ and ps3recomp/: title tests/scripts are COPIED
# into a staging tree whose generated/ points at the prepared output.
#
#   experiments/spu/verify_spu_workloads.sh [OUT=experiments/spu/out/generated]
set -euo pipefail
WS="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$(realpath "${1:-$WS/experiments/spu/out/generated}")"
WORK="$(dirname "$OUT")/work"
STAGE="$(dirname "$OUT")/stage"
PY="$WS/experiments/game-tools-venv/bin/python"
RT="$WS/ps3recomp/runtime/spu"
fail=0
step() { printf '\n== %s\n' "$*"; }
check() { if "$@"; then echo "RESULT PASS: $*"; else echo "RESULT FAIL($?): $*"; fail=1; fi; }

step "objects present for every lifted image"
n_l=$(ls -d "$OUT"/spu_lifted/*/ | wc -l); n_o=$(ls "$WORK"/*/spu_recomp.o 2>/dev/null | wc -l)
echo "lifted=$n_l objects=$n_o"; [ "$n_l" = "$n_o" ] || { echo "run prepare with --compile"; exit 2; }

step "link-level registry/dispatch harness (unmodified src/gen/spu_workloads.c)"
clang -O1 -I "$RT" -c "$WS/experiments/spu/tests/dispatch_harness.c" -o "$WORK/harness.o"
clang -O1 -c "$WS/experiments/spu/tests/dispatch_doubles.c" -o "$WORK/doubles.o"
clang -O1 -I "$RT" -c "$WS/tokyojungle/src/gen/spu_workloads.c" -o "$WORK/spu_workloads.o"
clang -o "$WORK/dispatch_harness" "$WORK/harness.o" "$WORK/doubles.o" "$WORK/spu_workloads.o" \
    "$WORK"/*/spu_recomp.o -lm
check "$WORK/dispatch_harness" "$OUT"/spu_images/*

step "staging tree (copies of title tests/scripts; generated -> prepared output)"
rm -rf "$STAGE"; mkdir -p "$STAGE/tokyojungle/"{tests,scripts,src/gen}
cp "$WS"/tokyojungle/tests/{test_geometry_stride_dispatch,test_spurs_job_guard_layout,test_spu_estimate_interpolation}.py \
   "$STAGE/tokyojungle/tests/"
cp "$WS"/tokyojungle/scripts/{repair_spu_computed_dispatch,fuse_spu_loops}.py "$STAGE/tokyojungle/scripts/"
cp "$WS/tokyojungle/src/gen/spu_workloads.c" "$STAGE/tokyojungle/src/gen/"
ln -s "$OUT" "$STAGE/tokyojungle/generated"
ln -s "$WS/ps3recomp" "$STAGE/ps3recomp"
# Linux-only harness define: the test compiles runtime spurs_job.c with -std=c11,
# which hides posix_memalign without a POSIX feature macro. Test logic unchanged.
sed 's/"-D_CRT_SECURE_NO_WARNINGS",/"-D_CRT_SECURE_NO_WARNINGS", "-D_POSIX_C_SOURCE=200809L",/' \
    "$STAGE/tokyojungle/tests/test_spurs_job_guard_layout.py" \
    > "$STAGE/tokyojungle/tests/test_spurs_job_guard_layout_posix.py"
cd "$STAGE/tokyojungle"

step "title test: geometry stride jump table + animation interrupt-window branches"
check "$PY" -I tests/test_geometry_stride_dispatch.py
step "title test: SPURS staging owner vs original animation guard CRT (POSIX define added)"
check "$PY" -I tests/test_spurs_job_guard_layout_posix.py
step "title test: SPU estimate interpolation vs interpreter"
check "$PY" -I tests/test_spu_estimate_interpolation.py
step "title test: socjob13 EventFlag (tests/socjob_event_flag/main.c, CMake target equivalent)"
L="$OUT/spu_lifted/socjob13"
clang -O2 -std=gnu11 -I "$RT" -I "$L" "$WS/tokyojungle/tests/socjob_event_flag/main.c" \
    "$L/spu_recomp.c" -o "$WORK/tj_socjob_event_flag_test" -lm
check "$WORK/tj_socjob_event_flag_test"
step "post-lift: repair_spu_computed_dispatch.py audit (read-only)"
check "$PY" -I scripts/repair_spu_computed_dispatch.py --report "$STAGE/repair_audit.json"
step "post-lift: fuse_spu_loops.py status (read-only; optional fusion)"
check "$PY" -I scripts/fuse_spu_loops.py --runtime "$WS/ps3recomp/runtime/spu"

echo
[ $fail = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit $fail
