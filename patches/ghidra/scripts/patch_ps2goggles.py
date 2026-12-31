"""Night vision and infrared goggles as on the PS2. Input is never changed. Args: IN.ELF OUT.ELF
After patch_radiosity.py (1.3.0: its helpers and its filter). Needs C:\\msys64\\ucrt64\\bin for llvm-mc / llvm-objcopy.

PS2 v1.03, CPostEffects::Render 0x513b10: after the colour filter and before the glow, each with its grain behind it.
  Night vision 0x515f20 (colour 0 130 0): while it warms up (a count from 50 down), picture += picture * 4 / 128 that many times; then, with blending off,
    picture = picture * colour / 128 (0x519cf0: PRIM 0x116, MODULATE), so only the green channel is left. Grain 16.
  Infrared 0x5162b0 (colours 110 40 60 and 100 0 200): four times picture += picture moved by (-r -r) (r -r) (r r) (-r r) * colour / 255, r = 0.003 of a texture
    of 1024 x 512, each from the result of the one before (the PS2 draws the frame buffer onto itself); then picture * second colour / 128. Grain 24.
PS3: MobileRender tinted the last pass instead (0x5e7660..0x5e7830: other channels x 0.125, red and blue x 6 for infrared), after glow, haze and water. That
part is left out now and the two effects are drawn from Render's own calls (0x5e653c, 0x5e65d4), which patch_grain.py uses for the grain: this goes on to it.
The PS2 samples the layers with the NEAREST filter (state 9 = 1), so a layer moves by whole pixels and stays sharp. Here the front buffer is always smoothed (its texture's
filter is shared with the glow), so the shift is made a whole number of pixels: then smoothing changes nothing (1.0.2; 1.0.1 moved 6.1 and 2.5 pixels: four times blurred).
Strength (1.0.1, 2026-12-30): a textured 2D picture of RenderWare gets colour * 128 / 255 (GS dumps: white arrives as 128, plain ones keep their value), so the layers and the
warm-up have half the strength 1.0.0 gave them; the two last quads (0x519cf0) write the GS themselves: colour / 128.
Colours above 128 of 128 need a second, added quad (a PS3 colour ends at 1.0). The warm-up is drawn as doublings instead of up to 50 quads: same factor."""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
BASE = 0x10000
BIN = r"C:\msys64\ucrt64\bin"
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
bl = lambda at, to: 0x48000001 | ((to - at) & 0x03FFFFFC)
to = lambda at: at + ((word(at) & 0x03FFFFFC) ^ 0x02000000) - 0x02000000
hi = lambda v: (v + 0x8000) >> 16
lo = lambda v: v - (hi(v) << 16)

NV_CALL, IR_CALL, BODY, BODY_END = 0x5E653C, 0x5E65D4, 0x5E44B0, 0x5E4A20       # the body of the game's NightVision: nothing calls it
TINT, TINT_END = 0x5E7660, 0x5E7830                              # MobileRender's goggles
FRONT, QUAD, RS_SET = 0x7C9D1C, 0xBD466C + 136, 0x73D2C
COUNT, STEP = 0xBD4804, 0xA77E1C                                 # warm-up count; CTimer::ms_fTimeStep
NV_GRAIN, IR_GRAIN = 0x7C9CAC, 0x7C9CB4
UV_OFFS = (20, 24, 48, 52, 76, 80, 104, 108)                     # u v of the corners 0: left top, 1: right top, 2: left bottom, 3: right bottom
COPY = cavelib.lookup("copy", 0x74F360)
SAVE, RESTORE, QFULL = (cavelib.lookup("pfx_" + n, 0) for n in ("save", "restore", "qfull"))
assert SAVE and word(SAVE) >> 16 == 0xF821, "needs patch_radiosity.py 1.3.0"
assert word(BODY) >> 16 == 0xF821 and word(NV_CALL) >> 26 == 18 and word(IR_CALL) >> 26 == 18, "patch_grain.py's calls are not there"
assert to(NV_CALL) != BODY and to(IR_CALL) != 0x5E4058, "Render still calls the game's goggles: --no-goggles is missing"
assert word(TINT) == 0x3C6000BD and word(TINT - 4) == 0x480001D4, "MobileRender's goggles moved"
FRAME, BUF, UVS, REGS, TMP, SHIFT = 288, 112, 152, 184, 224, 232
rs = lambda state, value: " li 3, %d\n li 4, %d\n bl {RS_SET}\n nop\n" % (state, value)
full = lambda r, g, b, raster: " li 3, %d\n li 4, %d\n li 5, %d\n %s\n bl {QFULL}\n" % (r, g, b, "mr 6, 31" if raster else "li 6, 0")
COPYIT = " bl {COPY}\n nop\n"
enter = """ stdu 1, -%d(1)
 mflr 0
 std 0, %d(1)
 std 29, %d(1)
 std 30, %d(1)
 std 31, %d(1)
 stfd 31, %d(1)
 lis 3, %d
 lwz 31, %d(3)
 addi 3, 1, %d
 bl {SAVE}
""" % (FRAME, FRAME + 16, REGS, REGS + 8, REGS + 16, REGS + 24, hi(FRONT), lo(FRONT), BUF)
leave = """ addi 3, 1, %d
 bl {RESTORE}
 ld 0, %d(1)
 mtlr 0
 ld 29, %d(1)
 ld 30, %d(1)
 ld 31, %d(1)
 lfd 31, %d(1)
 addi 1, 1, %d
""" % (BUF, FRAME + 16, REGS, REGS + 8, REGS + 16, REGS + 24, FRAME)
con = lambda n: " lfs %d, {%s}(11)\n"

F32 = dict(one=1.0, two=2.0, half=0.5, gain=1.03125, white=255.0, u=0.003 * 1024 / 640, v=0.003 * 512 / 448)
KP = {n: 4 * i for i, n in enumerate(F32)}
base = " lis 11, {KHI}\n addi 11, 11, {KLO}\n"
k = lambda f, n: " lfs %d, %d(11)\n" % (f, KP[n])
night = enter + """ lis 12, %d
 lfs 1, %d(12)
 fsub 0, 0, 0
 fcmpu 0, 1, 0
 ble WARM
 lis 9, %d
 lfs 2, %d(9)
 fsubs 1, 1, 2
 fsub 3, 1, 0
 fsel 1, 3, 1, 0
 stfs 1, %d(12)
 fctiwz 1, 1
 stfd 1, %d(1)
 lwz 9, %d(1)
""" % (hi(COUNT), lo(COUNT), hi(STEP), lo(STEP), lo(COUNT), TMP, TMP + 4)
night += base + k(31, "one") + k(2, "gain") + " cmpwi 9, 0\n ble WARM\nPOWER:\n fmuls 31, 31, 2\n addic. 9, 9, -1\n bgt POWER\n" + rs(10, 9) + rs(11, 2)
night += "DOUBLE:\n" + base + k(2, "two") + " fcmpu 0, 31, 2\n blt LAST\n" + full(255, 255, 255, 0) + base + k(2, "half") + " fmuls 31, 31, 2\n b DOUBLE\nLAST:\n"
night += k(1, "one") + " fsubs 1, 31, 1\n" + k(2, "white") + " fmuls 1, 1, 2\n fctiw 1, 1\n stfd 1, %d(1)\n lwz 3, %d(1)\n mr 4, 3\n mr 5, 3\n li 6, 0\n bl {QFULL}\nWARM:\n" % (TMP, TMP + 4)
night += COPYIT + rs(10, 2) + rs(11, 1) + full(0, 255, 0, 1) + rs(11, 2) + full(0, 130 * 255 // 128 - 255, 0, 1) + leave + " b {GRAIN_NV}\n"
infra = enter + " lis 29, %d\n addi 29, 29, %d\n" % (hi(QUAD), lo(QUAD)) + "".join(" lwz 5, %d(29)\n stw 5, %d(1)\n" % (o, UVS + 4 * i) for i, o in enumerate(UV_OFFS))
# the shift in whole pixels of this screen: trunc(share * size + 0.5) / size
infra += base + " lis 9, %d\n addi 9, 9, %d\n" % (hi(0xB8927C), lo(0xB8927C))
for n, (name, at) in enumerate((("u", 4), ("v", 8))):
    infra += " lwa 10, %d(9)\n std 10, %d(1)\n lfd 3, %d(1)\n fcfid 3, 3\n frsp 3, 3\n" % (at, TMP, TMP) + k(1, name) + k(2, "half")
    infra += " fmadds 1, 1, 3, 2\n fctidz 1, 1\n fcfid 1, 1\n frsp 1, 1\n fdivs 1, 1, 3\n stfs 1, %d(1)\n" % (SHIFT + 4 * n)
infra += " li 30, 0\nLAYER:\n" + COPYIT + base + " lfs 1, %d(1)\n lfs 2, %d(1)\n" % (SHIFT, SHIFT + 4) + k(3, "one")
infra += " addi 9, 30, 1\n andi. 9, 9, 2\n bne RIGHT\n fneg 1, 1\nRIGHT:\n cmpwi 30, 2\n bge LOW\n fneg 2, 2\nLOW:\n fadds 5, 1, 3\n fadds 6, 2, 3\n"        # u: - + + -, v: - - + +
infra += "".join(" stfs %d, %d(29)\n" % q for q in zip((1, 2, 5, 2, 1, 6, 5, 6), UV_OFFS))
infra += rs(10, 2) + rs(11, 2) + full(110, 40, 60, 1) + " addi 30, 30, 1\n cmpwi 30, 4\n blt LAYER\n"
infra += " fsub 1, 1, 1\n" + base + k(3, "one") + "".join(" stfs %d, %d(29)\n" % q for q in zip((1, 1, 3, 1, 1, 3, 3, 3), UV_OFFS))
infra += COPYIT + rs(10, 2) + rs(11, 1) + full(100 * 255 // 128, 0, 255, 1) + rs(11, 2) + full(0, 0, 200 * 255 // 128 - 255, 1)
infra += "".join(" lwz 5, %d(1)\n stw 5, %d(29)\n" % (UVS + 4 * i, o) for i, o in enumerate(UV_OFFS)) + leave + " b {GRAIN_IR}\n"

size = lambda text: 4 * sum(1 for l in text.split("\n") if l.strip() and not l.endswith(":"))
NIGHT, INFRA = BODY, BODY + size(night)
CONST = INFRA + size(infra)
targets = dict(RS_SET=RS_SET, SAVE=SAVE, RESTORE=RESTORE, QFULL=QFULL, COPY=COPY, GRAIN_NV=to(NV_CALL), GRAIN_IR=to(IR_CALL))


def assemble(text, at):
    out, pc = [], at
    for line in text.strip("\n").replace("{KHI}", str(hi(CONST))).replace("{KLO}", str(lo(CONST))).split("\n"):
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
        subprocess.run([BIN + r"\llvm-mc", "--triple=powerpc64", "--mcpu=pwr7", "-filetype=obj", "-o", o, s], check=True)
        subprocess.run([BIN + r"\llvm-objcopy", "-O", "binary", "--only-section=.text", o, b], check=True)
        blob = open(b, "rb").read()
    assert len(blob) == pc - at, "an instruction did not assemble to one word"
    return blob


blob = assemble(night, NIGHT) + assemble(infra, INFRA) + struct.pack(">%df" % len(F32), *F32.values())
assert BODY + len(blob) <= BODY_END, "does not fit (%d bytes)" % len(blob)
d[BODY - BASE:BODY - BASE + len(blob)] = blob
put = lambda va, x: struct.pack_into(">I", d, cavelib.fileoff(d, va), x)
put(NV_CALL, bl(NV_CALL, NIGHT))
put(IR_CALL, bl(IR_CALL, INFRA))
put(TINT, 0x48000000 | (TINT_END - TINT))
# grain strengths of the PS2 (data segment)
off, va = struct.unpack_from(">QQ", d, struct.unpack_from(">Q", d, 32)[0] + 56 + 8)
for at, old, new in ((NV_GRAIN, 48, 16), (IR_GRAIN, 64, 24)):
    assert struct.unpack_from(">I", d, off + at - va)[0] == old, "grain strength moved"
    struct.pack_into(">I", d, off + at - va, new)
open(dst, "wb").write(d)
print("goggles of the PS2: night vision %x, infrared %x, %d of %d bytes" % (NIGHT, INFRA, len(blob), BODY_END - BODY))
