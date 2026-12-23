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
