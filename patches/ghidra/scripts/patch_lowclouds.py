"""San Andreas's own low clouds, steady (2026-12-30). Args: IN.ELF OUT.ELF

CClouds::Render 0x5c5270 draws 12 low clouds (loop 0x5c5c78..0x5c5d40, texture cloud1) in a ring 800 m round the camera, 40 to 142 m high, at
their real depth. The PS3 drops each one whenever the far clip (400 to 800 m by the hour) is nearer than it stands before the camera, so
they blink and vanish as the camera turns; they also go along with the player (as on the PS2), and from a plane they lie under the horizon.
Here the loop is left out and clouds() of vceffects/vceffects.c, compiled with -DLOW_CLOUDS, draws 24 of them as pieces of the world,
fixed over the map 9 to 19 km away and 1500 to 2000 m high: the same 2 to 12 degrees over the horizon, the same shape and the colour the game
made of the weather (r31, r29, r27); the wind moves them by the game's clock.
Part of patch_vceffects.py 1.3.0 to 1.6.0, a patch of its own since then: it needs no Vice City. The C code is PPC32 (clang)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib
from patch_ps2hud import BLR, ENTER, LEAVE, asm, link32, mr, stub
from patch_vceffects import FLUSH, compiled

LOOP = 0x5C5C78                                          # up to 0x5c5d44; r19 (the camera), which the rainbow needs, is ready here
STUBS = [*stub("on_screen", 0x5FD3F8), *stub("flush", FLUSH), *stub("sine", 0x62E2BC, [mr(4, 3)])]


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    stubs, at = asm(base, STUBS)
    blob, c = link32(compiled("-DLOW_CLOUDS"), base + len(stubs), at)
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(stubs) + len(blob), ["low:", *ENTER, mr(3, 31), mr(4, 29), mr(5, 27), ("bl", c["clouds"]), *LEAVE, BLR])
    blob = stubs + blob + code
    cavelib.commit(d, base, blob)
    off = cavelib.fileoff(d, LOOP)
    assert struct.unpack_from(">2I", d, off) == (0x2C040000, 0x4182000C), "the loop of the low clouds"            # cmpwi r4,0; beq
    struct.pack_into(">2I", d, off, 0x48000001 | (lab["low"] - LOOP) & 0x3FFFFFC, 0x48000000 | 0x5C5D44 - LOOP - 4)
    open(dst, "wb").write(d)
    print("lowclouds: %d bytes at %#x" % (len(blob), base))


if __name__ == "__main__":
    main(*sys.argv[1:3])
