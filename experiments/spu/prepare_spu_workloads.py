#!/usr/bin/env python3
"""Reproducible Tokyo Jungle SPU workload preparation from the decrypted EBOOT.

Recovers every SPU image registered in tokyojungle/src/gen/spu_workloads.c
*statically* from the user's own decrypted EBOOT.ELF (no runtime SPU_DUMP_MISS
capture needed), verifies the runtime fingerprint of each, and lifts them with
the tool revisions that reproduce the historical lifted text.

All 16 SPURS job binaries (raw jobbin blobs) and both SPURS task ELFs live in
the EBOOT's read-only data; the "loaded from data files" note in
spu_workloads.c was an assumption made when the images were captured
dynamically. Every registered fingerprint occurs exactly once.

Pipeline (per image):
  1. Locate: verify the recorded offset/size (manifest) by FNV-1a-64; if the
     EBOOT differs, brute-force every 16-byte-aligned offset/length with the
     C scanner tools/fpscan.c (jobs) or every embedded SPU ELF sized like
     runtime spu_elf_image_size() (tasks). Uniqueness of each match is checked
     by a full scan unless --no-unique-scan.
  2. Write images: generated/spu_images/spujob_<FP>_<size>.bin for jobs (the
     exact filename SPU_DUMP_MISS produces and the title's tests/repair script
     read); generated/spu_images/spuelf_<FP>_<size>.elf for tasks (deliberately
     NOT spujob_*: repair_spu_computed_dispatch.py disassembles spujob_* at
     base 0, which is wrong for an ELF).
  3. Functions: ps3recomp-upstream/tools/find_spu_functions.py
     (--raw --base 0 for jobs; ELF mode for tasks). The pinned tree's finder
     has no --raw; upstream's reproduces the documented counts
     (socjob 886 fns / 95.5 %, socjob13 114 / 87.0 %).
  4. Lift: pinned ps3recomp/tools/spu_lifter.py with --symbol-prefix tj_<name>
     (output matches the pinned runtime; reproduces the SHA-pinned loop text
     fuse_spu_loops.py guards for geometryjob17), run through
     tools/spu_lift_tj.py which backports upstream's basic-block
     compute_link_returns (see that file; --lifter pinned for the verbatim tool).
  5. Optionally compile each lifted TU with the title's CMake flags.

Outputs only under --out (default experiments/spu/out/generated); nothing in
tokyojungle/ or the Downloads package is modified. Integration: copy or
symlink <out>/spu_images and <out>/spu_lifted into tokyojungle/generated/.

usage:
  experiments/game-tools-venv/bin/python -I experiments/spu/prepare_spu_workloads.py \
      [--eboot tokyojungle/input/EBOOT.ELF] [--out experiments/spu/out/generated] \
      [--compile] [--jobs N]
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE.parents[1]
sys.path.insert(0, str(HERE / "tools"))
from spu_fp import fnv1a64, spu_elf_image_size  # noqa: E402

DEF_EBOOT = WS / "tokyojungle/input/EBOOT.ELF"
DEF_REGISTRY = WS / "tokyojungle/src/gen/spu_workloads.c"
DEF_OUT = HERE / "out/generated"
PINNED = WS / "ps3recomp"
UPSTREAM = WS / "ps3recomp-upstream"
MANIFEST = HERE / "spu_manifest.json"
LIFTERS = {
    # pinned lifter + upstream basic-block link-return classifier (default)
    "tj-fixed": HERE / "tools/spu_lift_tj.py",
    # pinned lifter verbatim: mislifts geometryjob17 0x27C8 `bi $r2` as a return
    "pinned": PINNED / "tools/spu_lifter.py",
}
LIFTER = "tj-fixed"

KNOWN_EBOOTS = {
    "afd07ed514f7812029e7a12c3c9d843f9f5ddfb008558d7c02bdc3741c4a83f0": "EU NPEA00275 01.00 (Downloads PKG, decrypted)",
    "6d253f6429485b43b816fd6884611377626ee95db5dd9200ea58395c93a0812d": "US NPUA80523 01.00 (project baseline)",
}


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def parse_registry(path):
    text = path.read_text()
    fps = {m[0].lower(): int(m[1], 16)
           for m in re.findall(r"#define TJ_(\w+)_FP\s+0x([0-9A-Fa-f]+)ULL", text)}
    regs = re.findall(
        r"spu_workload_register_img\(\s*TJ_(\w+)_FP\s*,\s*(tj_(\w+?)spu_func_([0-9A-F]{8}))\s*,\s*(\d+)\s*,\s*\"(\w+)\"",
        text, re.S)
    # Jobs that may run fused: TJ_REGISTER_JOB(name, TJ_NAME_FP, image), entry 0.
    regs += [(macro, f"tj_{name}spu_func_00000000", name, "00000000", image_id, name)
             for name, macro, image_id in re.findall(
                 r"^\s*TJ_REGISTER_JOB\(\s*(\w+)\s*,\s*TJ_(\w+)_FP\s*,\s*(\d+)\s*\)", text, re.M)]
    # Every fingerprint must be registered, or the build would miss an image.
    unread = set(fps) - {r[0].lower() for r in regs}
    if unread:
        raise SystemExit(f"{path}: no registration understood for {sorted(unread)}")
    out = []
    for macro, entry_sym, prefix_name, entry_hex, image_id, name in regs:
        assert prefix_name == name, (prefix_name, name)
        out.append({"name": name, "fp": fps[macro.lower()], "image_id": int(image_id),
                    "entry_symbol": entry_sym, "entry": int(entry_hex, 16),
                    "kind": "task_elf" if int(entry_hex, 16) else "job_raw"})
    return out


def build_scanner():
    exe = HERE / "tools/fpscan"
    src = HERE / "tools/fpscan.c"
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["cc", "-O2", "-fopenmp", "-o", str(exe), str(src)], check=True)
    return exe


def scan_jobs(eboot_path):
    """All (offset, size, fp) hits of registered fingerprints, 16-aligned."""
    exe = build_scanner()
    r = subprocess.run([str(exe), str(eboot_path), "16", "262144"],
                       capture_output=True, text=True)
    hits = []
    for line in r.stdout.splitlines():
        off, size, fp, name = line.split()
        hits.append((int(off, 16), int(size), int(fp, 16)))
    return hits


def scan_elfs(data):
    hits = []
    pos = data.find(b"\x7fELF")
    while pos >= 0:
        if len(data) >= pos + 0x34 and data[pos + 5] == 2 and \
                struct.unpack_from(">H", data, pos + 0x12)[0] == 23:
            n = spu_elf_image_size(data, pos)
            if n:
                hits.append((pos, n, fnv1a64(data[pos:pos + n])))
        pos = data.find(b"\x7fELF", pos + 1)
    return hits


def locate(images, data, eboot_path, manifest, unique_scan, log):
    known = manifest.get("images", {}) if manifest else {}
    need_scan = unique_scan
    for img in images:
        m = known.get(img["name"])
        if m and fnv1a64(data[m["offset"]:m["offset"] + m["size"]]) == img["fp"]:
            img["offset"], img["size"], img["located_by"] = m["offset"], m["size"], "manifest"
        else:
            need_scan = True
    if not need_scan:
        return
    log("scanning EBOOT for registered fingerprints (jobs: 16-aligned brute force; tasks: SPU ELFs)")
    hits = scan_jobs(eboot_path) + scan_elfs(data)
    by_fp = {}
    for off, size, fp in hits:
        by_fp.setdefault(fp, set()).add((off, size))
    for img in images:
        found = sorted(by_fp.get(img["fp"], ()))
        img["occurrences"] = [{"offset": o, "size": s} for o, s in found]
        if "offset" not in img and len(found) == 1:
            img["offset"], img["size"] = found[0]
            img["located_by"] = "scan"
        if "offset" in img and (img["offset"], img["size"]) not in found:
            raise SystemExit(f"{img['name']}: manifest location not confirmed by scan")


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{' '.join(map(str, cmd))} failed ({r.returncode}):\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def prepare_one(img, out, py, do_compile):
    name = img["name"]
    images_dir = out / "spu_images"
    lift_dir = out / "spu_lifted" / name
    work = out.parent / "work" / name
    lift_dir.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    fp_hex = f"{img['fp']:016X}"
    if img["kind"] == "job_raw":
        image_path = images_dir / f"spujob_{fp_hex}_{img['size']}.bin"
    else:
        image_path = images_dir / f"spuelf_{fp_hex}_{img['size']}.elf"
    funcs = lift_dir / "functions.json"
    finder = UPSTREAM / "tools/find_spu_functions.py"
    if img["kind"] == "job_raw":
        flog = run([py, "-I", str(finder), "--raw", "--base", "0", "--out", str(funcs),
                    str(image_path)], cwd=UPSTREAM / "tools")
        lift_input, base = image_path, 0
    else:
        code = work / "text.bin"
        flog = run([py, "-I", str(finder), "--out", str(funcs), "--code-out", str(code),
                    str(image_path)], cwd=UPSTREAM / "tools")
        mbase = re.search(r"base[^0-9]*(0x[0-9A-Fa-f]+)", flog)
        base = int(mbase.group(1), 16) if mbase else None
        lift_input = code
    funclist = json.loads(funcs.read_text())
    if base is None:
        base = min(int(str(f["start"]), 0) for f in funclist) & ~0xFFF
    starts = {int(str(f["start"]), 0) for f in funclist}
    if img["entry"] not in starts:
        raise RuntimeError(f"{name}: registered entry 0x{img['entry']:X} not a detected function")
    llog = run([py, "-I", str(LIFTERS[LIFTER]), str(lift_input),
                "--base", hex(base), "--functions", str(funcs),
                "--symbol-prefix", f"tj_{name}", "-o", str(lift_dir)], cwd=PINNED / "tools")
    src = (lift_dir / "spu_recomp.c").read_text()
    defs = re.findall(rf"^void (tj_{name}spu_func_[0-9A-F]{{8}})\(spu_context\* ctx\) \{{", src, re.M)
    res = {
        "name": name, "image_id": img["image_id"], "kind": img["kind"],
        "fingerprint": f"0x{fp_hex}", "eboot_offset": f"0x{img['offset']:08X}",
        "size": img["size"], "located_by": img.get("located_by"),
        "occurrences": len(img.get("occurrences", [])) or None,
        "image_file": str(image_path.relative_to(out)),
        "image_sha256": sha256(image_path.read_bytes()),
        "lift_base": hex(base),
        "functions": len(funclist),
        "coverage": (re.search(r"coverage: ([^\n]*)", flog) or [None, None])[1],
        "entry_symbol_defined": img["entry_symbol"] in defs,
        "register_symbol_defined": f"void tj_{name}spu_recomp_register(void)" in src,
        "unsupported": (re.search(r"(\d+) unsupported instruction", llog) or [None, "0"])[1],
        "spu_recomp_c_sha256": sha256((lift_dir / "spu_recomp.c").read_bytes()),
        "spu_recomp_h_sha256": sha256((lift_dir / "spu_recomp.h").read_bytes()),
    }
    if do_compile:
        obj = work / "spu_recomp.o"
        cmd = ["clang", "-c", "-O2", "-std=gnu11", "-mssse3",
               "-DSPU_USE_DISPATCH_MT", "-DSPU_DISABLE_TRACE", "-DSPU_DISABLE_LS_DIAGNOSTICS",
               "-I", str(PINNED / "runtime/spu"), "-I", str(lift_dir),
               "-Wno-everything", str(lift_dir / "spu_recomp.c"), "-o", str(obj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        res["compile"] = "ok" if r.returncode == 0 else "FAILED: " + r.stderr[-2000:]
        res["object"] = str(obj) if r.returncode == 0 else None
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eboot", type=Path, default=DEF_EBOOT)
    ap.add_argument("--registry", type=Path, default=DEF_REGISTRY)
    ap.add_argument("--out", type=Path, default=DEF_OUT)
    ap.add_argument("--compile", action="store_true", help="compile each lifted TU (clang, title flags)")
    ap.add_argument("--no-unique-scan", action="store_true",
                    help="trust the manifest; skip the full-EBOOT uniqueness scan")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--report", type=Path, default=None)
    ap.add_argument("--lifter", choices=sorted(LIFTERS), default="tj-fixed")
    a = ap.parse_args()
    global LIFTER
    LIFTER = a.lifter
    log = lambda s: print(s, flush=True)

    data = a.eboot.read_bytes()
    digest = sha256(data)
    log(f"EBOOT {a.eboot} sha256={digest} ({KNOWN_EBOOTS.get(digest, 'UNKNOWN revision: will scan')})")
    if data[:4] != b"\x7fELF":
        raise SystemExit("input is not a decrypted ELF (encrypted SELF? prepare it first)")
    images = parse_registry(a.registry)
    log(f"registry: {len(images)} images, {len({i['fp'] for i in images})} distinct fingerprints, "
        f"{len({i['image_id'] for i in images})} distinct image ids")
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else None
    if manifest and manifest.get("eboot_sha256") != digest:
        manifest = None
    locate(images, data, a.eboot, manifest, not a.no_unique_scan, log)

    missing = [i["name"] for i in images if "offset" not in i]
    dup = [i["name"] for i in images if len(i.get("occurrences", [1])) > 1]
    if missing or dup:
        raise SystemExit(f"cannot prepare: missing={missing} ambiguous={dup}")

    out = a.out.resolve()
    (out / "spu_images").mkdir(parents=True, exist_ok=True)
    for img in images:
        b = data[img["offset"]:img["offset"] + img["size"]]
        assert fnv1a64(b) == img["fp"]
        fp_hex = f"{img['fp']:016X}"
        fn = (f"spujob_{fp_hex}_{img['size']}.bin" if img["kind"] == "job_raw"
              else f"spuelf_{fp_hex}_{img['size']}.elf")
        (out / "spu_images" / fn).write_bytes(b)

    py = sys.executable
    results = []
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        futs = {ex.submit(prepare_one, img, out, py, a.compile): img["name"] for img in images}
        for f in cf.as_completed(futs):
            r = f.result()
            results.append(r)
            log(f"  {r['name']:15s} id={r['image_id']:2d} {r['fingerprint']} {r['eboot_offset']} "
                f"{r['size']:6d} B  {r['functions']:4d} fns  entry={'ok' if r['entry_symbol_defined'] else 'MISSING'}"
                + (f"  compile={r['compile'][:6]}" if a.compile else ""))
    results.sort(key=lambda r: r["image_id"])

    if not MANIFEST.exists():
        MANIFEST.write_text(json.dumps({
            "eboot_sha256": digest, "eboot_revision": KNOWN_EBOOTS.get(digest, "unknown"),
            "images": {r["name"]: {"offset": int(r["eboot_offset"], 16), "size": r["size"],
                                   "fingerprint": r["fingerprint"], "kind": r["kind"]} for r in results}},
            indent=2) + "\n")
    ok = all(r["entry_symbol_defined"] and r["register_symbol_defined"] for r in results) and \
        (not a.compile or all(r["compile"] == "ok" for r in results))
    report = {"eboot": str(a.eboot), "eboot_sha256": digest,
              "eboot_revision": KNOWN_EBOOTS.get(digest, "unknown"),
              "tools": {"finder": "ps3recomp-upstream/tools/find_spu_functions.py",
                        "finder_sha256": sha256((UPSTREAM / "tools/find_spu_functions.py").read_bytes()),
                        "lifter": str(LIFTERS[LIFTER].relative_to(WS)),
                        "lifter_sha256": sha256(LIFTERS[LIFTER].read_bytes()),
                        "pinned_lifter_sha256": sha256((PINNED / "tools/spu_lifter.py").read_bytes())},
              "unique_scan": not a.no_unique_scan, "ok": ok, "images": results}
    rp = a.report or out.parent / "prepare_report.json"
    rp.write_text(json.dumps(report, indent=2) + "\n")
    log(f"{'OK' if ok else 'FAILED'}: {len(results)} images; report {rp}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
