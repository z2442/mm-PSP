"""Interleave two voices using the same ABI2 filter coefficients."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / "src/port/psp/backend/oot_psp_mixer.c").read_text()
start = source.index("void OotPspMixer_Filter(")
body = source[start:source.index("void OotPspMixer_HiLoGain(", start)]
harness = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef int16_t s16;
typedef uint16_t u16;
typedef int32_t s32;
typedef uint8_t u8;
#define A_INIT 1
#define OOT_PSP_MIXER_STATE()
#define OOT_PSP_FILTER_TAP_COUNT 8
#define ROUND_UP_16(x) (((x)+15)&~15)
static struct {
    const s16* filter2Lut;
    s16 filterScratch[8];
    int filter2Count, filter2Valid;
} sMixer;
static s16 dmem[8];
#define DMEM_S16(addr) (dmem+(addr)/2)
static s16 OotPspMixer_Clamp16(int x) {
    assert(x >= -32768 && x <= 32767);
    return x;
}
"""
test = r"""
int main(void) {
    s16 shared[8]={0}, a[16], b[16];
    shared[1]=8192;
    OotPspMixer_Filter(2,16,shared);
    dmem[0]=1000;
    OotPspMixer_Filter(A_INIT,0,a);
    assert(a[9]==8192 && a[0]==1000);
    shared[1]=16384;
    OotPspMixer_Filter(0,0,a);
    assert(a[9]==12288 && shared[1]==16384);
    OotPspMixer_Filter(A_INIT,0,b);
    assert(b[9]==16384 && a[9]==12288);
    OotPspMixer_Filter(0,0,a);
    assert(a[9]==14336 && b[9]==16384 && shared[1]==16384);
}
"""
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory)
    (path / "filter.c").write_text(harness + body + test)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Werror", "-fsanitize=undefined",
                    str(path / "filter.c"), "-o", str(path / "filter")], check=True)
    subprocess.run([str(path / "filter")], check=True)
