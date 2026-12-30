# Majora's Mask PSP port

The PSP port runs MM's native game code with a vendored Allegrex/libultra,
F3DEX2/GU renderer, audio mixer, controls, video output, and HOME menu from
[z2442/oot-PSP](https://github.com/z2442/oot-PSP). Shared PSP changes were adapted
through `a7121761885c90111f07644d22aac60a0b8f94ca` (December 27, 2026).
No sibling OoT checkout is needed.

MM requires PSP-2000/3000/Go expanded memory, or PPSSPP with a Slim memory
model. The EBOOT requests `MEMSIZE=1`. Its game arena remains 8 MiB, allocated
at runtime separately from the 1 MiB newlib font/bootstrap heap. PSP-1000 is
unsupported. Renderer storage and temporary conversion/cache allocations use
separate user-partition blocks.

## Build and install

Install PSPSDK, intraFont, and the VME-capable Media Engine library pinned in
[the workflow](../.github/workflows/psp-build.yml). Host tools include GNU Make,
Python 3 with PyYAML and colorama, and MIPS binutils. A normal PSP build requires
no ROM, extraction tree, or `make setup`:

```sh
python3 -m venv .venv
.venv/bin/python3 -m pip install 'PyYAML>=6.0.1,<7.0.0' 'colorama>=0.4.3'
./psp.sh VERSION=n64-us
python3 tools/package_psp.py build/psp-port/n64-us build/mm-psp-n64-us.zip
```

Use `JOBS=8 ./psp.sh` to limit parallelism. `MAKE=gmake` is supported, and macOS
selects `gmake` by default. Builds are incremental; configuration changes
invalidate compiled objects. `make psp-port-clean` removes the selected PSP
build directory.

Keep PSP build output in `build/psp-port/n64-us`; the installer ZIP is
`build/mm-psp-n64-us.zip`. Use a temporary directory outside the checkout for
private reference builds.

Extract the ZIP and copy `MM_PSP` into `PSP/GAME` on either storage device:

- PSP Go internal storage: `ef0:/PSP/GAME/MM_PSP/`
- Memory Stick or PSP Go M2 card: `ms0:/PSP/GAME/MM_PSP/`

The same package works on both. Add your own **compressed,
big-endian US Majora's Mask ROM**, 32 MiB, CRC32 **B428D8A7**, as
`MM_PSP/data/basrom.z64` (`baserom.z64` also works). The installed layout is:

```text
PSP/GAME/MM_PSP/
├── EBOOT.PBP
├── Plugins/dvemgr.prx
├── README.txt
├── PSPSDK-LICENSE.txt
├── THIRD-PARTY-NOTICES.txt
├── COPYING.GPL-2.0.txt
└── data/basrom.z64          # supplied by the user
```

The first launch validates the ROM, displays conversion progress, and creates
`data/segments/oot_psp_assets.bin` through a temporary file. The retained filename
is a backend compatibility detail; every asset comes from MM. Later launches
reuse the pack. Delete it to rebuild. The executable's zero placeholders are
filled from the pack each launch. Message arrays preserve offsets and lengths;
message text is read directly from the pack. The package contains no ROM or converted
assets. Flash saves are stored as `mm-psp-save.bin` beside the EBOOT.
Completed writes are reported to MM's save state machine so name entry and
options return after their normal two-second confirmation delay. Game deadlines
use the N64 counter's time units.

The launch directory determines the storage for the ROM, asset pack, saves,
`controls.ini`, `video.ini`, plugins, and sleep recovery data. A Go internal
installation reads `ef0:/PSP/GAME/MM_PSP/data/basrom.z64`, for example. Startup
resolves bare or relative executable names against the launch working directory;
later working-directory changes do not move storage to another device. Separate
installations keep separate saves and settings. Copy the entire `MM_PSP` folder
when moving between internal storage and a card.

## Rendering and presentation

The backend includes GPU ambient/diffuse lighting, immutable native mesh
caching, batched GE submissions, improved texture stride/mirroring and cache
reuse, decal depth fixes, zero-opacity fog suppression, and effect material
fixes. MM's two-cycle material cache, animated water, per-tile palettes, HUD
projection, and native motion blur are retained. Player silhouette shadows use
the GU stamp path; MM's fractional shadow rows are quantized to pixel rows.

HOME > Video Settings offers 20 FPS (default) and 60 FPS presentation, VSync,
LCD/TV output, and 4:3, 16:9 or 16:9 Stretch. Stretch fills the display with the
original world projection and preserves anchored HUD proportions. Save
`video.ini` to persist settings. At 60 FPS the scheduler interpolates transforms,
texture scrolls and actor effect colors between simulation ticks. It skips
expired intermediate passes and restores the recorded commands on the final pass. Frame history resets on state/scene/room/camera changes,
HOME, video mode changes, and sleep. Presentation waits run on a video thread.
The shortened foreground camera plane preserves the original fog curve and
first-person model-selection threshold.
Normal cutscenes retain MM's original near plane for depth precision. Texture
sampler modes are restored when returning from fused materials to cached tree
layers and shadows. Motion blur blends history with unlit 32-pixel sprite strips
and captures the blended scene before the HUD with a GE image transfer in the
same command list. The history buffer stays GPU-owned after initialization;
normal blur frames need no CPU framebuffer copy, cache writeback, or extra CPU
wait for the GE. List exhaustion still fences before reusing command storage.
Clock Town's wrapped tile bounds use 12-bit extents consistently for imports,
mirroring, and both layers' UVs. Scrolling across zero keeps the same texture
dimensions and allocation.
Completed two-texture scroll phases use a bounded 1 MiB CPU pixel cache while
reusing synchronized GPU allocations. The fairy fountain's mist uses lossless
8-bit intensity storage; its water retains independent color and opacity.
After one animation cycle, those layers reuse blended pixels instead of
resampling their sources each frame.
Texture imports invalidate the remembered draw binding because uploads and
GPU shadow generation can select another image internally. The base texture is
rebound after both layers are prepared. Creating a shader submits the previous
material's buffered geometry before changing the live GPU state.

Display output is Hor+ widescreen rather than a stretched 4:3 image. Fullscreen
perspective views use the physical display aspect: square pixels on the LCD
(480x272 is 1.765:1, not exact 16:9), anamorphic TV pixels (PAR 8:9 for 4:3 and
32:27 for 16:9), and square pixels for native 320x240 240p. Vertical FOV and the
depth range stay unchanged; sub-viewports keep their own projection aspect. TV
480i/480p viewports are 672x448 in 4:3 and 690x460 in 16:9 inside the 720x480
scanout frame; LCD viewports are 362x272 in 4:3 and 480x272 in 16:9. The
`16:9 Stretch` option keeps the original 4:3 world projection and expands it in
the full-screen viewport; only anchored HUD sections receive the pane scale and
anchor offset.

Orthographic full-screen 2D content (HUD, menus, text, scissor windows and
texture-rectangle edge extension) is fitted to a centered 4:3 pane whose scale
is (4:3)/presentation aspect. `OOT_PSP_HUD_ANCHOR_LEFT`/`RIGHT` move that pane to
a screen edge; `NONE` and `CENTER` keep it centered. Orthographic projections are
identified from the loaded matrix's homogeneous w column, also after matrix
multiplication, so full-screen perspective 2D quads (pause, title, file-select)
shrink with the Hor+ projection and coincide with the centered texrect pane.
Sub-viewports such as the A-button prompt use the same pane mapping for their
viewport and scissor, so they stay beside the 2D HUD at their own aspect. The
lock-on reticle multiplies its world-projected X by presentation aspect/(4:3) to
stay on target; the shop selection cursors (`EnFsn`, `EnOssan`, `EnSob1`,
`EnTrt`) apply the same conversion with `OotPspGfx_HudProjectedX`. Scissors are
resolved against the view that draws, because the view-apply helpers emit them
before their viewport and projection commands. Depth readback maps logical
320x240 coordinates across the active viewport, including the viewport origin
inside the framebuffer.

Each frame resynchronizes cached GE depth mask, shader, sampler, env color and
binding state after callback rendering. The material texture cache never
overwrites an allocation already referenced by a draw queued in the current
frame; it reuses idle allocations, preferring matching dimensions, instead of
allocating a new texture ID on every material change, and falls back to the
ordinary two-pass path when all 128 entries are in use in the same frame.
Mutable (dynamic) texture sources keep the same-frame guard used for palette
changes. Texture uploads reject images larger than 512x512 or needing a resample
target beyond the 256x256 scratch; the intensity CLUT is reloaded after reset,
cache clear, video mode change, wake or intraFont text rendering instead of
every frame.

LCD uses triple buffering; TV modes use double buffering to fit VRAM. DVE output
requires supported hardware, a cable, and `Plugins/dvemgr.prx`. The firmware font
`flash0:/font/ltn0.pgf` supplies HOME text through intraFont, with a bitmap fallback.

## Media Engine options

The standard `./psp.sh` build uses the [Media Engine renderer](psp-me-render.md).
It caches decoded combiner commands, writes batches directly into the GE
vertex arena and [converts eligible textures](psp-me-textures.md) inline.

Use `./psp.sh PSP_ME_RENDER=0` for Allegrex rendering with ME audio and texture
conversion. Disabling the ME worker with `PSP_AUDIO_MEDIA_ENGINE=0` also selects
Allegrex rendering. Run `./psp.sh` to restore the standard build.
These commands use the same output directory unless you set `PSP_BUILD_DIR`.
For sampling on Allegrex, build with `PSP_ZONE_PROFILE=1`. Press Select+L+R
to start capturing and press again to write `mm-psp-zones.txt` beside the EBOOT.

## Audio and sleep

MM synthesizes at 32 kHz. Allegrex builds the audio commands and mixes them
while the ME renders. With Allegrex rendering, the ME worker handles mixing
when available. Each voice keeps its own filter history so shared
coefficients stay intact. Output uses software
resampling and a normal PSP audio channel. Diagnostic overrides include:

```sh
PSP_AUDIO_MEDIA_ENGINE=0 ./psp.sh
PSP_AUDIO_HARDWARE_SRC=1 ./psp.sh
PSP_AUDIO_DIAGNOSTICS=1 PSP_WAKE_DIAGNOSTICS=1 ./psp.sh
```

The power callback requests coordinated sleep. The game thread drains graphics
and audio, snapshots/releases volatile asset memory, and waits for firmware
resume completion before restoring assets, graphics, clocks, frame pacing, and
the ME worker. Failed restoration stays on a retry/quit screen. MM's 32 kHz
pitch range does not need OoT's 22.05 kHz four-part high-pitch synthesis path.

## CI and validation

The PSP workflow runs on pushes, pull requests, and manual requests. It verifies
pinned toolchain and ME-library downloads, builds, runs host regressions, and
uploads `mm-psp-build` containing `mm-psp-n64-us.zip` for 30 days. Successful
push/manual builds of the default branch update the rolling `latest`
prerelease. An older rerun cannot replace a newer branch-head release.

Run host regressions after building:

```sh
python3 tools/run_psp_tests.py
```

The tests exercise actual renderer/texture/transform code, VFPU instruction
models, frame interpolation and pacing, video workers, sleep recovery,
`ef0:`/`ms0:` storage routing, MM ROM header/checksum validation, and the complete
asset builder with raw, Yaz0, and MM's zero-filled symbol-only segments. Synthetic
ROM fixtures also check temporary-file cleanup after failed extraction. The tests
also cover file-select save completion, two-second deadlines, owl backup writes,
blur across rotating framebuffers, and sampler restoration after material/effect
changes. Blur tests queue scene, blend, capture, and HUD commands to check feedback
pixels, 16/32-bit LCD/TV output, narrow viewports, history resets, texture/transfer
ordering, state restoration, and list rollover without normal-path CPU waits.
Clock Town wall tests sweep both tiles across the complete coordinate
wrap and compare scrolling combined-material pixels. Material-transition tests
also cover secondary uploads, cache hits, mutable images, GPU shadow imports,
and cached draw bindings after uploads. Shader lifecycle tests run the real
frontend lookup and GU cache construction, checking that first-use and cached
lookups leave pending geometry and active GPU state identical. Only the final
pipeline switch flushes and selects a shader. Layer tests run clipped triangles
through emission and both draw passes, checking independent UVs and identical
positions/depth bias, including multiply materials too large for the combined
texture cache. VFPU instruction checks also verify interpolated positions and
UVs across all six planes. They do not emulate PSP rasterization.
Fountain tests replay three animation cycles, checking identical phase pixels,
no source resampling after warmup, three reused GPU allocations, cache eviction,
independent water opacity, and invalidation after asset reloads or cache resets.
MM's letterbox regression also runs its native bar-drawing function through the
renderer, checking every row against the scaled scene scissor for all bar sizes
from 0 to 32 on LCD and TV. Both use the same endpoint rounding so Z-targeting
cannot leave clear-color gaps along the black bars. Widescreen tests compile
the video-mode table, pixel-aspect and screen-metric helpers, orthographic
projection selection, view aspect selection, the A-button sub-viewport and
scissor pane mapping, lock-on reticle and shop cursor alignment, depth readback
mapping and upload guards, covering LCD 4:3/16:9, TV 4:3/16:9 480i/480p, 240p,
HUD anchors, perspective/ortho separation and TV pixel aspect. Combiner tests
fill all 128 material cache entries in one frame, check the 129th entry falls
back without overwriting in-flight allocations, and verify idle texture-ID and
dimension reuse across frames.
On hardware,
check Clock Town floors and scrolling water, HUD and pause, aiming, animated
limbs and lighting, state transitions, TV changes, and repeated sleep/wake with
sound. Measure performance on hardware before claiming an FPS improvement.

## Refreshing build interfaces and conversion recipes

The repository contains C interfaces, symbol addresses, array sizes and
source-offset conversion recipes. Compilation emits **zero storage only** for
assets. There is no pre-extracted asset archive or archive restore step.
Every live asset is reconstructed from the PSP-created pack before game code
runs. The build regenerates schedule code from the checked-in schedule scripts.

Maintainers can refresh the interface descriptions and recipes from a private
reference build:

```sh
make setup
make -j8 assets
./psp.sh MM_PSP_ROM_INDEPENDENT=0 PSP_BUILD_DIR=/tmp/mm-psp-reference/n64-us
python3 tools/psp_port_build_interfaces.py create \
    /tmp/mm-psp-reference/n64-us extracted/n64-us/baserom assets/psp/n64-us
python3 tools/psp_port_runtime_patches.py create n64-us \
    /tmp/mm-psp-reference/n64-us/mm-psp-port.base.elf \
    /tmp/mm-psp-reference/n64-us/oot_psp_asset_segments.c \
    extracted/n64-us/baserom assets/psp/n64-us/runtime_patches.z
```

`build_interfaces.json` describes declarations and storage sizes. It contains no
asset initializers; source includes contain only zeros. Runtime pointer targets
are resolved by symbol name so no pointer-bearing asset initializer is needed
at compile time. The linker retains this zero storage for first-boot loading.
Never commit ROMs, extraction trees, reference ELFs, or the converted asset
pack. ROM-independent interfaces currently support `n64-us`.

After a fresh ROM-independent build, validate the metadata against the private
reference (the optional ROM argument also checks the actual C Yaz0 decoder):

```sh
python3 tools/validate_psp_metadata.py \
    /tmp/mm-psp-reference/n64-us build/psp-port/n64-us extracted/n64-us/baserom \
    --rom baseroms/n64-us/baserom.z64
```

This checks packed bytes, runtime conversion recipes, every changed live
initialized object, and linked message sizes and ordering.
