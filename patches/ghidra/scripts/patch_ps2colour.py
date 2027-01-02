"""Screen colour filter as on the PS2. Input is never changed. Args: IN.ELF OUT.ELF   (after patch_grassdraw_ps2.py)

PS2 (SLUS_209.46, 0x514210 -> filter 0x51a670), per channel, from the two filter colours of timecyc.dat:
    out = src*rgb1/128 + src*rgb2/128 * a2/128          (rgb already scaled by the shade factor; a1 is not used)
PS3 (0x5e6d18) draws out = src*mult + add, with mult/add taken from data/colorcycle.dat and only the hue of the two
filter colours. This patch makes mult the PS2 value and add 0; colorcycle.dat then has no effect on the picture.
1.1.0 (2027-01-01): the PS3's reader of timecyc.dat (0x3f4628) doubles the alpha and keeps it in a byte. 212 (sunny LA, midnight) became 424 - 256 = 168 and
162 (sunny LA, 5 h) became 68: from 22 to 6 h the filter was far too weak (midnight: green 1.40 instead of 2.03, blue 2.17 instead of 2.99). The PS2's
reader (INIT.NM 0x893090) keeps the number as it is, so a2 is no longer doubled (0x3f4f54) and
    mult = (rgb1*128 + rgb2*a2) / 16384
The PS3's own timecyc.dat has 255 in every row, where the PS2 has 127 in all but those two: step "timecyc" puts the PS2's file in.
Without that file 255 (250 and more; the PS2 has at most 212) counts as 127, or the filter would be twice as strong.
Checked with tools/ps2sim/check_timecyc.py: every field of the colours of the moment is the PS2's.
Later effects of the same function (night vision, brightness setting, flashes) still apply on top."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
BASE = 0x10000
A1_LOAD, A2_LOAD, HOOK, BACK = 0x5E7470, 0x5E7474, 0x5E7580, 0x5E75B0
DOUBLE = 0x3F4F54                                # fmuls f4,f4,f29 (2.0): the alpha of the second filter colour
word = lambda va: struct.unpack_from(">I", d, va - BASE)[0]
D = lambda op, rt, ra, imm: op << 26 | rt << 21 | ra << 16 | (imm & 0xFFFF)
b = lambda at, to: 0x48000000 | ((to - at) & 0x03FFFFFC)
li = lambda r, v: D(14, r, 0, v)
lis = lambda r, v: D(15, r, 0, v)
stw = lambda r, off, a: D(36, r, a, off)
lfs = lambda f, off, a: D(48, f, a, off)
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
fmr = lambda t, s: 63 << 26 | t << 21 | s << 11 | 72 << 1

assert word(A1_LOAD) == D(34, 7, 1, 0x73), "not lbz r7,0x73(r1)"
assert word(A2_LOAD) == D(34, 9, 1, 0x77), "not lbz r9,0x77(r1)"
assert word(HOOK) == fmuls(2, 2, 6) and word(HOOK + 4) == fmuls(3, 3, 6), "not the hue normalisation"
assert word(DOUBLE) == fmuls(4, 4, 29) and word(DOUBLE - 12) == 0xC08102A4, "not the doubled alpha"
assert word(BACK - 4) == fmuls(3, 6, 17), "not the end of the matrix gain"

CAVE = cavelib.cave(d)

# in: f2, f3, f7 = rgb1*128 + rgb2*a2 for R, G, B.  r3 and f6 are free here; f1 and f5 are still needed afterwards.
code = [lis(3, 0x3880), stw(3, 0x18, 1), lfs(6, 0x18, 1),       # 1/16384
        fmuls(20, 2, 6), fmuls(2, 3, 6), fmuls(3, 7, 6),        # mult R, G, B  (m00, m11, m22)
        li(3, 0), stw(3, 0x18, 1), lfs(6, 0x18, 1)]             # 0
code += [fmr(r, 6) for r in (23, 24, 19, 25, 26, 21, 27, 28, 22)]   # the other six entries and the three offsets
code.append(b(CAVE + 4 * len(code), BACK))
A2 = CAVE + 4 * len(code)                                       # a2 in r9; cr6 is free here (set again at 0x5e756c)
code += [D(34, 9, 1, 0x77), 0x2F0900FA, 0x41980008, li(9, 127)]  # lbz r9,0x77(r1); cmpwi cr6,r9,250; blt cr6,+8; li r9,127
code.append(b(A2 + 16, A2_LOAD + 4))
blob = struct.pack(">%dI" % len(code), *code)

cavelib.commit(d, CAVE, blob)
struct.pack_into(">I", d, A1_LOAD - BASE, li(7, 128))
struct.pack_into(">I", d, A2_LOAD - BASE, b(A2_LOAD, A2))
struct.pack_into(">I", d, HOOK - BASE, b(HOOK, CAVE))
struct.pack_into(">I", d, DOUBLE - BASE, 0x60000000)
open(dst, "wb").write(d)
print("cave %x..%x" % (CAVE, CAVE + len(blob)))
