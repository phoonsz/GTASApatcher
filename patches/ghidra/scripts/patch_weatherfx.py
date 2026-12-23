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
"""
import os, struct, sys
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
open(dst, "wb").write(d)
print("weather fx: water fog, moving fog, volumetric clouds called from RenderEffects (cave %x); wet road reflections: depth fixed" % A)
