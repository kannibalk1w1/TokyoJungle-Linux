#!/usr/bin/env bash
# Fetch everything the build needs, each pinned to an exact revision.
# Safe to re-run: existing checkouts are moved to their pinned revision.
# Nothing here contains game code or data; you supply your own game later
# (see README.md).
set -euo pipefail
R="$(cd "$(dirname "$0")" && pwd)"
cd "$R"

# name                     url                                                   revision
REPOS=(
  "ps3recomp               https://github.com/kannibalk1w1/ps3recomp.git          73f0c414ce6f7270aa099e8b8a967d13a0be8c0b"
  "tokyojungle             https://github.com/kannibalk1w1/tokyojungle.git        26ecb8209df8d346523911a2c12a032a2a070ca5"
  "ps3recomp-upstream      https://github.com/sp00nznet/ps3recomp.git             e85647a33ce5f9391788f0e3f52ab395a7fe6a89"
  "research/Vulkan-Headers https://github.com/KhronosGroup/Vulkan-Headers.git     27673755cc88467e5d201001df7152475275a97f"
  "research/resistance-recomp https://github.com/erikomis/resistance-recomp.git   72fae9fdeed08c1ae4369aab3fcdde05c83b870d"
  "research/RecompAchievements https://github.com/elripalda/RecompAchievements.git 493eca89f4951a6055008bcdba83e00ed39aeae5"
)
# RPCS3's key derivation reference, read (not embedded) by the input preparation.
RPCS3_REV=b8ca6d953f734900c23f2cfbe79a36e598171553
KEY_VAULT=(
  "key_vault.h   d5d0cede74c7900bb23ca8d60066194648ed4b976eaee60315c0bcbed7dc2aaf"
  "key_vault.cpp a2947ff6b681258c198552ec6344e16685e2df649018206daa3f41a0a1aadbd7"
)
PY_PACKAGES=(capstone==5.0.9 construct==2.10.70 pycryptodome==4.8.0 tabulate==0.10.0 tqdm==4.70.2)

need() { command -v "$1" >/dev/null 2>&1 || { echo "missing tool: $1 ($2)" >&2; exit 1; }; }
need git "install git"; need curl "install curl"; need python3 "install Python 3"

for line in "${REPOS[@]}"; do
  read -r dir url rev <<<"$line"
  if [ ! -d "$dir/.git" ] && [ ! -f "$dir/.git" ]; then
    echo "== fetching $dir"
    mkdir -p "$(dirname "$dir")"
    git init -q "$dir"
    git -C "$dir" remote add origin "$url"
  fi
  if [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null)" != "$rev" ]; then
    git -C "$dir" fetch -q --depth 1 origin "$rev"
    git -C "$dir" -c advice.detachedHead=false checkout -q "$rev"
  fi
  echo "ok $dir @ ${rev:0:10}"
done

mkdir -p experiments
for line in "${KEY_VAULT[@]}"; do
  read -r f sha <<<"$line"
  if [ "$(sha256sum "experiments/$f" 2>/dev/null | cut -d' ' -f1)" != "$sha" ]; then
    curl -fsSL "https://raw.githubusercontent.com/RPCS3/rpcs3/$RPCS3_REV/rpcs3/Crypto/$f" -o "experiments/$f.tmp"
    [ "$(sha256sum "experiments/$f.tmp" | cut -d' ' -f1)" = "$sha" ] || { echo "unexpected $f from RPCS3" >&2; exit 1; }
    mv "experiments/$f.tmp" "experiments/$f"
  fi
  echo "ok experiments/$f"
done

if [ ! -x experiments/game-tools-venv/bin/python ]; then
  echo "== creating Python environment"
  python3 -m venv experiments/game-tools-venv
  experiments/game-tools-venv/bin/pip install -q --upgrade pip
  experiments/game-tools-venv/bin/pip install -q "${PY_PACKAGES[@]}"
fi
echo "ok experiments/game-tools-venv"
echo
echo "Setup done. Next: ./build.sh --pkg <your .pkg> --rap <your .rap>   (see README.md)"
