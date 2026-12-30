"""Build the game from the player's own package and licence.

    --game=<.pkg> --rap=<.rap> [--jobs=N]
    --dlc=<folder>        install the DLC packages (.pkg with their .rap) of a folder; after the build

Runs inside the AppImage's own Python. Reads the AppImage, writes only to $TJ_HOME:
game/ (the decrypted copy), build/ (work files) and bin/tokyojungle.
Prints "progress <0..1> <text>" lines, as RecompLauncher expects.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.request

import certifi

APP = Path(__file__).resolve().parent
HOME = Path(os.environ["TJ_HOME"]).resolve()
WORK = HOME / "build"
TREE = WORK / "tree"
VERSION = (APP / "version").read_text().strip()
PLAN = json.loads((APP / "plan.json").read_text())
SPACE = 7 << 30
CA_FILES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/cert.pem",
            "/etc/ssl/ca-bundle.pem")


class Stop(Exception):
    """A reason the player can act on."""


def progress(value, text):
    print("progress %.3f %s" % (value, text), flush=True)


def wrong(which, reason):
    print("wrong-input %s %s" % (which, reason), flush=True)
    raise Stop(reason)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(4 << 20):
            h.update(block)
    return h.hexdigest()


def environment():
    env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "PYTHONPATH", "PYTHONHOME", "LD_PRELOAD")}
    # zig needs writable caches; CC is what the scripts build their one small helper with
    env.update(PYTHONDONTWRITEBYTECODE="1", ZIG_GLOBAL_CACHE_DIR=str(WORK / "zig-cache"), ZIG_LOCAL_CACHE_DIR=str(WORK / "zig-cache"),
               CC=shlex.join([str(APP / "zig/zig"), "cc", "-target", PLAN["target"]]))
    return env


def run(what, command, start, end, seconds, cwd=TREE):
    """Run one step; move the bar by time, as these tools report none."""
    log = WORK / "prepare.log"
    begin = time.monotonic()
    with open(log, "a") as out:
        print("\n== %s: %s" % (what, " ".join(map(str, command))), file=out, flush=True)
        process = subprocess.Popen([str(c) for c in command], cwd=cwd, env=environment(), stdout=out, stderr=out)
        while process.poll() is None:
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                share = 1 - 0.5 ** ((time.monotonic() - begin) / seconds)
                progress(start + (end - start) * share, what)
    if process.returncode:
        raise Stop("%s failed: %s\nThe full log is %s" % (what, last_reason(log), log))


def last_reason(log):
    lines = [line.strip() for line in log.read_text(errors="replace").splitlines() if line.strip()]
    return lines[-1][:400] if lines else "no message"


def fetch_sources():
    """The files that hold console keys are not in this download; their own projects publish them."""
    # The system's certificates where there are any, else the bundled set.
    system = next((name for name in CA_FILES if Path(name).exists()), None)
    context = ssl.create_default_context(cafile=system or certifi.where())
    keep = HOME / "downloads"
    keep.mkdir(exist_ok=True)
    for item in PLAN["fetch"]:
        name, digest, url = item["to"], item["sha256"], item["url"]
        target = keep / Path(name).name
        if not target.exists() or sha256(target) != digest:
            try:
                with urllib.request.urlopen(url, timeout=60, context=context) as reply:
                    data = reply.read(8 << 20)
            except OSError as error:
                raise Stop("Could not download %s (%s). Check the internet connection and try again."
                           % (url, error)) from error
            if hashlib.sha256(data).hexdigest() != digest:
                raise Stop("%s is not the expected file" % url)
            target.write_bytes(data)
        (TREE / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(target, TREE / name)


def check_inputs(game, rap):
    if not game.is_file():
        wrong("game", "Choose the .pkg file of the game.")
    with open(game, "rb") as f:
        head = f.read(0x60)
    title = re.search(rb"NPEA00275|NPUA80523", head[0x30:0x60])
    if head[:4] != b"\x7fPKG" or not title:
        wrong("game", "That is not a Tokyo Jungle package (NPEA00275 or NPUA80523).")
    if game.stat().st_size < 1 << 30:
        wrong("game", "That package is too small to be the game: is it the update, or a DLC?")
    if not rap.is_file() or rap.stat().st_size != 16:
        wrong("rap", "Choose the game's licence, a .rap file of 16 bytes.")
    return title[0].decode()


def prepare_game(game, rap, title):
    """Decrypt into game/. Kept when it was made from this same package."""
    out = HOME / "game"
    stamp = {"package": game.name, "size": game.stat().st_size, "title": title}
    marker = HOME / "game-from.json"
    if (out / "manifest.json").exists() and marker.exists() and json.loads(marker.read_text()) == stamp:
        return
    if shutil.disk_usage(HOME).free < SPACE:
        raise Stop("Not enough free space: about 7 GB is needed on the drive with %s" % HOME)
    # Only ever our own output: DLC is moved over, the rest is made again.
    dlc = out / "assets/USRDIR/data/dlc"
    saved = WORK / "dlc"
    if dlc.is_dir() and not saved.exists():
        shutil.move(str(dlc), str(saved))
    trophies = out / "gamedata"
    if trophies.is_dir():
        shutil.copytree(trophies, WORK / "gamedata", dirs_exist_ok=True)
    marker.unlink(missing_ok=True)
    if out.exists():
        if not (out / "manifest.json").exists():
            raise Stop("%s exists and was not made by this program. Move it away and try again." % out)
        shutil.rmtree(out)
    run("Decrypting your copy", [sys.executable, "tokyojungle/scripts/prepare_native_inputs.py", "--pkg", game,
                                 "--rap", rap, "--output", out], 0.03, 0.15, 60)
    if saved.is_dir():
        shutil.move(str(saved), str(dlc))
    if (WORK / "gamedata").is_dir():
        shutil.copytree(WORK / "gamedata", trophies, dirs_exist_ok=True)
    marker.write_text(json.dumps(stamp))


def generate(jobs):
    shutil.copyfile(HOME / "game/input/EBOOT.ELF", TREE / "tokyojungle/input/EBOOT.ELF")
    run("Recompiling the game's code", [sys.executable, "scripts/analyze.py", "--tools-dir", TREE / "ps3recomp/tools",
                                        "--jobs", "1"], 0.15, 0.30, 90, cwd=TREE / "tokyojungle")
    run("Recompiling the graphics programs",
        [sys.executable, "-I", "experiments/spu/prepare_spu_workloads.py", "--jobs", jobs], 0.30, 0.36, 30)
    made = TREE / "experiments/spu/out/generated"
    for name in ("spu_images", "spu_lifted"):
        shutil.copytree(made / name, TREE / "tokyojungle/generated" / name, dirs_exist_ok=True)
    (TREE / "spu_fused").mkdir(exist_ok=True)
    for source in PLAN["fused"]:
        command = [sys.executable if c == "{python}" else c.replace("{root}", str(TREE)) for c in source]
        run("Recompiling the graphics programs", command, 0.36, 0.38, 60)


def compile_all(jobs):
    objects = WORK / "objects"
    shutil.rmtree(objects, ignore_errors=True)
    objects.mkdir()
    done, lock, stop = [0], threading.Lock(), threading.Event()
    ppu = sorted((TREE / "tokyojungle/generated").glob("ppu_recomp_*.cpp"))
    # In the order they are linked; the longest are started first.
    units = [dict(PLAN["ppu"], file=str(p.relative_to(TREE))) for p in ppu] + PLAN["compile"]
    order = sorted(range(len(units)), key=lambda i: -(TREE / units[i]["file"]).stat().st_size)
    total = sum((TREE / u["file"]).stat().st_size for u in units)
    env = environment()

    def one(index):
        unit = units[index]
        if stop.is_set():
            return None
        out = objects / ("%03d.o" % index)
        flags = [f.replace("{root}", str(TREE)).replace("{app}", str(APP)) for f in unit["flags"]]
        result = subprocess.run([str(APP / "zig/zig"), "c++" if unit["cpp"] else "cc", "-target", PLAN["target"],
                                 *flags, "-c", str(TREE / unit["file"]), "-o", str(out)],
                                capture_output=True, text=True, env=env, cwd=TREE)
        if result.returncode:
            stop.set()
            with open(WORK / "prepare.log", "a") as log:
                print("\n== compile %s\n%s" % (unit["file"], result.stderr), file=log)
            raise Stop("Compiling %s failed: %s" % (unit["file"], (result.stderr.strip().splitlines() or
                       ["out of memory?"])[-1][:300]))
        with lock:
            done[0] += (TREE / unit["file"]).stat().st_size
        return out

    finished = threading.Event()

    def report():
        begin = time.monotonic()
        while not finished.wait(20):
            minutes = int((time.monotonic() - begin) / 60)
            progress(0.38 + 0.58 * done[0] / total, "Compiling the game (%d min so far)" % minutes)

    threading.Thread(target=report, daemon=True).start()
    try:
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            return sorted(pool.map(one, order))
    finally:
        finished.set()


def link(objects):
    out = WORK / "tokyojungle"
    libs = [str(APP / "prebuilt" / name) for name in PLAN["archives"]]
    run("Finishing", [APP / "zig/zig", "cc", "-target", PLAN["target"], "-s", "-o", out,
                      APP / "prebuilt/prebuilt.o", *objects, "-Wl,--start-group", *libs, "-Wl,--end-group",
                      APP / "lib/libSDL2-2.0.so.0", "-lm", "-lpthread", "-ldl"], 0.96, 0.99, 20)
    return out


def unpack_tools():
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "prepare.log").write_text("Tokyo Jungle %s\n" % VERSION)
    progress(0.01, "Unpacking the tools")
    shutil.rmtree(TREE, ignore_errors=True)
    shutil.copytree(APP / "tree", TREE)
    subprocess.run(["chmod", "-R", "u+w", str(TREE)], check=True)
    fetch_sources()


def install_dlc(folder):
    if not (HOME / "game/assets/USRDIR").is_dir():
        raise Stop("Build the game first; then add the DLC.")
    if not folder.is_dir():
        raise Stop("%s is not a folder" % folder)
    unpack_tools()
    try:
        run("Installing DLC", [sys.executable, "tokyojungle/scripts/add_dlc.py", "--game", HOME / "game", folder], 0.1, 0.9, 20)
    finally:
        for line in (WORK / "prepare.log").read_text(errors="replace").splitlines():
            if line.startswith(("installed ", "skipped ", "DLC:")) or "DLC slots installed" in line:
                print(line, flush=True)
        for name in ("tree", "zig-cache"):
            shutil.rmtree(WORK / name, ignore_errors=True)
    progress(1, "DLC installed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path)
    parser.add_argument("--rap", type=Path)
    parser.add_argument("--jobs", type=int, default=0)
    parser.add_argument("--dlc", type=Path)
    args = parser.parse_args()
    if args.dlc:
        return install_dlc(args.dlc.expanduser().resolve())
    if not args.game or not args.rap:
        parser.error("--game and --rap are needed")
    game, rap = args.game.expanduser().resolve(), args.rap.expanduser().resolve()
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") >> 30
    jobs = args.jobs or max(1, min(os.cpu_count() or 2, memory // 2))
    title = check_inputs(game, rap)
    built = HOME / "bin/built-with"
    stamp = "%s %s %s" % (VERSION, title, game.stat().st_size)
    if built.exists() and built.read_text() == stamp and (HOME / "bin/tokyojungle").exists():
        progress(1, "Already built")
        return
    unpack_tools()
    prepare_game(game, rap, title)
    generate(jobs)
    program = link(compile_all(jobs))
    (HOME / "bin").mkdir(exist_ok=True)
    built.unlink(missing_ok=True)
    os.replace(program, HOME / "bin/tokyojungle")
    built.write_text(stamp)
    if not os.environ.get("TJ_KEEP_BUILD"):
        for name in ("tree", "objects", "zig-cache"):
            shutil.rmtree(WORK / name, ignore_errors=True)
    progress(1, "Ready to play")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except Stop as reason:
        sys.exit(str(reason))
