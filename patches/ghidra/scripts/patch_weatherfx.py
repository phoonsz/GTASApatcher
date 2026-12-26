"""PS2 weather fog effects (2026-12-11). Input is never changed. Args: IN.ELF OUT.ELF

PS2 / PC RenderEffects, after CWaterCannons::Render:
    CWaterLevel::RenderWaterFog();      // fog layers over water (water fog volumes)
    CClouds::MovingFogRender();         // the drifting fog patches of foggy / rainy / sandstorm weather
    CClouds::VolumetricCloudsRender();  // the low volumetric clouds around the player (rain, fog)
Mobile / PS3 RenderEffects (0x344f08) dropped those three calls; the functions are still in the EBOOT, compiled from
the same source (no callers): RenderWaterFog 0x5c1620, MovingFogRender 0x5c93f8 (calls MovingFog_Update itself),
VolumetricCloudsRender 0x5c8490. Their data is still set up (CClouds::Init calls VolumetricCloudsInit and
MovingFogInit; textures cloudmasked / cloudhigh are in texdb txd).
This patch: the `bl 0x604510` (CWaterCannons::Render) at 0x344fac goes to a cave that calls it and then the three
functions in the PS2 order.

Wet road reflections of lights (2026-12-23): CCoronas::RenderReflections 0x5cabd0 is the PS2 code (v1.03 0x297e00), same
constants and blending, called after RenderRoads, but nothing showed. It passes RwIm2DGetNearScreenZ() (0x73d0c) as the
sprite's ScreenZ; on mobile CSprite::RenderBufferedOneXLUSprite (0x5fef18) runs that through GetZVal, which expects the
distance from the camera: s = z * 0.95 - 1, (2fn/(f-n) - s*(f+n)/(f-n)) / -s. For z = -1, 0 or 1 this gives 1.1 .. 37,
past the far plane, so the GPU clips every reflection. The PS2 draws them with the depth test off, so the depth never
matters. Fix: 0x5cb038 `fmr f3,f1` -> `lfs f3,0xa4(r1)` = ShinyDudeScreenR.z, the real distance (always inside the
planes: CalcScreenCoors rejects the rest); depth test and write stay off, as on the PS2.

Sprite scale (2026-12-25): CSprite::CalcScreenCoors gives the pixels a metre has on the screen. PS2 (0x11d0e0): 640 * 70 / FOV / z wide and
448 * 70 / FOV / z high, in the 640x448 picture of a 4:3 television. Phone (0x5fd3f8): W * 50 / FOV * (640/448) / aspect wide and H * 70 / FOV
high: 1.31 times too narrow; and on 16:9 its FOV is the wider angle, which shrinks both. The moon, stars, low clouds and rainbow (CClouds::Render
0x5c5270, PS2 0x2ec240), the clouds seen from above (0x5c6e78, PS2 0x2ef050) and the reflections on wet roads (0x5cabd0, PS2 0x297e00) use both
numbers exactly as the PS2 does, so their seven calls now go through a routine that turns them into the PS2's: x * 1.306667 * r, y * r, where
r = FOV / (angle across a 4:3 picture of the same height), 1 on a 4:3 screen. Other callers keep the phone's numbers.
"""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
bl = lambda frm, to: b(frm, to) | 1

SITE, WATER_CANNONS = 0x344FAC, 0x604510
WATER_FOG, MOVING_FOG, VOLUMETRIC = 0x5C1620, 0x5C93F8, 0x5C8490
assert word(SITE) == bl(SITE, WATER_CANNONS), "not bl CWaterCannons::Render at 0x344fac"
assert word(SITE + 4) == 0x60000000
for f in (WATER_FOG, MOVING_FOG, VOLUMETRIC):
    assert word(f) >> 16 == 0xF821, "0x%x is not a function start" % f

A = cavelib.cave(d)
w = [0xF821FF91, 0x7C0802A6, 0xF8010080]                 # stdu r1,-0x70(r1); mflr r0; std r0,0x80(r1)
for f in (WATER_CANNONS, WATER_FOG, MOVING_FOG, VOLUMETRIC):
    w += [bl(A + 4 * len(w), f), 0x60000000]
w += [0xE8010080, 0x7C0803A6, 0x38210070, 0x4E800020]      # ld r0; mtlr r0; addi r1,r1,0x70; blr
cavelib.commit(d, A, b"".join(struct.pack(">I", x) for x in w))
struct.pack_into(">I", d, cavelib.fileoff(d, SITE), bl(SITE, A))
REFL_Z = 0x5CB038
assert word(REFL_Z) == 0xFC600890 and word(REFL_Z + 0x34) == bl(REFL_Z + 0x34, 0x5FEF18), "reflection sprite call moved"
assert word(0x5CAF80) == 0xC04100A4, "ShinyDudeScreenR.z is not at 0xa4(r1)"
struct.pack_into(">I", d, cavelib.fileoff(d, REFL_Z), 0xC06100A4)      # lfs f3,0xa4(r1)

# ---- sprite scale
CALC, TANF, ATAN2F, FOV, ASPECT = 0x5FD3F8, 0x62D690, 0x62BFA4, 0x7C964C, 0xBB319C
SCALED = (0x5C54D8, 0x5C5968, 0x5C5AA4, 0x5C5CE0, 0x5C5E28, 0x5C7CAC, 0x5CAF74)
flt = lambda va: struct.unpack_from(">f", d, cavelib.fileoff(d, va))[0]
assert (round(flt(0x5FD3EC)), round(flt(0x5FD3F4)), round(flt(0x5FD3F0), 6)) == (50, 70, round(640 / 448, 6)), "CalcScreenCoors changed"
F = lambda x: struct.unpack(">I", struct.pack(">f", x))[0]
D = lambda op, t, a, imm: op << 26 | t << 21 | a << 16 | (imm & 0xFFFF)
fm = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
S = cavelib.cave(d)
c = [F(math.pi / 360), F(4 / 3), F((4 / 3) * 70 / (50 * 640 / 448))]
base = [D(15, 11, 0, (S + 0x8000) >> 16), D(14, 11, 11, S)]
k = lambda t, i: D(48, t, 11, 4 * i)
glob = lambda t, va: [D(15, 12, 0, (va + 0x8000) >> 16), D(48, t, 12, va)]
START = S + 4 * len(c)
to = lambda f: [bl(S + 4 * len(c), f), 0x60000000]
c += [D(62, 1, 1, -0xA0) | 1, 0x7C0802A6, D(62, 0, 1, 0xB0), D(62, 31, 1, 0x98), D(62, 30, 1, 0x90), D(62, 29, 1, 0x88),   # stdu, mflr, std
      0x7CBE2B78, 0x7CDD3378]                                                            # mr r30,r5 (scale x); mr r29,r6 (scale y)
c += to(CALC)
c += [0x7C7F1B78, 0x2C030000]                                                            # mr r31,r3; cmpwi r3,0
SKIP = len(c); c += [0]
c += base + [k(3, 0)] + glob(1, FOV) + [fm(1, 1, 3)]; c += to(TANF)
c += base + [k(3, 1), fm(1, 1, 3)] + glob(2, ASPECT); c += to(ATAN2F)
c += base + [k(3, 0)] + glob(2, FOV) + [fm(2, 2, 3), 59 << 26 | 1 << 21 | 2 << 16 | 1 << 11 | 18 << 1]             # r = fdivs f1,f2,f1
c += [D(48, 2, 29, 0), fm(2, 2, 1), D(52, 2, 29, 0), k(3, 2), fm(3, 3, 1), D(48, 2, 30, 0), fm(2, 2, 3), D(52, 2, 30, 0)]
c[SKIP] = 0x41820000 | 4 * (len(c) - SKIP)                                               # beq: nothing to draw
c += [0x7FE3FB78, D(58, 0, 1, 0xB0), 0x7C0803A6, D(58, 31, 1, 0x98), D(58, 30, 1, 0x90), D(58, 29, 1, 0x88), D(14, 1, 1, 0xA0), 0x4E800020]
cavelib.commit(d, S, struct.pack(">%dI" % len(c), *c))
for a in SCALED:
    assert word(a) == bl(a, CALC), "%x: not bl CalcScreenCoors" % a
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, START))
open(dst, "wb").write(d)
print("sprite scale: %d bytes at %x" % (4 * len(c), S))
print("weather fx: water fog, moving fog, volumetric clouds called from RenderEffects (cave %x); wet road reflections: depth fixed" % A)
