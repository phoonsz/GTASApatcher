"""Bone weights of skinned models that add up to exactly 1 (2026-12-22). Args: IN.ELF OUT.ELF.

What the PS2 does: the four bone weights of a vertex are floats that add up to 1.
What the PS3 does: 0x489a0 fills the vertex buffer. Skins with no 4th weight of 0.07 or more get one byte per weight,
trunc(w * 255). The bytes of a vertex shared by several bones (or blended by CClothesBuilder, sum 0.9999999) add up to
253 or 254. The shader (BoneToLocal += Bones[i] * w) does not normalise, so the vertex moves 1/255 or 2/255 of its
distance to the origin of the ped. CJ's head, computed from the game's files: 317 of 581 vertices move, up to 5.9 mm
standing, 12 mm in the barber's chair, 3.3 mm crouched; the other vertices stay, so the jaw, cheeks and brows look swollen.

Change (in place, 0x48ec4..0x48f7f, no new code area): weights 2 and 3 are rounded to the nearest byte and weight 1 (the
largest, 0x48104 sorts them) takes the rest: 255 - b1 - b2. A 4th weight below 0.07 is still dropped and the others scaled
up, as before. The 16 bit path (4 weights) is not touched: its error is about 1/32767.

2. (1.1.0, 2026-12-25) The sort 0x48104 brings the weights of a vertex into falling order and moves their bones along: weight n has
byte n of the four bone numbers (the reader 0x4b008, CJ's body mixer 0x3d2018 and 0x3d1a94 all keep it so), but the sort swapped bytes
3 - n, as on a little endian machine. Models come sorted from their files, so it only showed on CJ when his body is mixed from
"Fat" and "Ripped": the few percent of one body come first, the sort swaps, and the points hang on wrong bones (body fat 205, muscle
1000: 49 of 401 points of the bare torso). Now it swaps the bytes that belong to the weights. The PS2 has no such sort.

3. (1.2.0, 2026-12-25) CJ's body mixer 0x3d2018 collects up to 8 bones for a point and kept the first 4 it met, "Fat" before "Ripped". With
much muscle and a little fat the heavy bone was often left out: the waist (17 points of the torso, 56 of the legs) followed the
thighs, up to 6 cm. Now the 4 heaviest stay, scaled to a sum of 1 as before. NOT the PS2's rule: the PS2 (CLOTHES.NM 0x890fd0) keeps the
first 4 and has the same fault; diechrist asked for the correction. Points with 4 bones or fewer keep the same weights. In place,
0x3d29d4..0x3d2a67.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
START, END = 0x48EC4, 0x48F80
STOCK = """c07e000c fc030800 40820054""".split()


def get(va):
    return struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]


D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | (i & 0xFFFF)
lfs = lambda t, a, i: D(48, t, a, i)
stfd = lambda t, a, i: D(54, t, a, i)
lwz = lambda t, a, i: D(32, t, a, i)
stb = lambda t, a, i: D(38, t, a, i)
lbz = lambda t, a, i: D(34, t, a, i)
subfic = lambda t, a, i: D(8, t, a, i)
add = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 266 << 1
fadds = lambda t, a, b: 59 << 26 | t << 21 | a << 16 | b << 11 | 21 << 1
fdivs = lambda t, a, b: 59 << 26 | t << 21 | a << 16 | b << 11 | 18 << 1
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
fcmpu = lambda a, b: 63 << 26 | a << 16 | b << 11
fmr = lambda t, b: 63 << 26 | t << 21 | b << 11 | 72 << 1
fctid = lambda t, b: 63 << 26 | t << 21 | b << 11 | 814 << 1  # rounds to nearest (fctidz truncates)
beq = lambda n: 16 << 26 | 12 << 21 | 2 << 16 | n * 4
NOP = 0x60000000

# r30 = weights, r7 = vertex + weight offset, r22 = 0, f1 = 0.0, f2 = 255.0, r3 / r4 / f3..f5 free
code = [
    lfs(3, 30, 12), fcmpu(3, 1), fmr(4, 2), beq(7),             # 4th weight 0: scale 255
    lfs(3, 30, 0), lfs(4, 30, 4), lfs(5, 30, 8),
    fadds(4, 3, 4), fadds(4, 4, 5), fdivs(4, 2, 4),             # else 255 / (w0 + w1 + w2), as the stock code
    lfs(3, 30, 4), fmuls(3, 3, 4), fctid(3, 3), stfd(3, 1, 0x18), lwz(3, 1, 0x1C),
    lfs(3, 30, 8), fmuls(3, 3, 4), fctid(3, 3), stfd(3, 1, 0x18), lwz(4, 1, 0x1C),
    stb(3, 7, 1), stb(4, 7, 2), add(3, 3, 4), subfic(3, 3, 255), stb(3, 7, 0), stb(22, 7, 3),
]
code.append(18 << 26 | (END - (START + 4 * len(code))))         # b END
code += [NOP] * ((END - START) // 4 - len(code))
assert len(code) == 47

SORT = {0x481D0: 3, 0x481D4: 2, 0x481E0: 3, 0x481E4: 2, 0x48208: 2, 0x4820C: 1, 0x48218: 2, 0x4821C: 1,
        0x48240: 1, 0x48244: 0, 0x4824C: 1, 0x48250: 0}          # lbz / stb of a bone number, offset from r26
for va, n in SORT.items():
    w = get(va)
    assert w >> 26 in (34, 38) and w >> 16 & 31 == 26 and w & 0xFFFF == n, "%x: %08x" % (va, w)
    struct.pack_into(">I", d, cavelib.fileoff(d, va), w & 0xFFFF0000 | 3 - n)

MIX, MIX_END = 0x3D29D4, 0x3D2A68
addi = lambda t, a, i: D(14, t, a, i)
mr = lambda t, a: 31 << 26 | a << 21 | t << 16 | a << 11 | 444 << 1
fneg = lambda t, b: 63 << 26 | t << 21 | b << 11 | 40 << 1
lfsx = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 535 << 1
stfsx = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 663 << 1
jump = lambda bo, bi, n: 16 << 26 | bo << 21 | bi << 16 | (4 * n & 0xFFFC)
# r1 + 0xdc: 8 weights, the list ends at the first 0; r1 + 0x100: their bones; r5, r12: where the point's bones and weights go; r27 = 0,
# f5 = 0.0; free: r3, r7, r8, r25, r26, f1..f4 (all are loaded again at 0x3d2a68, r5 too)
mix = [
    addi(7, 0, 0), fmr(3, 5), mr(3, 1), D(36, 27, 1, 0xFC),       # a list of 8 ends, too
    mr(8, 1), mr(26, 1), fmr(2, 5), addi(25, 0, 0),              # 4: the next of the 4
    lfs(1, 8, 0xDC), fcmpu(1, 5), jump(12, 2, 9), fcmpu(1, 2), jump(4, 1, 4), fmr(2, 1), mr(3, 8), lbz(25, 26, 0x100),   # 8
    addi(8, 8, 4), addi(26, 26, 1), 18 << 26 | (-10 * 4 & 0x3FFFFFC),                                               # 16
    stb(25, 5, 0), addi(5, 5, 1), stfsx(2, 12, 7), fadds(3, 3, 2), fneg(2, 2), D(52, 2, 3, 0xDC),                # 19: taken: < 0
    addi(7, 7, 4), D(11, 0, 7, 16), jump(12, 0, -23),
    lfs(1, 1, 0xEC), fcmpu(1, 5), jump(12, 2, 6),                # 28: 4 bones or fewer: the sum is 1 already
    D(13, 7, 7, -4), lfsx(1, 12, 7), fdivs(1, 1, 3), stfsx(1, 12, 7), jump(4, 2, -4), NOP]
assert len(mix) * 4 == MIX_END - MIX
for va, w in {MIX: 0x60000000 | 27 << 21 | 7 << 16, 0x3D29F8: 0x7C6539AE, 0x3D2A04: 0x7C2C452E, 0x3D2A10: 0xC02100EC, 0x3D2A64: 0xD02C000C,
              MIX_END: 0x60000000 | 11 << 21 | 3 << 16}.items():
    assert get(va) & 0xFFFFFFFF == w, "%x: %08x, expected %08x" % (va, get(va), w)
for i, w in enumerate(mix):
    struct.pack_into(">I", d, cavelib.fileoff(d, MIX + 4 * i), w)

for i, w in enumerate(STOCK):
    assert get(START + 4 * i) == int(w, 16), "%x: %08x" % (START + 4 * i, get(START + 4 * i))
for va in (0x48ED8, 0x48EF0, 0x48F08, 0x48F3C, 0x48F54, 0x48F6C):
    assert get(va) == 0xFC601E5E, "%x: not fctidz f3,f3: %08x" % (va, get(va))
assert get(END) == 0x80650000 and get(0x48F18) == 0x98670002 and get(0x48F7C) == 0x98670002
o = cavelib.fileoff(d, 0x48970)
assert struct.unpack_from(">f", d, o)[0] == 0.0 and struct.unpack_from(">f", d, o + 0x28)[0] == 255.0
for i, w in enumerate(code):
    struct.pack_into(">I", d, cavelib.fileoff(d, START + 4 * i), w)
open(dst, "wb").write(d)
print("skinweights: 0x%x..0x%x" % (START, END))
