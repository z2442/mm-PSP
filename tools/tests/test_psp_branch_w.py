"""Exercise MM's F3DZEX2 distance branches with South Clock Town's water LODs."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'src/port/psp/backend/gfx/gfx_fast3d.c').read_text()
start = source.index('static bool gfx_sp_branch_less_w(')
function = source[start:source.index('\n}', start) + 2]

code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#define MAX_VERTICES 64
static struct { struct { float _w; } loaded_vertices[MAX_VERTICES]; } rsp;
static float pendingW;
static uint64_t seen;
static void gfx_native_materialize(uint64_t mask) {
    seen = mask;
    if (mask == 1) rsp.loaded_vertices[0]._w = pendingW;
}
''' + function + r'''

// DL_012180 selects close water. DL_0123B0 skips the second mesh
// at close range by branching to DL_011740 (an empty list).
static int water(float w) {
    pendingW = w;
    int near = gfx_sp_branch_less_w(0, 560);
    int mid = !gfx_sp_branch_less_w(0, 560) && gfx_sp_branch_less_w(0, 640);
    return near + 2 * mid;
}
int main(void) {
    assert(water(559.75f) == 1);
    assert(water(560) == 2);
    assert(water(639.75f) == 2);
    assert(water(640) == 0);
    rsp.loaded_vertices[3]._w = 900;
    assert(!gfx_sp_branch_less_w(6, 800) && seen == 8);
    assert(gfx_sp_branch_less_w(6, 400000));
    assert(!gfx_sp_branch_less_w(128, 800));
    assert(!gfx_sp_branch_less_w(1, 800));
    assert(seen == 8);
}
'''
with tempfile.TemporaryDirectory() as directory:
    binary = Path(directory) / 'branch'
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Werror',
                    '-x', 'c', '-', '-o', binary], input=code, text=True, check=True)
    subprocess.run([binary], check=True)
