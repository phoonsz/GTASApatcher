"""PS2 mist around lamps (2026-12-30). Input is never changed. Args: IN.ELF OUT.ELF

CPointLights::RenderFogEffect (PS2 v1.03 0x2a4300, PS3 0x5dfa90) draws turning, coloured "cloud1" sprites on the ground around lamps:
in foggy weather (2dfx light flag 2) and always at the casino entrances of Las Venturas (flag 4). The PS3 runs it, but nothing shows.
Point lights (types 0, 3, 4), strength I (0 .. 37 * 0.4):
  colour     PS2 I*Red, I*Green, I*Blue, each + 16 for the "always" lights (s3, 0x2a4460), with intensity 255 (0x2a5100)
             PS3 I*Red .. without the 16, with intensity I again: 14 * 14 >> 8 = 0, black, and black added to the picture is nothing.
             5e0298: extsh r3,r4 -> li r3,0xff (the intensity); 5e02e8: the sprite call goes through ADD16
  size       PS2 half width = half height = 448 * 70 / FOV * FogSizes / distance pixels of its 640x448 picture on a 4:3 screen
             (f13 = f12 at 0x2a5140; corners in the VU1 program at 0x5cb2c0)
             PS3 height * 0.7 (5e02dc -> nop), and the phone's CalcScreenCoors 0x5fd3f8: W * 50 / FOV * (640/448) / aspect wide, H * 70 / FOV
             high. SCALED turns that into the PS2's: x * 0.914667 * r, y * r; r = FOV / (angle across a 4:3 picture of the same height)
Directional lights (type 1: headlights), 0x5dfedc: the PS2 multiplies I twice as well, so only the size changes; the
height of the sprite stays the PS3's (the ground): the PS2 reads it from a stack place nothing writes (sp+240, 0x2a4900).
Left as it is: a sprite nearer than the near plane + 1 m is not drawn (the PS3's sprite depth does not go nearer).
"""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
flt = lambda va: struct.unpack_from(">f", d, cavelib.fileoff(d, va))[0]
put = lambda va, x: struct.pack_into(">I", d, cavelib.fileoff(d, va), x)
bl = lambda frm, to: 0x48000001 | ((to - frm) & 0x03FFFFFC)

CALC, SPRITE, TANF, ATAN2F, FOV, ASPECT = 0x5FD3F8, 0x5FF2B0, 0x62D690, 0x62BFA4, 0x7C964C, 0xBB319C
assert word(0x5DFA90) == 0xF821FE01, "RenderFogEffect moved"
assert word(0x5E0298) == 0x7C830734 and word(0x5E02A0) == 0x388000FF and word(0x5E02C8) == 0xF8610070, "intensity argument moved"
assert word(0x5E02DC) == 0xECA504B2 and round(flt(0x5DFA10 + 0x74), 4) == 0.7, "height * 0.7 moved"
assert word(0x5E022C) == 0xC052001C and word(0x5DFBD8) == 0x887D002D, "r18 is not the light, or its fog type is not at 0x2d"
assert (round(flt(0x5FD3EC)), round(flt(0x5FD3F4)), round(flt(0x5FD3F0), 6)) == (50, 70, round(640 / 448, 6)), "CalcScreenCoors changed"

F = lambda x: struct.unpack(">I", struct.pack(">f", x))[0]
D = lambda op, t, a, imm: op << 26 | t << 21 | a << 16 | (imm & 0xFFFF)
fm = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
S = cavelib.cave(d)
c = [F(math.pi / 360), F(4 / 3), F(448 / 640 * (4 / 3) * 70 / (50 * 640 / 448))]
base = [D(15, 11, 0, (S + 0x8000) >> 16), D(14, 11, 11, S)]
k = lambda t, i: D(48, t, 11, 4 * i)
glob = lambda t, va: [D(15, 12, 0, (va + 0x8000) >> 16), D(48, t, 12, va)]
to = lambda f: [bl(S + 4 * len(c), f), 0x60000000]
# ---- SCALED(in, out, &w, &h, far, near): CalcScreenCoors, then the PS2's scale
SCALED = S + 4 * len(c)
c += [D(62, 1, 1, -0xA0) | 1, 0x7C0802A6, D(62, 0, 1, 0xB0), D(62, 31, 1, 0x98), D(62, 30, 1, 0x90), D(62, 29, 1, 0x88),   # stdu, mflr, std
      0x7CBE2B78, 0x7CDD3378]                                                            # mr r30,r5 (&w); mr r29,r6 (&h)
c += to(CALC)
c += [0x7C7F1B78, 0x2C030000]                                                            # mr r31,r3; cmpwi r3,0
SKIP = len(c); c += [0]
c += base + [k(3, 0)] + glob(1, FOV) + [fm(1, 1, 3)]; c += to(TANF)                      # tan(FOV / 2)
c += base + [k(3, 1), fm(1, 1, 3)] + glob(2, ASPECT); c += to(ATAN2F)                    # atan2(tan * 4/3, aspect)
c += base + [k(3, 0)] + glob(2, FOV) + [fm(2, 2, 3), 59 << 26 | 1 << 21 | 2 << 16 | 1 << 11 | 18 << 1]             # r = fdivs f1,f2,f1
c += [D(48, 2, 29, 0), fm(2, 2, 1), D(52, 2, 29, 0), k(3, 2), fm(3, 3, 1), D(48, 2, 30, 0), fm(2, 2, 3), D(52, 2, 30, 0)]
c[SKIP] = 0x41820000 | 4 * (len(c) - SKIP)                                               # beq: nothing to draw
c += [0x7FE3FB78, D(58, 0, 1, 0xB0), 0x7C0803A6, D(58, 31, 1, 0x98), D(58, 30, 1, 0x90), D(58, 29, 1, 0x88), D(14, 1, 1, 0xA0), 0x4E800020]
# ---- ADD16: colour + 16 unless the light's fog type is 1 (only in fog), then the sprite routine (it returns to the caller)
ADD16 = S + 4 * len(c)
c += [D(34, 11, 18, 0x2D), D(11, 0, 11, 1), 0x41820010, D(14, 8, 8, 16), D(14, 9, 9, 16), D(14, 10, 10, 16)]
c += [0x48000000 | ((SPRITE - (S + 4 * len(c))) & 0x03FFFFFC)]
cavelib.commit(d, S, struct.pack(">%dI" % len(c), *c))

for a in (0x5DFEDC, 0x5E021C):
    assert word(a) == bl(a, CALC), "%x: not bl CalcScreenCoors" % a
    put(a, bl(a, SCALED))
assert word(0x5E02E8) == bl(0x5E02E8, SPRITE), "sprite call moved"
put(0x5E02E8, bl(0x5E02E8, ADD16))
put(0x5E0298, 0x386000FF)                                                                # li r3,0xff
put(0x5E02DC, 0x60000000)                                                                # nop
open(dst, "wb").write(d)
print("ps2fog: %d bytes at %x; sprite calls 5dfedc, 5e021c, 5e02e8; intensity 5e0298; height 5e02dc" % (4 * len(c), S))
