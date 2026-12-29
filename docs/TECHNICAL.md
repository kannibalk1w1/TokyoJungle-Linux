# Technical reference

`build.sh` and `play.sh` wrap the commands below; this page is for people who want the details.

## Native Linux developer workflow

These commands build the official `tokyojungle` CMake target and launch it against the prepared inputs (`game/`, made by `build.sh`). They do not ship game assets, licences or derived keys. Build scripts, runtime sources and the executable belong in the developer checkout/build tree, outside the prepared game-data tree.

## Build and launch

Use Linux x86-64, Python 3, Clang/Clang++, CMake >= 3.20, Ninja, a C compiler and the bundle's shell/binutils tools. The current developer build also requires SDL2 headers/libraries, a Vulkan driver/loader, glslang/SPIRV/SPIRV-Tools libraries, the pinned `ps3recomp-upstream` and Vulkan-Headers checkouts, and the reviewed graphics recipe under `ps3recomp/vulkan-bridge`. Missing sources or packages fail explicitly. No temporary parity binary or private link script is substituted.

PPU sources and all 18 corrected SPU images must already be generated from the verified EU input. SPU generation must include both the basic-block link-return correction and the `orbi`/`xorhi`/`xorbi` RI10 decoder additions. The model owner's stable generation/provenance contract is a prerequisite; stale source count alone is insufficient. Generation helpers are owned separately and are not silently run by the build wrapper.

From the checkout root:

```sh
python3 tokyojungle/scripts/build_linux.py \
  --prepared '/absolute/path/to/prepared EU' \
  --build-dir '/absolute/path/to/native build' \
  --jobs 2

python3 tokyojungle/scripts/run_linux.py \
  --prepared '/absolute/path/to/prepared EU' \
  --build-dir '/absolute/path/to/native build'
```

Both commands support `--dry-run`. Build dry-run prints argument arrays after input/source validation and writes nothing. Launch dry-run also verifies the existing official build receipt and executable; it creates no save/config/cache directories. Paths with spaces remain single subprocess arguments. Default build location is `build/linux` under the checkout; jobs default to 2 because generated translation units are large.

The build enables `PS3RECOMP_RSX_VULKAN_BRIDGE=ON`, `TJ_ENABLE_VULKAN_BRIDGE=ON` and `TJ_ENABLE_SPU=ON`. It disables diagnostic tail/drain variants, tracing and generated VM fast access, uses Clang/Ninja and `RelWithDebInfo`, and requests only the official `tokyojungle` target. Successful builds write `native-build.json` next to the executable with binary/input identity, exact commands, compiler versions, compilation/header dependencies and the graphics bundle recipe/manifest/object hashes. A failed rebuild removes the previous success receipt. A receipt is local provenance, not a digital signature or a reproducible-build claim.

The launcher verifies the EU ELF, SFO, every cataloged asset and the authenticated EDAT on each invocation. It requires the official build receipt and checks the executable hash. It launches from the prepared root with `input/EBOOT.ELF` as an argument and an absolute `PS3_VFS_ROOT` pointing to its `assets`. No original PKG/RAP or cryptographic reference material is needed at launch.

## Renderer policy

The default (since 2026-12-18) is `--profile development`: `TJ_RENDERER=vulkan`, `PS3RECOMP_VK_WINDOW=1`,
`PS3RECOMP_VKB_POLICY=development-gpu-depth`, with guest MLAA on. This is the playable profile. It has been
playtested through Survival on the RTX 4070.
- Depth stays GPU-owned and is reported as `gpu_owned_depth_completions`.
- CPU frame copies (NV3089/NV0039) are applied as whole-word spans.
- Dropped or substituted draws and a missing named scanout are still hard errors.
- Rendered colour stays on the GPU at each completion (since 2026-12-18). The RSX copy path reads back exactly the
  rows a copy needs (`rsx_vkb_guest_read`). With every completed colour target page-guarded
  (`TJ_VKB_EXPERIMENT_WATCH=1`) through Survival play, X presses, movement and pause, that path was the only reader:
  no PPU code and no SPU DMA. The old eager copy, 12 targets and 26 MB per frame, halved the Steam Deck's frame rate.
  `PS3RECOMP_VKB_EAGER_WRITEBACK=1` restores it.

`--profile strict-vulkan` (`PS3RECOMP_VKB_POLICY=strict`) is a fail-closed verification mode, not a playable profile.
Tokyo Jungle blocks it on the first frames, for three reasons:
- the compression-9 depth tile;
- the per-frame NV3089 blur-atlas copy, because the exact-blit ownership protocol is not implemented;
- depth write-back beyond clears.

Strict stays available for verifying renderer work.

`--disable-mlaa` skips the guest's SPU MLAA (`TJ_DISABLE_MLAA=1`) and uses host FXAA on the GPU instead
(`PS3RECOMP_VK_POST_AA=fxaa`). It is not needed for correctness, because the MLAA hang was fixed in ps3recomp 60cbe508.
It is for speed: the lifted MLAA costs over a CPU core per frame. On the Steam Deck it is the difference between
12 fps and 30 fps, and the Deck launcher uses it by default. It is rejected under strict policy and never enabled
silently. `--no-disable-mlaa`
overrides a saved choice. A profile saved with `--save-settings` still wins over the default. Both policies use the
same official binary, so switching between them needs no rebuild. This workflow has no headless,
fake-completion or private parity profile.

## Settings, saves and caches

The launcher uses these per-user locations, honoring absolute XDG base overrides:

| Purpose | Default |
| --- | --- |
| Persistent launcher settings | `$XDG_CONFIG_HOME/tokyojungle/linux.json`, otherwise `~/.config/tokyojungle/linux.json` |
| Saves | `$XDG_DATA_HOME/tokyojungle/savedata`, otherwise `~/.local/share/tokyojungle/savedata` |
| SPIRV cache | `$XDG_CACHE_HOME/tokyojungle/spirv`, otherwise `~/.cache/tokyojungle/spirv` |

`--save-root '/path/to/separate saves'` overrides saves through `PS3_SAVEDATA_ROOT`; paths inside prepared inputs/assets and paths exceeding the runtime's 1023-byte limit are rejected. `--state-root '/path/to/test state'` isolates all three XDG directories as `config`, `data`, `cache` beneath that root. Directories are created before the child starts with private defaults. Saves are never written into the authenticated asset tree.

Add `--save-settings` to persist the selected absolute prepared/build/save paths, profile and MLAA choice. Later invocations may omit those options; explicit CLI choices take precedence. Dry-run never persists settings. Existing settings are data-only JSON with a fixed key/type schema; they cannot inject commands, arbitrary flags or environment variables.

Only a deliberate desktop, driver and controller/session environment allowlist reaches the child. This includes display/audio/session discovery, selected Vulkan driver selection and supported SDL/Steam controller session values. Ambient game/debug/forced-render knobs, licence environment values and loader injection variables are not inherited. The printed plan includes only the explicit launch variables, never the complete environment. This is a developer launcher, not a sandbox.

## Validation and current limits

The desktop build links against the host's libraries; `build.sh --deck` makes the portable
Steam Runtime (sniper) build instead, which needs only glibc 2.31.

## Render scale

`--render-scale 2`, `3` or `4` renders at 2560×1440, 3840×2160 or 5120×2880 instead of the PS3's 1280×720.
`--fullscreen` goes borderless full screen. Both can be saved with `--save-settings`.

The work is split across three patches.

`ps3recomp/vulkan-bridge/patches/upstream-render-scale.patch` (`PS3RECOMP_VK_RENDER_SCALE`):
- The Vulkan backend allocates every colour and depth target at that multiple of its guest size.
- The engine and the game keep guest sizes and coordinates.
- Viewport, scissor and framebuffer are scaled.
- Read-backs to guest memory are filtered down; guest writes are replicated up.
- A fragment program's WPOS is divided back to guest pixels.
- Frames go to a display image at the scaled size.
- The UI has a layer of its own (`upstream-ui-layer.patch`). The game draws a frame's world and effects first, then the
  UI: blended, with no depth test. The first such draw into a target that gets shown starts the layer: FXAA runs over the
  world only, the result is scaled up to the layer, and the UI is drawn there. Anything else that touches the target gets
  the layer copied back first.
  - The layer's scale follows the window: 1x up to 1600x900, 2x at 1080p and 1440p, 3x at 4K
    (`PS3RECOMP_VK_UI_SCALE=0..4`, 0 turns it off). `PS3RECOMP_VK_UI_MAX` limits it; `run.sh` sets 2 on a Deck.
  - On a larger layer, text and icons are sampled from copies of twice the size with clean edges, made on the GPU the
    first time a picture is used (`PS3RECOMP_VK_UI_SHARPEN=0` turns them off; at most 256 MB).
  - **FSR 1** (`PS3RECOMP_VK_FSR=1`, menu): the world goes up to a finer UI layer with AMD's EASU and RCAS instead of plain
    scaling. About 8 fps on a Steam Deck driving a 1440p layer; off by default.
  - **Fill the screen** (`PS3RECOMP_VK_WIDE=1`, menu): the layer takes the window's shape (4:3 to 32:9), the 1280x720 world is
    stretched over it, and the game's camera (`tokyojungle/src/tj_camera.cpp`) shows that much more, so nothing looks fat. The
    UI stays 16:9 in the middle; menus, the map and Dress Up keep their bars. A higher render scale helps on ultrawide.
    `run.sh` turns it on on a Deck (`PS3RECOMP_VK_WIDE=0` or the menu turns it off).
  - `PS3RECOMP_VK_UI_STATS=1` logs what the layer does.

`upstream-scale-box.patch` averages each S×S block of the display image into a 720p copy:
- The frame dump and read-back use that copy.
- So does a window no wider than about 1.25× the guest frame, such as the Steam Deck's 1280×720 picture.
- Larger windows show the full display image.
- A single linear blit would read only 2×2 of the samples, which aliases at 3× and 4×.

`upstream-depth-sample.patch` implements `depth_as_color` for Vulkan. Until now only the Metal backend had it.
- Tokyo Jungle samples its shadow map and scene depth as linear A8R8G8B8 textures every frame.
- Without the hook, the engine stores both depths into guest memory for that: a GPU wait, a CPU conversion and an
  upload, twice a frame.
- A compute pass now writes the same texels on the GPU, rounding exactly as the CPU store does, and keeps them at the
  scaled size.
- `PS3RECOMP_VK_DEPTH_AS_COLOR=0` restores the old path.

`upstream-gpu-copy.patch`, with the runtime's `gpu_copy` tap, handles exact 1:1 A8R8G8B8 NV3089 copies between two colour
surfaces on the GPU, in command order.
- The game copies each finished frame into its blur atlas this way, as four copies a frame. On the CPU path each one
  waited for the GPU, read back, copied and uploaded again.
- The rectangles resolve to surfaces exactly as the CPU path's do.
- Guest memory at the destination is not written. A texture log showed every read of that region is of a surface of the
  same size and pitch.
- Development policy only. `PS3RECOMP_VK_GPU_COPY=0` restores the CPU copy.

Render scale also turns on draw batching (`VK_DRAW_BATCH=1`). Without it, every draw waits for the GPU, and the larger
targets made those waits cost the frame rate.

The design matches the Windows forks' D3D12 2K/4K mode (LasVola, sumeriangod): sticky per-surface host scale, whole
numbers only.

Desktop (RTX 4070 laptop): 30 fps at 2×, 3× and 4×.

Steam Deck LCD (gameplay, MLAA off, batching on):

| Setting | fps |
|---|---|
| 1× + FXAA, `TJ_DECK_FPS=60` | 60 (59.0–60.1) |
| 1× + FXAA | 30 |
| 2× | 30 |
| 3× | 30 |
| 4×, GPU pinned | 20–21 |

All of these hold with the GPU clock on `auto` (the 4× row was measured pinned).

At 4× the GPU is the limit: it is busy about 62% of the time at 20.7 fps, roughly 30 ms of GPU work per frame. That
leaves too little margin for a locked 30 even if the CPU's waits overlapped.

The Deck launcher defaults to 1× at 30 fps:
- `TJ_DECK_SCALE=2|3|4` sets the render scale.
- `TJ_DECK_FPS=60` sets the frame rate.
- `TJ_DECK_GPU_PIN=1` pins the GPU clock at 1600 MHz while the game runs. It uses SteamOS's `steamos-priv-write`,
  the helper behind Steam's "Manual GPU clock", goes back to `auto` on exit, and leaves a clock already set to something
  other than `auto` alone.

Known gaps:
- Point-sprite and line sizes are not scaled.
- The opt-in present thread (`PS3RECOMP_RSX_PRESENT_THREAD`) path does not use the scaled display image.

60 fps: `TJ_FORCE_FLIP60=1` clears the game's own 30-fps fallback switch, so it always tries for 60. That is for
measurement only.

| Forced 60 | 1× | 2× |
|---|---|---|
| Desktop | 53–57 fps | 52–55 fps |
| Deck, GPU on auto (before depth-as-colour) | 41 fps | 32 fps |
| Deck, GPU pinned (before depth-as-colour) | 46 fps | 35 fps |
| Deck, GPU pinned (with depth-as-colour) | 59.5–60 fps | 47–48 fps |

The CPU-side depth stores were the largest per-frame cost. What remains is per-draw CPU work on the RSX thread (texture
decode, vertex remap, content hashing), the NV3089 copies, and their waits on the GPU.

In normal play, the game's own governor drops back to 30 when it misses vblanks. It returns to 60 only through a signal
that the RSX port drains too fast to give.

LasVola's `TJ_FLIP_PROMOTE` supplies that signal. Together with `TJ_FLIP30_LIMIT=9` (drop to 30 only when all of the
last nine frames missed), it is the 60 fps mode, which now also builds on Linux:
- `run_linux.py --fps 60`
- `TJ_DECK_FPS=60` on the Deck

With the GPU-side copies, the Deck holds 60 at 1× in Survival gameplay.

The GPU-side copies leave work queued at vblank, so the game's own promotion to 60 now fires without help. On a machine
that only just makes 60, it switched between 60 and 30 every few seconds.

The default (`--fps 30`, `TJ_DECK_FPS=30`) therefore sets `TJ_FLIP_HOLD30=1`. It holds the governor's 30 fps mode: N at
0xC0410C stays 2, and the promotion count at 0xC0411C stays 0.

Known gaps:
- Point-sprite and line sizes are not scaled.
- The opt-in present thread (`PS3RECOMP_RSX_PRESENT_THREAD`) path does not use the scaled display image.

## Steam Deck: Game Mode and button prompts

### Game Mode

To add the game to Steam, run `~/TokyoJungle/add-to-steam.sh` once on the Deck, in Desktop Mode, with Steam running. It
writes `TokyoJungle.desktop` and passes it to SteamOS's `steamos-add-to-steam`. The game then appears under Library >
Non-Steam and starts from Game Mode.

Controls:
- Steam's default Deck template for non-Steam games presents the Deck as an Xbox pad.
- The SDL GameController path in `cellPad.c` reads that pad directly: A ✕, B ○, X □, Y △, LB/RB L1/R1, LT/RT L2/R2,
  View SELECT, Menu START, and the sticks and D-pad as themselves.
- No keyboard or mouse emulation is needed.
- If the controls do nothing, set the shortcut's controller layout to "Gamepad".

Settings go in the shortcut's Launch Options, before `%command%`, for example `TJ_DECK_SCALE=3 %command%`. Without a
terminal, `run.sh` writes its log to `~/.local/share/tokyojungle/last-run.log`. It keeps the four runs before that
(`last-run.1.log` .. `last-run.4.log`) and turns on the per-second bridge report (`TJ_VKB_PERF=1`).

### Button prompts

`run.sh` sets `TJ_PROMPTS=deck` by default; `TJ_DECK_PROMPTS=ps3` keeps the game's own prompts.

With `TJ_PROMPTS=deck`, the PS3 prompts show the Deck's buttons, in two places:

- **The key-guide atlas.** This is `effectTexPack_EN.pac[0]`, a 1024×512 DXT5 texture with the tutorial and HUD
  prompts.
  - `upstream-texture-hook.patch` makes the Vulkan engine pass every single-level 2D texture to
    `rsx_prompt_texture_patch` (`libs/video/rsx_prompt_atlas.c`) between decode and upload.
  - The atlas is matched by content hash (EU `AA414A4BC9C72785`, US `8C81BB63DB97BBB4`; same layout).
  - Its cells are redrawn in the staging copy by `libs/input/pad_prompt_glyph.c`: ✕ ○ □ △ become A B X Y in the Xbox
    colours on the game's own dark button, L1/R1/L2/R2 become LB/RB/LT/RT, SELECT becomes View and START becomes Menu.
  - The D-pad and stick glyphs stay, because the Deck has both.
  - Guest memory is not touched, so the texture cache's own hash still sees the original.
  - Patching takes well under 1 ms, once per upload.
  - `TJ_PROMPT_DUMP=<dir>` writes the atlas before and after as raw RGBA, plus any unknown atlas-sized DXT5 texture.
- **Text.** `tokyojungle/src/tj_prompt_text.cpp` already rewrites button references in the game's strings for
  keyboard players on Windows. Under `TJ_PROMPTS=deck` it uses the controller names instead: "Press the □ button to
  claw" becomes "Press the X button to claw"; L1 becomes LB, R2 becomes RT, START becomes Menu and SELECT becomes View.
  The game's "○○" placeholder, the D-pad wording and the stick wording are unchanged.

Still PS3 under `TJ_PROMPTS=deck`:
- The Controls screen (SELECT in game): its DualShock picture, the "○ Close" footer, and the table text ("○ Button",
  "R1 Button").
  - The table text does not go through the text hook; the game's font draws it into 720×256 A8R8G8B8 textures.
  - The picture is not among the single-level DXT5 textures.

The front-end footer glyphs (US `titleTexPack_EN.pac[3]`) are not yet found in the EU data. The EU 1920×1920 title
atlas is the name sheet and has no button glyphs, so menu footers may still show PS3 symbols.

### Scripted input for tests

`TJ_PAD_CMD=<file>` gives cellPad a remote input file for runs without a player (headless desktop, the Deck over ssh):
- `echo cross > $TJ_PAD_CMD` presses ✕ for 150 ms.
- `lstick 1 0 800` pushes the left stick right for 800 ms.

`experiments/steamdeck/drive.sh` wraps it: it runs a launch command and a list of steps (`w:` wait, `p:` press, `m:`
stick, `s:` save the current frame). Example, the Deck from a fresh save, to the tutorial's first prompt:

    XDG_DATA_HOME=/tmp/fresh DISPLAY=:0 ./drive.sh /tmp/out ./run.sh -- w:80 p:cross w:5 p:cross w:6 \
        p:cross w:12 p:cross w:6 p:cross w:4 s:prompt

`TJ_PROMPT_DUMP_ALL=1` (with `TJ_PROMPT_DUMP`) dumps every distinct DXT5 texture of 128×128 or more, and logs the
format, size and hash of every other texture, to find where an on-screen glyph lives.

## Performance diagnostics

- `TJ_VKB_PERF=1` prints per-frame bridge costs every 2 s: fps, completions, colour readbacks (count, ms, MB), copy
  reads and writes, depth-to-guest requests and present time.
- `TJ_VKB_EXPERIMENT_WATCH=1` page-guards completed colour targets instead of writing them back. It reports which
  code touches them. Measurement only: a direct reader sees stale pixels.
- `PS3RECOMP_VK_POST_AA=fxaa` is the compute pass in `ps3recomp/vulkan-bridge/patches/upstream-post-aa.patch`. Its
  shader is `ps3recomp/vulkan-bridge/bridge/rsx_vk_post_aa.comp`; the embedded SPIR-V `.spv.h` is regenerated with the
  command in the shader header.

Steam Deck LCD, Survival opening, scripted input:

| Setup | fps |
|---|---|
| MLAA + eager write-back | ~12 |
| MLAA off | ~21 |
| MLAA off + on-demand write-back + FXAA | 28–30 (the game's cap) |

In the last setup the GPU is about 28% busy and the busiest thread uses about 54% of a core.

