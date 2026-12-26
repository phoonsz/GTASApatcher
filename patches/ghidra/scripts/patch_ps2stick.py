"""PS2 analogue sticks: walking, camera, bicycle (2.0.0 2026-12-23). Args: IN.ELF OUT.ELF. In place, no code cave.

1. Reading the sticks. PS2 (CPad update 0x247980, 0x2482b8 and 0x2487b8), each axis of both sticks, v = raw - 128:
     -42 <= v <= 42 -> 0, else (v -/+ 42) * 127 / 85, whole number: starts at 0 and reaches 127 / -128.
   PS3 (pad poll 0x165b0, loop 0x16900): only zeroes |v| < 32, so an axis jumps from 0 to 32. A diagonal enters at once and
   a light push already makes CJ run. Now the PS2 rule for the 4 stick axes; L2 / R2 (entries 4 and 5) keep theirs.
   CHID::IsPressed 0xdfd38 calls an axis pressed above 0.1 (0xdfd2c): now above 0, so the first 12 steps are not lost.
2. CPad::GetSteeringLeftRight / UpDown (0x34a378, 0x34a6a8): the mobile curve (tweak sliders 35 / 70) goes; PS2 0x248ea0 and
   0x248f40 return the stick itself.
3. Walking, CTaskSimplePlayerOnFoot::PlayerControlZelda 0x52c138 (PS2 0x4670e0): the speed goes up by 0.07 * step and comes
   down at once on the PS2; the PS3 also limits the way down.
4. Camera. PS2: offset = 0.007^2 * |s| * s * (0.0714286 across, 0.0428571 up) * FOV / 80, then the camera's own smoothing.
   This version uses a straight line with a pad, and on foot turns the camera with no smoothing at all.
     on foot 0x30d440 (PS2 0x207ed0): the pad block is skipped; the PS2 formula before it is still there, its factors
       -2.6 / 1.95 are -1 / 1 again
     cars 0x30f5d0 (PS2 0x209c90), aiming 0x3144a0.. (PS2 0x204ce0): PS2 formula in place of the pad block
     first person 0x316140.. (PS2 0x20c630) and rocket launcher (PS2 0x20de80): 0.0571429 * |s|s / 100^2 across,
       0.0714286 * |s|s / 150^2 up
   The menu's sensitivity stays: factor slider / 100 + 0.3 -> + 0.5, so the default 50 is exactly the PS2.
5. CBmx::ProcessControl: sprint boost constant 0.3 (PS2 0x3dc0f8) instead of 0.25 (float 0x575bc4), so tapping reaches the
   PS2's top speed. The rest of the formula and the sprint counter are the same in both games.
6. Radar range, which follows the speed (PS2 0x267c10, PS3 0x3ab4c0): 160 up to speed 0.3, + 190 to 350 at 0.9 (PS3 180 + 170);
   planes 320 + 30 (PS3 340 + 10); on foot 160, or 160 - zoom (PS3 180).
7. Bicycles roll freely (2.1.0, owner 2026-12-25, "the BMX does not reach its top speed and the radar jumps with each tap").
   CVehicle::ProcessBikeWheel, no throttle (PS2 0x169c38, PS3 0x5b0474): a bicycle is only slowed (0.5) while the wheel's speed
   term is within -0.05..0.05; faster than that the PS2 slows it by nothing (0x169c50, 0x169c60 -> 0x169d64). The mobile code
   falls into the next case, the engine brake of a motorbike (0.6), so the bicycle braked between two taps of Cross. It also asks
   for the accelerate button inside that range; the PS2 does not. Both wheels of bikes: no throttle = gas < 0.01 with its sign.
Not ported: in a car the PS2 also tilts the camera when the LEFT stick is pushed all the way up or down (0x20b008)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
get = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
F = lambda x: struct.unpack(">I", struct.pack(">f", x))[0]
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | (i & 0xFFFF)
lis = lambda t, v: D(15, t, 0, v)
lwz = lambda t, a, i: D(32, t, a, i)
lfs = lambda t, a, i: D(48, t, a, i)
lfd = lambda t, a, i: D(50, t, a, i)
std = lambda t, a, i: D(62, t, a, i)
A = lambda op, xo, t, a, b, c: op << 26 | t << 21 | a << 16 | b << 11 | c << 6 | xo << 1
fdivs = lambda t, a, b: A(59, 18, t, a, b, 0)
fsubs = lambda t, a, b: A(59, 20, t, a, b, 0)
fadds = lambda t, a, b: A(59, 21, t, a, b, 0)
fmuls = lambda t, a, c: A(59, 25, t, a, 0, c)
fmadds = lambda t, a, c, b: A(59, 29, t, a, b, c)        # t = a * c + b
fsel = lambda t, a, c, b: A(63, 23, t, a, b, c)          # t = a >= 0 ? c : b
X = lambda xo, t, b: 63 << 26 | t << 21 | b << 11 | xo << 1
frsp, fneg, fmr, fabs_ = (lambda t, b, xo=x: X(xo, t, b) for x in (12, 40, 72, 264))
fctidz, fcfid = lambda t, b: X(815, t, b), lambda t, b: X(846, t, b)
extsw = lambda t, s: 31 << 26 | s << 21 | t << 16 | 986 << 1
cmpwi = lambda a, v: 11 << 26 | a << 16 | (v & 0xFFFF)
fcmpu = lambda a, b: 63 << 26 | a << 16 | b << 11
B = lambda at, to: 18 << 26 | ((to - at) & 0x3FFFFFC)
BGE = lambda at, to: 16 << 26 | 4 << 21 | ((to - at) & 0xFFFC)
BLE = lambda at, to: 16 << 26 | 4 << 21 | 1 << 16 | ((to - at) & 0xFFFC)
NOP = 0x60000000
TS = 0x7E1C                                               # CTimer::ms_fTimeStep, from 0xa70000


def put(va, words, end=None):
    if end is not None:
        assert len(words) <= (end - va) // 4, "%#x: %d words" % (va, len(words))
        words = words + [NOP] * ((end - va) // 4 - len(words))
    for i, w in enumerate(words):
        struct.pack_into(">I", d, cavelib.fileoff(d, va + 4 * i), w)


def one(va, old, new):
    assert get(va) == old, "%#x is %08x, not the stock word" % (va, get(va))
    put(va, [new])


def block(va, end, first, last, code, consts):
    """Code + a jump to end + constants, over a stock block checked by its first and last words."""
    assert (get(va), get(end - 4)) == (first, last), "%#x: %08x %08x" % (va, get(va), get(end - 4))
    at = va + 4 * (len(code(lambda i: 0)) + 1)
    c = lambda i: at + 4 * i - 0x310000                   # offset of constant i from lis 0x31
    body = code(c)
    put(va, body + [B(va + 4 * len(body), end)] + [F(x) for x in consts], end)


KX, KY = 0.007 * 0.007 * 0.0714286, 0.007 * 0.007 * 0.0428571                             # third person
PX, PY = 0.0571429 / 100 / 100, 0.0714286 / 150 / 150                                    # first person

# 4. on foot: joypad goes to the shared "Beta += BetaSpeed * step"; the rest of its block is free for the stick reading
assert get(0x30E85C) == 0x40820120 and get(0x30E94C) == B(0x30E94C, 0x30E9B4)
FREE, FREE_END = 0x30E864, 0x30E950
one(0x30E860, 0x63C30000, B(0x30E860, 0x30E950))
one(0x30D3D8, F(-2.6), F(-1.0))
one(0x30D3DC, F(1.95), F(1.0))
one(0x34F050, F(0.3), F(0.5))
one(0x34F348, F(0.3), F(0.5))

# 1. sticks, hook after the loop's load: f3 = v / 128, r3 pad, r4 offset, r5 = r4, r27 entry; f1, f2, r25 belong to the loop
HOOK, NEXT = 0x16908, 0x1691C
assert [get(a) for a in (0x16900, 0x16904, HOOK, 0x1690C, NEXT)] == [0x78850020, 0x7C651C2E, 0xFC831000, 0xFC030800, 0x337B0001]
STFSX = 31 << 26 | 3 << 21 | 5 << 16 | 3 << 11 | 663 << 1                                 # stfsx f3, r5, r3
AT = lambda i: FREE + 4 * i
K = lambda i: AT(27 + i) - 0x310000
put(FREE, [
    cmpwi(27, 4), BGE(AT(1), AT(25)), lis(5, 0x31),
    lfs(4, 5, K(0)), fmuls(3, 3, 4), lfs(6, 5, K(1)), fabs_(5, 3), fcmpu(5, 6), BLE(AT(8), AT(20)),   # k = raw - 128
    fneg(5, 6), fsel(6, 3, 6, 5), fsubs(3, 3, 6), lfs(5, 5, K(2)), fmuls(3, 3, 5), lfs(5, 5, K(3)), fdivs(3, 3, 5),
    fctidz(3, 3), fcfid(3, 3), fdivs(3, 3, 4), B(AT(19), AT(22)),
    lfs(3, 5, K(4)), B(AT(21), AT(22)),                                                    # 20: inside the dead zone
    0x78850020, STFSX, B(AT(24), NEXT),                                                    # 22: store
    get(HOOK), B(AT(26), HOOK + 4)]                                                        # 25: L2 / R2 as before
    + [F(x) for x in (128.0, 42.0, 127.0, 85.0, 0.0)], FREE_END)
put(HOOK, [B(HOOK, FREE)])

# 4. cars: f31 = across, r3 = up, r26 camera -> f25, f31 (both without the step: it is applied after the smoothing), f28 = 1
block(0x310744, 0x3107E4, 0x7C6307B4, 0xEFFF0172, lambda c: [
    extsw(3, 3), std(3, 1, 0x18), lfd(1, 1, 0x18), fcfid(1, 1), frsp(1, 1),
    lis(5, 0x31), lfs(5, 26, 0x8C), lfs(2, 5, c(0)), lfs(3, 5, c(1)),
    fabs_(4, 31), fmuls(4, 4, 31), fmuls(4, 4, 2), fmuls(4, 4, 5), fneg(25, 4),
    fabs_(4, 1), fmuls(4, 4, 1), fmuls(4, 4, 3), fmuls(31, 4, 5), lfs(28, 5, c(2))],
    [KX / 80, KY / 80, 1.0])

# 4. aiming: f23 = across, f27 = up, r28 camera -> f30, f31 (with the step)
block(0x3155C8, 0x31565C, 0x3C60007E, 0xEFE107F2, lambda c: [
    lis(4, 0x31), lis(3, 0xA7), lfs(1, 4, c(0)), lfs(2, 4, c(1)), lfs(6, 28, 0x8C), lfs(7, 3, TS), fmuls(6, 6, 7),
    fabs_(3, 23), fmuls(3, 3, 23), fmuls(3, 3, 1), fmuls(30, 3, 6), fneg(30, 30),
    fabs_(3, 27), fmuls(3, 3, 27), fmuls(3, 3, 2), fmuls(31, 3, 6)],
    [KX / 80, KY / 80])

# 4. first person: f27 = across, f26 = up, r27 camera -> f6 * f7 * f2 * f1 and f4 * f5 * f3 * f1
assert get(0x31608C) == F(0.3) and get(0x3160A8) == F(0.5) and get(0x3161D4) == 0x38636080
one(0x3161E4, lfs(28, 3, 0x0C), lfs(28, 3, 0x28))         # f28: the slider's base; f23 (camera distance) keeps 0.3
one(0x3161F8, fmr(23, 28), lfs(23, 3, 0x0C))
block(0x316A38, 0x316AB8, 0x809E0328, 0xFC802018, lambda c: [
    lis(4, 0x31), lis(3, 0xA7), lfs(6, 4, c(0)), lfs(4, 4, c(1)), lfs(2, 27, 0x8C), fmr(3, 2), lfs(1, 3, TS),
    fmr(7, 27), fmr(5, 26), fabs_(8, 27), fmuls(6, 6, 8), fabs_(8, 26), fmuls(4, 4, 8)],
    [PX / 80, PY / 80])
CPX, CPY = 0x316A38 + 4 * 14, 0x316A38 + 4 * 15                                            # its two constants
assert get(CPX) == F(PX / 80) and get(CPY) == F(PY / 80)

# 4. rocket launcher: f31 = across, f30 = up, f1 = FOV, r4 settings -> f31, f1; pool 0x317b48: +0x18 = 0.01
ROC, ROC_END = 0x317E58, 0x317ED8
assert (get(ROC), get(ROC_END - 4), get(ROC_END)) == (0x80A40328, 0xEC210172, 0x48000108) and get(0x317B60) == F(0.01)
put(ROC, [
    lwz(5, 4, 0x328), lwz(4, 4, 0x348), lis(3, 0x31), extsw(5, 5), extsw(4, 4),
    std(5, 1, 0x18), lfd(5, 1, 0x18), std(4, 1, 0x18), lfd(8, 1, 0x18), fcfid(5, 5), fcfid(8, 8), frsp(5, 5), frsp(8, 8),
    lfs(2, 3, 0x7B60), lfs(4, 3, 0x60A8), fmadds(5, 5, 2, 4), fmadds(8, 8, 2, 4), fmuls(31, 31, 5), fmuls(30, 30, 8),
    lis(4, 0xA7), lfs(5, 4, TS), fmuls(1, 1, 5), lfs(2, 3, CPX - 0x310000), lfs(4, 3, CPY - 0x310000),
    fabs_(3, 31), fmuls(3, 3, 31), fmuls(3, 3, 2), fmuls(31, 3, 1),
    fabs_(3, 30), fmuls(3, 3, 30), fmuls(3, 3, 4), fmuls(1, 3, 1)], ROC_END)

one(0xDFD2C, F(0.1), 0)

# 2. steering without the mobile curve: f1 = stick, f6 = tilt
one(0x34A584, 0xEC2130BA, fadds(1, 1, 6))
one(0x34A7D0, 0xEC2130BA, fadds(1, 1, 6))

# 3. walking: less stick, less speed at once
one(0x52C318, 0xFC601050, B(0x52C318, 0x52C340))
assert get(0x52C340) == 0xD3E50014

# 5, 6. bicycle boost and radar range
for va, old, new in ((0x575BC4, F(0.25), F(0.3)), (0x3AB49C, F(340.0), F(320.0)), (0x3AB4A0, F(10.0), F(30.0)),
                     (0x3AB4B0, F(180.0), F(160.0)), (0x3AB4B4, F(170.0), F(190.0)), (0x3AB67C, 0x206300B4, 0x206300A0)):
    one(va, old, new)
# 7. bicycles without throttle: no motorbike engine brake
BEQ1 = lambda at, to: 16 << 26 | 12 << 21 | 6 << 16 | ((to - at) & 0xFFFC)
one(0x5B0498, BEQ1(0x5B0498, 0x5B0508), BEQ1(0x5B0498, 0x5B05A4))
one(0x5B04B0, BEQ1(0x5B04B0, 0x5B0508), BEQ1(0x5B04B0, 0x5B05A4))
one(0x5B04B4, lwz(3, 29, 0x460), B(0x5B04B4, 0x5B04DC))
one(0x5B0458, fabs_(1, 1), NOP)                          # gas < 0.01 with its sign, as PS2 0x169bcc
open(dst, "wb").write(d)
print("ps2stick: PS2 dead zone and range, walking speed drops at once, PS2 camera formula on foot, in cars and aiming; "
      "bicycle boost 0.3 and no engine brake, radar 160..350")
