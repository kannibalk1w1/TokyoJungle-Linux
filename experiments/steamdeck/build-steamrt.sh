#!/usr/bin/env bash
# Build the Tokyo Jungle Linux binary for Steam Deck inside the Steam Linux
# Runtime 3 (sniper) SDK, plus clang 19 (see Dockerfile). Same CMake options as
# the official build_linux.py build. Output: build/steamrt/tokyojungle, which
# needs only glibc 2.31; glslang and libstdc++ are linked statically.
# Usage: build-steamrt.sh [jobs]
set -euo pipefail
R="$(cd "$(dirname "$0")/../.." && pwd)"
B="$R/build/steamrt"; J="${1:-8}"; IMG=tj-steamrt-sniper
docker image inspect "$IMG" >/dev/null 2>&1 || docker build -t "$IMG" "$R/experiments/steamdeck"
mkdir -p "$B"
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp \
  -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0='*' \
  -v "$R:$R" -w "$R" "$IMG" bash -euo pipefail -c '
R="$1"; B="$2"; J="$3"
cmake -S "$R/tokyojungle" -B "$B" -G Ninja \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_EXPORT_COMPILE_COMMANDS=ON "-DTJ_VERSION=${4:-0.0.0}" \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DPS3RECOMP_DIR="$R/ps3recomp" \
  -DTJ_ENABLE_SPU=ON -DTJ_ENABLE_GENERATED_VM_FAST_ACCESS=ON -DTJ_ENABLE_SPU_FUSE=ON -DTJ_ENABLE_SPU_VERIFY=OFF \
  -DPS3RECOMP_RSX_VULKAN_BRIDGE=ON -DTJ_ENABLE_VULKAN_BRIDGE=ON \
  -DPS3RECOMP_BUILD_TESTS=OFF -DPS3RECOMP_BUILD_GRAPHICS_TESTS=OFF \
  "-DCMAKE_C_FLAGS_RELWITHDEBINFO=-O2 -g -DNDEBUG" \
  "-DCMAKE_CXX_FLAGS_RELWITHDEBINFO=-O2 -g -DNDEBUG" \
  "-DCMAKE_EXE_LINKER_FLAGS=-static-libstdc++ -static-libgcc" \
  "-DCMAKE_CXX_STANDARD_LIBRARIES=-lMachineIndependent -lGenericCodeGen -lOSDependent -lpthread" \
  -DTJ_ENABLE_SPU_TRACE=OFF -DTJ_ENABLE_SPU_LS_DIAGNOSTICS=OFF \
  -DTJ_DIAG_GEOMETRY_FAST_DRAIN=OFF -DTJ_DIAG_SPU_DIRECT_TAIL=OFF \
  -DTJ_DIAG_TASK9A00_DIRECT_TAIL=OFF -DTJ_DIAG_TASK9A00_HOT_LOOP_TAIL=OFF \
  -DTJ_TASK9A00_HOT_LOOP_TAIL=OFF
cmake --build "$B" --target tokyojungle --parallel "$J"
' _ "$R" "$B" "$J" "${TJ_VERSION:-0.0.0}"
echo "built: $B/tokyojungle"
objdump -T "$B/tokyojungle" | grep -o "GLIBC_[0-9.]*" | sort -uV | tail -1 | sed "s/^/max glibc symbol: /"
