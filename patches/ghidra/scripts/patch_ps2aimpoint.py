"""Shots go where the gun crosshair points (2026-12-25). Args: IN.ELF OUT.ELF.

The crosshair stands at 0.53 x width, 0.4 x height (0xa5f9f8, 0xa5f9fc; PS2 0x66b61c, 0x66b620). Three functions turn that place into a
direction with tan(view angle / 2): CCamera::Find3rdPersonCamTargetVector 0x31ea70 (the shot), the aiming camera 0x314560 (where
a locked target stands) and Find3rdPersonQuickAimPitch 0x314138. They take the angle the camera asks for (camera + 0x1fc).
On the PS2 that is the angle of the picture. Here CDraw::SetFOV 0x5d0220 makes the picture's angle wider on a 16:9 screen: 70 becomes
81, or 86 with patch_widescreen.py and patch_ps2aim.py. So the shot landed between the crosshair and the middle of the screen: at
86, 0.75 of the way, 18 of 720 lines too low.
Change: the five calls of tan (0x62d690) in these functions first send the angle through SetFOV itself, whatever patches it has, and
put the picture's own angle (0x7c964c) back."""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

SETFOV, TANF, FOV = 0x5D0220, 0x62D690, 0x7C964C
CALLS = (0x31EB24, 0x31EB44, 0x314AF8, 0x314B24, 0x3141AC)
src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
F = lambda x: struct.unpack(">I", struct.pack(">f", x))[0]
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
bl = lambda va, to: 18 << 26 | (to - va) & 0x3FFFFFC | 1
hi, lo = (lambda a: (a + 0x8000) >> 16), (lambda a: a & 0xFFFF)
lfs, stfs, lis = (lambda t, o, a: D(48, t, a, o)), (lambda t, o, a: D(52, t, a, o)), (lambda t, v: D(15, t, 0, v))
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1

at = cavelib.cave(d)
code = [F(360 / math.pi), F(math.pi / 360)]                       # half an angle in radians <-> the angle in degrees
start = at + 8
here = lambda: at + 4 * len(code)
code += [D(62, 1, 1, -0x90) | 1, 0x7C0802A6, D(62, 0, 1, 0xA0), D(54, 31, 1, 0x80),   # stdu r1, mflr, std r0, stfd f31
         lis(3, hi(FOV)), lfs(31, lo(FOV), 3), lis(3, hi(at)), lfs(2, lo(at), 3), fmuls(1, 1, 2), D(14, 4, 0, 0)]
code.append(bl(here(), SETFOV))
code += [0x60000000, lis(3, hi(FOV)), lfs(1, lo(FOV), 3), stfs(31, lo(FOV), 3), lis(3, hi(at + 4)), lfs(2, lo(at + 4), 3), fmuls(1, 1, 2)]
code.append(bl(here(), TANF))
code += [0x60000000, D(50, 31, 1, 0x80), D(58, 0, 1, 0xA0), 0x7C0803A6, D(14, 1, 1, 0x90), 0x4E800020]
cavelib.commit(d, at, struct.pack(">%dI" % len(code), *code))
for va in CALLS:
    o = cavelib.fileoff(d, va)
    assert struct.unpack_from(">I", d, o)[0] == bl(va, TANF), "no call of tan at %x" % va
    struct.pack_into(">I", d, o, bl(va, start))
open(dst, "wb").write(d)
print("ps2aimpoint: %d bytes at %#x" % (4 * len(code), at))
