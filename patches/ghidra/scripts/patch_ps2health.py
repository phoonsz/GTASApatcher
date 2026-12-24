"""CJ's health as on the PS2 (2026-12-24). Args: IN.ELF OUT.ELF.

CStats::GetFatAndMuscleModifier (PS2 0x2d8c20, SLUS_209.46 v1.03; PS3 0x378780): 9 = highest health now = top * stat 24 / 1000,
10 = the top itself. The top is 176 on the PS2 (0x667278, read in a running game) and 220 here (the float at 0x378770, which only
these two results read). A new game (stat 569) has 100 health on the PS2 and 125 on the PS3.
Change: that float -> 176."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
off = cavelib.fileoff(d, 0x378770)
assert struct.unpack_from(">f", d, off)[0] == 220.0, "highest health not found"
struct.pack_into(">f", d, off, 176.0)
open(dst, "wb").write(d)
print("ps2health: highest health 220 -> 176")
