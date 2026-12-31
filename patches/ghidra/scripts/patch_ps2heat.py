"""Heat shimmer only around the heat, as on the PS2 (2026-12-30). Input is never changed. Args: IN.ELF OUT.ELF
(after patch_postfx_render.py --gpu-copy --no-heat-stencil --heat-no-mask and patch_radiosity.py 1.3.0; needs llvm-mc)

PS2 v1.03 CPostEffects::HeatHazeFX 0x516d80 with the mask, checked in the GS dumps 20261222070052 / 070054:
  1. clear Z; a black quad over the screen, SRCALPHA / ONE, alpha 128: colours stay, the top bit of the alpha is set everywhere;
  2. the heat particles (black, alpha 127, no alpha test: TEST 0x5140a): each clears that bit in its WHOLE rectangle, also in front of walls (Z is clear);
  3. copy the picture; 120 pieces of 50 x 50 out of 640 x 448, moved, drawn over it with TEST 0x34008 (only where the bit is clear), mixed with the
     fixed strength 40 / 128, alpha not written.
PS3 (0x5e2158): a stencil mask that made the picture white, left out by the two switches of patch_postfx_render.py: the whole picture shimmered.
Here the mask is the alpha of the picture (A8R8G8B8), with plain blends only and without clearing Z (what is drawn later may still need it):
  ALPHA, first thing (0x5e21fc), for both kinds of heat: black quad alpha 255 SRCALPHA / ONE -> alpha 1, colours untouched. The copy has alpha 1 by itself.
  MASK, at the first state after the camera is open again (0x5e25ec), only with a mask: black quad ZERO / INVSRCCOLOR -> alpha 0; the particles with the copy as
     their picture (alpha 1) and without Z test, SRCALPHA / ONE -> alpha 1 in their rectangles; black quad with alpha 255 - strength (80),
     ZERO / INVSRCCOLOR -> alpha 80 / 255 there and 0 elsewhere.
     1.0.0 and 1.0.1 did this at the copy (0x5e25b4), between RwCameraEndUpdate and RwCameraBeginUpdate: the 2d draw (0x218b0) turns pixels into the screen's
     units only while a camera is open (*0x7cdad8), so the quads covered the top right quarter only and the whole picture shimmered at full strength.
  BLEND, at the last state before the pieces (0x5e26c4): with a mask DESTALPHA / INVDESTALPHA. A piece has the same alpha a as the mask, so the alpha
     stays: a*a + a*(1-a) = a, and pieces may overlap.
  END, at the last state (0x5e3308): alpha back to 1.
Also as on the PS2: 120 pieces, not 180; and the speed of the pieces is a share of the picture's height (PS2 pixels out of 448).
The code lies in the old mask code 0x5e2200..0x5e2540, which nothing reaches any more."""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
BIN = r"C:\msys64\ucrt64\bin"
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
put = lambda va, v: struct.pack_into(">I", d, cavelib.fileoff(d, va), v)
to = lambda at: at + (((word(at) & 0x03FFFFFC) ^ 0x02000000) - 0x02000000)
bl = lambda at, t: 0x48000001 | ((t - at) & 0x03FFFFFC)
hi = lambda a: ((a + 0x8000) >> 16) & 0xFFFF
lo = lambda a: ((a & 0xFFFF) ^ 0x8000) - 0x8000

BLOCK, BLOCK_END, PLAIN = 0x5E2200, 0x5E2540, 0x5E2544
START, COPY_CALL, OPEN_CALL, BLEND_CALL, END_CALL, COUNT, ASK = 0x5E21FC, 0x5E25B4, 0x5E25EC, 0x5E26C4, 0x5E3308, 0x5E2F70, 0x5E67E8
RS_SET, DRAW_QUAD, SYSTEM_RENDER = 0x73D2C, 0x5E11DC, 0x2782D4
RSGLOBAL, STRENGTH, FXMAN, CAMERA = 0xB8927C, 0x7C9C8C, 0x92CC04, 0xA5F398
FLAG = 0xBD479C                      # was the old mask's saved source blend: only the replaced code used it
ONE = 0x5E214C
COPY = cavelib.lookup("copy", 0x74F360)
SAVE, RESTORE, QUAD = (cavelib.lookup("pfx_" + n, 0) for n in ("save", "restore", "qfulla"))
assert SAVE and word(SAVE) >> 16 == 0xF821, "needs patch_radiosity.py 1.3.0"
assert word(START) == 0x41860348 and word(0x5E21F4) == 0x60000000, "HeatHazeFX is not as patch_postfx_render.py --no-heat-stencil leaves it"
assert to(COPY_CALL) == COPY and to(OPEN_CALL) == RS_SET and to(BLEND_CALL) == RS_SET and to(END_CALL) == RS_SET, "HeatHazeFX moved"
assert word(ASK) == 0x38800000, "Render does not call HeatHazeFX without mask: --heat-no-mask is missing"
assert word(COUNT) == 0x2C1600B4, "180 pieces moved"
# RenderHeatHaze 0x26d000: its picture (texture -> raster) becomes the front buffer, whose alpha is 1 everywhere; the switch of pictures in the loop is skipped.
# Without a picture im3d must not have texture positions (flag 1), so "no picture" is not an option here.
PICTURE = {0x26D09C: (0x809A000C, 0x3C80007D), 0x26D0A4: (0x83E40000, 0x83E49D1C), 0x26D7EC: (0x4182008C, 0x4800008C)}
for a, (w, _) in PICTURE.items():
    assert word(a) == w, "RenderHeatHaze moved (%x: %08x)" % (a, word(a))
SPEED = next(a for a in range(0x5E26F8, 0x5E293C, 4) if word(a) & 0xFC1FFFFF == 0xC004000C)      # lfs fN, 0xc(r4): 0.5, times the time step

rs = lambda s, v: " li 3, %d\n li 4, %d\n bl {RS_SET}\n nop\n" % (s, v)
# black quads only: raster 0 or the front buffer (F, alpha 1)
quad = lambda a, front: " li 3, 0\n li 4, 0\n li 5, 0\n li 6, 0\n" + (" lis 6, %d\n lwz 6, %d(6)\n" % (hi(0x7C9D1C), lo(0x7C9D1C)) if front else "") + a + " bl {QUAD}\n"
solid = " li 7, 255\n"
rest = " lis 7, %d\n lwz 7, %d(7)\n subfic 7, 7, 255\n" % (hi(STRENGTH), lo(STRENGTH))        # 255 - strength: alpha * (1 - that) = strength
enter = " stdu 1, -176(1)\n mflr 0\n std 0, 192(1)\n std 31, 160(1)\n"
leave = " ld 31, 160(1)\n ld 0, 192(1)\n mtlr 0\n addi 1, 1, 176\n blr\n"
flag = " lis 11, %d\n lwz 0, %d(11)\n cmpwi 0, 0\n" % (hi(FLAG), lo(FLAG))
code = {}
# in the function's own frame: remember whether there is a mask (cr1), then alpha 1, then on to the part both kinds share
code["FIRST"] = " li 0, 1\n bne 1, WITH\n li 0, 0\nWITH:\n lis 11, %d\n stw 0, %d(11)\n bl {ALPHA}\n b {PLAIN}\n" % (hi(FLAG), lo(FLAG))
code["ALPHA"] = enter + " addi 3, 1, 112\n bl {SAVE}\n" + rs(11, 2) + quad(solid, 0) + " addi 3, 1, 112\n bl {RESTORE}\n" + leave
code["MASK"] = (enter + " bl {RS_SET}\n nop\n" + flag + " beq NOMASK\n addi 3, 1, 112\n bl {SAVE}\n" + rs(10, 1) + rs(11, 4) + quad(solid, 1)
    + " lis 31, %d\n lwz 31, %d(31)\n b MORE\nNEXT:\n mr 3, 31\n lis 4, %d\n lwz 4, %d(4)\n lis 11, %d\n lfs 1, %d(11)\n li 5, 0\n li 6, 1\n bl {SYSTEM_RENDER}\n nop\n lwz 31, 4(31)\nMORE:\n cmpwi 31, 0\n bne NEXT\n"
      % (hi(FXMAN), lo(FXMAN), hi(CAMERA), lo(CAMERA), hi(ONE), lo(ONE))
    + " li 0, 0\n lis 11, %d\n stb 0, %d(11)\n" % (hi(FXMAN + 0xB8), lo(FXMAN + 0xB8))
    + rs(10, 1) + rs(11, 4) + quad(rest, 1) + " addi 3, 1, 112\n bl {RESTORE}\nNOMASK:\n" + leave)
# BLEND: the state it replaces, then with a mask DESTALPHA / INVDESTALPHA; the speed's factor 0.5 * height / 448 into the caller's 0x80(r1)
code["BLEND"] = (enter + " bl {RS_SET}\n nop\n" + flag + " beq SPEEDONLY\n" + rs(10, 7) + rs(11, 8) + "SPEEDONLY:\n lis 11, %d\n lwa 12, %d(11)\n" % (hi(RSGLOBAL + 8), lo(RSGLOBAL + 8))
    + " std 12, 112(1)\n lfd 1, 112(1)\n fcfid 1, 1\n frsp 1, 1\n lis 11, {K_HI}\n lfs 2, {K_LO}(11)\n fmuls 1, 1, 2\n stfs 1, 304(1)\n" + leave)
code["END"] = (enter + " bl {RS_SET}\n nop\n" + flag + " beq DONE\n li 0, 0\n stw 0, %d(11)\n addi 3, 1, 112\n bl {SAVE}\n" % lo(FLAG) + rs(11, 2) + quad(solid, 0)
    + " addi 3, 1, 112\n bl {RESTORE}\nDONE:\n" + leave)

targets = dict(RS_SET=RS_SET, QUAD=QUAD, SYSTEM_RENDER=SYSTEM_RENDER, SAVE=SAVE, RESTORE=RESTORE, PLAIN=PLAIN)
size = lambda t: 4 * sum(1 for l in t.strip("\n").split("\n") if l.strip() and not l.endswith(":"))
pos = BLOCK
for n, t in code.items():
    targets[n] = pos
    pos += size(t)
K = pos                              # 0.5 / 448
assert K + 4 <= BLOCK_END, "does not fit (%d bytes)" % (K + 4 - BLOCK)


def assemble(text, at):
    out, pc = [], at
    text = text.replace("{K_HI}", str(hi(K))).replace("{K_LO}", str(lo(K)))
    for line in text.strip("\n").split("\n"):
        if line.endswith(":"):
            out.append(line)
            continue
        if "{" in line:
            name = line[line.index("{") + 1:line.index("}")]
            off = targets[name] - pc
            line = line.replace("{%s}" % name, ".%+d" % off)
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


blob = b"".join(assemble(t, targets[n]) for n, t in code.items()) + struct.pack(">f", 0.5 / 448)
blob += struct.pack(">I", 0x7FE00008) * ((BLOCK_END - BLOCK - len(blob)) // 4)
o = cavelib.fileoff(d, BLOCK)
d[o:o + len(blob)] = blob
put(START, 0x48000000 | (targets["FIRST"] - START))
put(OPEN_CALL, bl(OPEN_CALL, targets["MASK"]))
put(BLEND_CALL, bl(BLEND_CALL, targets["BLEND"]))
put(END_CALL, bl(END_CALL, targets["END"]))
put(COUNT, 0x2C160078)                                      # 120 pieces
put(SPEED, (word(SPEED) & 0xFFE00000) | 1 << 16 | 0x80)      # lfs fN, 0x80(r1)
put(ASK, 0x38800001)                                        # the heat of things: with the mask again
for a, (_, w) in PICTURE.items():
    put(a, w)                                               # particles with the front buffer: the whole rectangle, alpha 1
open(dst, "wb").write(d)
print("heat shimmer with the PS2's mask: %d of %d bytes at %#x; speed at %#x" % (K + 4 - BLOCK, BLOCK_END - BLOCK, BLOCK, SPEED))
