# Media Engine texture conversion

The default ME renderer converts and swizzles eligible textures inline.
With Allegrex rendering, the ME converts them between audio jobs.
The shared GE list follows mcidclan's gu-shared-list sample. See the
[third-party notices](psp-third-party-notices.txt).

MM checks the source span and the selected tile's palette separately. If
either needs native word swapping or asset-relative byte mapping, MM uses
its original importer. The shared converter handles RGBA16/32, IA4/8/16, I4/8
and CI4/8 in canonical byte order. It requires power-of-two dimensions,
at least 16 bytes per row and eight rows, and at most 32 KiB of output.
Mirroring, padding and resampling stay on the regular path.

Each queued job owns a staging allocation and a snapshot of its palette.
The GE stall address holds back a transfer until conversion finishes. A CPU
upload that would overwrite the same destination waits for pending transfers.
Staging is limited to 512 KiB per list. A full arena or an offline worker
falls back to the regular importer.

Run `python3 tools/tests/test_psp_me_textures.py` to compare decoded bytes with
MM's importers and check the queue, timeout, swizzle and upload paths.
