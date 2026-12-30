"""Planes stay until they are as far away as on the PS2 (2026-12-30). Args: IN.ELF OUT.ELF.

CPlane::DoPlaneGenerationAndRemoval (PS3 0x58cd58, PS2 0x31e2c0) makes the planes that fly over the player: the big ones (577 AT400,
592 Andromada) 340 m away, the others 140 m. CCarCtrl::PossiblyRemoveVehicle (PS3 0x1c1078, PS2 0x1c5d80) fades a vehicle out within
about a second (alpha - 8 per frame on the PS2, - 6 on the PS3: not changed) once it is farther from the camera than
    PS2: size * max(range, 120) / 120,  size = 120 * 70 / view angle          (70 instead when the camera looks straight down)
    PS3: size * max(range, 170) / 170,  size = 170 * 0.875 * LOD / view angle (the same 70)
"range" is the vehicle's ExtendedRemovalRange (+0x4ac). The mobile version raised the base from 120 to 170 and with it the ranges of
helicopters and mission vehicles from 180 to 255, but left the two of the planes in the sky as they were: 360 (big ones and the
Hydra) and 150. So a big plane, made at 340 m, may only be 315 m away on foot, 297 with the 16:9 camera and 220 at speed: it fades
as soon as it is made, in full view. On the PS2 it may be 360 m away.
Change: for these two ranges (nobody else uses them, stores at 0x58d9d0 and 0x58d9ec) the PS2's formula with the PS2's numbers.
Everything else on wheels, rotors and water keeps the PS3's distances.

View angle: the PS2's 0x21dfe0 divides 70 by the angle the camera asks for, or takes 1 in two special views. The PS3's camera
(0x329760..0x3297d0) divides by the angle of the wide picture (0x7c964c). Next to it, new code makes the PS2's factor from the angle
that was asked (0x90(r1)) and keeps it in 0xa5fbec (4 unused bytes between two values of the keyboard camera). With the patch
"widescreen" (0x5d0228 is then a jump) the camera asks for 86 to 116 on foot and in vehicles where the PS2 asks for 70 to 100:
max(min(angle, 70), angle - 16)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda a: struct.unpack_from(">I", d, cavelib.fileoff(d, a))[0]
HOOK, DONE, CAM, FACTOR = 0x1c12c8, 0x1c1328, 0x3297d0, 0xa5fbec
# the rest of the size, and what follows sets r3, r4, r5 and f1 to f7 before reading them
SITES = {0x1c12c8: 0xa09f04ac, 0x1c12cc: 0x3c60001c, 0x1c12e4: 0xc0430000, 0x1c12ec: 0xc0630008,
         0x1c12f4: 0xc083000c, 0x1c12fc: 0xc0a40008, 0x1c1300: 0xc0c30010, 0x1c1324: 0xec2100b2,
         0x1c1328: 0xfc1c0800, 0x1c1334: 0x887f03ba, 0x1c1340: 0x809f0014, 0x1c1380: 0x3ca0008a,
         0x58d9d0: 0xb07d04ac, 0x58d9ec: 0xb07d04ac,
         0x329714: 0xc0210090, 0x329768: 0x2c030000, 0x329770: 0x3c6000a5, 0x32977c: 0x4082000c, 0x3297cc: 0xec2100b2,
         0x3297d0: 0xd03e00f0, 0x3297d4: 0xc0230054, 0x3297d8: 0x809b0004, 0x329764: 0x8863e89b, 0x329774: 0x8863e89d}


def D(op, t, a, v):                                     # lwz lfs lhz addi addis cmpwi ...
    return op << 26 | t << 21 | a << 16 | v & 0xffff


def A(t, a, c, b, xo, op=59):                           # float: fmuls 25 (c), fdivs 18, fsubs 20, fnmsubs 30, fsel 23 (op 63)
    return op << 26 | t << 21 | a << 16 | b << 11 | c << 6 | xo << 1


class Asm:
    def __init__(self, at):
        self.at, self.w, self.l, self.fix = at, [], {}, []

    def __call__(self, *ws):
        self.w += ws

    def label(self, n):
        self.l[n] = len(self.w)

    def bc(self, bo, bi, n):
        self.fix.append((len(self.w), n))
        self.w.append(16 << 26 | bo << 21 | bi << 16)

    def b(self, to):
        if isinstance(to, str):
            self.fix.append((len(self.w), to))
            return self.w.append(18 << 26)
        self.w.append(0x48000000 | (to - self.at - 4 * len(self.w)) & 0x3fffffc)

    def blob(self):
        for i, n in self.fix:
            self.w[i] |= 4 * (self.l[n] - i) & 0xfffc
        return struct.pack(">%dI" % len(self.w), *self.w)


LFS, STFS, LBZ, LHZ, LIS, ADDI = 48, 52, 34, 40, 15, 14
VALUES = 360, 150, 70, 16, 120, 45, -0.9, 1


def code(at, consts):
    a = Asm(at)
    k = lambda f, n: D(LFS, f, 5, 4 * VALUES.index(n))
    base = D(LIS, 5, 0, consts + 0x8000 >> 16), D(ADDI, 5, 5, consts)
    # the camera's factor, from 0x3297d0; r3 is still needed there
    a(D(STFS, 1, 30, 0xf0), *base)                      # the stock word: GenerationDistMultiplier, for everything else
    a(k(1, 1), D(LIS, 4, 0, 0xa5))
    a(D(LBZ, 0, 4, -0x1765), D(11, 0, 0, 0)); a.bc(12, 2, "angle")
    a(D(LBZ, 0, 4, -0x1763), D(11, 0, 0, 0)); a.bc(12, 2, "keep")
    a.label("angle")
    a(D(LFS, 2, 1, 0x90), k(3, 70))
    a(D(LIS, 4, 0, 0x5d), D(LHZ, 4, 4, 0x228), D(10, 0, 4, 0x4800)); a.bc(4, 2, "divide")
    a(k(4, 16), A(4, 2, 0, 4, 20))                      # f4 = angle - 16
    a(A(5, 2, 0, 3, 20), A(2, 5, 3, 2, 23, 63))         # f2 = min(angle, 70)
    a(A(5, 4, 0, 2, 20), A(2, 5, 4, 2, 23, 63))         # f2 = max(f2, f4)
    a.label("divide")
    a(A(1, 3, 0, 2, 18))                                # f1 = 70 / f2
    a.label("keep")
    a(D(LIS, 4, 0, FACTOR + 0x8000 >> 16), D(STFS, 1, 4, FACTOR))
    a.b(CAM + 4)
    # the distance, from 0x1c12c8; r3 to r5 and f2 to f9 are free there, f1 = the size so far
    entry = a.at + 4 * len(a.w)
    a(D(LHZ, 4, 31, 0x4ac), *base)                      # the vehicle's range
    a(k(9, 150), D(11, 0, 4, 150)); a.bc(12, 2, "plane")
    a(k(9, 360), D(11, 0, 4, 360)); a.bc(12, 2, "plane")
    a.b(HOOK + 4)                                       # any other vehicle: as it was
    a.label("plane")
    a(k(6, 45), 63 << 26 | 1 << 16 | 6 << 11); a.bc(12, 2, "ratio")        # 45: the small size for one out of sight
    a(D(LIS, 4, 0, FACTOR + 0x8000 >> 16), D(LFS, 1, 4, FACTOR), k(3, 120), A(1, 1, 3, 0, 25))
    a.label("ratio")
    a(D(LIS, 4, 0, 0xa6), D(LFS, 2, 4, 0xa5f3d4 - 0xa60000))               # f2 = the camera's forward z
    a(k(3, -0.9), k(4, 70), A(3, 2, 0, 3, 20), A(1, 3, 1, 4, 23, 63))      # f1 = 70 if it is below -0.9
    a(k(4, 120), A(4, 9, 0, 4, 18), A(1, 1, 4, 0, 25))  # f1 *= range / 120
    a.b(DONE)
    return a.blob(), entry


if __name__ == "__main__":
    for at, w in SITES.items():
        assert word(at) == w, "0x%x: found %08x, not %08x" % (at, word(at), w)
    at = cavelib.cave(d)
    size = len(code(at, at)[0])
    text, entry = code(at, at + size)
    blob = text + struct.pack(">%df" % len(VALUES), *VALUES)
    cavelib.commit(d, at, blob)
    for site, to in (CAM, at), (HOOK, entry):
        struct.pack_into(">I", d, cavelib.fileoff(d, site), 0x48000000 | (to - site) & 0x3fffffc)
    open(dst, "wb").write(d)
    print("ps2planes: %d bytes at 0x%x" % (len(blob), at))
