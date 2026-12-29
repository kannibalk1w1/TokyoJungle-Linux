"""Fill the AppDir: the scripts' tree, the compile plan and the list of ready-made objects."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

ROOT, APPDIR, VERSION = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
BUILD = ROOT / "build/steamrt"
TREE = APPDIR / "tree"
ARCHIVES = ["rl_achievements/librl_achievements.a", "ps3recomp/libps3recomp_runtime.a",
            "ps3recomp/graphics/libps3recomp_vulkan_bridge.a"]
SYSTEM = ["libSPIRV.a", "libglslang.a", "libSPIRV-Tools-opt.a", "libSPIRV-Tools.a", "libglslang-default-resource-limits.a",
          "libMachineIndependent.a", "libGenericCodeGen.a", "libOSDependent.a", "libstdc++.a", "libgcc_eh.a", "libgcc.a"]
# Files that hold console keys. They are never in the AppImage: the player's machine
# downloads the ones it needs from these projects, at the revisions in setup.sh.
FETCH = ["ps3recomp-upstream/tools/pkg_extract.py", "ps3recomp-upstream/libs/filesystem/edat.c",
         "research/resistance-recomp/tools/decrypt_self.py", "ps3recomp/runtime/ppu/sdata_decrypt.h"]
LEAVE_OUT = ["ps3recomp/tools/pkg_extract.py", "ps3recomp/tools/extract_jobmods.py",
             "ps3recomp-upstream/tools/extract_jobmods.py", "tokyojungle/scripts/extract_pkg.py"]
MARCH = {"-march=x86-64-v2": "-march=x86_64_v2", "-march=x86-64-v3": "-march=x86_64_v3"}


def from_game(path):
    return "/tokyojungle/generated/" in path or "/spu_fused/" in path


def key_values(text):
    """Every 16-byte constant given a KEY-like name, as raw bytes."""
    found = set()
    for m in re.finditer(r"\w*(?:KEY|RAP_|KLIC)\w*\s*(?:\[\w*\])*\s*=\s*(?:bytes\(\[|bytes\.fromhex\(\s*|\{)([^;\])}]{40,2000})",
                         text, re.I):
        raw = bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", m[1]))
        raw = raw or bytes.fromhex("".join(re.findall(r"[0-9A-Fa-f]{32}", m[1])))
        found |= {raw[i:i + 16] for i in range(0, len(raw) - 15, 16)}
    return {k for k in found if len(set(k)) > 4 and k != bytes(range(16))}


def check_no_keys():
    names = [ROOT / n for n in FETCH + LEAVE_OUT] + [ROOT / "experiments/key_vault.h", ROOT / "experiments/key_vault.cpp"]
    keys = set().union(*(key_values(n.read_text(errors="replace")) for n in names))
    if len(keys) < 8:
        sys.exit("the key check found only %d keys to look for; it no longer works" % len(keys))
    files = [p for p in TREE.rglob("*") if p.is_file()] + [
        BUILD / o for o in (APPDIR / "objects.txt").read_text().split() + ARCHIVES]
    for path in files:
        data = path.read_bytes()
        plain = re.sub(rb"0x|[^0-9A-Fa-f]", b"", data).lower() if path.is_relative_to(TREE) else b""
        for key in keys:
            if key in data or key.hex().encode() in plain:
                sys.exit("%s holds a console key; not packaged" % path)
    print("no console keys (%d looked for in %d files)" % (len(keys), len(files)))


def relocate(text):
    return text.replace(str(BUILD / "spu_fused"), "{root}/spu_fused").replace(str(ROOT), "{root}")


def main():
    # Which objects read a file made from the game, according to the compiler.
    deps, current, tainted = {}, None, set()
    out = subprocess.run(["ninja", "-C", str(BUILD), "-t", "deps"], capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        if line and not line[0].isspace():
            current = line.split(": #deps")[0]
            deps[current] = 0
        elif line.strip():
            deps[current] += 1
            if from_game(line):
                tainted.add(current)
    ninja = (BUILD / "build.ninja").read_text()
    objects = re.search(r"^build tokyojungle: \S+ (.*?) \|", ninja, re.M)[1].split()
    missing = [o for o in objects if not deps.get(o)]
    if missing:
        sys.exit("no dependency record for %s" % missing[:3])
    in_archives = [o for o in tainted if o not in objects]
    if in_archives:
        sys.exit("a ready-made library read generated files: %s" % in_archives[:3])
    (APPDIR / "objects.txt").write_text("\n".join([o for o in objects if o not in tainted]) + "\n")
    compile_units = []
    for entry in json.loads((BUILD / "compile_commands.json").read_text()):
        words = shlex.split(entry["command"])
        name = words[words.index("-o") + 1]
        if name not in tainted:
            continue
        cpp, flags, i = "++" in words[0], [], 1
        while i < len(words):
            if words[i] in ("-o", "-c", "-isystem"):
                i += 2
                continue
            if words[i] != "-g":
                flags.append(relocate(MARCH.get(words[i], words[i])))
            i += 1
        flags += ["-w", "-fno-sanitize=all", "-isystem", "{app}/include/SDL2"]
        if entry["file"].endswith("/src/main.cpp"):
            flags.append("-DTJ_VM_BASE_ALIAS")      # zig's linker has no --defsym
        if cpp:
            # The ready-made half uses the runtime's libstdc++, so this half must too. -I puts it before
            # zig's C headers, which it has to find with #include_next.
            flags += ["-nostdinc++", "-I{app}/include/c++", "-I{app}/include/c++-target"]
        compile_units.append({"file": relocate(entry["file"]).replace("{root}/", "", 1), "cpp": cpp, "flags": flags})
    if len(compile_units) != len(tainted):
        sys.exit("compile plan covers %d of %d objects" % (len(compile_units), len(tainted)))
    # How many files the PPU code is cut into is settled on the player's machine: keep one entry for all.
    ppu = [u for u in compile_units if "/generated/ppu_recomp_" in u["file"]]
    if not ppu or any(u["flags"] != ppu[0]["flags"] for u in ppu):
        sys.exit("the PPU files are not built alike")
    compile_units = [u for u in compile_units if u not in ppu]
    fused = []
    for command in re.findall(r"^  COMMAND = (.*spu_fused/\w+\.c.*)$", ninja, re.M):
        words = shlex.split(command.split("&&")[-1])
        fused.append(["{python}"] + [relocate(w) for w in words[1:]])
    setup = (ROOT / "setup.sh").read_text() if (ROOT / "setup.sh").exists() else Path(__file__).parent.parent.joinpath("setup.sh").read_text()
    pins = {name: (url, rev) for name, url, rev in
            re.findall(r'^  "(\S+)\s+https://github\.com/(\S+?)\.git\s+([0-9a-f]{40})"', setup, re.M)}
    raw = "https://raw.githubusercontent.com/%s/%s/%s"
    rpcs3 = re.search(r"RPCS3_REV=(\w+)", setup)[1]
    fetch = [{"to": "experiments/" + name, "sha256": digest, "url": raw % ("RPCS3/rpcs3", rpcs3, "rpcs3/Crypto/" + name)}
             for name, digest in re.findall(r'"(key_vault\.\w+)\s+([0-9a-f]{64})"', setup)]
    for name in FETCH:
        repo = max((r for r in pins if name.startswith(r + "/")), key=len)
        fetch.append({"to": name, "sha256": hashlib.sha256((ROOT / name).read_bytes()).hexdigest(),
                      "url": raw % (*pins[repo], name[len(repo) + 1:])})
    plan = {"target": "x86_64-linux-gnu.2.31", "compile": compile_units,
            "ppu": {"cpp": True, "flags": ppu[0]["flags"]}, "fused": fused, "archives": [Path(a).name for a in ARCHIVES] + SYSTEM,
            "fetch": fetch}
    (APPDIR / "plan.json").write_text(json.dumps(plan, indent=1))

    # The recompiler, its scripts and the headers. Tracked files only, so no build output or game file slips in.
    def tracked(repo, *paths):
        listing = subprocess.run(["git", "-C", str(ROOT / repo), "ls-files", "-z", "--", *paths],
                                 capture_output=True, check=True).stdout.decode().split("\0")
        for name in filter(None, listing):
            source, target = ROOT / repo / name, TREE / repo / name
            if source.is_file() and "%s/%s" % (repo, name) not in FETCH + LEAVE_OUT:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
    headers = [":(glob)%s/**/*.h" % d for d in ("include", "runtime", "libs", "vulkan-bridge/bridge")]
    tracked("ps3recomp", "tools", "LICENSE", "runtime/ppu", *headers,
            ":(glob)libs/**/*.c", ":(glob)runtime/**/*.c")      # nid_database.py reads the function names in them
    tracked("tokyojungle", "scripts", "src", "LICENSE")
    tracked("ps3recomp-upstream", "tools", "libs/filesystem", "LICENSE")
    tracked("research/RecompAchievements", "sdk/include", "LICENSE")
    for name in ("prepare_spu_workloads.py", "spu_manifest.json", "tools/fpscan.c", "tools/spu_fp.py", "tools/spu_lift_tj.py"):
        target = TREE / "experiments/spu" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "experiments/spu" / name, target)
    (TREE / "tokyojungle/input").mkdir()
    for unit in compile_units:
        if not from_game("/" + unit["file"]) and not (TREE / unit["file"]).is_file():
            sys.exit("missing source " + unit["file"])
    check_no_keys()
    names = [subprocess.run([sys.executable, "-B", "-c", "import nid_database as n; d = n.get_default_db()._by_nid; "
                             "print(sorted((k, v[1]) for k, v in d.items()))"], cwd=where / "ps3recomp/tools",
                            capture_output=True, text=True, check=True).stdout for where in (ROOT, TREE)]
    if names[0] != names[1]:
        sys.exit("the packaged scripts know other system functions than the full source tree")
    print("%d ready-made objects, %d to compile from the player's copy" % (len(objects) - len(tainted), len(tainted)))


main()
