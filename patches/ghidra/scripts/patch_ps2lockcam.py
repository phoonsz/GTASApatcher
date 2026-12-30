"""The PS2's camera when the aim locks on: it closes in at once (2026-12-30). Args: IN.ELF OUT.ELF.

CCamera::CamControl 0x322f50 (PS2 v1.03 0x214e80) decides whether a new camera slides in (0.4 s) or is there at once ("jump cut").
The mobile version took out the PS2's rules for the aiming camera (mode 53) and left only their empty shell, for the keyboard.
1. Aim, PS2 0x218a6c..0x218d30: from the camera on foot (mode 4), without a jetpack, it slides only when the camera looks within 30 degrees
   of the target (of CJ's own direction without a target) and is not further from CJ than 1.5 * (2 + the camera distance chosen,
   TheCamera + 0xd4, PS3 + 0xd0). Otherwise, and for the cameras 55 and 65 or from any other camera, it cuts.
2. Back to the camera on foot, PS2 0x2190ac..0x219200: with a weapon CJ can run and shoot with, not ducked, it slides only within 30 degrees
   of CJ's direction and with CJ on the ground. Otherwise it cuts, to behind CJ.
PS3: 1 = 0x326820 (r31 = cut), 2 = 0x326bf8 (r29 = cut on the way back).
3. Only with patch_ps2aim.py and patch_widescreen.py: the zoom of the lock-on in 16:9. PCSX2's widescreen patch opens the view on foot from 70 to
   86 degrees and leaves the aiming camera at the game's own angles (70; AK-47 and M4 50, country rifle 35), and the PS2's CDraw::SetFOV only
   stores what it gets: so the picture closes in from 86 to 70 when the aim locks on, with bare hands too. ps2aim shows 70 to 86 as one
   picture and hid that. Now CDraw::SetFOV 0x5d0220 stores the angle as it comes for the aiming cameras (53, 55, 65), and on the way back to
   the camera on foot (4) or behind the car (18) until it is at 86 again (the angle shown before, 0x7c964c, is still below 86). Scopes and
   all other cameras keep ps2aim's rule. The shot stays on the crosshair: patch_ps2aimpoint.py asks SetFOV itself. (On a 4:3 PS2 without
   PCSX2's patch the angle is 70 all the time: there only the camera's place moves.)"""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda a: struct.unpack_from(">I", d, cavelib.fileoff(d, a))[0]
F = lambda v: struct.unpack(">I", struct.pack(">f", v))[0]
NOP, BLR, MFLR, MTLR = 0x60000000, 0x4E800020, 0x7C0802A6, 0x7C0803A6
D = lambda op: lambda t, o, a: op << 26 | t << 21 | a << 16 | o & 0xFFFF
lwz, lhz, lbz, lfs, std, ld, addi, mulli = map(D, (32, 40, 34, 48, 62, 58, 14, 7))
stfs = D(52)
lis = lambda t, v: 15 << 26 | t << 21 | v & 0xFFFF
li = lambda t, v: 14 << 26 | t << 21 | v & 0xFFFF
stdu = lambda t, o, a: 62 << 26 | t << 21 | a << 16 | o & 0xFFFC | 1
mr = lambda t, s: 31 << 26 | s << 21 | t << 16 | s << 11 | 444 << 1
add = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 266 << 1
cmpwi = lambda a, v: 11 << 26 | a << 16 | v & 0xFFFF
fcmpu = lambda a, b: 63 << 26 | a << 16 | b << 11
A = lambda op, x: lambda t, a, b: op << 26 | t << 21 | a << 16 | b << 11 | x << 1
fadds, fsubs = A(59, 21), A(59, 20)
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
fmadds = lambda t, a, c, b: 59 << 26 | t << 21 | a << 16 | b << 11 | c << 6 | 29 << 1
fsqrts = lambda t, b: 59 << 26 | t << 21 | b << 11 | 22 << 1
fneg = lambda t, b: 63 << 26 | t << 21 | b << 11 | 40 << 1
fabs = lambda t, b: 63 << 26 | t << 21 | b << 11 | 264 << 1
BRANCH = dict(b=0x48000000, bl=0x48000001, beq=0x41820000, bne=0x40820000, blt=0x41800000, bge=0x40800000, bgt=0x41810000, ble=0x40810000)
br = lambda op, at, to: BRANCH[op] | (to - at) & (0x3FFFFFC if op in ("b", "bl") else 0xFFFC)
ATAN2, JETPACK = 0x62BFA4, 0x459E50
SETFOV = word(0x5D0220)
zoom = SETFOV != 0x5483063E and word(0x5D0228) == 0x4800002C       # ps2aim and widescreen are in
assert not zoom or SETFOV >> 26 == 18 and not SETFOV & 3, "SetFOV starts with %08x" % SETFOV
FOVCODE = 0x5D0220 + ((SETFOV & 0x3FFFFFC ^ 0x2000000) - 0x2000000)
FRAME = [stdu(1, -0x80, 1), MFLR, std(0, 0x90, 1)]
END = [ld(0, 0x90, 1), addi(1, 0x80, 1), MTLR, BLR]

at = cavelib.cave(d)
PI = struct.unpack(">f", struct.pack(">f", math.pi))[0]
VALUES = [math.pi / 2, math.pi, 2 * math.pi, struct.unpack(">f", struct.pack(">f", PI * 30))[0] / 180, 2.0, 1.5, 86.0]
k = lambda t, n: lfs(t, (at & 0xFFFF) + 4 * n, 11)
base = lis(11, at + 0x8000 >> 16)


def place(to, thing, n):
    """to = address of the thing's position (matrix + 0x30, or thing + 4)"""
    return [lwz(to, 0x14, thing), cmpwi(to, 0), ("beq", "p%d" % n), addi(to, 0x30, to), ("b", "q%d" % n), "p%d:" % n, addi(to, 4, thing), "q%d:" % n]


code = [
    # r3 = 1: the aiming camera cuts, 0: it slides (r25 = TheCamera)
    "aim:", *FRAME, lis(3, 0x7C), lhz(3, -0x3C0C, 3), cmpwi(3, 0x35), ("bne", "cut"),
    lbz(3, 0x57, 25), mulli(3, 0x210, 3), add(3, 3, 25), lhz(3, 0x17E, 3), cmpwi(3, 4), ("bne", "cut"),
    lwz(3, 0x8DC, 25), lwz(3, 0x43C, 3), ("bl", JETPACK), NOP, cmpwi(3, 0), ("bne", "cut"),
    lwz(3, 0x8DC, 25), lwz(4, 0x71C, 3), ("bl", "angle"), base, k(2, 3), fcmpu(1, 2), ("bgt", "cut"),
    lwz(3, 0x8DC, 25), *place(4, 3, 0),
    lfs(1, 0, 4), lfs(4, 0x92C, 25), lfs(2, 4, 4), lfs(5, 0x930, 25), lfs(3, 8, 4), lfs(6, 0x934, 25),
    fsubs(1, 1, 4), fsubs(2, 2, 5), fsubs(3, 3, 6), fmuls(1, 1, 1), fmadds(1, 2, 2, 1), fmadds(1, 3, 3, 1), fsqrts(1, 1),
    k(2, 4), lfs(3, 0xD0, 25), fadds(2, 2, 3), k(3, 5), fmuls(2, 3, 2), fcmpu(1, 2), ("bgt", "cut"),
    "slide:", li(3, 0), ("b", "end"),
    # the same for the way back to the camera on foot
    "back:", *FRAME, lwz(3, 0x8DC, 25), li(4, 0), ("bl", "angle"), base, k(2, 3), fcmpu(1, 2), ("bgt", "cut"),
    lwz(3, 0x8DC, 25), lwz(3, 0x480, 3), cmpwi(3, 0), ("blt", "slide"),
    "cut:", li(3, 1), "end:", *END,
    # f1 = angle between the camera's direction and the one from ped r3 to r4 (r4 = 0: the ped's own)
    "angle:", *FRAME, cmpwi(4, 0), ("beq", "own"), *place(6, 4, 1), *place(7, 3, 2),
    lfs(1, 0, 6), lfs(0, 0, 7), fsubs(1, 1, 0), fneg(1, 1), lfs(2, 4, 6), lfs(0, 4, 7), fsubs(2, 2, 0), ("b", "atan"),
    "own:", lwz(6, 0x14, 3), cmpwi(6, 0), ("beq", "heading"), lfs(1, 0x10, 6), fneg(1, 1), lfs(2, 0x14, 6),
    "atan:", ("bl", ATAN2), NOP, ("b", "turn"), "heading:", lfs(1, 0x10, 3),
    "turn:", base, k(0, 0), fsubs(1, 1, 0), lbz(5, 0x57, 25), mulli(5, 0x210, 5), add(5, 5, 25), lfs(2, 0x204, 5), k(3, 1), k(4, 2),
    fadds(0, 2, 3), fcmpu(1, 0), ("ble", "notover"), fsubs(1, 1, 4), ("b", "near"),
    "notover:", fsubs(0, 2, 3), fcmpu(1, 0), ("bge", "near"), fadds(1, 1, 4),
    "near:", fsubs(1, 1, 2), fabs(1, 1), *END,
    # CDraw::SetFOV(f1 angle, r4 bars): the aiming cameras' angle as it comes, else ps2aim's code
    "fov:", lis(3, 0xA6), addi(3, -0x1540, 3), lbz(5, 0x57, 3), mulli(5, 0x210, 5), add(5, 5, 3), lhz(5, 0x17E, 5), lis(3, 0x7D),
    cmpwi(5, 0x35), ("beq", "raw"), cmpwi(5, 0x37), ("beq", "raw"), cmpwi(5, 0x41), ("beq", "raw"),
    cmpwi(5, 4), ("beq", "return"), cmpwi(5, 0x12), ("bne", "other"),
    "return:", base, k(3, 6), lfs(2, -0x69B4, 3), fcmpu(2, 3), ("bge", "other"),
    "raw:", stfs(1, -0x69B4, 3), BLR, "other:", ("b", FOVCODE)]
lab, n = {}, len(VALUES)
for c in code:
    if isinstance(c, str):
        lab[c[:-1]] = at + 4 * n
    else:
        n += 1
words = [F(v) for v in VALUES]
for c in code:
    if not isinstance(c, str):
        words.append(br(c[0], at + 4 * len(words), lab.get(c[1], c[1])) if isinstance(c, tuple) else c)
blob = struct.pack(">%dI" % len(words), *words)


def put(a, old, new):
    for i, (o, w) in enumerate(zip(old, new)):
        assert word(a + 4 * i) == o, "0x%x: found %08x, not %08x" % (a + 4 * i, word(a + 4 * i), o)
        struct.pack_into(">I", d, cavelib.fileoff(d, a + 4 * i), w)


assert word(0x3267E8) == cmpwi(4, 0x35) and word(0x32681C) == br("beq", 0x32681C, 0x32690C) and word(0x326908) == 0x62FF0000, "CamControl differs"
put(0x326820, [0x807908DC, 0x62FB0000, br("bl", 0x326828, 0x6800AC), NOP, 0x2C030000],
    [br("bl", 0x326820, lab["aim"]), cmpwi(3, 0), br("beq", 0x326828, 0x32690C), 0x635F0000, br("b", 0x326830, 0x32690C)])   # ori r31, r26, 0
put(0x326BF8, [0x60830000, br("bl", 0x326BFC, 0x67CAF4), NOP, br("bl", 0x326C04, 0xDDF20), NOP],
    [br("bl", 0x326BF8, lab["back"]), cmpwi(3, 0), br("beq", 0x326C00, 0x326C18), 0x635D0000, br("b", 0x326C08, 0x326C18)])  # ori r29, r26, 0
if zoom:
    put(0x5D0220, [SETFOV], [br("b", 0x5D0220, lab["fov"])])
cavelib.commit(d, at, blob)
open(dst, "wb").write(d)
print("PS2 lock-on camera%s: %d bytes at %x" % (", zoom of the lock-on" if zoom else "", len(blob), at))
