# Steam Linux Runtime 3 (sniper) SDK + clang 19 from the runtime's own apt repo.
# Binaries built here need only glibc 2.31 and run under SteamOS / the sniper runtime.
FROM registry.gitlab.steamos.cloud/steamrt/sniper/sdk:latest
RUN apt-get update && apt-get install -y --no-install-recommends clang-19 lld-19 llvm-19 \
 && ln -sf /usr/bin/clang-19 /usr/local/bin/clang \
 && ln -sf /usr/bin/clang++-19 /usr/local/bin/clang++ \
 && ln -sf /usr/bin/llvm-ar-19 /usr/local/bin/llvm-ar \
 && ln -sf /usr/bin/llvm-ranlib-19 /usr/local/bin/llvm-ranlib \
 && ln -sf /usr/bin/llvm-objcopy-19 /usr/local/bin/llvm-objcopy \
 && ln -sf /usr/bin/llvm-nm-19 /usr/local/bin/llvm-nm \
 && rm -rf /var/lib/apt/lists/*
