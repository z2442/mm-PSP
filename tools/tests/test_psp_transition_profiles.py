"""PSP transition profiles must be usable without loading N64 overlays."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
code = r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#define PLATFORM_PSP 1
#define DECLARE_OVERLAY_SEGMENT(name)
typedef struct {
    int init, destroy, update, draw, start, setType, setColor, setEnvColor, isDone;
} TransitionProfile;
typedef struct {
    struct { unsigned count, addr; } loadInfo;
    void *vramStart, *vramEnd;
    uintptr_t vromStart, vromEnd;
    TransitionProfile *profile;
    size_t size;
} TransitionOverlay;
typedef struct {
    int fbdemoType, init, destroy, update, draw, start, setType, setColor, setEnvColor, isDone;
} TransitionContext;
#define DEFINE_TRANSITION_INTERNAL(id, type, member) \
    typedef int type; TransitionProfile type##_Profile = { .draw = __LINE__ };
#define DEFINE_TRANSITION(id, type, member, name) DEFINE_TRANSITION_INTERNAL(id, type, member)
#include "tables/transition_table.h"
#undef DEFINE_TRANSITION
#undef DEFINE_TRANSITION_INTERNAL

static void TransitionOverlay_Load(TransitionOverlay *entry) {
    assert(!entry->vromStart && !entry->vromEnd);
    assert(!entry->vramStart && !entry->vramEnd);
}
static void TransitionOverlay_Free(TransitionOverlay *entry) { assert(!entry->loadInfo.addr); }
static uintptr_t Lib_PhysicalToVirtual(uintptr_t addr) { return addr; }

#include "src/code/z_fbdemo_dlftbls.c"

int main(void) {
    TransitionContext ctx = {0};
#define DEFINE_TRANSITION_INTERNAL(id, type, member) \
    Transition_Init(&ctx); \
    assert(ctx.draw == type##_Profile.draw); \
    Transition_Destroy(&ctx); \
    ctx.fbdemoType++;
#define DEFINE_TRANSITION(id, type, member, name) DEFINE_TRANSITION_INTERNAL(id, type, member)
#include "tables/transition_table.h"
    return 0;
}
'''
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory)
    for header in ('z64transition.h', 'segment_symbols.h', 'z64lib.h'):
        (path / header).touch()
    binary = path / 'test'
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Werror',
                    '-I', path, '-I', root, '-I', root / 'include',
                    '-x', 'c', '-', '-o', binary], input=code, text=True, check=True)
    subprocess.run([binary], check=True)
