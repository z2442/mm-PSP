# Vendored OoT PSP backend

Source: [z2442/oot-PSP at d4ad96c045d39e18a80f7a1f5d7f8fdba9621d38](https://github.com/z2442/oot-PSP/tree/d4ad96c045d39e18a80f7a1f5d7f8fdba9621d38/src/port/psp)
(November 10, 2026), with shared PSP updates through
[a71217618](https://github.com/z2442/oot-PSP/tree/a7121761885c90111f07644d22aac60a0b8f94ca/src/port/psp)
on December 27, 2026.

MM retains its mixed-endian asset loader and per-tile palette selection.
Canonical sources can use ME texture conversion. The default ME renderer uses
MM's scheduler, GU wrapper, object DMA and audio submission paths. MM's
blur service executes on Allegrex during an ME frame. OoT-specific model
bounds, scene benchmarks and gameplay data are excluded.

MM retains its two-cycle material cache, per-tile palettes, HUD projection,
8 MiB arena, flash saves, archive handling, 32 kHz synthesis, partition-backed
allocations, and native motion blur. Its additional material passes use the
new 36-byte vertex format and GE upload arena. Allegrex builds and mixes audio
commands while the ME renders.

MM also restores sampler settings after fused material/effect passes and converts
PSP RTC timestamps to N64 counter units for game deadlines. Its flash shim retains
a completed result until MM collects it. The native blur wrapper restarts lists
through the shared framebuffer selector and disables lighting for its sprites.
Tile-size calculations preserve the RDP's 12-bit wrapping for Clock Town wall
layers, scrolling origins, mirror decisions, and texture coordinates.
The final material setup selects its draw texture after secondary-layer and
GPU-shadow uploads; the backend suppresses redundant binding commands. Shader
construction only populates the cache. The pipeline flushes previous geometry
and selects the shader at the same point for both first-use and cached materials.
OoT's Z-focus scissor fix (`580b175c79caab607cce5f15f409aad55c23ad32`)
is retained. MM additionally scales the scene scissor and rectangle endpoints
consistently, preventing uncovered rows between the scene and letterbox bars.

MM uses Hor+ widescreen presentation: fullscreen perspective projections take
the physical display aspect (480x272 LCD, TV PAR 8:9/32:27, 240p PAR 1) while
vertical FOV stays fixed. The `16:9 Stretch` option keeps the original 4:3 world
projection and only pane-scales anchored HUD sections. Fullscreen orthographic
2D views are scaled into a centered/anchored 4:3 pane using the loaded
projection's homogeneous w column (also after matrix multiplication) to
separate them from perspective projections; sub-viewport viewports (A-button
prompt), scissors, texrect extensions, the lock-on reticle and shop cursors
follow the same pane. Scissors
are resolved against the view in effect when drawn. TV 480i/480p viewports are
672x448 (4:3) and 690x460 (16:9) in the 720x480 scanout. Depth readback includes
the viewport origin. The material cache reuses idle texture allocations
(preferring matching dimensions) instead of leaking a texture ID per miss,
never rewrites an allocation queued in the current frame, and falls back when
all 128 entries are busy. Frame start re-synchronizes GE state cleared by
callback rendering, dynamic texture sources keep the same-frame guard as
palettes, texture uploads reject unsupported sizes, and the intensity CLUT is
invalidated only by reset/clear, video mode changes, wake or intraFont drawing.

The MM integration in `../mm_psp_*.c` owns startup, scheduling, first-boot ROM
parameters, and game-specific hooks. First-boot metadata, packaging, and the
PSP CI workflow are adapted from the same upstream revision. OoT-only actor,
scene, equipment, and 22.05 kHz synthesis changes are represented by their MM
counterparts where applicable, rather than introducing OoT game data.

See [the MM PSP guide](../../../../docs/psp-port.md) for builds and validation.
