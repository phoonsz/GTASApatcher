"""Stealth kill with the knife while standing, as on the PS2 (2026-12-30). Args: IN.ELF OUT.ELF.

CTaskSimplePlayerOnFoot::ProcessPlayerWeapon 0x529898 (PS2 0x463de0): with a target that can be killed from behind
(TestForStealthKill 0x465eb8, PS2 0x482ff0) CJ takes the pose STEALTH_READY (animation 0x15b), and the kill starts only from that pose
(0x529f28; PS2 0x464170). The PS2 blends the pose in for a ducked CJ (0x4640d4) and for a standing one (0x4640f4). The mobile version, and
so the PS3, skips it when CJ does not duck: 0x529e3c goes to 0x529f10, past the block at 0x529ea4 that blends it in.
Changed: that one branch goes to 0x529ea4. Range, angle, animation, button and the kill itself are already the PS2's."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda a: struct.unpack_from(">I", d, cavelib.fileoff(d, a))[0]
beq = lambda at, to: 0x41820000 | (to - at) & 0xFFFC
for a, w in ((0x529E38, 0x2C030000), (0x529E3C, beq(0x529E3C, 0x529F10)), (0x529E5C, beq(0x529E5C, 0x529EA4)), (0x529EB8, 0x38A0015B)):
    assert word(a) == w, "0x%x: found %08x, not %08x" % (a, word(a), w)
struct.pack_into(">I", d, cavelib.fileoff(d, 0x529E3C), beq(0x529E3C, 0x529EA4))
open(dst, "wb").write(d)
print("PS2 stealth kill while standing: 1 word at 0x529e3c")
