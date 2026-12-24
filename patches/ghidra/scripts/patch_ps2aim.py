"""PS2 crosshair sizes and weapon zoom for the PS3 EBOOT (1.1.0 2026-12-23). Args: IN.ELF OUT.ELF (no options).
Every number is the one the PS2 v1.03 code uses; the PS2 draws on 640 x 448, shown on a 4:3 screen, so with H = screen
height a PS2 x distance is px * H / 480 and a PS2 y distance is px * H / 448 (same shape as on a 4:3 television).

1. CHud::DrawCrossHairs 0x3a1c50 (PS2 0x2aa7f0), half sizes in PS2 pixels:
     sniper scope 210 x 210 (PS3 0.4 H), camera 256 x 192 (PS3 0.275 H), rocket launchers / Hydra / Hunter 24 x 24 at
     20, 20 from the middle (PS3 0.04 H at 20/640 W, 20/448 H); gun crosshair 64 x spread and M16 64 (PS3 the same height
     but as wide as high); the smallest gun crosshair's dot is 1 pixel each way (PS3 one screen pixel).
   The PS3 keeps one half size (f29); the y one goes to the free frame slot 0xd0(r1).
2. Zoom. CDraw::SetFOV 0x5d0220 adds (aspect - 4/3) * 24.75 degrees (11 at 16:9) to every view angle: fine for the normal
   70, but the sniper's closest 15 became 26 and the camera's 3 became 14. Below 70 the angle now gives the PS2
   magnification: tan(F/2) = tan(f/2) * tan(N/2) / tan(35), N = the normal view (81 at 16:9). 70 and more, 4:3 and
   cutscenes with bars are unchanged.
   With patch_widescreen.py (runs before; its SetFOV adds nothing and it asks for 86 on foot and in cars itself): N = the
   70 of a 4:3 screen at this aspect, tan(N/2) = tan(35) * aspect * 3/4 (86.1 at 16:9), used up to 70; between 70 and 86 the
   result stays at N, above it the angle passes as it comes. So aiming keeps the height of the PS2 picture too.
3. Sniper: closest zoom 15 degrees (PS2 0x20c630) instead of 12 (float 0x3160b4).
4. Over-the-shoulder aim: a camera reset sets the view angle at once for the country rifle too (PS2 0x204e9c)."""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
F = lambda x: struct.unpack(">I", struct.pack(">f", x))[0]


def put(va, new, old):
    o = cavelib.fileoff(d, va)
    have, = struct.unpack_from(">I", d, o)
    assert have == old, "%x: %08x, expected %08x" % (va, have, old)
    struct.pack_into(">I", d, o, new)


D = lambda op, t, a, imm: op << 26 | t << 21 | a << 16 | (imm & 0xFFFF)
lfs, stfs = (lambda t, o, a: D(48, t, a, o)), (lambda t, o, a: D(52, t, a, o))
A3 = lambda x5: lambda t, a, c, b=0: 59 << 26 | t << 21 | a << 16 | b << 11 | c << 6 | x5 << 1
fmuls, fmadds, fmsubs = A3(25), A3(29), A3(28)                    # fmadds(t, a, c, b) = a * c + b
fadds = lambda t, a, b: 59 << 26 | t << 21 | a << 16 | b << 11 | 21 << 1
fsubs = lambda t, a, b: 59 << 26 | t << 21 | a << 16 | b << 11 | 20 << 1
fdivs = lambda t, a, b: 59 << 26 | t << 21 | a << 16 | b << 11 | 18 << 1
fsqrts = lambda t, b: 59 << 26 | t << 21 | b << 11 | 22 << 1
fmr = lambda t, b: 63 << 26 | t << 21 | b << 11 | 72 << 1
frsp = lambda t, b: 63 << 26 | t << 21 | b << 11 | 12 << 1
fcmpu = lambda a, b: 63 << 26 | a << 16 | b << 11
cmpwi = lambda a, v: 11 << 26 | a << 16 | (v & 0xFFFF)
b = lambda frm, to, link=0: 18 << 26 | ((to - frm) & 0x03FFFFFC) | link
NOP, BLR = 0x60000000, 0x4E800020
BEQ, BNE, BGE = (12, 2), (4, 2), (4, 0)

at = cavelib.cave(d)
ATAN = [(-1) ** k / (2 * k + 1) for k in range(10)]               # atan y / y in y^2, y <= 0.42
VAL = dict(y_x=480 / 448, x_y=448 / 480, cam_y=192 / 448, p480=1 / 480, p448=1 / 448, a43=4 / 3, wide=11 * 2.25, f70=70.0,
           half=math.pi / 360, tq=0.75, cot35=1 / math.tan(math.radians(35)), one=1.0, out=4 * 180 / math.pi)
code, K = [], {}
for n, x in VAL.items():
    K[n] = 4 * len(code); code.append(F(x))
K["atan"] = 4 * len(code)
code += [F(x) for x in ATAN]
KH, KL = (at + 0x8000) >> 16 & 0xFFFF, at & 0xFFFF
lab, fix = {}, []
e = lambda *ws: code.extend(ws)
here = lambda: at + 4 * len(code)
base = lambda r=11: e(D(15, r, 0, KH), D(14, r, r, KL))
k = lambda t, n: e(lfs(t, K[n], 11))


def L(n):
    lab[n] = len(code)


def bc(cond, n):
    fix.append((len(code), cond, n)); code.append(0)


def go(to):
    e(b(here(), to))


Y = 0xD0                                                          # y half size in DrawCrossHairs' frame
# ---- 1. crosshairs: f31 = 0.5, f27 / f28 = W / H (gun crosshair: f29 / f30 = W / H, f26 / f27 = aim point) ----
L("dot"); base(); k(5, "p480"); k(1, "p448")
e(fmuls(5, 30, 5), fmuls(1, 30, 1), fmsubs(2, 29, 26, 5), fmsubs(3, 30, 27, 1), fmadds(4, 29, 26, 5)); go(0x3A2020)
L("gun"); base(); k(4, "x_y")                                     # f28 = height, f4 = width
e(fmuls(1, 28, 31), fmuls(4, 28, 4), fmuls(5, 4, 31), fmadds(2, 29, 26, 5), fmadds(3, 30, 27, 1), fsubs(31, 2, 4),
  fsubs(30, 3, 28), fadds(29, 31, 5), fadds(27, 30, 1), fadds(26, 31, 4)); go(0x3A20C4)
L("m16"); base(); k(4, "x_y")
e(fmuls(1, 30, 31), fmuls(4, 30, 4), fmuls(5, 4, 31), fmsubs(29, 27, 31, 5), fmsubs(31, 28, 31, 1), fadds(28, 29, 5),
  fadds(27, 31, 1), fadds(26, 29, 4)); go(0x3A2254)
L("scope"); base()                                                # f25 = H, f1 = x half size / H, r29 weapon, r6 script
e(fmuls(29, 25, 1)); k(1, "y_x"); e(fmuls(1, 29, 1), cmpwi(29, 0x2B)); bc(BEQ, "cam")
e(cmpwi(6, 2)); bc(BNE, "sc_go")
L("cam"); k(1, "cam_y"); e(fmuls(1, 25, 1))
L("sc_go"); e(stfs(1, Y, 1)); go(0x3A23EC)
L("rocket"); base(); e(fmuls(26, 1, 26)); k(1, "y_x"); e(fmuls(1, 29, 1), stfs(1, Y, 1)); go(0x3A2508)
L("bar_t"); e(lfs(24, Y, 1), fmsubs(24, 28, 31, 24)); go(0x3A2520)
L("bar_b"); e(lfs(22, Y, 1), fmadds(22, 28, 31, 22)); go(0x3A258C)
L("quad"); e(lfs(1, Y, 1), fmuls(1, 1, 31), stfs(1, Y, 1), fmuls(29, 29, 31)); go(0x3A26B0)
L("quad_b"); e(lfs(2, Y, 1), fmadds(2, 28, 31, 2)); go(0x3A2770)

# ---- 2. SetFOV(f1 angle, r4 bars) ----
TANF, ASPECT, FOV = 0x62D690, (0xBB, 0x319C), (0x7D, -0x69B4)
L("fov"); e(21 << 26 | 4 << 21 | 3 << 16 | 24 << 6 | 31 << 1, cmpwi(3, 0)); bc(BNE, "store")     # clrlwi r3,r4,24
WIDE = struct.unpack_from(">I", d, cavelib.fileoff(d, 0x5D0228))[0]
assert WIDE in (0x4082002C, 0x4800002C), "SetFOV is not the stock one nor patch_widescreen's: %08x" % WIDE
WIDE = WIDE == 0x4800002C
fsel = lambda t, a, c, b: 63 << 26 | t << 21 | a << 16 | b << 11 | c << 6 | 23 << 1     # t = a >= 0 ? c : b
FRAME = (D(62, 1, 1, -0x90) | 1, 0x7C0802A6, D(62, 0, 1, 0xA0), D(54, 30, 1, 0x80), D(54, 31, 1, 0x88))
base(); e(D(15, 3, 0, ASPECT[0]), lfs(2, ASPECT[1], 3))
if WIDE:
    e(*FRAME); k(3, "tq"); k(5, "f70"); k(4, "half")
    e(fmr(31, 1), fmuls(30, 2, 3), fsubs(2, 1, 5), fsel(1, 2, 5, 1), fmuls(1, 1, 4)); e(b(here(), TANF, 1))
    base(); k(3, "one"); e(fmuls(1, 1, 30))
else:
    k(3, "a43"); k(4, "wide"); k(5, "f70")
    e(fsubs(2, 2, 3), fcmpu(1, 5), fmuls(2, 2, 4)); bc(BGE, "plain")
    e(*FRAME)
    e(fmr(31, 1), fadds(1, 5, 2)); k(3, "half"); e(fmuls(1, 1, 3), b(here() + 4, TANF, 1))
    e(fmr(30, 1)); base(); k(3, "half"); e(fmuls(1, 31, 3)); e(b(here(), TANF, 1))
    base(); k(2, "cot35"); k(3, "one")
    e(fmuls(1, 1, 30), fmuls(1, 1, 2))
e(fmadds(2, 1, 1, 3), fsqrts(2, 2), fadds(2, 2, 3), fdivs(1, 1, 2))                       # y = x / (1 + sqrt(1 + x^2))
e(fmuls(2, 1, 1), lfs(3, K["atan"] + 4 * (len(ATAN) - 1), 11))
for i in range(len(ATAN) - 2, -1, -1):
    e(lfs(4, K["atan"] + 4 * i, 11), fmadds(3, 3, 2, 4))
k(4, "out"); e(fmuls(1, 1, 3), fmuls(1, 1, 4))                     # 2 * (2 atan y) in degrees
if WIDE:
    e(fsubs(2, 1, 31), fsel(1, 2, 1, 31))                          # not less than what was asked
e(D(58, 0, 1, 0xA0), 0x7C0803A6, D(50, 30, 1, 0x80), D(50, 31, 1, 0x88), D(14, 1, 1, 0x90))
fix.append((len(code), (20, 0), "store")); code.append(0)
L("plain"); e(fadds(1, 1, 2))
L("store"); e(D(15, 3, 0, FOV[0]), stfs(1, FOV[1], 3), BLR)

for i, (bo, bi), n in fix:
    code[i] = 16 << 26 | bo << 21 | bi << 16 | (4 * (lab[n] - i) & 0xFFFC)
blob = struct.pack(">%dI" % len(code), *code)
cavelib.commit(d, at, blob)
for va, n, old in ((0x3A2014, "dot", fmsubs(2, 29, 26, 1)), (0x3A20A8, "gun", fmuls(1, 28, 31)),
                   (0x3A2240, "m16", fmuls(1, 30, 31)), (0x3A23E8, "scope", fmuls(29, 25, 1)),
                   (0x3A2504, "rocket", fmuls(26, 1, 26)), (0x3A251C, "bar_t", fmsubs(24, 28, 31, 29)),
                   (0x3A2588, "bar_b", fmadds(22, 28, 31, 29)), (0x3A26AC, "quad", fmuls(29, 29, 31)),
                   (0x3A276C, "quad_b", fmadds(2, 28, 31, 29)), (0x5D0220, "fov", 0x5483063E)):
    put(va, b(va, at + 4 * lab[n]), old)
put(0x3A20F0, NOP, fadds(26, 31, 28))                              # done in "gun" / "m16"
put(0x3A2280, NOP, fadds(26, 29, 30))
put(0x3A26D8, fmsubs(3, 28, 31, 1), fmsubs(3, 28, 31, 29))
for va in (0x3A26EC, 0x3A2748, 0x3A2798, 0x3A27E0):
    put(va, lfs(5, Y, 1), fmr(5, 29))
put(0x3A24F0, frsp(1, 4), frsp(1, 1))                              # rocket x offset from H, not W
for va, new, old in ((0x3A1C2C, 256 / 480, 0.275), (0x3A1C30, 210 / 480, 0.4), (0x3A1C34, 24 / 480, 0.04),
                     (0x3A1C38, 1 / 480, 1 / 640), (0x3160B4, 15.0, 12.0)):
    put(va, F(new), F(old))
put(0x3147B0, NOP, 0x419A000C)

open(dst, "wb").write(d)
print("PS2 crosshairs and zoom%s: %d bytes at %x" % (" (with widescreen)" if WIDE else "", len(blob), at))
