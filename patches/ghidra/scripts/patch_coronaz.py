"""The sun, lamp and headlight coronas as the PS2 draws them. Input is never changed. Args: IN.ELF OUT.ELF

Compared with the PS2 program, v1.03 (SLUS_209.46): CCoronas::Render 0x297040, the sprite's VU1 program 0x5cb2c0 / 0x5cb870, CRegisteredCorona::
Update 0x2969b0, CCoronas::Update 0x296ed0, DoSunAndMoon 0x299c30, RenderSunReflection 0x2983f0. PS3: 0x5ca148, 0x5c9c28, 0x5c9fa0, 0x5cc330,
0x5cb260. Update, registration, sun direction, flare tables, fade speeds and blending are the same; these are not:

 1. Depth test (1.0.0). The phone forces the depth test on before every corona (0x5ca520), so cars and trees cut the sun's glow. The PS2 has no such
    call: coronas with the line of sight check (the sun's glow) are drawn over everything (TEST 0x3140a in the PS2's packets).
 2. Size. PS2: half size = Size * fog * 640 * 70 / FOV / z PIXELS, both ways, in the 640x448 picture (0x297088..0x2970b4, 0x297590, `mov f13,f12`
    0x29771c). Phone: Size * W * 50 / FOV * (640/448) / aspect wide and Size * fog * H * 70 / FOV high (0x5fd3f8): 1.43 times too low, 1.31 times too
    narrow. FOV: the PS2 formula wants the angle across a 4:3 picture, so on 16:9 it gets the 4:3 angle with the same picture height.
 3. The sun's distance. PS2: 0.95 * far clip of timecyc.dat (up to 1500 in clear weather). The phone caps every far clip at 450..800
    (0x37c890), which makes the sun nearer = larger. Now timecyc's value is kept and the cap is applied where the camera takes it (0x345a6c), so
    the world is drawn as far as before and the size of the sun uses the PS2's distance. With patch_farclip.py there is no cap.
 4. Turn. The PS2 turns the sprite by 20 / z (0x297720 mul f14, sine and cosine at 0x3c4490); the phone passes that number as 1/z and turn 0.
 5. White core. Coronas with the white core flag (lamps, car lights) get a second sprite: colour 100, a tenth of the size, turn 30 / z (0x297730..
    0x297868). The phone stores the flag and draws nothing.
 6. Edge of the drawing area. The PS2's VU1 program (0x5cb2c0) drops the whole sprite when one corner is more than 1727.9 pixels to the side or 1823.9
    pixels up or down from the middle of the 640x448 picture (pairs 0x04b..0x081): a big sunset glow vanishes when you zoom in on it.
 7. Lens flares. The phone tests the line of sight against cars and people for every flare (0x5ca8e4); the PS2 does not. Flare half size: PS2 4 * Size
    pixels of 640x448 (0x297af8); phone the same number in pixels of its own, larger screen. The coloured headlight flares also want 4 * Size.
 8. Sun glint on the sea: the phone mixes the sun's colour halfway to grey (0x5cb55c..); the PS2 uses the colour as it is (0x298a28..0x298b5c)."""
import math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
flt = lambda va: struct.unpack_from(">f", d, cavelib.fileoff(d, va))[0]
put = lambda va, x: struct.pack_into(">I", d, cavelib.fileoff(d, va), x)
b = lambda frm, to, link=0: 18 << 26 | ((to - frm) & 0x03FFFFFC) | link
F = lambda x: struct.unpack(">I", struct.pack(">f", x))[0]
D = lambda op, t, a, imm: op << 26 | t << 21 | a << 16 | (imm & 0xFFFF)
lfs, lfd, stfd = (lambda t, o, a: D(48, t, a, o)), (lambda t, o, a: D(50, t, a, o)), (lambda t, o, a: D(54, t, a, o))
stfs, lwz, lbz = (lambda t, o, a: D(52, t, a, o)), (lambda t, o, a: D(32, t, a, o)), (lambda t, o, a: D(34, t, a, o))
ld, std = (lambda t, o, a: D(58, t, a, o)), (lambda t, o, a: D(62, t, a, o))
stdu, addi, lis = (lambda t, o, a: D(62, t, a, o) | 1), (lambda t, a, i: D(14, t, a, i)), (lambda t, i: D(15, t, 0, i))
ori = lambda a, s, i: D(24, s, a, i)
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
fdivs = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 11 | 18 << 1
fsub = lambda t, a, c: 63 << 26 | t << 21 | a << 16 | c << 11 | 20 << 1
fsel = lambda t, a, c, e: 63 << 26 | t << 21 | a << 16 | e << 11 | c << 6 | 23 << 1          # t = a >= 0 ? c : e
fneg, fmr = (lambda t, a: 63 << 26 | t << 21 | a << 11 | 40 << 1), (lambda t, a: 63 << 26 | t << 21 | a << 11 | 72 << 1)
fadds = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 11 | 21 << 1
fabs_, fcfid = (lambda t, a: 63 << 26 | t << 21 | a << 11 | 264 << 1), (lambda t, a: 63 << 26 | t << 21 | a << 11 | 846 << 1)
fctiwz = lambda t, a: 63 << 26 | t << 21 | a << 11 | 15 << 1
fcmpu = lambda a, c: 63 << 26 | a << 16 | c << 11
subf = lambda t, a, c: 31 << 26 | t << 21 | a << 16 | c << 11 | 40 << 1                        # t = c - a
cmpwi = lambda a, v: 11 << 26 | a << 16 | (v & 0xFFFF)
MFLR0, MTLR0, BLR, NOP = 0x7C0802A6, 0x7C0803A6, 0x4E800020, 0x60000000
BEQ, BNE, BLE, BGT = (12, 2), (4, 2), (4, 1), (12, 1)

RS_SET, ZTEST, TEXTURE = 0x73D2C, 0x5CA520, 0x5CA534
SPRITE, SPRITE_CALL = 0x5FDC50, 0x5CA6D4                      # CSprite::RenderOneXLUSprite_Rotate_Aspect
SPRITE2D, FLARE, SPECTRUM = 0x600244, 0x5CA928, (0x5CAA6C, 0x5CAB04)    # CSprite::RenderBufferedOneXLUSprite2D
SIGHT, SIGHT_CALL = 0x384F68, 0x5CA8E4                        # CWorld::ProcessLineOfSight
TANF, ATAN2F, SET_FAR, FAR_CALL = 0x62D690, 0x62BFA4, 0x5D254, 0x345A6C
CAP = 0x37C890                                                # fsub f2,f1,f29 / fsel f1,f2,f29,f1: min(far clip, cap)
FOV, ASPECT, FARCLIP, TC_FAR = 0x7C964C, 0xBB319C, 0xBB3194, 0xA775BC
SINCOS, SCREEN = 0x62E2BC, 0xB89280                            # f1 angle, r4 0 sine / 1 cosine; RsGlobal width, height
CAPVAR = 0xBB2268                                             # CCoronas::SunScreenX, written every frame and read by nobody

assert word(ZTEST) == b(ZTEST, RS_SET, 1), "not bl RwRenderStateSet at 0x5ca520"
assert {word(ZTEST - 4), word(ZTEST - 8)} == {0x38600006, 0x38800001}, "not li r3,6 / li r4,1 (z test TRUE)"
assert word(TEXTURE) == b(TEXTURE, RS_SET, 1) and word(TEXTURE - 4) != 0x38600006, "the texture raster call moved"
assert word(SPRITE_CALL) == b(SPRITE_CALL, SPRITE, 1) and word(FLARE) == b(FLARE, SPRITE2D, 1), "sprite calls moved"
assert all(word(a) == b(a, SPRITE2D, 1) for a in SPECTRUM) and word(SIGHT_CALL) == b(SIGHT_CALL, SIGHT, 1)
# what the new code takes from CCoronas::Render: w = Size * scale x (f4), h = Size * scale y * fog (f5), fog f29, 1/z f31, corona r20
assert [word(a) for a in (0x5CA630, 0x5CA654, 0x5CA658, 0x5CA65C, 0x5CA680, 0x5CA684)] == \
    [0xECA400B2, 0xEC8401F2, 0xECA50772, 0xFCE0F090, 0xFB210070, 0xF8610088], "sprite arguments moved"
assert word(0x5CA424) == 0xEFFD0824 and word(0x5CA7E8) == 0xFFA0E818 and word(0x5CA7EC) == 0xFF80E018, "1/z or half screen moved"
assert (round(flt(0x5FD3EC)), round(flt(0x5FD3F4)), round(flt(0x5FD3F0), 6)) == (50, 70, round(640 / 448, 6)), "CalcScreenCoors changed"

put(ZTEST, NOP)

at = cavelib.cave(d)
VAL = dict(half=math.pi / 360, c43=4 / 3, kx=(4 / 3) * 70 / (50 * 640 / 448), ky=640 / 448, m20=-20.0, tenth=0.1, core=1.5, hundred=100.0,
           fx=1 / 240, fy=1 / 224, four=4.0, p480=480.0, p448=448.0, two=0.5,
           limx=struct.unpack(">f", struct.pack(">I", 0x44D7FDFF))[0], limy=struct.unpack(">f", struct.pack(">I", 0x44E3FDFF))[0])
code, K, lab, fix = [F(x) for x in VAL.values()], {n: 4 * i for i, n in enumerate(VAL)}, {}, []
e = lambda *ws: code.extend(ws)
here = lambda: at + 4 * len(code)
base = lambda: e(lis(11, (at + 0x8000) >> 16), addi(11, 11, at))
k = lambda t, n: e(lfs(t, K[n], 11))
hi, lo = (lambda v: (v + 0x8000) >> 16), (lambda v: v & 0xFFFF)
glob = lambda t, va, r=12: e(lis(r, hi(va)), lfs(t, lo(va), r))
call = lambda to: e(b(here(), to, 1), NOP)


def L(n):
    lab[n] = here()


def bc(cond, n):
    fix.append((len(code), cond, n)); code.append(0)


# ---- r = FOV / (angle across a 4:3 picture of the same height); 1 on a 4:3 screen
L("ratio")
e(stdu(1, -0x80, 1), MFLR0, std(0, 0x90, 1)); base(); k(3, "half"); glob(1, FOV); e(fmuls(1, 1, 3)); call(TANF)
base(); k(3, "c43"); e(fmuls(1, 1, 3)); glob(2, ASPECT); call(ATAN2F)
base(); k(3, "half"); glob(2, FOV); e(fmuls(2, 2, 3), fdivs(1, 2, 1))
e(ld(0, 0x90, 1), MTLR0, addi(1, 1, 0x80), BLR)

# ---- the corona sprite (from 0x5ca6d4)
FR = 0x120
L("corona")
e(stdu(1, -FR, 1), MFLR0, std(0, FR + 0x10, 1))
e(ld(0, FR + 0x70, 1), std(0, 0x70, 1), ld(0, FR + 0x88, 1), std(0, 0x88, 1))                  # intensity, alpha
e(std(8, 0x90, 1), std(9, 0x98, 1), std(10, 0xA0, 1))
for i in range(1, 6):
    e(stfd(i, 0xA8 + 8 * i, 1))
e(b(here(), lab["ratio"], 1)); base()
e(lfd(4, 0xC8, 1), lfd(5, 0xD0, 1)); k(2, "kx"); k(3, "ky"); k(7, "m20")
e(fmuls(2, 2, 1), fmuls(3, 3, 1), fmuls(4, 4, 29), fmuls(4, 4, 2), fmuls(5, 5, 3), fmuls(7, 7, 31))
e(lwz(12, 0xC, 20), cmpwi(12, 2)); bc(BGT, "draw")                                            # 1, 2 = the sun; 0 is no corona
glob(1, FARCLIP); glob(2, TC_FAR)
e(fsub(3, 3, 3), fcmpu(2, 3)); bc(BLE, "draw")
e(fdivs(1, 1, 2), fmuls(4, 4, 1), fmuls(5, 5, 1), fmuls(7, 7, 1))
L("draw")
e(stfd(4, 0xC8, 1), stfd(5, 0xD0, 1), stfd(7, 0xD8, 1)); fix.append((len(code), None, "sprite")); code.append(0)
e(lbz(12, 0x36, 20), 0x718C0010); bc(BEQ, "out")                                              # andi. r12,r12,0x10: white core
base(); k(6, "hundred"); e(fdivs(6, 6, 29), fctiwz(6, 6), stfd(6, 0xE0, 1), lwz(8, 0xE4, 1))
e(std(8, 0x90, 1), std(8, 0x98, 1), std(8, 0xA0, 1))
k(6, "tenth"); e(lfd(4, 0xC8, 1), lfd(5, 0xD0, 1), fmuls(4, 4, 6), fmuls(5, 5, 6)); k(6, "core")
e(lfd(7, 0xD8, 1), fmuls(7, 7, 6), stfd(4, 0xC8, 1), stfd(5, 0xD0, 1), stfd(7, 0xD8, 1)); fix.append((len(code), None, "sprite")); code.append(0)
L("out")
e(ld(0, FR + 0x10, 1), MTLR0, addi(1, 1, FR), BLR)

# one sprite: colour 0x90.., place 0xB0.., half size 0xC8 / 0xD0, turn 0xD8 of the frame above; dropped as the PS2 does
FS = 0xC0
OF = lambda o: FS + o
L("sprite")
e(stdu(1, -FS, 1), MFLR0, std(0, FS + 0x10, 1))
e(ld(0, OF(0x70), 1), std(0, 0x70, 1), ld(0, OF(0x88), 1), std(0, 0x88, 1))
for i, o in enumerate((0x90, 0x98)):                          # |sine|, |cosine|
    e(lfd(1, OF(0xD8), 1), D(14, 4, 0, i)); call(SINCOS); e(fabs_(1, 1), stfd(1, o, 1))
base()
for f, o in ((8, 0), (9, 4)):                                 # f8 width, f9 height of the screen
    e(lis(12, hi(SCREEN)), lwz(12, lo(SCREEN) + o, 12), std(12, 0xA0, 1), lfd(f, 0xA0, 1), fcfid(f, f))
k(0, "two"); glob(10, ASPECT); k(11, "p480"); e(fmuls(10, 10, 11), fdivs(10, 10, 8)); k(11, "p448"); e(fdivs(11, 11, 9))    # PS2 pixels in one of ours
e(lfd(4, OF(0xC8), 1), lfd(5, OF(0xD0), 1), fmuls(4, 4, 10), fmuls(5, 5, 11), lfd(6, 0x90, 1), lfd(7, 0x98, 1))
for v, siz, scl, at_, near, far, lim in ((1, 8, 10, 0xB0, 4, 5, "limx"), (2, 9, 11, 0xB8, 5, 4, "limy")):
    e(lfd(v, OF(at_), 1), fmuls(12, siz, 0), fsub(v, v, 12), fabs_(v, v), fmuls(v, v, scl))
    e(fmuls(12, near, 7), fadds(v, v, 12), fmuls(12, far, 6), fadds(v, v, 12)); k(3, lim); e(fcmpu(v, 3)); bc(BGT, "drop")
e(*[lfd(f, OF(o), 1) for f, o in ((1, 0xB0), (2, 0xB8), (3, 0xC0), (4, 0xC8), (5, 0xD0), (7, 0xD8))])
e(ld(8, OF(0x90), 1), ld(9, OF(0x98), 1), ld(10, OF(0xA0), 1)); call(SPRITE)
L("drop")
e(ld(0, FS + 0x10, 1), MTLR0, addi(1, 1, FS), BLR)

# ---- flares: f29, f28 = half width, half height of the screen; f3 = 4 * Size (0x5ca928) or Size (spectrum)
L("spectrum"); base(); k(5, "four"); e(fmuls(3, 3, 5))
L("flare"); base(); k(5, "fy"); e(fmuls(4, 28, 5), fmuls(4, 4, 3)); k(5, "fx"); e(fmuls(5, 29, 5), fmuls(3, 3, 5)); glob(5, ASPECT)
e(fdivs(3, 3, 5), b(here() + 4, SPRITE2D))

# ---- the camera's far clip = min(timecyc's, cap); no cap known yet: as it is
L("far"); glob(2, CAPVAR); e(fsub(0, 2, 2), fcmpu(2, 0)); bc(BEQ, "set")
e(fsub(0, 1, 2), fsel(1, 0, 2, 1))
L("set"); e(b(here(), SET_FAR))

for i, cond, n in fix:
    if cond is None:
        code[i] = b(at + 4 * i, lab[n], 1); continue
    bo, bi = cond
    code[i] = 16 << 26 | bo << 21 | bi << 16 | (lab[n] - (at + 4 * i) & 0xFFFC)
cavelib.commit(d, at, struct.pack(">%dI" % len(code), *code))
put(SPRITE_CALL, b(SPRITE_CALL, lab["corona"], 1))
put(FLARE, b(FLARE, lab["flare"], 1))
for a in SPECTRUM:
    put(a, b(a, lab["spectrum"], 1))
put(SIGHT_CALL, 0x38600000)                                   # li r3,0: nothing in the way

# ---- far clip cap: keep timecyc's value, remember the cap (f29) for the camera
if word(CAP + 4) == NOP:
    cap = "no cap (patch_farclip)"
else:
    assert [word(CAP + 4 * i) for i in range(-1, 3)] == [0xC03D0050, 0xFC41E828, 0xFC220F6E, 0xD03D0050], "far clip cap moved"
    assert word(FAR_CALL) == b(FAR_CALL, SET_FAR, 1) and word(FAR_CALL - 12) == 0xC03D0050, "camera far clip call moved"
    assert word(0x5CC5F8) == 0xD0232268 and word(0x5CC618) == 0x90652268, "SunScreenX is not written at 0x5cc5f8 / 0x5cc618"
    put(0x5CC5F8, NOP); put(0x5CC618, NOP)
    put(CAP, lis(3, hi(CAPVAR))); put(CAP + 4, stfs(29, lo(CAPVAR), 3))
    put(FAR_CALL, b(FAR_CALL, lab["far"], 1))
    cap = "cap moved to the camera"

# ---- glint on the sea: r4 = red, r5 = red + green, r7 = blue -> r30, r31, r29
GLINT = {0x5CB544: (0x7CA53814, subf(31, 4, 5)), 0x5CB54C: (0x30A50001, NOP), 0x5CB550: (0x1CA50155, NOP), 0x5CB558: (0x54A5B2BE, NOP),
         0x5CB55C: (0x7C842814, NOP), 0x5CB560: (0x7C840E70, NOP), 0x5CB564: (0x7FC40194, NOP), 0x5CB568: (0x57DE063E, ori(30, 4, 0)),
         0x5CB56C: (0x7C9E2814, NOP), 0x5CB570: (0x7C850E70, NOP), 0x5CB574: (0x7FE50194, NOP), 0x5CB578: (0x7C9D0E70, ori(29, 7, 0)),
         0x5CB57C: (0x7FBD0194, NOP)}
for a, (old, new) in GLINT.items():
    assert word(a) == old, "%x: %08x, expected %08x (glint colour)" % (a, word(a), old)
    put(a, new)
open(dst, "wb").write(d)
print("coronas as on the PS2: code %x, %d bytes; %s" % (at, 4 * len(code), cap))
