"""CJ (and any ped) no longer changes brightness with a weapon in the hand. Args: IN.ELF OUT.ELF.

The PS2 draws the weapon inside the ped's own Render, between SetupLighting and RemoveLighting. The PS3 (as PC and mobile)
keeps the armed peds in a list and draws the weapons later, 0x613958 RenderWeaponPedsForPC: it calls the ped's SetupLighting
(virtual +0x50, 0x36e810) and never its RemoveLighting (0x36e934). The sun and the extra lights stay on and their count
(0xc10344) is not set back to 0, so whatever is lit next gets the same lamps a second time: CJ, in the next frame, near
lamps and in rooms. Here the end of each weapon (0x613d54, ResetGunFlashAlpha 0x4366bc) also runs RemoveLighting."""
import struct, sys
import cavelib
src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, va - 0x10000)[0]
bl = lambda a, t: 0x48000001 | (t - a) & 0x3FFFFFC
SITE, RESET, REMOVE = 0x613D54, 0x4366BC, 0x36E934
assert word(SITE) == bl(SITE, RESET) and word(SITE + 4) == 0x60000000, "the end of the weapon loop"
assert word(SITE - 4) == 0x62E30000, "r3 is not the ped (ori r3, r23, 0): %08x" % word(SITE - 4)
assert word(REMOVE) >> 16 == 0xF821, "RemoveLighting"
at = cavelib.cave(d)
code = [0xF821FF81, 0x7C0802A6, 0xF8010090, 0xF8610070]          # stdu r1,-0x80; mflr r0; std r0,0x90; std r3,0x70
code += [bl(at + 4 * len(code), RESET), 0x60000000, 0xE8610070]
code += [bl(at + 4 * len(code), REMOVE), 0x60000000, 0xE8010090, 0x7C0803A6, 0x38210080, 0x4E800020]
cavelib.commit(d, at, struct.pack(">%dI" % len(code), *code))
struct.pack_into(">I", d, SITE - 0x10000, bl(SITE, at))
open(dst, "wb").write(d)
print("weapon light: %x, %d words" % (at, len(code)))
