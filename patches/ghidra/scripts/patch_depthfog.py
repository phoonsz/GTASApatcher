"""Distance fog by depth, as on the PS2: the EBOOT's part. Args: IN.ELF OUT.ELF. Input is never changed. Runs after patch_ps2water.py.

The fog itself is in the shaders (patch_fogdepthcache.py, step depthcache: PS3Cache.dat). Here:
- patch_ps2water.py gets depth fog for the water alone by moving the shaders' camera point and the fog start 65536 m back. With the new shaders
  only the start would move and the water would have no fog, so that step becomes 0 m (one word: lis r8,0x4780 = 65536.0 -> lis r8,0).
- a mark in this patch's code slot tells fartrees.c (the pictures of far trees carry their own fog) to use the depth too."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
BASE = 0x10000
word = lambda va: struct.unpack_from(">I", d, va - BASE)[0]
DEAD, DEAD_END, WATER = 0x5BEF80, 0x5BF144, 0x5BFAB0
FAR_BACK = (0x3D004780, 0x91070010)                                 # lis r8,0x4780; stw r8,0x10(r7)
at = [va for va in range(DEAD, DEAD_END - 4, 4) if (word(va), word(va + 4)) == FAR_BACK]
hooked = word(WATER) >> 26 == 18 and DEAD <= WATER + ((word(WATER) & 0x3FFFFFC ^ 0x2000000) - 0x2000000) < DEAD_END
assert len(at) == hooked, "the water patch has changed"
for va in at:
    struct.pack_into(">I", d, va - BASE, 0x3D000000)
MARK = cavelib.cave(d)
cavelib.commit(d, MARK, b"DEPTHFOG")
open(dst, "wb").write(d)
print("fog by depth: mark at %x, water %s" % (MARK, "set back" if at else "not patched"))
