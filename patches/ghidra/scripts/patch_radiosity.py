"""PS2 radiosity (the bloom/glow) on the PS3. Input is never changed. Args: IN.ELF OUT.ELF
(after patch_postfx_render.py --gpu-copy and patch_grain.py; needs C:\\msys64\\ucrt64\\bin for llvm-mc / llvm-objcopy).

PS2 / PC (SkyGfx postfx.cpp CPostEffects::Radiosity, fixed-function path; defaults from android PostEffects.cpp and
the PS2 STREAM.INI: pe_bRadiosity 1, filter passes 2, render passes 1, intensity 35, limit = timecyc
HighLightMinIntensity or 220, U/V correction 2):
  1. downsample the screen copy twice (linear filter): pass n draws a (dw/2+1) x (dh/2+1) quad at 0,0 with
     UV (corr+0.5)/W .. (dw+0.5)/W (dw = W, then W/2);
  2. in place: c = 2 * max(0, c - X), X = limit*128/255 (D3D stage SUBTRACT with a constant, then ADD to itself);
     (the colour filter has already run on the PS2, so c is the filtered picture);
  3. back on the screen: the small picture stretched over the whole screen, UV 0.5/W .. (W/4+0.5)/W, colour
     255,255,255,intensity, blend SRCALPHA / ONE, render passes times; then the front buffer is updated.
    PS2 v1.03 (0x517a90, seen in a GS dump): limit step c = clamp(2*c - limit), glow added with FIX = intensity*128/255 = 17 (17/128).
Mobile / PS3: Radiosity 0x5e33a8 is a broken port (no copies between passes, the glow is never added), and
m_bRadiosity (0xbd4815) comes from the save file, not only stream.ini.
This patch (no render-target switching: the work is done in the top-left corner of the scene and the scene is put
back from the front buffer, the same copy routine (0x74f360) the other effects use):
  - a second screen-sized camera-texture raster S (bss 0xc271a4, in the 16 bytes patch_grain.py added), made once;
  - copy scene -> F; pass 1 (F, opaque) in the corner, copy -> S; pass 2 (S) in the corner;
  - corner *= m/2 first (m = the colour filter multiplier the final blit will apply), X = limit/4 and two
    doublings, glow tinted by 1/m so the final blit does not multiply it again (2026-12-25: also where m < 1, the blue of a
    sunset: the tint was cut at 255 there; and the PS2's strength 17/128 instead of 35/255);
    1.2.0 (2026-12-30): the filter comes first, as on the PS2 (ColourFilter, then Radiosity): scene *= m in place (2 * colour * scene, DESTCOLOR /
    SRCCOLOR, colour = m*127.5), the corner is then only halved and the glow is white. Before, the glow was added to the picture before the filter and cut at
    white there: under a sunset filter (m = 1.46 0.95 0.55) nothing could get lighter than 255 243 139, the PS2 reaches 248 248 151. The final blit
    keeps what is left of m (m of this frame / m applied, nearly 1): MobileRender's last call (0x5e7acc) goes through AFTER, which divides;
    1.3.0 (2026-12-30): the filter is drawn at its own place, Render's call of ColourFilter (0x5e6284), so before the darkness and speed effects as on the
    PS2; the glow only does it when that call did not run. The routine and three helpers for later patches lie in the body of the game's InfraredVision
    (0x5e4058), which nothing calls with patch_postfx_render.py --no-goggles;
  - X step with plain blends on the W/4 x H/4 corner (X = limit/4, doubled twice): invert (white, INVDESTCOLOR/ZERO), add X (ONE/ONE, saturates),
    invert again = max(0, c - X), double (white, DESTCOLOR/ONE); copy -> S;
  - scene back (F full screen, ONE/ZERO); glow (S corner stretched, SRCALPHA/ONE, alpha = intensity) render-passes
    times; copy -> F (as UpdateFrontBuffer);
  - written over the old Radiosity body (no room after the text segment), so Render's two calls for m_bRadiosity
    (0x5e6634, 0x5e666c) run it; the m_bRadiosity test (0x5e65e4) is removed so it is always on as on the PS2; the
    darkness-filter call (0x5e62e0, Radiosity(45, 0, 2, 255), never drew anything on the PS3) is removed."""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
NOFILTER = "--no-filter" in sys.argv    # test build: the shared quad subroutine with build M's bloom maths
RT = "--rt" in sys.argv                 # fast: the small passes draw straight into S / F (target switch)
ULTRA = "--ultra" in sys.argv           # ultra fast (2026-12-10): --rt, one downsample W -> W/4 straight into S (no W/2 pass),
                                        # all small steps in S, glow from S, and no front-buffer update afterwards
RT = RT or ULTRA
d = bytearray(open(src, "rb").read())
BASE = 0x10000
BIN = r"C:\msys64\ucrt64\bin"
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
bl = lambda at, to: 0x48000001 | ((to - at) & 0x03FFFFFC)

RADIOSITY, CALLS, GATE, DARKNESS = 0x5E33A8, (0x5E6634, 0x5E666C), 0x5E65E4, 0x5E62E0
COPY = cavelib.lookup("copy", 0x74F360)                      # patch_postfx_render.py --gpu-copy: scene (alt RT) -> *(0x7c9d1c)'s target
FRONT = 0x7C9D1C                     # pRasterFrontBuffer
RASTER_CREATE, RS_SET = 0x64F70, 0x73D2C
DRAW_QUAD = 0x5E11DC
RASTER_EXT = 0x7CDAE0                # u32: offset of the RQ texture pointer in a raster (plugin data)
QUAD = 0xBD466C + 136
RSGLOBAL, SCENE = 0xB8927C, 0xB892B8 # width +4 / height +8; camera at +4, its raster at +96 (width +12, depth +20)

for at in CALLS:
    assert word(at) == bl(at, RADIOSITY), "not bl Radiosity at %x" % at
assert word(GATE) == 0x4182008C and word(GATE - 8) == 0x88634815, "not lbz m_bRadiosity / beq +140"
assert word(0x5E5B00) == bl(0x5E5B00, COPY), "copy routine not at 0x74f360 (needs --gpu-copy)"
assert word(COPY + 0x14) == 0x3C60007D and word(COPY + 0x18) == 0x80639D1C, "copy does not read pRasterFrontBuffer"
assert word(DRAW_QUAD) == 0xF821FF51

phoff, = struct.unpack_from(">Q", d, 32)
text = list(struct.unpack_from(">IIQQQQQQ", d, phoff))
data = list(struct.unpack_from(">IIQQQQQQ", d, phoff + 56))
assert data[3] + data[6] == 0xC271B0, "needs patch_grain.py (bss 0xc271a0..0xc271b0)"
SRASTER = 0xC271A4

hi = lambda v: (v + 0x8000) >> 16
lo = lambda v: v - (hi(v) << 16)
TMP, SAVE, UVSAVE, GPRS, KQ, FRAME = 128, 136, 176, 208, 288, 336
OLDRT = 320                          # --rt: the target that was selected (scene)
SELECT, VIEWPORT, CURRENT_RT = 0x5685C, 0x5A42C, 0x7E4670   # as patch_postfx_render.py's copy routine
VP_W, VP_H = 0x7D694C, 0x7D6950        # viewport size the copy routine restores after a target switch
FILTER_MULT = 0x7D68E8               # final blit per-channel multiplier R, G, B (floats; set by 0x35c00, mode 0)
STATES = ((10, 5), (11, 6), (14, 0), (20, 1), (6, 0), (8, 0), (7, 2), (12, 1), (2, 3), (9, 2))
UV_OFFS = (20, 24, 48, 52, 76, 80, 104, 108)
MOBILE_END, SET_MULT = 0x5E7ACC, 0x35C00    # MobileRender's last call: bl 0x35c00 (stores the multiplier)
HALF = 0x434AB8                      # 127.5 among the constants of the game's code
STATE = 0xC271A8                     # grain's 16 bytes: 0 = not filtered, 1 r g b = filtered in this frame with colour r g b, 2 r g b = and divided out
# r22 = S, r23 = F, r24 = render passes, r25 = X colour, r26 = intensity, r27 = W, r28 = H, r29 = quad


def tofloat(r, f):
    return " std %d, %d(1)\n lfd %d, %d(1)\n fcfid %d, %d\n frsp %d, %d\n" % (r, TMP, f, TMP, f, f, f, f)


def rs(state, value):
    return " li 3, %d\n li 4, %d\n bl {RS_SET}\n nop\n" % (state, value)


def ratio(f, num, den):
    """f = num / den; num, den = lines that leave an int in r11 / r12."""
    return num + den + tofloat(11, f) + tofloat(12, 13) + " fdivs %d, %d, 13\n" % (f, f)


def uvs(u0, v0, u1, v1):
    """float regs -> quad (0: u0 v0, 1: u1 v0, 2: u0 v1, 3: u1 v1)"""
    return "".join(" stfs %d, %d(29)\n" % (f, o) for f, o in zip((u0, v0, u1, v0, u0, v1, u1, v1), UV_OFFS))


def quad(w, h, raster, rgba):
    """DrawQuad(0, 0, w, h, rgba, raster) through QSUB; w, h = lines leaving ints in r11 / r12; raster = register or
    None; rgba items: int, "rN" (register) or "@N" (word at N(1))"""
    s = w + h + ((" mr 6, %d\n" % raster) if raster else " li 6, 0\n")
    for i, v in enumerate(rgba):
        if isinstance(v, int):
            s += " li %d, %d\n" % (7 + i, v)
        elif v[0] == "@":
            s += " lwz %d, %s(1)\n" % (7 + i, v[1:])
        else:
            s += " mr %d, %s\n" % (7 + i, v[1:])
    return s + " bl QSUB\n"


def clamp255():
    """f1 -> r3 = clamp(int(f1), 0, 255)"""
    return (" fctiwz 1, 1\n stfd 1, %d(1)\n lwz 3, %d(1)\n cmpwi 3, 255\n ble .+8\n li 3, 255\n"
            " cmpwi 3, 0\n bge .+8\n li 3, 0\n" % (TMP, TMP + 4))


def copy_to(reg):
    return " lis 3, %d\n stw %d, %d(3)\n bl {COPY}\n nop\n lis 3, %d\n stw 23, %d(3)\n" % (
        hi(FRONT), reg, lo(FRONT), hi(FRONT), lo(FRONT))


W, H = " mr 11, 27\n", " mr 12, 28\n"


def select_raster(reg):
    """--rt: render into raster reg's target (raster + *(0x7cdae0) + 24), viewport = its size"""
    return (" lis 4, %d\n lwz 4, %d(4)\n add 3, %d, 4\n lwz 3, 24(3)\n li 4, 1\n bl {SELECT}\n nop\n"
            " lwz 5, 12(%d)\n lwz 6, 16(%d)\n li 3, 0\n li 4, 0\n bl {VIEWPORT}\n nop\n" % (hi(RASTER_EXT), lo(RASTER_EXT), reg, reg, reg))


def select_back():
    return (" lwz 3, %d(1)\n li 4, 1\n bl {SELECT}\n nop\n lis 3, %d\n lwz 5, %d(3)\n lis 3, %d\n lwz 6, %d(3)\n"
            " li 3, 0\n li 4, 0\n bl {VIEWPORT}\n nop\n" % (OLDRT, hi(VP_W), lo(VP_W), hi(VP_H), lo(VP_H)))
half = lambda r, dst: " srawi %d, %d, 1\n" % (dst, r)
code = """
 stdu 1, -%d(1)
 mflr 0
 std 0, %d(1)
""" % (FRAME, FRAME + 16)
code += "".join(" std %d, %d(1)\n" % (r, GPRS + 8 * (r - 22)) for r in range(22, 32))
code += """
 mr 24, 5
 mr 26, 6
 mulli 25, 3, %s
 li 0, 255
 divw 25, 25, 0
 lis 3, %d
 lwz 23, %d(3)
 cmpwi 23, 0
 beq OUT
 lis 3, %d
 addi 3, 3, %d
 lwz 27, 4(3)
 lwz 28, 8(3)
 lis 30, %d
 addi 30, 30, %d
 lwz 22, 0(30)
 cmpwi 22, 0
 bne HAVE
 lis 3, %d
 addi 3, 3, %d
 lwz 3, 4(3)
 lwz 3, 96(3)
 lwz 5, 20(3)
 lwz 4, 16(3)
 lwz 3, 12(3)
 extsw 5, 5
 li 6, 5
 bl {RASTER_CREATE}
 nop
 cmpwi 3, 0
 beq OUT
 stw 3, 0(30)
 mr 22, 3
HAVE:
 lis 29, %d
 addi 29, 29, %d
""" % (128 if NOFILTER else 64, hi(FRONT), lo(FRONT), hi(RSGLOBAL), lo(RSGLOBAL), hi(SRASTER), lo(SRASTER), hi(SCENE), lo(SCENE),
       hi(QUAD), lo(QUAD))
# Linear sampling for S and F. PS3 texture bind (0x54a78): the RQ texture's mip mode (+0x60) 0 = filter NEAREST /
# NEAREST, 2 = LINEAR_LINEAR / LINEAR; the filter render state (0x24ef0) only changes textures with mips (+0xc), so a
# camera-texture raster stays point-sampled and the stretched quarter picture looks blocky. RQ texture =
# *(raster + *(0x7cdae0)) (raster plugin offset).
code += " lis 3, %d\n lwz 3, %d(3)\n li 5, 2\n" % (hi(RASTER_EXT), lo(RASTER_EXT))
for r, name in ((22, "S"), (23, "F")):
    code += " lwzx 4, %d, 3\n cmpwi 4, 0\n beq NOTEX%s\n stw 5, 96(4)\nNOTEX%s:\n" % (r, name, name)
for i, o in enumerate(UV_OFFS):
    code += " lwz 5, %d(29)\n stw 5, %d(1)\n" % (o, UVSAVE + 4 * i)
for i, (state, value) in enumerate(STATES):
    code += " li 3, %d\n addi 4, 1, %d\n bl {RS_GET}\n nop\n" % (state, SAVE + 4 * i) + rs(state, value)
# 0. the colour filter, once in a frame
if not NOFILTER:
    code += " bl {FILTER}\n nop\n cmpwi 3, 0\n beq FILTERED\n" + rs(10, 9) + rs(11, 3)
    code += quad(W, H, None, ("@%d" % KQ, "@%d" % (KQ + 4), "@%d" % (KQ + 8), 255)) + "FILTERED:\n"
# 1. scene -> F
code += " bl {COPY}\n nop\n"
if RT:
    code += " lis 3, %d\n lwz 3, %d(3)\n stw 3, %d(1)\n" % (hi(CURRENT_RT), lo(CURRENT_RT), OLDRT) + select_raster(22)
code += rs(10, 2) + rs(11, 1)
# pass 1: F, UV 2.5/W .. (W+0.5)/W, quad W/2+1
uv_first = (ratio(1, " li 11, 5\n", " slwi 12, 27, 1\n") + ratio(2, " li 11, 5\n", " slwi 12, 28, 1\n"))
corner_w = " srawi 11, 27, 2\n addi 11, 11, 1\n"
corner_h = " srawi 12, 28, 2\n addi 12, 12, 1\n"
code += uv_first
code += ratio(5, " slwi 11, 27, 1\n addi 11, 11, 1\n", " slwi 12, 27, 1\n")
code += ratio(6, " slwi 11, 28, 1\n addi 11, 11, 1\n", " slwi 12, 28, 1\n")
code += uvs(1, 2, 5, 6)
if ULTRA:
    # the whole screen (F) straight into S's W/4 corner; S stays the target for every small step
    code += quad(corner_w, corner_h, 23, (255, 255, 255, 255))
else:
    code += quad(half(27, 11) + " addi 11, 11, 1\n", half(28, 12) + " addi 12, 12, 1\n", 23, (255, 255, 255, 255))
    code += select_raster(23) if RT else copy_to(22)
    # pass 2: S, UV 2.5/W .. (W/2+0.5)/W, quad W/4+1
    code += uv_first
    code += ratio(5, half(27, 11) + " slwi 11, 11, 1\n addi 11, 11, 1\n", " slwi 12, 27, 1\n")
    code += ratio(6, half(28, 11) + " slwi 11, 11, 1\n addi 11, 11, 1\n", " slwi 12, 28, 1\n")
    code += uvs(1, 2, 5, 6)
    code += quad(corner_w, corner_h, 22, (255, 255, 255, 255))
if not NOFILTER:
    # PS2 order: ColourFilter runs before Radiosity, so the limit applies to the filtered picture. The PS3 filters only in
    # the final blit (multiplier m per channel at 0x7d68e8, last frame's). k = m*128 (corner *= m/2), q = 255/m (glow
    # colour, undoes the final blit's m on the glow); both clamped to 0..255; m <= 0 gives k 0, q 255.
    # in the script's own code slot (the old Radiosity body is full); a leaf that works in this frame
    glow = " lis 30, %d\n addi 30, 30, %d\n li 11, 255\n" % (hi(FILTER_MULT), lo(FILTER_MULT)) + tofloat(11, 13)
    glow += " li 11, 128\n" + tofloat(11, 10)
    for c in range(3):
        glow += " fdivs 12, 10, 10\n fmuls 1, 12, 10\n" + clamp255() + " stw 3, %d(1)\n" % (KQ + 4 * c)
        glow += " fdivs 1, 13, 12\n stfs 1, %d(1)\n" % (KQ + 12 + 4 * c)
    # glow strength g = floor(intensity*128/255)/128 (the GS's FIX, 17/128 for 35) and tint q = 255/m, which is above 255 when a
    # channel's m is below 1: alpha = the next whole number above 255*g*max(q)/255, colour = q*g*255/alpha, so alpha*colour = g*q
    glow += " mulli 26, 26, 128\n li 0, 255\n divw 26, 26, 0\n mulli 26, 26, 255\n" + tofloat(26, 12) + " fdivs 12, 12, 10\n"
    glow += " li 11, 1900\n" + tofloat(11, 8) + " fmr 9, 13\n"
    for c in range(3):
        glow += " lfs 1, %d(1)\n fsub 2, 1, 9\n fsel 9, 2, 1, 9\n" % (KQ + 12 + 4 * c)
    glow += " fsub 2, 9, 8\n fsel 9, 2, 8, 9\n fmuls 2, 12, 9\n fdivs 2, 2, 13\n fctiwz 2, 2\n stfd 2, %d(1)\n lwz 26, %d(1)\n" % (TMP, TMP + 4)
    glow += " addi 26, 26, 1\n" + tofloat(26, 11) + " fdivs 11, 12, 11\n"
    for c in range(3):
        glow += " lfs 1, %d(1)\n fmuls 1, 1, 11\n fctiw 1, 1\n stfd 1, %d(1)\n lwz 3, %d(1)\n" % (KQ + 12 + 4 * c, TMP, TMP + 4)
        glow += " cmpwi 3, 255\n ble .+8\n li 3, 255\n stw 3, %d(1)\n" % (KQ + 12 + 4 * c)
    glow += " blr\n"
    code += " bl {GLOW}\n nop\n"
    # FILTER (leaf in this frame): m of the last frame from what the blit was left with -> colours at KQ, STATE; r3 = 0 when this frame is filtered already
    st = " lis 30, %d\n addi 30, 30, %d\n lis 12, %d\n addi 12, 12, %d\n lwz 4, 0(12)\n srwi 5, 4, 24\n" % (hi(FILTER_MULT), lo(FILTER_MULT), hi(STATE), lo(STATE))
    # f10 = 127.5; f12 = m
    assert word(HALF) == 0x42FF0000, "the game's 127.5 moved"
    half127 = " lis 11, %d\n lfs 10, %d(11)\n" % (hi(HALF), lo(HALF))
    filt = st + " li 3, 0\n cmpwi 5, 1\n beqlr\n" + half127 + " lis 6, 256\n"
    for c in range(3):
        filt += " lfs 12, %d(30)\n cmpwi 5, 0\n beq .+32\n rlwinm 11, 4, %d, 24, 31\n" % (4 * c, (16, 24, 0)[c]) + tofloat(11, 11)
        filt += " fmuls 12, 12, 11\n fdivs 12, 12, 10\n fmuls 1, 12, 10\n fctiw 1, 1\n stfd 1, %d(1)\n lwz 3, %d(1)\n" % (TMP, TMP + 4)
        filt += " cmpwi 3, 255\n ble .+8\n li 3, 255\n cmpwi 3, 1\n bge .+8\n li 3, 1\n stw 3, %d(1)\n slwi 3, 3, %d\n or 6, 6, 3\n" % (KQ + 4 * c, (16, 8, 0)[c])
    filt += " stw 6, 0(12)\n li 3, 1\n blr\n"
    # AFTER (called instead of 0x35c00): store m, then take out what the picture was multiplied with
    after = " stdu 1, -128(1)\n mflr 0\n std 0, 144(1)\n std 30, 112(1)\n bl {SET_MULT}\n nop\n" + st + " li 6, 0\n cmpwi 5, 1\n bne NONE\n" + half127
    for c in range(3):
        after += " lfs 12, %d(30)\n rlwinm 11, 4, %d, 24, 31\n std 11, 96(1)\n lfd 11, 96(1)\n fcfid 11, 11\n frsp 11, 11\n" % (4 * c, (16, 24, 0)[c])
        after += " fmuls 12, 12, 10\n fdivs 12, 12, 11\n stfs 12, %d(30)\n" % (4 * c)
    after += " addis 6, 4, 256\nNONE:\n stw 6, 0(12)\n ld 30, 112(1)\n ld 0, 144(1)\n mtlr 0\n addi 1, 1, 128\n blr\n"
    code += rs(10, 9) + rs(11, 1) + quad(corner_w, corner_h, None, ("@%d" % KQ, "@%d" % (KQ + 4), "@%d" % (KQ + 8), 255))
# limit step: invert, + X (= limit/4), invert, then x4 (two doublings) = saturate(2*m*c - limit)
code += rs(10, 10) + rs(11, 1) + quad(corner_w, corner_h, None, (255, 255, 255, 255))
code += rs(10, 2) + rs(11, 2) + quad(corner_w, corner_h, None, ("r25", "r25", "r25", 255))
code += rs(10, 10) + rs(11, 1) + quad(corner_w, corner_h, None, (255, 255, 255, 255))
code += rs(10, 9) + rs(11, 2) + quad(corner_w, corner_h, None, (255, 255, 255, 255))
if not NOFILTER:
    code += quad(corner_w, corner_h, None, (255, 255, 255, 255))
if RT:
    code += select_back()
else:
    code += copy_to(22)
    # scene back: F full screen, UV 0..1, opaque
    code += rs(10, 2) + rs(11, 1)
    code += " li 11, 0\n" + tofloat(11, 1) + " li 11, 1\n" + tofloat(11, 5)
    code += uvs(1, 1, 5, 5)
    code += quad(W, H, 23, (255, 255, 255, 255))
# glow: S corner stretched, UV 0.5/W .. (W/4+0.5)/W, SRCALPHA/ONE, render passes times
code += rs(10, 5) + rs(11, 2)
code += """
 cmpwi 24, 0
 ble DONE
LOOP:
"""
code += ratio(1, " li 11, 1\n", " slwi 12, 27, 1\n") + ratio(2, " li 11, 1\n", " slwi 12, 28, 1\n")
code += ratio(5, " srawi 11, 27, 2\n slwi 11, 11, 1\n addi 11, 11, 1\n", " slwi 12, 27, 1\n")
code += ratio(6, " srawi 11, 28, 2\n slwi 11, 11, 1\n addi 11, 11, 1\n", " slwi 12, 28, 1\n")
code += uvs(1, 2, 5, 6)
code += quad(W, H, 23 if RT and not ULTRA else 22, (255, 255, 255, "r26") if NOFILTER else
             ("@%d" % (KQ + 12), "@%d" % (KQ + 16), "@%d" % (KQ + 20), "r26"))
code += """
 addic. 24, 24, -1
 bgt LOOP
DONE:
"""
if not ULTRA:
    code += " bl {COPY}\n nop\n"
for i, (state, value) in enumerate(STATES):
    code += " li 3, %d\n lwz 4, %d(1)\n bl {RS_SET}\n nop\n" % (state, SAVE + 4 * i)
for i, o in enumerate(UV_OFFS):
    code += " lwz 5, %d(1)\n stw 5, %d(29)\n" % (UVSAVE + 4 * i, o)
code += "OUT:\n"
code += "".join(" ld %d, %d(1)\n" % (r, GPRS + 8 * (r - 22)) for r in range(22, 32))
code += """
 ld 0, %d(1)
 mtlr 0
 addi 1, 1, %d
 blr
QSUB:
 stdu 1, -128(1)
 mflr 0
 std 0, 144(1)
 clrldi 6, 6, 32
 std 6, 112(1)
 std 11, 120(1)
 lfd 3, 120(1)
 fcfid 3, 3
 frsp 3, 3
 std 12, 120(1)
 lfd 4, 120(1)
 fcfid 4, 4
 frsp 4, 4
 li 11, 0
 std 11, 120(1)
 lfd 1, 120(1)
 fcfid 1, 1
 frsp 1, 1
 fmr 2, 1
 bl {DRAW_QUAD}
 nop
 ld 0, 144(1)
 mtlr 0
 addi 1, 1, 128
 blr
""" % (FRAME + 16, FRAME)

targets = dict(RASTER_CREATE=RASTER_CREATE, RS_SET=RS_SET, RS_GET=0x73DAC, DRAW_QUAD=DRAW_QUAD, COPY=COPY,
               SELECT=SELECT, VIEWPORT=VIEWPORT)


size = lambda text_: 4 * sum(1 for l in text_.split("\n") if l.strip() and not l.endswith(":"))
GLOW = cavelib.cave(d) if not NOFILTER else 0
FILT = GLOW + size(glow) if not NOFILTER else 0
AFTER = FILT + size(filt) if not NOFILTER else 0
targets.update(GLOW=GLOW, FILTER=FILT, SET_MULT=SET_MULT)


def assemble(text_, at):
    out, pc = [], at
    for line in text_.strip("\n").split("\n"):
        if not line.strip():
            continue
        if line.endswith(":"):
            out.append(line)
            continue
        if "{" in line:
            name = line[line.index("{") + 1:line.index("}")]
            off = targets[name] - pc
            line = line.replace("{%s}" % name, (".+%d" % off) if off >= 0 else (".-%d" % -off))
        out.append(line)
        pc += 4
    with tempfile.TemporaryDirectory() as t:
        s, o, b = (os.path.join(t, n) for n in ("c.s", "c.o", "c.bin"))
        open(s, "w").write("\n".join(out) + "\n")
        subprocess.run([BIN + r"\llvm-mc", "--triple=powerpc64", "--mcpu=pwr7", "-filetype=obj", "-o", o, s],
                       check=True)
        subprocess.run([BIN + r"\llvm-objcopy", "-O", "binary", "--only-section=.text", o, b], check=True)
        blob = open(b, "rb").read()
    assert len(blob) == pc - at, "an instruction did not assemble to one word"
    return blob


# written over the old Radiosity body (0x5e33a8..0x5e3eb4, 2828 bytes; its only callers are Render's three bl)
END_OLD = 0x5E3EB4
assert word(END_OLD - 4) == 0x4E800020, "old Radiosity does not end at %x" % END_OLD
blob = assemble(code, RADIOSITY)
if not NOFILTER:
    cavelib.commit(d, GLOW, assemble(glow, GLOW) + assemble(filt, FILT) + assemble(after, AFTER))
    # ---- the filter at its own place
    F_GATE, F_CALL, F_OLD = 0x5E6248, 0x5E6284, 0x5E52AC
    HELP, HELP_END, IR_CALL = 0x5E4058, 0x5E44AC, 0x5E65D4
    assert word(F_GATE) == 0x48000040 and word(F_CALL) == bl(F_CALL, F_OLD), "Render's ColourFilter is not skipped as patch_postfx_render.py leaves it"
    assert word(HELP) >> 16 == 0xF821 and word(IR_CALL) != bl(IR_CALL, HELP), "InfraredVision is still called: --no-goggles is missing"
    # SAVE / RESTORE (r3 = room for ten words): the render states the effects use, set as ImmediateModeRenderStatesSet does
    loop = " stdu 1, -144(1)\n mflr 0\n std 0, 160(1)\n std 29, 112(1)\n std 30, 120(1)\n std 31, 128(1)\n mr 31, 3\n lis 29, {TABLE_HI}\n addi 29, 29, {TABLE_LO}\n li 30, 10\n%s:\n"
    done = " addi 29, 29, 2\n addi 31, 31, 4\n addic. 30, 30, -1\n bgt %s\n ld 0, 160(1)\n mtlr 0\n ld 29, 112(1)\n ld 30, 120(1)\n ld 31, 128(1)\n addi 1, 1, 144\n blr\n"
    save = loop % "SLOOP" + " lbz 3, 0(29)\n mr 4, 31\n bl {RS_GET}\n nop\n lbz 3, 0(29)\n lbz 4, 1(29)\n bl {RS_SET}\n nop\n" + done % "SLOOP"
    restore = loop % "RLOOP" + " lbz 3, 0(29)\n lwz 4, 0(31)\n bl {RS_SET}\n nop\n" + done % "RLOOP"
    # QFULL (r3 r4 r5 colour, r6 raster or 0): a quad over the whole screen; QFULLA: r7 = alpha too
    # Only while a camera is open: the 2d draw (0x218b0) turns pixels into screen units only then. The raster and vertex alpha are set before the quad, so what
    # an earlier effect or the copy left does not matter.
    qfull = " li 7, 255\n"
    keep = " stdu 1, -176(1)\n mflr 0\n std 0, 192(1)\n" + "".join(" std %d, %d(1)\n" % (r, 128 + 8 * (r - 3)) for r in range(3, 8))
    qfulla = keep + " li 3, 1\n lis 4, %d\n lwz 4, %d(4)\n bl {RS_SET}\n nop\n li 3, 1\n ld 4, 152(1)\n bl {RS_SET}\n nop\n" % (hi(FRONT), lo(FRONT)) + rs(12, 1)
    qfulla += " ld 7, 128(1)\n ld 8, 136(1)\n ld 9, 144(1)\n ld 6, 152(1)\n ld 10, 160(1)\n clrldi 6, 6, 32\n std 6, 112(1)\n lis 11, %d\n addi 11, 11, %d\n" % (hi(RSGLOBAL), lo(RSGLOBAL))
    qfulla += " lwa 12, 4(11)\n std 12, 120(1)\n lfd 3, 120(1)\n fcfid 3, 3\n frsp 3, 3\n lwa 12, 8(11)\n std 12, 120(1)\n lfd 4, 120(1)\n fcfid 4, 4\n frsp 4, 4\n"
    qfulla += " fsub 1, 3, 3\n fmr 2, 1\n bl {DRAW_QUAD}\n nop\n ld 0, 192(1)\n mtlr 0\n addi 1, 1, 176\n blr\n"
    now = " stdu 1, -%d(1)\n mflr 0\n std 0, %d(1)\n std 30, %d(1)\n addi 3, 1, %d\n bl {SAVE}\n" % (FRAME, FRAME + 16, GPRS, SAVE)
    now += " bl {FILTER}\n nop\n cmpwi 3, 0\n beq NOTNOW\n" + rs(10, 9) + rs(11, 3) + " lwz 3, %d(1)\n lwz 4, %d(1)\n lwz 5, %d(1)\n li 6, 0\n bl {QFULL}\n" % (KQ, KQ + 4, KQ + 8)
    now += " bl {COPY}\n nop\nNOTNOW:\n addi 3, 1, %d\n bl {RESTORE}\n ld 30, %d(1)\n ld 0, %d(1)\n mtlr 0\n addi 1, 1, %d\n blr\n" % (SAVE, GPRS, FRAME + 16, FRAME)
    parts, pos = {}, HELP
    for name, text_ in (("SAVE", save), ("RESTORE", restore), ("QFULL", qfull), ("QFULLA", qfulla), ("NOW", now)):
        parts[name] = (pos, text_)
        targets[name] = pos
        pos += size(text_)
    TABLE = pos
    help_ = b"".join(assemble(t.replace("{TABLE_HI}", str(hi(TABLE))).replace("{TABLE_LO}", str(lo(TABLE))), a) for a, t in parts.values())
    help_ += bytes(x for q in STATES for x in q)
    assert HELP + len(help_) <= HELP_END, "the helpers do not fit"
    help_ += b"\0" * (-len(help_) % 4)
    d[HELP - BASE:HELP - BASE + len(help_)] = help_
    struct.pack_into(">I", d, F_GATE - BASE, 0x41820040)
    struct.pack_into(">I", d, F_CALL - BASE, bl(F_CALL, targets["NOW"]))
    for name in ("SAVE", "RESTORE", "QFULL", "QFULLA"):
        cavelib.define("pfx_" + name.lower(), targets[name])
    assert word(MOBILE_END) == bl(MOBILE_END, SET_MULT), "MobileRender's last call moved"
    struct.pack_into(">I", d, MOBILE_END - BASE, bl(MOBILE_END, AFTER))
assert len(blob) <= END_OLD - RADIOSITY, "does not fit (%d bytes)" % len(blob)
blob += struct.pack(">I", 0x7FE00008) * ((END_OLD - RADIOSITY - len(blob)) // 4)       # trap in the rest
d[RADIOSITY - BASE:END_OLD - BASE] = blob
struct.pack_into(">I", d, GATE - BASE, 0x60000000)
assert word(DARKNESS) == bl(DARKNESS, RADIOSITY)
struct.pack_into(">I", d, DARKNESS - BASE, 0x60000000)
open(dst, "wb").write(d)
print("Radiosity rewritten in place %x..%x | S raster at %x%s | %d bytes" % (RADIOSITY, END_OLD, SRASTER, (" | --ultra" if ULTRA else " | --rt") if RT else "", len(blob)))
