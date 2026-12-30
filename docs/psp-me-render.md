# Media Engine rendering on MM PSP

The standard `./psp.sh` build uses the ME audio worker to process display
lists while Allegrex mixes MM's 32 kHz audio. Use `./psp.sh PSP_ME_RENDER=0`
to render on Allegrex. Setting `PSP_AUDIO_MEDIA_ENGINE=0` also disables ME
rendering by default. If the worker is unavailable at runtime,
the scheduler processes graphics synchronously.

## Frame lifetime

1. The scheduler snapshots all segment bases and the interpolation sample pair.
   The driver queues graphics tasks in submission order. Audio tasks bypass
   the queue.
2. The game starts the next tick in the alternate graphics pool. Three history
   slots retain the two render samples while MM records the next one.
3. Allegrex starts each GU list. The ME translates the display list and
   publishes GE stall addresses. Kernel operations, list rollover, VisMono
   and MM motion blur run on Allegrex through the shared mailbox.
4. The driver finishes presentation and signals task completion. The game
   waits before reusing task storage, changing game states or replacing large
   assets. Non-audio DMA transfers of at least 4 KiB wait for the driver.

## Cache ownership and validation

`tools/psp_me_render_ld.py` groups renderer and libgu data into regions aligned
to 64-byte cache lines, including MM's GU wrapper. The worker reserves 192 KiB
of local RAM for instructions and relocates internal jumps when it boots or
resumes. It uses scalar transforms and clipping because the ME has no VFPU.
The ME build disables the native mesh cache.

Run `python3 tools/tests/test_psp_me_cache_layout.py` after building. For a
custom build directory, pass the path to `mm-psp-port.base.elf`. The test checks
the linked code size, entry point, isolated data regions and shared buffers.

On hardware compare the same save at 20 and 60 FPS. Check Clock Town walls,
camera aiming, fairy fountain fades, scene changes, motion blur, HOME and
sleep recovery. Listen for audio gaps. The zone profiler samples Allegrex
only, so measure actual frame delivery separately.

The renderer follows mupen-psp and mcidclan's gu-shared-list sample.
See [third-party notices](psp-third-party-notices.txt).
