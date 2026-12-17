"""PS2 moon phases (SkyGfx's moon mask fix, done the PS3 way). Input is never changed. Args: IN.ELF OUT.ELF

PS2 / Android CClouds::Render (PS3 0x5c5270) draws the moon in three sprites (CSprite::RenderOneXLUSprite 0x5fd730):
  1. black sprite, no texture, alpha 255, blend SRCALPHA/ONE      -> destination alpha = 1 over the moon
  2. mask "lunarm" (texture alpha 0 in a disc, 255 around it), alpha 255, SRCALPHA/ONE, moved sideways by
     (GetGameClockDays() / 31 - 0.5) * moon size * 5.4                      (call at 0x5c5680)
  3. moon "coronamoon", blend DESTALPHA/ONE: shows only where the mask left destination alpha 1.
On the PS2 the GS writes the fragment alpha straight into the frame buffer (alpha blending only mixes the colour),
so after 2. the destination alpha IS the mask alpha and the moon gets its phase. PC lost it (SkyGfx main.cpp,
renderMoonMask) because (a) the alpha test threw away the mask's alpha-0 texels and (b) the alpha channel was blended
like the colour (a*a + dst = 1). The PS3 has both faults:
  (a) the mask raster has alpha, so _rwGLHandleBlend turns on GL_ALPHA_TEST (bit 0 of curShaderStateFlags 0x7d9938)
      and AssignShader 0x3c690 queues rqSetAlphaTest(GREATER, 0.2) for the draw;
  (b) the render-queue blend state (handler rqBlendFunc 0x53d24, pending factors 0x7e44fc +0 src / +8 dst) is sent by
      the state flush 0x540c4 with cellGcmSetBlendFunc(ctx, src, dst, src, dst) (0x541ac): alpha = colour factors.
  The scene target is A8R8G8B8 (alt render target 0x77ec04 made by 0x56360(w, h, 1, 2) -> surface colour format 8 in
  0x555c4; colour mask 0x1010101, blend equation FUNC_ADD for both), so destination alpha exists.
This patch (like SkyGfx, only around the mask draw):
  - 0x5c5680 bl RenderOneXLUSprite -> a wrapper: clear the alpha test bit, queue rqBlendFunc (command 0x24) with
    SRC_ALPHA / ONE for the colour and, in the spare bits of the source word, separate alpha factors; draw; queue the
    plain SRC_ALPHA / ONE again (= RW's current state) and put the alpha test bit back as it was.
  - rqBlendFunc 0x53d24 -> a copy that also keeps alpha factors in the unused words +4 / +0xc of the pending state
    (bit 16 set = separate; 0 = same as colour, so every game blend stays exactly as before);
  - the flush 0x541a4/0x541a8 (ori r6,r4 / ori r7,r5) -> bl a routine that takes the alpha factors from +4 / +0xc
    when bit 16 is set, else the colour factors (the original).
Alpha factors for the mask: ONE / ZERO = the PS2 (destination alpha = mask alpha). SkyGfx uses SRCALPHA / ZERO
(alpha squared), which only differs on the few half-transparent texels at the mask's edge: --skygfx picks it."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

args = [a for a in sys.argv[1:] if not a.startswith("--")]
src, dst = args[:2]
SKYGFX = "--skygfx" in sys.argv
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
put = lambda va, x: struct.pack_into(">I", d, cavelib.fileoff(d, va), x)
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
bl = lambda frm, to: b(frm, to) | 1

# ---- game addresses (checked below)
CALL, SPRITE = 0x5C5680, 0x5FD730             # mask draw in CClouds::Render, CSprite::RenderOneXLUSprite
RS_SET = 0x73D2C
HANDLER, MAP = 0x53D24, 0x53A00               # rqBlendFunc handler, RQ factor -> GCM factor
FLUSH, GCM_BLEND = 0x541A4, 0x636CAC          # ori r6,r4 / ori r7,r5 before cellGcmSetBlendFunc
SHADER_FLAGS = 0x7D9938                       # curShaderStateFlags, bit 0 = GL_ALPHA_TEST
RQ_PTR = 0x77EF5C                             # renderQueue
MUTEX_LOCK, MUTEX_UNLOCK, RQ_PROCESS, RQ_FLUSH = 0x1AEE4, 0x1AF10, 0x56EEC, 0x57A70
CMD_BLEND = 0x24
RQ_ZERO, RQ_ONE, RQ_SRCALPHA = 0, 1, 4        # RQ blend factors (0x53a00: 0, 1, 0x302)

# CClouds::Render: lunarm raster, SRCBLEND SRCALPHA, DESTBLEND ONE, ..., mask draw, then SRCBLEND DESTALPHA
assert word(CALL) == bl(CALL, SPRITE) and word(CALL + 4) == 0x60000000, "not bl RenderOneXLUSprite at 0x5c5680"
assert word(0x5C55AC) == bl(0x5C55AC, SPRITE), "black moon sprite call moved"
assert [word(a) for a in (0x5C55CC, 0x5C55D0, 0x5C55DC, 0x5C55E0)] == [0x3860000A, 0x38800005, 0x3860000B, 0x38800002], \
    "mask blend is not SRCALPHA / ONE"
assert word(0x5C55D4) == bl(0x5C55D4, RS_SET) and word(0x5C55E4) == bl(0x5C55E4, RS_SET)
assert [word(a) for a in (0x5C5688, 0x5C568C)] == [0x3860000A, 0x38800007], "moon is not drawn with DESTALPHA"
# stack arguments of the call (intensity 0x70, alpha 0x80, flips 0x88 / 0x90): the wrapper copies 0x70..0x9f
assert [word(a) for a in range(0x5C5634, 0x5C5644, 4)] == [0xFBC10070, 0xFB410080, 0xFBC10088, 0xFBC10090]
# rqBlendFunc handler (original, so this patch is not applied twice)
assert word(HANDLER) == 0xF821FF81, "rqBlendFunc 0x53d24 already patched"
assert word(0x53D50) == bl(0x53D50, MAP) and word(0x53D6C) == bl(0x53D6C, MAP)
assert word(0x53D74) == 0x308544FC and word(0x53D9C) == 0x93E544FC and word(0x53DA0) == 0x90640008, "pending blend moved"
assert word(0x53DA4) == 0x98E6EE1C, "blend dirty byte moved"
# flush: r31 = 0x7e44fc, r4 / r5 = colour factors, then cellGcmSetBlendFunc(ctx, r4, r5, r6, r7)
assert word(0x54154) == 0x33FF44FC and word(0x5419C) == 0x5484043E and word(0x541A0) == 0x54A5043E
assert word(FLUSH) == 0x60860000 and word(FLUSH + 4) == 0x60A70000, "not ori r6,r4 / ori r7,r5 at 0x541a4"
assert word(FLUSH + 8) == bl(FLUSH + 8, GCM_BLEND)
assert word(0x541BC) == 0x80BF0004 and word(0x541D4) == 0x80BF000C, "the flush no longer copies all 16 bytes"
# queueing as in AssignShader 0x3c6d8.. (command id, work pointer +0x298, ApplyQueued)
assert word(0x3C6E4) == 0x809FEF5C and word(0x3C6E8) == 0x9064029C and word(0x3C6F0) == 0x80840298
assert word(0x3C764) == bl(0x3C764, MUTEX_LOCK) and word(0x3C7AC) == bl(0x3C7AC, MUTEX_UNLOCK)
assert word(0x3C7C4) == bl(0x3C7C4, RQ_PROCESS) and word(0x3C7E4) == bl(0x3C7E4, RQ_FLUSH)
assert word(0x24850) == 0x38E00024, "rqBlendFunc is not command 0x24"
assert word(0x3C8A8) == 0x57E307FE, "AssignShader does not test bit 0 for the alpha test"

# ---- mini assembler
D = lambda op, rt, ra, imm: op << 26 | rt << 21 | ra << 16 | (imm & 0xFFFF)
X = lambda rs, ra, rb, xo, rc=0: 31 << 26 | rs << 21 | ra << 16 | rb << 11 | xo << 1 | rc
li = lambda r, v: D(14, r, 0, v)
addi = lambda r, a, v: D(14, r, a, v)
lis = lambda r, v: D(15, r, 0, v)
ori = lambda a, s, v: D(24, s, a, v)
oris = lambda a, s, v: D(25, s, a, v)
andis_ = lambda a, s, v: D(29, s, a, v)
lwz = lambda r, off, a: D(32, r, a, off)
lbz = lambda r, off, a: D(34, r, a, off)
stw = lambda r, off, a: D(36, r, a, off)
stb = lambda r, off, a: D(38, r, a, off)
lfd = lambda f, off, a: D(50, f, a, off)
stfd = lambda f, off, a: D(54, f, a, off)
ld = lambda r, off, a: D(58, r, a, off & ~3)
std = lambda r, off, a: D(62, r, a, off & ~3)
stdu = lambda r, off, a: D(62, r, a, off & ~3) | 1
cmpwi = lambda r, v: D(11, 0, r, v)
cmpw = lambda a, c: X(0, a, c, 0)
cmplw = lambda a, c: X(0, a, c, 32)
mr = lambda a, s: X(s, a, s, 444)
subf = lambda t, a, c: X(t, a, c, 40)
add = lambda t, a, c: X(t, a, c, 266)
extsw = lambda a, s: X(s, a, 0, 986)
lwarx = lambda t, a, c: X(t, a, c, 20)
stwcx_ = lambda s, a, c: X(s, a, c, 150, 1)
rlwinm = lambda a, s, sh, mb, me, rc=0: 21 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1 | rc
rlwimi = lambda a, s, sh, mb, me: 20 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1
MFLR0, MTLR0, BLR, NOP, SYNC, ISYNC = 0x7C0802A6, 0x7C0803A6, 0x4E800020, 0x60000000, 0x7C0004AC, 0x4C00012C
BEQ, BNE, BLE = (12, 2), (4, 2), (4, 1)
ha = lambda a: ((a + 0x8000) >> 16) & 0xFFFF
lo = lambda a: a & 0xFFFF

code, labels = [], {}
def mark(n): labels[n] = len(code)
def emit(*w): code.extend(w)

ALPHA_SRC = RQ_SRCALPHA if SKYGFX else RQ_ONE
MASK_SRC = RQ_SRCALPHA | (ALPHA_SRC + 1) << 8 | (RQ_ZERO + 1) << 16    # colour SRC_ALPHA, alpha ALPHA_SRC / ZERO

# --- wrapper of the mask draw (main thread). Frame 0x160: 0x70..0x9f the call's stack arguments (copied from the
# caller's frame), 0xa0..0xdf f1..f8, 0xe0..0x11f r3..r10, 0x120 saved shader flags.
F = 0x160
mark("wrap")
emit(MFLR0, std(0, 0x10, 1), stdu(1, -F, 1))
for off in range(0x70, 0xA0, 8):
    emit(ld(11, F + off, 1), std(11, off, 1))
for i in range(8):
    emit(stfd(1 + i, 0xA0 + 8 * i, 1))
for i in range(8):
    emit(std(3 + i, 0xE0 + 8 * i, 1))
emit(lis(11, ha(SHADER_FLAGS)), lwz(12, lo(SHADER_FLAGS), 11), stw(12, 0x120, 1),
     rlwinm(12, 12, 0, 0, 30), stw(12, lo(SHADER_FLAGS), 11))              # alpha test off (= ALWAYS)
emit(lis(3, MASK_SRC >> 16), ori(3, 3, MASK_SRC & 0xFFFF), li(4, RQ_ONE), ("bl", "queue"))
for i in range(8):
    emit(lfd(1 + i, 0xA0 + 8 * i, 1))
for i in range(8):
    emit(ld(3 + i, 0xE0 + 8 * i, 1))
emit(("bl", SPRITE))
emit(li(3, RQ_SRCALPHA), li(4, RQ_ONE), ("bl", "queue"))                     # back to RW's SRCALPHA / ONE
emit(lis(11, ha(SHADER_FLAGS)), lwz(12, lo(SHADER_FLAGS), 11), lwz(0, 0x120, 1),
     rlwimi(12, 0, 0, 31, 31), stw(12, lo(SHADER_FLAGS), 11))              # alpha test bit as it was
emit(addi(1, 1, F), ld(0, 0x10, 1), MTLR0, BLR)

# --- queue rqBlendFunc(r3, r4): as AssignShader queues its commands (0x3c6d8..0x3c7e8)
mark("queue")
emit(MFLR0, std(0, 0x10, 1), stdu(1, -0x80, 1), std(31, 0x78, 1), std(30, 0x70, 1), std(29, 0x68, 1),
     mr(30, 3), mr(29, 4), lis(31, ha(RQ_PTR)), lwz(31, lo(RQ_PTR), 31),
     li(3, CMD_BLEND), stw(3, 0x29C, 31), lwz(4, 0x298, 31), stw(3, 0, 4), stw(30, 4, 4), stw(29, 8, 4),
     addi(4, 4, 12), stw(4, 0x298, 31),
     lbz(3, 0x27D, 31), cmpwi(3, 0), ("bc", BEQ, "q1"), lwz(3, 0x280, 31), ("bl", MUTEX_LOCK), NOP)
mark("q1")
emit(lwz(4, 0x298, 31), addi(3, 31, 0x294), lwz(5, 0x294, 31), subf(4, 5, 4), SYNC)
mark("q2")
emit(lwarx(5, 0, 3), add(0, 4, 5), stwcx_(0, 0, 3), ("bc", BNE, "q2"), ISYNC,
     lbz(3, 0x27D, 31), cmpwi(3, 0), ("bc", BEQ, "q3"), lwz(3, 0x280, 31), ("bl", MUTEX_UNLOCK), NOP)
mark("q3")
emit(lbz(3, 0x27C, 31), cmpwi(3, 0), ("bc", BNE, "q4"), mr(3, 31), ("bl", RQ_PROCESS), NOP)
mark("q4")
emit(lwz(3, 0x294, 31), lwz(4, 0x288, 31), addi(3, 3, 0x400), cmplw(3, 4), ("bc", BLE, "q5"),
     mr(3, 31), ("bl", RQ_FLUSH), NOP)
mark("q5")
emit(ld(29, 0x68, 1), ld(30, 0x70, 1), ld(31, 0x78, 1), addi(1, 1, 0x80), ld(0, 0x10, 1), MTLR0, BLR)

# --- rqBlendFunc handler (render thread), r3 = char **data. Source word: bits 0-7 colour factor, 8-15 alpha source
# factor + 1, 16-23 alpha destination factor + 1 (0 = as the colour). Pending: +0 src, +4 alpha src, +8 dst,
# +0xc alpha dst; alpha words are factor | 0x10000 when separate, else 0.
PEND = 0x7E44FC
mark("handler")
emit(MFLR0, std(0, 0x10, 1), stdu(1, -0x90, 1), std(31, 0x88, 1), std(30, 0x80, 1), std(29, 0x78, 1),
     std(28, 0x70, 1), std(27, 0x68, 1),
     lwz(4, 0, 3), lwz(31, 0, 4), lwz(30, 4, 4), addi(4, 4, 8), stw(4, 0, 3),
     rlwinm(3, 31, 0, 24, 31), ("bl", MAP), mr(29, 3),                      # colour src
     extsw(3, 30), ("bl", MAP), mr(28, 3),                                  # colour dst
     rlwinm(3, 31, 24, 16, 31, 1), li(27, 0), li(30, 0), ("bc", BEQ, "store"),
     rlwinm(3, 31, 24, 24, 31, 1), mr(27, 29), ("bc", BEQ, "h1"), addi(3, 3, -1), ("bl", MAP), mr(27, 3))
mark("h1")
emit(oris(27, 27, 1), rlwinm(3, 31, 16, 24, 31, 1), mr(30, 28), ("bc", BEQ, "h2"), addi(3, 3, -1), ("bl", MAP),
     mr(30, 3))
mark("h2")
emit(oris(30, 30, 1))
mark("store")
emit(lis(9, ha(PEND)), addi(9, 9, lo(PEND)),
     lwz(10, 0, 9), cmpw(10, 29), ("bc", BNE, "set"), lwz(10, 4, 9), cmpw(10, 27), ("bc", BNE, "set"),
     lwz(10, 8, 9), cmpw(10, 28), ("bc", BNE, "set"), lwz(10, 12, 9), cmpw(10, 30), ("bc", BEQ, "done"))
mark("set")
emit(stw(29, 0, 9), stw(27, 4, 9), stw(28, 8, 9), stw(30, 12, 9), lis(10, 0x78), li(11, 1), stb(11, -0x11E4, 10))
mark("done")
emit(ld(27, 0x68, 1), ld(28, 0x70, 1), ld(29, 0x78, 1), ld(30, 0x80, 1), ld(31, 0x88, 1), addi(1, 1, 0x90),
     ld(0, 0x10, 1), MTLR0, BLR)

# --- flush: alpha factors for cellGcmSetBlendFunc (r31 = pending, r4 / r5 = colour factors)
mark("alpha")
emit(lwz(6, 4, 31), andis_(0, 6, 1), ("bc", BNE, "a1"), mr(6, 4))
mark("a1")
emit(lwz(7, 12, 31), andis_(0, 7, 1), ("bc", BNE, "a2"), mr(7, 5))
mark("a2")
emit(rlwinm(6, 6, 0, 16, 31), rlwinm(7, 7, 0, 16, 31), BLR)

def bc(frm, to, bo, bi):
    assert -0x8000 <= to - frm < 0x8000
    return 16 << 26 | bo << 21 | bi << 16 | ((to - frm) & 0xFFFC)

A = cavelib.cave(d)
at = {n: A + 4 * i for n, i in labels.items()}
out = []
for i, x in enumerate(code):
    pc = A + 4 * i
    if isinstance(x, tuple):
        if x[0] == "bl":
            out.append(bl(pc, at.get(x[1], x[1])))
        else:
            out.append(bc(pc, at[x[2]], *x[1]))
    else:
        out.append(x)
cavelib.commit(d, A, b"".join(struct.pack(">I", x) for x in out))
put(CALL, bl(CALL, at["wrap"]))
put(HANDLER, b(HANDLER, at["handler"]))
put(FLUSH, bl(FLUSH, at["alpha"]))
put(FLUSH + 4, NOP)
open(dst, "wb").write(d)
print("moon phases: code %x..%x (%d bytes), mask alpha %s" % (A, A + 4 * len(out), 4 * len(out),
                                                               "SRCALPHA/ZERO (SkyGfx)" if SKYGFX else "ONE/ZERO (PS2)"))
