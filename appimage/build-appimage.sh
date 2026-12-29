#!/usr/bin/env bash
# Make TokyoJungle-x86_64.AppImage. For maintainers: needs a finished ./build.sh --deck
# (its ready-made objects are used) and Docker.
#
#   appimage/build-appimage.sh <version>
#
# Nothing made from the game goes in. Objects that saw a generated header are
# left out and compiled on the player's machine; package.py checks this against
# the compiler's own dependency records.
set -euo pipefail
R="${TJ_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
HERE="$(cd "$(dirname "$0")" && pwd)"
VERSION="${1:?usage: build-appimage.sh <version>}"
W="$R/build/appimage"; D="$W/AppDir"; C="$W/downloads"
[ -f "$R/build/steamrt/compile_commands.json" ] || { echo "run ./build.sh --deck first" >&2; exit 1; }
echo "== ready-made objects, as version $VERSION"
TJ_VERSION="$VERSION" "$R/experiments/steamdeck/build-steamrt.sh" "$(nproc)" | tail -2
rm -rf "$D"; mkdir -p "$D" "$C"
get() { # file url sha256
  [ -f "$C/$1" ] && echo "$3  $C/$1" | sha256sum -c --quiet 2>/dev/null || { curl -fsSL "$2" -o "$C/$1"; echo "$3  $C/$1" | sha256sum -c --quiet; }; }
get python.tar.gz https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz 482ab7e324d42b0701f9ae88a8a86e9591b84a9a89d69e91d760796474609aad
get zig.tar.xz https://ziglang.org/download/0.17.1/zig-x86_64-linux-0.17.1.tar.xz 3581863e3cbcfd0fce0efc682ce7e9e93da96668a977791d356a26d2a7e9b17a
get runtime https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d
echo "== tools"
tar -C "$D" -xzf "$C/python.tar.gz"
mkdir "$D/zig" && tar -C "$D/zig" --strip-components=1 -xJf "$C/zig.tar.xz"
rm -rf "$D/zig/doc" "$D"/zig/lib/libc/{mingw,musl,darwin,include/*windows*,include/*macos*,wasi,freebsd,netbsd,openbsd} "$D"/python/{include,share} \
  "$D"/python/lib/{tcl*,tk*,itcl*,thread*,libtcl*,libtk*} "$D"/python/lib/python3.12/{test,idlelib,tkinter,ensurepip,lib2to3}
"$D/python/bin/python3" -c 'import ssl' 
"$D/python/bin/python3" -m pip install -q --no-compile pycryptodome==4.8.0 capstone==5.0.9 certifi==2026.11.20
rm -rf "$D"/python/lib/python3.12/site-packages/{pip,pip-*,Crypto/SelfTest}
echo "== prebuilt parts"
"$D/python/bin/python3" "$HERE/package.py" "$R" "$D" "$VERSION"
docker run --rm -u "$(id -u):$(id -g)" -v "$R:$R" -v "$D:/D" -w "$R/build/steamrt" tj-steamrt-sniper bash -euo pipefail -c '
  L=/usr/lib/x86_64-linux-gnu; mkdir -p /D/lib /D/prebuilt /D/include
  xargs ld -r -o /D/prebuilt/prebuilt.o < /D/objects.txt
  cp rl_achievements/librl_achievements.a ps3recomp/libps3recomp_runtime.a ps3recomp/graphics/libps3recomp_vulkan_bridge.a /D/prebuilt/
  strip --strip-debug /D/prebuilt/*; rm /D/objects.txt
  cp -L $L/libSDL2-2.0.so.0 $L/libSDL3.so.0 /D/lib/
  cp $L/lib{SPIRV,glslang,SPIRV-Tools-opt,SPIRV-Tools,glslang-default-resource-limits,MachineIndependent,GenericCodeGen,OSDependent}.a /D/prebuilt/
  for f in libstdc++.a libgcc.a libgcc_eh.a; do cp "$(clang++ -print-file-name=$f)" /D/prebuilt/; done
  cp -r /usr/include/c++/10 /D/include/c++; cp -r /usr/include/x86_64-linux-gnu/c++/10 /D/include/c++-target
  cp -rL /usr/include/SDL2 /D/include/SDL2
  gcc -O2 -static -fopenmp -o /D/tree/experiments/spu/tools/fpscan '"$R"'/experiments/spu/tools/fpscan.c
  strip /D/tree/experiments/spu/tools/fpscan'
find "$D" -name __pycache__ -prune -exec rm -rf {} +
! grep -rlF "$R" "$D" || { echo "local paths left in the package" >&2; exit 1; }
cp "$HERE/AppRun" "$HERE/prepare.py" "$HERE/recomplauncher.json" "$HERE/THIRD-PARTY.txt" "$D/"
cp "$HERE/tokyojungle.desktop" "$HERE/tokyojungle.svg" "$D/"; ln -sf tokyojungle.svg "$D/.DirIcon"
cp "$R/experiments/steamdeck/run-deck.sh" "$D/run.sh"; cp -r "$HERE/../mod-examples" "$D/"
echo "$VERSION" > "$D/version"
touch "$D/tree/experiments/spu/tools/fpscan"; chmod +x "$D/AppRun"
grep -aqF "$VERSION" "$D/prebuilt/prebuilt.o" || { echo "the objects are not version $VERSION" >&2; exit 1; }
echo "== AppImage"
docker run --rm -v "$W:/w" debian:12-slim bash -c 'apt-get -qq update && apt-get -qq install -y squashfs-tools >/dev/null 2>&1
  mksquashfs /w/AppDir /w/fs -root-owned -noappend -comp zstd -Xcompression-level 19 -quiet -no-progress && chown '"$(id -u):$(id -g)"' /w/fs'
O="$R/build/TokyoJungle-x86_64.AppImage"
cat "$C/runtime" "$W/fs" > "$O"; chmod +x "$O"; rm "$W/fs"
ls -lh "$O"; sha256sum "$O"
