"""Map read from its files: the game no longer takes CColAccel data from models/CINFO.BIN. Args: IN.ELF OUT.ELF

The PS3 (like Android, ColAccel.cpp) keeps a cache of the map, models/CINFO.BIN in PS3DataMain.obb: the collision
bounds of every model (by model id), the IPL sections and the LOD / underwater flags of the IPL placements, and the
COL file bounds. CColAccel::startCache (0x3e3c..) reads it when the file opens AND bDontBuildPaths (0x8b6540, set by
the "dontbuildpaths" option) is on; then the IDE / IPL / COL loaders skip that work and copy the cached values onto
the models (cacheLoadCol 0x3e44b0). A changed map (other models, other ids, a mod map) then crashes there: the cache
names model ids that no longer exist (the whole-PS2-map test wrote through a null model at 0x3e4554).
Otherwise the game takes the path every PC game takes: it reads the real files and records the values (STATE_SAVING),
and CColAccel::endCache (0x3e42b0) writes them to CINFO.BIN.

This patch:
  0x3e3cf4  bne 0x3e3da8 -> nop   : always the reading-and-recording path (the open file is closed there)
  0x3e42d4  bne 0x3e4404 -> b     : never write CINFO.BIN (the disc is read-only; the tables are still freed)
  0x3e3bac  lwz r4,8(r4) -> li r4,20000 : room for 20000 collision models while recording (was the ColModel pool's
            size, 10150; the original map records 10145, so 6 more models with collision overflowed it unchecked).
            The table (0x30 each, 960 KB) lives only while the map loads (freed in endCache).
Loading the map takes longer: the work the cache saved is done each boot."""
import struct, sys

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
BASE = 0x10000
word = lambda va: struct.unpack_from(">I", d, va - BASE)[0]
put = lambda va, w: struct.pack_into(">I", d, va - BASE, w)
assert word(0x3E3CE8) == 0x3C60008B and word(0x3E3CEC) == 0x88636540, "not lis r3,0x8b / lbz r3,0x6540(r3)"
assert word(0x3E3CF0) == 0x2C030000 and word(0x3E3CF4) == 0x408200B4, "not cmpwi r3,0 / bne 0x3e3da8"
assert word(0x3E42D0) == 0x2C030001 and word(0x3E42D4) == 0x40820130, "not cmpwi r3,1 / bne 0x3e4404"
assert word(0x3E3BA8) == 0x8084CF40 and word(0x3E3BAC) == 0x80840008 and word(0x3E3BC8) == 0x9085ABA8, "not the caching size load"
put(0x3E3BAC, 0x38804E20)
put(0x3E3CF4, 0x60000000)
put(0x3E42D4, 0x48000130)
open(dst, "wb").write(d)
print("CINFO.BIN cache off at 3e3cf4, not written at 3e42d4, 20000 collision records at 3e3bac")
