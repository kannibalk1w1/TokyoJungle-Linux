#!/usr/bin/env python3
"""Pinned ps3recomp spu_lifter.py with two upstream fixes backported.

Runs the pinned lifter (ps3recomp/tools/spu_lifter.py, whose output format --
`tj_<name>spu_func_*`, g_spu_trampoline_fn trampolines -- matches the pinned
runtime and tokyojungle/src/gen/spu_workloads.c) unchanged, except that
compute_link_returns() is replaced by the ps3recomp-upstream (e85647a)
version, which scans the real BASIC BLOCK backwards instead of only the
enclosing lifted function fragment.

Why: find_spu_functions splits straight-line code at every branch target, so
geometryjob17's stride jump table `ila r11,0x27CC ... rotqby r2 ... a r2 ...
bi $r2` (0x2798..0x27C8) arrives as one-instruction fragments; the pinned
scan saw `bi $r2` alone, found no in-fragment write to r2 and emitted a
link-register RETURN (SPU_RET via r0), skipping the jump table. The title's
own tests/test_geometry_stride_dispatch.py detects that (13 failures).

Second fix (2026-12-17, model-fix): the pinned spu_disasm.py RI10_TABLE lacks
orbi (op8 0x06), xorhi (0x45) and xorbi (0x46); upstream e85647a has them and
the pinned lifter/helpers already implement them (spu_orbi/spu_xorhi/spu_xorbi).
Undecoded, each was lifted as `/* TODO spu: .word */` -- a silent no-op.
geometryjob17's `orbi $r35,$r19,8` at 0x4D20 builds a shufb control; dropping
it byte-splatted every Edge output vertex (the exploding player dog).

The pinned files are NOT modified; they are imported and patched in-process.
Copied function source: ps3recomp-upstream/tools/spu_lifter.py
compute_link_returns (verbatim).
usage: identical to spu_lifter.py
"""
import os
import sys

PINNED_TOOLS = os.environ.get("TJ_PINNED_SPU_TOOLS") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "ps3recomp", "tools")
sys.path.insert(0, os.path.abspath(PINNED_TOOLS))
import spu_lifter as _pinned  # noqa: E402
import spu_disasm as _pinned_disasm  # noqa: E402

# Upstream e85647a RI10 entries missing from the pinned table (verbatim names).
_RI10_BACKPORT = {0b00000110: "orbi", 0b01000101: "xorhi", 0b01000110: "xorbi"}
for _op8, _mne in _RI10_BACKPORT.items():
    _have = _pinned_disasm.RI10_TABLE.get(_op8)
    if _have not in (None, _mne):
        raise SystemExit(f"RI10 op8 {_op8:#04x} already decodes as {_have}, refusing backport")
    _pinned_disasm.RI10_TABLE[_op8] = _mne
from spu_lifter import _bi_target_reg, _dest_reg, _is_identity_move, _NO_RT_WRITE  # noqa: E402,F401


def compute_link_returns(insns, bounds) -> set:
    """A `bi $rN` / conditional `bi{z,nz,hz,hnz} $rC,$rN` with N != 0 is emitted
    as a generic indirect branch, but Sony's SPU compiler also uses a NON-r0
    caller-saved register as the LINK register for leaf/helper calls: the caller
    does `brsl $rN, helper` (or `bisl $rN, ...`) and the helper returns via
    `bi $rN`. Modelled as a generic indirect branch, that return targets the
    caller's mid-function return address -- which is NOT a registered function
    entry -> branch-to-0 (observed: LBP's wwsjob policy module uses r4/r5/r6/r8/
    r78/r79 as link registers; e.g. `bi $r78` returned to 0x2C58/0x2D28/0x3048
    and stalled the whole WWS job engine).

    Detect it: rN is used as a link register somewhere in the image (the rt of
    some brsl/brasl/bisl/bisled), AND within the enclosing function block rN is a
    pure live-in -- never written before the branch. A COMPUTED branch (tail
    call, jump table, vtable dispatch) always materialises its target register
    in-block (lqx/rotqby/ai/il/ila...), so the write check excludes it; only a
    genuine link-register return leaves rN untouched. Then the branch is a
    RETURN -> emit a host `return;` so it composes with the brsl->C-call nesting,
    exactly like `bi $r0`. Returns the set of such branch addresses."""
    link_regs = set()
    for insn in insns:
        if insn.mnemonic in ("brsl", "brasl", "bisl", "bisled"):
            link_regs.add(insn.raw & 0x7F)
    link_regs.discard(0)   # r0 is handled by compute_bi_r0_jumps()
    if not link_regs:
        return set()

    returns = set()
    ordered = sorted(insns, key=lambda x: x.addr)

    # Predecessor map for the refinement below: every br/bra source per target.
    # A `bi $rN` whose block is ENTERED by a branch from a block that COMPUTED
    # rN (jump-table rotqby etc.) is a dispatch, not a return -- the write is
    # invisible to the in-bound liveness scan. Observed: pm_wwsjob's command
    # interpreter loads the handler into r6 from the LS 0x15B0 table (0x1BD8),
    # `br 0x2DF8` into the shared decode block, and dispatches via `bi $r6` at
    # 0x2E74; classifying that as a link-return silently skipped EVERY job
    # command handler (jobs never staged; LBP's loading queue never drained).
    preds: dict = {}
    for insn in ordered:
        if insn.mnemonic in ("br", "bra"):
            i16 = (insn.raw >> 7) & 0xFFFF
            if i16 & 0x8000:
                i16 -= 0x10000
            t = (i16 << 2) if insn.mnemonic == "bra" else (insn.addr + (i16 << 2))
            preds.setdefault(t & 0x3FFFF, []).append(insn.addr)
    idx_of_all = {ins.addr: i for i, ins in enumerate(ordered)}
    for (s, e) in bounds:
        fn = [i for i in ordered if s <= i.addr < e]
        for idx, insn in enumerate(fn):
            tr = _bi_target_reg(insn)
            if tr is None or tr == "0":
                continue
            try:
                rn = int(tr)
            except ValueError:
                continue
            if rn not in link_regs:
                continue
            # rN must be a pure live-in (the link address the caller planted):
            # if any earlier insn in this block writes rN (other than an identity
            # move), the target was computed here -> a real indirect branch, not
            # a return. Scan stops at unconditional flow breaks (block boundary
            # -- see the twin guard in compute_bi_r0_jumps).
            # Scan the real BASIC BLOCK, not the enclosing lifted function.
            # The two are not the same: the lifter splits long straight-line
            # runs into several functions that chain by fallthrough, and a scan
            # bounded by `fn` stops at a split that is not a control-flow edge
            # at all. pm_wwsjob's command-dispatch prologue is exactly that --
            # one 0x7C-byte block cut into five functions (0x2DF8, 0x2E18,
            # 0x2E38, 0x2E60, 0x2E78) -- so the `bi $r6` at 0x2E74 was examined
            # against the four instructions of 0x2E60..0x2E78 alone. Its
            # predecessor, the `br 0x2DF8` that loads r6 from the LS 0x15B0
            # handler table, enters the block far above that window and was
            # invisible, so the guard below could not fire and every job
            # command handler was skipped -- the very case its comment cites.
            written = False
            block_start = s
            gi = idx_of_all[insn.addr]
            for j in range(gi - 1, -1, -1):
                w = ordered[j]
                if w.mnemonic in ("bi", "br", "bra", "iret", "stop", "stopd"):
                    block_start = ordered[j + 1].addr
                    break
                if (w.mnemonic not in _NO_RT_WRITE and _dest_reg(w) == rn
                        and not _is_identity_move(w)):
                    written = True
                    break
            if written:
                continue
            # Predecessor refinement: rN is a live-in here -- but if a br/bra
            # ENTERS this block from a block whose tail COMPUTED rN, the value
            # is a dispatch target (jump table), not a caller's link.
            computed_in = False
            for t, srcs in preds.items():
                if not (block_start <= t <= insn.addr):
                    continue
                for src in srcs:
                    k = idx_of_all.get(src)
                    if k is None:
                        continue
                    for j in range(k - 1, max(-1, k - 24), -1):
                        w = ordered[j]
                        if w.mnemonic in ("bi", "br", "bra", "iret", "stop", "stopd"):
                            break
                        if (w.mnemonic not in _NO_RT_WRITE and _dest_reg(w) == rn
                                and not _is_identity_move(w)):
                            computed_in = True
                            break
                    if computed_in:
                        break
                if computed_in:
                    break
            if not computed_in:
                returns.add(insn.addr)
    return returns


_pinned.compute_link_returns = compute_link_returns

if __name__ == "__main__":
    _pinned.main()
