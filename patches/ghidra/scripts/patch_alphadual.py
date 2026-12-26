"""PS2 alpha test: blend always, the test only decides the Z write (dual pass). Input is never changed. Args: IN.ELF OUT.ELF
Replaces patch_alphamode3.py (do not apply both). Earlier producer-side version (builds Z2..Z6): patch_alphadual.py.z6.

PS2 (SLUS_209.46 v1.03; GS dumps: tools\\gsblend\\gsstates.py):
  0x35962c  TEST_1 |= 0x140b: test on, GEQUAL, AREF 0x40 (0x80 = 1.0), AFAIL = FB_ONLY: a texel under the reference is drawn without Z. No
            texel is thrown away. 0x350530: the switch of the test is also the switch of the blending, (Cs-Cd)*As+Cd.
  0x2924bc, 0x29256c  things that fade in or out with alpha a (0..255): GREATER, AREF = max(a, 32) >> 2, AFAIL = FB_ONLY.
  Grass: AFAIL = RGB_ONLY and no Z at all (ZMSK).
PS3: the port throws texels away in the fragment shader (KIL: alpha < 0.2, 0.5 with camnorm = leaves, 0.8 with hasbias). It also has the way
over the RSX test, switched by the byte 0x7db493, but that byte is 0 from the start (0x4e970).
1.0.0 repeated the draws that use the RSX test, so it never did anything but on patch_rotorblur.py's draws. Since 1.1.0:
  1. Bind 0x240e8: alpha test and blend = the picture has an alphamode (3 = grass: with --mode3-single blend only, one pass, as on the PS2).
  2. AssignShader 0x3c690, hook at 0x3c894 (the shader flags are final, r31): a draw with the test (bit 0) takes the RSX way: shader without
     bit 0, so without KIL, and rqSetAlphaTest(GREATER, ref):
       ref = 127 = GEQUAL 0x40 of 0x80 in 0..255;  with material alpha (bit 2) the PS2's rule for fading things, in 0..255.
     Not for leaves lit by the sun (bits 0x200 and 0xe000: pot plants): their vertex program without bit 0 is not in PS3Cache.dat.
     The byte 0x7db493 says that the RSX test is on; the next other draw (here, or 0x3c6cc for the game's own shaders) turns it off.
     This replaces the decision at 0x3c898..0x3c8d8, patch_rotorblur.py's change there included (it may be applied or not).
  3. The handlers rqDrawIndexed 0x4e184 and rqDrawNonIndexed 0x4e35c (descriptors 0x7527f0 / 0x7527f8) go to a wrapper on the render thread:
       no GREATER test: the handler, once
       pass 1  the handler: texels above the reference, blended, Z written
       pass 2  the same with LEQUAL, Z write off: exactly the texels pass 1 left out. Same vertices, shader, constants, textures.
       with Z read or Z write off nothing is left for the test to decide: one pass with ALWAYS
     Blending is turned on where it was off; a draw that has its own blend function keeps it.
The game calls and the queue: GL emulation only appends commands to a render queue (ctx *0x77ef5c); the render thread runs them through a
handler table. Handlers keep cached state (depth read 0x7e452a, depth write 0x7e452b, blend enable 0x7e450c, blend func 0x7e44fc / 0x7e4504,
dirty bytes 0x77ee30 / 0x77ee1c) that the flush 0x540c4 sends to the RSX inside each draw. Calling the game's draw 0x37538 twice on the
producer side does not work (builds Z2..Z6)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
MODE3_SINGLE = "--mode3-single" in sys.argv
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
D = lambda op, rt, ra, imm: op << 26 | rt << 21 | ra << 16 | (imm & 0xFFFF)
b = lambda at, to: 0x48000000 | ((to - at) & 0x03FFFFFC)
bl = lambda at, to: 0x48000001 | ((to - at) & 0x03FFFFFC)
lis = lambda r, v: D(15, r, 0, v)
li = lambda r, v: D(14, r, 0, v)
ori = lambda a, s, v: D(24, s, a, v)
addi = lambda t, a, v: D(14, t, a, v)
lwz = lambda r, off, a: D(32, r, a, off)
lbz = lambda r, off, a: D(34, r, a, off)
stw = lambda r, off, a: D(36, r, a, off)
stb = lambda r, off, a: D(38, r, a, off)
lfs = lambda r, off, a: D(48, r, a, off)
stfd = lambda r, off, a: D(54, r, a, off)
ld = lambda r, off, a: D(58, r, a, off)
std = lambda r, off, a: D(62, r, a, off)
mr = lambda a, s: ori(a, s, 0)
cmpwi = lambda r, v: D(11, 0, r, v)
MFLR0, MTLR0, BLR, NOP = 0x7C0802A6, 0x7C0803A6, 0x4E800020, 0x60000000
MTCTR_R29, BCTRL, FCTIWZ_1_1 = 0x7FA903A6, 0x4E800421, 0xFC20081E
bc = lambda at, to, bo, bi: 0x40000000 | bo << 21 | bi << 16 | ((to - at) & 0xFFFC)
beq = lambda at, to: bc(at, to, 12, 2)
bne = lambda at, to: bc(at, to, 4, 2)
bge = lambda at, to: bc(at, to, 4, 0)
andi_ = lambda a, s, v: D(28, s, a, v)
rlwinm = lambda a, s, sh, mb, me: 21 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1
srawi = lambda a, s, n: 31 << 26 | s << 21 | a << 16 | n << 11 | 824 << 1
mulli = lambda t, a, v: D(7, t, a, v)
andc = lambda a, s, r: 31 << 26 | s << 21 | a << 16 | r << 11 | 60 << 1
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
fadds = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 11 | 21 << 1
lfd = lambda r, off, a: D(50, r, a, off)
FCFID_1_1, FRSP_1_1 = 0xFC200E9C, 0xFC200818

# ---- 1. bind (as alphamode3, but mode 3 also tests): checks
AT, BACK = 0x240E8, 0x24120
assert word(AT - 4) == 0x5463C73E, "not rlwinm r3,r3,24,28,31 (the alphamode)"
assert word(AT) == 0x3083FFFE and word(AT + 24) == b(AT + 24, BACK), "not the alphamode tests (do not apply after patch_alphamode3)"

# ---- 2. checks of the game code used
OPD_IDX, OPD_NONIDX = 0x7527F0, 0x7527F8          # descriptors of the handlers rqDrawIndexed / rqDrawNonIndexed
H_IDX, H_NONIDX = 0x4E184, 0x4E35C
assert word(OPD_IDX) == H_IDX and word(OPD_NONIDX) == H_NONIDX, "draw handler descriptors moved"
assert word(H_IDX) >> 16 == 0xF821 and word(H_NONIDX) >> 16 == 0xF821, "draw handlers changed"
ALPHAFUNC_GCM, GCM_CTX = 0x636ABC, 0xC255A8         # (ctx, func, ref) as called by rqSetAlphaTest 0x53fc8
assert word(0x5408C) == bl(0x5408C, ALPHAFUNC_GCM) and word(0x54080) == lwz(3, 0x55A8, 30), "rqSetAlphaTest changed"
assert word(0x54014) == lwz(3, -0x11C4, 4) and word(0x5402C) == lfs(1, -0x11C0, 3), "alpha func / ref cache moved"
# consumer-side cached state (written by handlers 0x53c2c/53c70/53be8/53d24/53dc0)
assert word(0x53C94) == lbz(5, 0x452B, 3) and word(0x53C50) == lbz(5, 0x452A, 3), "depth read/write cache moved"
assert word(0x53C00) == lbz(5, 0x450C, 3) and word(0x53DF0) == stw(3, -0x11D4, 4), "blend enable / depth func cache moved"
assert word(0x53D78) == lwz(5, 0x44FC, 5) and word(0x53DA0) == stw(3, 8, 4), "blend func cache moved"
assert word(0x53CAC) == stb(6, -0x11D0, 5) and word(0x53C20) == stb(6, -0x11E4, 5), "dirty bytes moved"

# AssignShader
HOOK, QUEUE_ON, QUEUE_OFF, SELECT, MATALPHA = 0x3C894, 0x3C918, 0x3CA4C, 0x3CB60, 0x32C8C
assert word(0x3C890) == 0x3063B488 and word(HOOK) == stw(29, -0x66C8, 30), "AssignShader changed (r3 = 0x7db488, r29 = the flags to keep)"
assert word(0x3C88C) == lwz(31, -0x66C8, 30) and word(0x3C858) == lis(3, 0x7E), "AssignShader: r31 is not the shader flags"
assert word(0x3C920) == li(5, 4) and word(0x3C924) == 0xEC2100B2, "AssignShader: not rqSetAlphaTest(GREATER, f1 * f2)"
assert word(0x3CA4C) == lis(30, 0x78) and word(0x3CA54) == li(5, 0), "AssignShader: not rqSetAlphaTest(NEVER) = off"
assert word(0x4E970) == stb(7, 0xB, 3) and word(0x4E960) == li(7, 0), "the RSX alpha test is on from the start"
assert word(0x3C6CC) == lbz(3, 0xB, 3), "the game's own shaders do not turn the RSX test off"
assert word(MATALPHA + 4) == lfs(1, -0x1408, 3), "not GetAlphaModulate"

SAVE = 0xC27E00
STATE_HI = 0x7E                 # 0x7e0000 + 0x452a/b, 0x450c, 0x44fc, 0x4504
FLAGS_HI = 0x78                 # 0x780000 - 0x11d0 dirty depth, -0x11e4 dirty blend, -0x11c4 alpha func, -0x11c0 alpha ref

CAVE = cavelib.cave(d)
code = []
labels = {}
def mark(name):
    labels[name] = len(code)
def emit(*w):
    code.extend(w)

# --- ENTER (render thread, only r3..r11)
mark("enter")
emit(lis(9, STATE_HI), lis(10, FLAGS_HI), lis(11, SAVE >> 16), ori(11, 11, SAVE & 0xFFFF),
     lbz(4, 0x452B, 9), stb(4, 1, 11),                          # depth write
     lbz(5, 0x450C, 9), stb(5, 2, 11),                          # blend enable
     lwz(7, 0x44FC, 9), stw(7, 8, 11),                          # blend src
     lwz(8, 0x4504, 9), stw(8, 12, 11),                         # blend dst
     li(3, 0), stb(3, 0x452B, 9),                               # depth write off
     cmpwi(5, 0), ("bne", "own"),                               # the draw blends already: with its own function
     li(3, 1), stb(3, 0x450C, 9),                               # blend on
     li(3, 0x302), stw(3, 0x44FC, 9),                           # SRC_ALPHA
     li(3, 0x303), stw(3, 0x4504, 9))                           # ONE_MINUS_SRC_ALPHA
mark("own")
emit(li(3, 1), stb(3, -0x11D0, 10), stb(3, -0x11E4, 10),        # dirty: depth, blend
     BLR)

# --- LEAVE
mark("leave")
emit(lis(9, STATE_HI), lis(10, FLAGS_HI), lis(11, SAVE >> 16), ori(11, 11, SAVE & 0xFFFF),
     lbz(3, 1, 11), stb(3, 0x452B, 9),
     lbz(3, 2, 11), stb(3, 0x450C, 9),
     lwz(3, 8, 11), stw(3, 0x44FC, 9),
     lwz(3, 12, 11), stw(3, 0x4504, 9),
     li(3, 1), stb(3, -0x11D0, 10), stb(3, -0x11E4, 10),
     BLR)

# --- draw wrapper (render thread). The two entries load the real handler into r12.
mark("w_idx")
emit(lis(12, H_IDX >> 16), ori(12, 12, H_IDX & 0xFFFF), ("b", "wbody"))
mark("w_nonidx")
emit(lis(12, H_NONIDX >> 16), ori(12, 12, H_NONIDX & 0xFFFF), ("b", "wbody"))


def alphafunc(func):
    """AlphaFunc(ctx, func, (int) cached ref), as rqSetAlphaTest calls it."""
    return [lis(3, GCM_CTX >> 16), lwz(3, GCM_CTX & 0xFFFF, 3), li(4, func),
            lis(9, FLAGS_HI), lfs(1, -0x11C0, 9), FCTIWZ_1_1, stfd(1, 112, 1), lwz(5, 116, 1),
            ("bl", ALPHAFUNC_GCM), NOP]


mark("wbody")
emit(0xF821FF71, MFLR0, std(0, 160, 1), std(29, 120, 1), std(30, 128, 1), std(31, 136, 1),   # stdu r1,-144(r1)
     mr(29, 12), mr(31, 3), lwz(30, 0, 31),                     # r30 = argument pointer before pass 1
     lis(9, FLAGS_HI), lwz(0, -0x11C4, 9), cmpwi(0, 0x204), ("bne", "once"),   # alpha test on with GREATER
     lis(9, STATE_HI), lbz(0, 0x452A, 9), cmpwi(0, 0), ("beq", "all"),         # depth test off (2D)
     lbz(0, 0x452B, 9), cmpwi(0, 0), ("beq", "all"),            # depth write off
     MTCTR_R29, BCTRL,                                          # pass 1, as the game draws it
     ("bl", "enter"))
emit(*alphafunc(0x203))                                         # LEQUAL: only what pass 1 rejected
mark("last")
emit(stw(30, 0, 31), mr(3, 31), MTCTR_R29, BCTRL,               # pass 2: arguments rewound, same draw
     ("bl", "leave"))
emit(*alphafunc(0x204))                                         # back to GREATER
emit(("b", "wout"))
mark("all")
emit(("bl", "enter"))
emit(*alphafunc(0x207))                                         # ALWAYS
emit(("b", "last"))
mark("once")
emit(MTCTR_R29, BCTRL)
mark("wout")
emit(ld(0, 160, 1), MTLR0, ld(29, 120, 1), ld(30, 128, 1), ld(31, 136, 1), addi(1, 1, 144), BLR)

# --- bind code
mark("bind")
orr = lambda a, s, r: 31 << 26 | s << 21 | a << 16 | r << 11 | 444 << 1
cntlzw = lambda a, s: 31 << 26 | s << 21 | a << 16 | 26 << 1
is_set = lambda a, s: 21 << 26 | s << 21 | a << 16 | 27 << 11 | 31 << 6 | 31 << 1       # rlwinm a,s,27,31,31
xori = lambda a, s, v: D(26, s, a, v)
emit(cntlzw(31, 3), is_set(31, 31), xori(31, 31, 1),            # alpha test = the picture has an alphamode
     ori(4, 31, 0),                                             # blend = the same (PS2 0x350530)
     *([addi(0, 3, -3), cntlzw(0, 0), is_set(0, 0), andc(31, 31, 0)] if MODE3_SINGLE else []),   # mode 3 (grass): no test
     ("b", BACK))

# --- AssignShader: r3 = 0x7db488, r29 = flags to put back, r30 = 0x7e0000, r31 = shader flags. r0, r4..r12, f0..f13 and 0x70(r1) are free
FADE = (255.0, 0.5, 127.0, 1.0)
mark("shader")
emit(stw(29, -0x66C8, 30),
     andi_(4, 31, 1), ("beq", "notest"),
     andi_(4, 31, 0x200), ("beq", "rsx"),
     andi_(4, 31, 0xE000), ("bne", "notest"))                   # leaves lit by the sun: KIL
mark("rsx")
emit(li(4, 1), stb(4, 0xB, 3),
     rlwinm(31, 31, 0, 0, 30),                                  # the shader without the test
     ("la", 5, "floats"), ("la2", 5, "floats"),
     lfs(1, 8, 5), lfs(2, 12, 5),                               # 127, 1.0
     andi_(4, 31, 4), ("beq", "queue"),
     ("bl", MATALPHA),                                          # f1 = a / 255 (changes r3 only)
     lfs(0, 0, 5), fmuls(1, 1, 0), lfs(0, 4, 5), fadds(1, 1, 0), FCTIWZ_1_1, stfd(1, 0x70, 1), lwz(4, 0x74, 1),
     cmpwi(4, 32), ("bge", "ref"), li(4, 32))
mark("ref")
emit(srawi(4, 4, 2), mulli(4, 4, 255), srawi(4, 4, 7),          # max(a, 32) >> 2, from 0..128 to 0..255
     std(4, 0x70, 1), lfd(1, 0x70, 1), FCFID_1_1, FRSP_1_1)
mark("queue")
emit(("b", QUEUE_ON))
mark("notest")
emit(lbz(4, 0xB, 3), cmpwi(4, 0), ("bne", "off"), ("b", SELECT))
mark("off")
emit(li(4, 0), stb(4, 0xB, 3), ("b", QUEUE_OFF))
mark("floats")
emit(*[struct.unpack(">I", struct.pack(">f", f))[0] for f in FADE])

out = []
for i, w in enumerate(code):
    if isinstance(w, int):
        out.append(w)
        continue
    if w[0] == "la":                                            # lis, then la2 = addi
        a = CAVE + 4 * labels[w[2]]
        out.append(lis(w[1], (a + 0x8000) >> 16))
        continue
    if w[0] == "la2":
        out.append(addi(w[1], w[1], CAVE + 4 * labels[w[2]]))
        continue
    kind, tgt = w
    to = CAVE + 4 * labels[tgt] if isinstance(tgt, str) else tgt
    at = CAVE + 4 * i
    out.append({"b": b, "bl": bl, "beq": beq, "bne": bne, "bge": bge}[kind](at, to))
blob = struct.pack(">%dI" % len(out), *out)
cavelib.commit(d, CAVE, blob)
A = lambda k: CAVE + 4 * labels[k]
struct.pack_into(">I", d, cavelib.fileoff(d, AT), b(AT, A("bind")))
struct.pack_into(">I", d, cavelib.fileoff(d, HOOK), b(HOOK, A("shader")))
struct.pack_into(">I", d, cavelib.fileoff(d, OPD_IDX), A("w_idx"))
struct.pack_into(">I", d, cavelib.fileoff(d, OPD_NONIDX), A("w_nonidx"))
open(dst, "wb").write(d)
print("draw wrappers %x / %x, enter %x, leave %x, bind %x, AssignShader %x, end %x" %
      (A("w_idx"), A("w_nonidx"), A("enter"), A("leave"), A("bind"), A("shader"), CAVE + len(blob)))
