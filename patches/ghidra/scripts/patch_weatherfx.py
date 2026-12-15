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
functions in the PS2 order. Nothing else changes.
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
open(dst, "wb").write(d)
print("weather fx: water fog, moving fog, volumetric clouds called from RenderEffects (cave %x)" % A)
