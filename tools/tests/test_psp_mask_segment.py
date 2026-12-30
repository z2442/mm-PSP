"""Check segment A mask operands that also point inside the PSP game arena."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'src/port/psp/backend/gfx/gfx_fast3d.c').read_text()
start = source.index('static inline bool gfx_addr_looks_segmented(')
function = source[start:source.index('\n}', start) + 2]

code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#define GFX_PSP_GE 1
#define NUM_SEGMENTS 16
#define PSP_SEGMENTED_COLLISION_OFFSET_MAX 0x10000U
static struct { void* segments[NUM_SEGMENTS]; } rsp;
static uintptr_t gSegments[NUM_SEGMENTS];
static bool gfx_addr_is_native(uintptr_t addr) {
    return addr >= 0x08800000 && addr < 0x0C000000;
}
static bool OotPsp_IsSystemHeapRange(const void* ptr, size_t size) {
    uintptr_t addr = (uintptr_t)ptr;
    return addr >= 0x09980000 && addr + size <= 0x0A180000;
}
static bool gfx_is_valid_native_read_range_cached(uintptr_t addr, size_t size) {
    return OotPsp_IsSystemHeapRange((void*)addr, size) || addr == 0x0900AAC0;
}
''' + function + r'''
int main(void) {
    assert(!gfx_addr_looks_segmented(0x0A0004A0));
    rsp.segments[10] = (void*)0x099FA000;
    assert(gfx_addr_looks_segmented(0x0A0004A0)); // Keaton Mask DL
    assert(gfx_addr_looks_segmented(0x0A000688)); // palette
    assert(gfx_addr_looks_segmented(0x0A0037FF));
    assert(!gfx_addr_looks_segmented(0x0A003800));
    assert(!gfx_addr_looks_segmented(0x0A091000));
    rsp.segments[9] = (void*)0x099FA000;
    assert(!gfx_addr_looks_segmented(0x0900AAC0));
    assert(gfx_addr_looks_segmented(0x09000000));
    rsp.segments[10] = (void*)0x0900AAC0;
    assert(!gfx_addr_looks_segmented(0x0A0004A0));
}
'''
with tempfile.TemporaryDirectory() as directory:
    binary = Path(directory) / 'mask'
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Werror',
                    '-x', 'c', '-', '-o', binary], input=code, text=True, check=True)
    subprocess.run([binary], check=True)
