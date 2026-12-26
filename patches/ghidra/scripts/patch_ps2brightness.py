"""Brightness setting as on the PS2: it changes only the ambient light. Input is never changed. Args: IN.ELF OUT.ELF

The PS3 applies the menu brightness (0x7e55d0, 60 = neutral) twice: to the time-cycle ambient colour (0x378000 area,
same formula as the PS2's 0x27a9cc rescaled), and again to the whole picture in the screen colour filter (0x5e6d18:
above 60 a grey lift of (B-60)*0.003125, below 60 a multiply by 0.75 + B/240). The PS2 has no screen step.
The filter's test `cmpwi r3,60; beq +0x9c` (0x5e78f0) becomes `b +0x9c`: the screen step is always skipped.

2026-12-24, two more differences from the PS2 v1.03:
- Upper part of the bar. PS2 0x27a988: k = 1 + 2 * (B - 256) / 256, bar 0..384 (menu 0x23b62c), neutral 256: k = 2 at the
  end. PS3 0x37e950: k = 1 + 2 * (B - 60) / 40, bar 0..100 (table 0x7891d0), neutral 60: k = 3 at the end, twice the added
  light. The PS3's 60..100 is the PS2's 256..384, so 1/40 (0x37cf54, one reader 0x37e970) becomes 1/80. Below neutral
  both are 0.2 + 0.8 * B / neutral.
- Least ambient in interiors. The mobile SetLightColoursForPedsCarsAndObjects (0x60d0e0) raises the ambient of peds, cars
  and objects to 0.2 when currArea is not 0; the PS2 (0x111a90) has no such step. `beq 0x60d1b0` at 0x60d17c becomes `b`.
- Light of peds, cars and objects. Their multiplier is (light of the ground + mean ambient) * 0.95 + 0.05. CPhysical::
  GetLightingFromCol of v1.03 (0x25f590) and GetLightingTotal (0x25f680) take the ambient AFTER the bar (0x27b300 / 320 /
  340); the PS3 (0x35ee18, 0x35ef18) and a later PS2 version take it from before the bar (0x37ed74 / 90 / ac). Their six calls
  now go to the first set (0x37ecf4 / ed0c / ed28). At neutral both sets are equal."""
import struct, sys

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
BASE, CMP, BEQ = 0x10000, 0x5E78F0, 0x5E78F4
word = lambda va: struct.unpack_from(">I", d, va - BASE)[0]
assert word(CMP) == 0x2C03003C, "not cmpwi r3,60"
assert word(BEQ) == 0x4182009C, "not beq +0x9c"
struct.pack_into(">I", d, BEQ - BASE, 0x4800009C)
SLOPE, MINAMB = 0x37CF54, 0x60D17C
assert struct.unpack_from(">f", d, SLOPE - BASE) == struct.unpack(">f", struct.pack(">f", 1 / 40)), "not 1/40"
assert word(0x37E970) == 0xC0E3007C, "not lfs f7,0x7c(r3)"
assert word(MINAMB) == 0x41820034 and word(MINAMB - 0xC) == 0x2C050000, "not cmpwi r5,0 ... beq +0x34"
struct.pack_into(">f", d, SLOPE - BASE, 1 / 80)
struct.pack_into(">I", d, MINAMB - BASE, 0x48000034)
bl = lambda at, to: 0x48000001 | ((to - at) & 0x03FFFFFC)
AFTER = {0x37ED74: 0x37ECF4, 0x37ED90: 0x37ED0C, 0x37EDAC: 0x37ED28}          # red, green, blue: before -> after the bar
for old, new in AFTER.items():                                               # the same getter 0x18 bytes (6 floats) apart
    assert word(new) == word(old) == 0x3C6000A7
for at, old in ((0x35EE48, 0x37EDAC), (0x35EE54, 0x37ED74), (0x35EE60, 0x37ED90),
                (0x35EF8C, 0x37EDAC), (0x35EF98, 0x37ED74), (0x35EFA4, 0x37ED90)):
    assert word(at) == bl(at, old), "not bl %x at %x" % (old, at)
    struct.pack_into(">I", d, at - BASE, bl(at, AFTER[old]))
open(dst, "wb").write(d)
print("brightness screen step skipped at %x, upper bar 1/80 at %x, no least interior ambient at %x, ped / car light after the bar" % (BEQ, SLOPE, MINAMB))
