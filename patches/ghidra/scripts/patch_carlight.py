"""Car base lighting level (2026-12-11, v2). Input is never changed. Args: IN.ELF OUT.ELF [K]  (K also from env CARLIGHT_K)

The mobile/PS3 code multiplies the ped/car/object ambient colour and the directional colour by 1.5
(LIGHTS_FRAME_BRIGHTNESS_MULT, constant 0x60c3e8, used in SetLightsWithTimeOfDayColour 0x60c400). The PS2 has none:
GS dump of the owner's car (07:53) gave vertex colour bytes = float light x 128, 128 = 1.0, no x2, no 1.5.
CVehicle::SetupLighting 0x36e358 computes Mult = pointLights * (col * 0.95 + 0.05) into f31, passes it to
SetFxEnvMapLightMult 0x1273e0 (bl at 0x36e448, the reflection light factor) and then to
SetLightColoursForPedsCarsAndObjects 0x60d0e0 (fmr f1,f31 at 0x36e450; bl at 0x36e454), which scales ambient and
directional. v1 scaled the shared 0.95/0.05 literals, so the reflection factor was scaled too (test 2 "muito escuro").
v2 scales only the second call: 0x36e450 `fmr f1,f31` -> b cave: f1 = f31 * K; b 0x36e454. Cars only.
K = 1/1.5 removes the mobile factor (default, approved look 2026-12-11)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
K = float(sys.argv[3]) if len(sys.argv) > 3 else float(os.environ.get("CARLIGHT_K", "0.6666667"))
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
HOOK, BACK = 0x36E450, 0x36E454
FMR_F1_F31 = 63 << 26 | 1 << 21 | 31 << 11 | 72 << 1
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
assert word(HOOK) == FMR_F1_F31, "not fmr f1,f31 at 0x36e450"
assert word(BACK) == 0x48000001 | ((0x60D0E0 - BACK) & 0x03FFFFFC), "not bl 0x60d0e0 at 0x36e454"
assert word(0x36E448) == 0x48000001 | ((0x1273E0 - 0x36E448) & 0x03FFFFFC), "not bl SetFxEnvMapLightMult at 0x36e448"
at = cavelib.cave(d)
lit = at + 16
ha, lo = (lit + 0x8000) >> 16 & 0xFFFF, lit & 0xFFFF
code = [
    15 << 26 | 12 << 21 | ha,                                     # lis   r12, ha(K)
    48 << 26 | 1 << 21 | 12 << 16 | lo,                           # lfs   f1, lo(K)(r12)
    59 << 26 | 1 << 21 | 31 << 16 | 0 << 11 | 1 << 6 | 25 << 1,   # fmuls f1, f31, f1
    b(at + 12, BACK),                                             # b     0x36e454 (bl SetLightColours...)
]
blob = b"".join(struct.pack(">I", w) for w in code) + struct.pack(">f", K)
cavelib.commit(d, at, blob)
struct.pack_into(">I", d, cavelib.fileoff(d, HOOK), b(HOOK, at))
open(dst, "wb").write(d)
print("car light x%.4f at the SetLightColours call only (cave %x)" % (K, at))
