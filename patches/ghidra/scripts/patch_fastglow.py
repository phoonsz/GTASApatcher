"""The PS2 glow and colour filter with fewer passes over the whole screen and the same picture (2026-12-31). Args: IN.ELF OUT.ELF
(after patch_postfx_render.py --gpu-copy, patch_radiosity.py 1.3 without --rt and patch_ps2blur.py)

Measured on a PS3: these effects take 7.3 ms of the RSX in every frame, everywhere. They draw over the whole 1280x720 screen 12 times, 6 of them for nothing:
  0x5e5b00 scene -> F (front buffer picture)   ps2blur copies the same scene again before it draws: left out when ps2blur runs and nothing asks for F before
                                                (0x5e54e0, flag 0xbd47f5; ps2blur runs when 0x7c9d20 is set)
  0x5e3664 scene -> F at the start of the glow  the filter's place (0x5e4250) made the same copy: left out when no effect drew in between
  0x5e3794 scene -> S                           only the corner W/2 is read: scissor W/2 + 8, H/2 + 8
  0x5e3a4c scene -> S                           only the corner W/4 is read: scissor W/4 + 8, H/4 + 8
  0x5e3ae0 F -> scene, puts the scene back      only the corner W/2 + 1 was drawn on: 5/8 of the width and height
  0x5e3c14 scene -> F at the end                read by the heat shimmer (0x5e2158), which now asks for it first, and by the shimmer of particles
                                                (0x26d0a4, in the next frame): made as before for three frames after those were drawn
The game never uses its scissor command 0x20; selecting a target (0x55938) sets the whole target again. State: 20 bytes at STATE."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib
from patch_ps2tabs import NOP, BLR, MFLR, MTLR, BR, ENTER, LEAVE, TOOLS, addi, asm, checked, cmpwi, ld, link32, lis, lbz, li, lwz, std, stdu, stub

STATE = 0xC2D350
SAME, CUT, PEND, HEAT = (STATE + 4 * i for i in range(4))               # F is the scene; copy only a corner; F is old; frames to go with the last copy
HI = lambda a: (a + 0x8000) >> 16
LO = lambda a: a - (HI(a) << 16)
QSUB, SELECT, HAZE, FULL = 0x5E3D34, 0x5685C, 0x5E2158, 0xC47E00
GAME = {"mutex_lock": 0x1AEE4, "mutex_unlock": 0x1AF10, "queue_run": 0x56EEC, "queue_wrap": 0x57A70}
stw = lambda r, o, a: 36 << 26 | r << 21 | a << 16 | o & 0xFFFF
stfd = lambda f, o, a: 54 << 26 | f << 21 | a << 16 | o
lfd = lambda f, o, a: 50 << 26 | f << 21 | a << 16 | o


def put(at, value, base=12, tmp=11): return [lis(base, HI(at)), li(tmp, value), stw(tmp, LO(at), base)]
def get(at, r=11): return [lis(12, HI(at)), lwz(r, LO(at), 12)]


def compiled():
    tmp = tempfile.mkdtemp(prefix="fastglow_"); obj = os.path.join(tmp, "g.o")
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec", "-Os", "-ffreestanding", "-fno-builtin",
                    "-fno-pic", "-fno-jump-tables", "-msoft-float", "-c", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fastglow", "fastglow.c"), "-o", obj],
                   check=True, env=dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"]))
    o = open(obj, "rb").read(); shutil.rmtree(tmp, ignore_errors=True); checked(o)
    return o


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    def to(va):
        w = word(va); assert w >> 26 == 18 and w & 3 == 1, "no call at %x" % va
        return va + ((w & 0x3FFFFFC ^ 0x2000000) - 0x2000000)
    copy = to(0x5E5B00)
    assert word(copy) == 0xF821FF41 and word(copy + 0x14) == 0x3C60007D and word(copy + 0x18) == 0x80639D1C, "patch_postfx_render.py --gpu-copy"
    blur = to(0x5E6284); assert word(0x5E6248) == 0x41820040 and word(0x5E6218) == 0x88E79D20, "the colour filter's place"
    assert word(blur) == 0xF821FEE1 and any(word(a) == call(a, copy) for a in range(blur, blur + 0x400, 4)), "patch_ps2blur.py"
    for va in (0x5E4250, 0x5E3664, 0x5E3794, 0x5E3A4C, 0x5E3C14): assert to(va) == copy, "patch_radiosity.py: %x" % va
    assert to(0x5E3660) == to(0x5E3AE0) == QSUB and [word(a) for a in (0x5E3AAC, 0x5E3AB8, 0x5E3ABC, 0x5E3AC0, 0x5E3AC4, 0x5E3AC8)] == [
        0xD0BD0030, 0xD0BD0050, 0xD0BD0068, 0xD0BD006C, 0x7F6BDB78, 0x7F8CE378], "the scene is put back"
    assert to(0x3536C) == SELECT and word(0x26D0A0) == 0x63E30000 and word(0x26D0A4) in (0x83E49D1C, 0x83E40000)
    shimmer = word(0x26D0A4) == 0x83E49D1C                               # patch_ps2heat.py: the shimmer of particles reads F; without it it never does
    assert word(0x55D60 + 0) >> 16 == 0xF821 and struct.unpack_from(">I", d, cavelib.fileoff(d, 0x752B98))[0] == 0x55D60, "the scissor command"
    draws = {va: to(va) for va in (0x5E62C4, 0x5E649C, 0x5E64A4, 0x5E653C, 0x5E65D4)}
    haze = {va: to(va) for va in (0x5E6778, 0x5E67A0, 0x5E67C8, 0x5E67EC, 0xC51D6C) if word(va)}      # 0xc51d6c: patch_raingrain.py, when it is there
    base = cavelib.cave(d); stubs, at = asm(base, [w for n, a in GAME.items() for w in stub(n, a)])
    blob, c = link32(compiled(), base + len(stubs), at); blob += bytes(-len(blob) % 4)
    FR = [stdu(1, -0x80, 1), MFLR, std(0, 0x90, 1)]; BACK = [ld(0, 0x90, 1), MTLR, addi(1, 1, 0x80), BLR]
    code = ["first:", *put(SAME, 0), stw(11, LO(PEND), 12), lis(12, 0xBD), lbz(11, 0x47F5, 12), cmpwi(11, 0), ("bne", "copy"),
            lis(12, 0x7D), lbz(11, -0x62E0, 12), cmpwi(11, 0), ("beq", "copy"), BLR, "copy:", ("b", copy),
            "now:", *put(SAME, 1), ("b", copy),
            "glow:", *get(SAME), cmpwi(11, 0), ("beq", "copy"), *put(SAME, 0), BLR,
            "filter:", *put(SAME, 0, 4, 3), ("b", QSUB),                 # r6..r12 are its arguments
            "half:", *FR, *put(CUT, 1), ("bl", copy), *put(CUT, 0), *BACK,
            "quarter:", *FR, *put(CUT, 2), ("bl", copy), *put(CUT, 0), *BACK,
            "select:", *FR, ("bl", SELECT), NOP, *get(CUT, 3), cmpwi(3, 0), ("beq", "whole"), ("bl", "cut"), "whole:", *BACK,
            "cut:", *ENTER, ("bl", c["cut"]), *LEAVE, BLR,
            "back:", 0x7D636378, 0x70630007, ("bne", "all"),  # or r3, r11, r12; andi. r3, r3, 7
            0x1D6B0005, 0x1D8C0005, 0x7D6B1E70, 0x7D8C1E70, lis(3, 0x3F20), stw(3, 0x30, 29), stw(3, 0x50, 29), stw(3, 0x68, 29), stw(3, 0x6C, 29), "all:", ("b", QSUB),
            "last:", *get(HEAT), cmpwi(11, 0), ("beq", "later"), addi(11, 11, -1), stw(11, LO(HEAT), 12), ("b", copy), "later:", *put(PEND, 1), BLR,
            "shimmer:", 0x83E49D1C, *put(HEAT, 3, 4, 0), ("b", 0x26D0A8),
            "ask:", *get(PEND), cmpwi(11, 0), 0x4D820020,                # beqlr
            stdu(1, -0xC0, 1), MFLR, std(0, 0xD0, 1)] + [std(r, 0x70 + 8 * (r - 3), 1) for r in range(3, 9)] + [stfd(f, 0xA0 + 8 * (f - 1), 1) for f in (1, 2, 3)]
    code += [*put(PEND, 0), ("bl", copy)] + [ld(r, 0x70 + 8 * (r - 3), 1) for r in range(3, 9)] + [lfd(f, 0xA0 + 8 * (f - 1), 1) for f in (1, 2, 3)]
    code += [ld(0, 0xD0, 1), MTLR, addi(1, 1, 0xC0), BLR]
    for va, t in draws.items(): code += ["x%x:" % va, *put(SAME, 0), ("b", t)]
    for va, t in haze.items(): code += ["x%x:" % va, MFLR, stdu(1, -0x80, 1), std(0, 0x90, 1), ("bl", "ask"), ld(0, 0x90, 1), MTLR, addi(1, 1, 0x80), ("b", t)]
    code, lab = asm(base + len(stubs) + len(blob), code)
    blob = stubs + blob + code; cavelib.commit(d, base, blob)
    sites = {0x5E5B00: "first", 0x5E4250: "now", 0x5E3664: "glow", 0x5E3660: "filter", 0x5E3794: "half", 0x5E3A4C: "quarter", 0x3536C: "select", 0x5E3AE0: "back",
             0x5E3C14: "last", **{va: "x%x" % va for va in (*draws, *haze)}}
    for va, n in sites.items(): struct.pack_into(">I", d, cavelib.fileoff(d, va), call(va, lab[n]))
    if shimmer: struct.pack_into(">I", d, cavelib.fileoff(d, 0x26D0A4), call(0x26D0A4, lab["shimmer"]) & ~1)
    open(dst, "wb").write(d)
    print("fastglow: %d bytes at %#x" % (len(blob), base))


if __name__ == "__main__":
    main(*sys.argv[1:3])
