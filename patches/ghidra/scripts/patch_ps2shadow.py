"""PS2 shadows instead of the mobile ones (2026-12-22). Args: IN.ELF OUT.ELF.

What the PS2 does (SLUS_209.46 v1.03, gp = 0x66b0f0 from .reginfo; overlay CUTSCENE.NM loads at 0x88d880, header included):
  - In normal play every shadow is a projected texture (shad_ped, shad_car, ...). No real-time shadow exists there.
  - Pedestrian 0x115190/0x115200: nearer than 13 m (dist^2 < 169), full up to 6.5 m, then 1-(d-6.5)/6.5. In a vehicle only
    in the states 58 (dragged from car) and 61 (exit car). No other rule for interiors.
  - Cutscene objects 0x8906d0: only models 0..299, with the pedestrian texture shadow (0x115200), the same as in the street.
    The overlay also has code for a real-time silhouette (0x890290, 0x115730), but it never runs: 0x88f5ac creates one only
    if the byte gp+3988 (0x66c084) is set. That byte is in .bss (0) and its only writer (0x88ef38) stores 0.
  - Drawing 0x246cfc..0x246db4: near plane += (far-near) * n, n = k + f*(0.25k - k), k = 2^-24 * 256,
    f = 0 if Cams[ActiveCam].Front.z > 0 else -Front.z; UpdateStaticShadows, static shadows, stored shadows (one pass each);
    near plane back. The polygons are not raised above the ground.
What the PS3 (mobile) does: MS_Shadows is forced to 2 = real-time shadows of all peds and vehicles drawn to a screen
target and *_dark textures; the player is real-time at every setting; 15/32 m; weaker and smaller in interiors; two passes
(dark, then light); polygons raised 0.06 instead of the near plane shift.

Changes (all in place, no new code area):
 1. MS_Shadows = 1 where the game forces 2 (0xfa458, 0xfa758). Vehicles (0x5ee6e0) then run the code and the numbers of the
    PS2 0x1142a0, the stock textures load and RenderExtraPlayerShadows runs.
 2. CPed::PreRenderAfterTest 0x438bf0: the real-time choice is replaced by the PS2 test (strength, vehicle, state 58/61).
 3. Ped distance 15 -> 13; the interior rule in 0x5ef460 is skipped.
 4. CCutsceneObject::PreRender 0x3e396c: model test, then always the pedestrian texture; no silhouette is made.
    (1.0.0 to 1.0.2 ported the unused PS2 silhouette by mistake: a PS2 picture shows the round texture shadow.)
 5. RenderScene 0x344d70: the PS2 sequence. The pass tests in 0x5f1978 / 0x5f10a8 always pass. 0.06 -> 0.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
NOP = 0x60000000


def get(va):
    return struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]


def put(va, w):
    struct.pack_into(">I", d, cavelib.fileoff(d, va), w & 0xFFFFFFFF)


def one(va, old, new):
    assert get(va) == old, "%x: %08x, expected %08x" % (va, get(va), old)
    put(va, new)


def fconst(va, old, new):
    o, = struct.unpack(">f", struct.pack(">I", get(va)))
    assert abs(o - old) < 1e-6 * max(1, abs(old)), "%x: %r, expected %r" % (va, o, old)
    put(va, struct.unpack(">I", struct.pack(">f", new))[0])


# ---- tiny assembler ------------------------------------------------------------------------------------------------
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | (i & 0xFFFF)
F = lambda xo, t, a, b, c: 59 << 26 | t << 21 | a << 16 | b << 11 | c << 6 | xo << 1
lis = lambda t, i: D(15, t, 0, i)
addi = lambda t, a, i: D(14, t, a, i)
li = lambda t, i: D(14, t, 0, i)
lwz = lambda t, a, i: D(32, t, a, i)
lbz = lambda t, a, i: D(34, t, a, i)
lhz = lambda t, a, i: D(40, t, a, i)
lha = lambda t, a, i: D(42, t, a, i)
stw = lambda s, a, i: D(36, s, a, i)
lfs = lambda t, a, i: D(48, t, a, i)
mulli = lambda t, a, i: D(7, t, a, i)
cmpwi = lambda a, i: D(11, 0, a, i)
cmplwi = lambda a, i: D(10, 0, a, i)
mr = lambda a, s: 24 << 26 | s << 21 | a << 16
add = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 266 << 1
slwi = lambda a, s, n: 21 << 26 | s << 21 | a << 16 | n << 11 | (31 - n) << 1
rlwinm = lambda a, s, sh, mb, me: 21 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1
fadds = lambda t, a, b: F(21, t, a, b, 0)
fsubs = lambda t, a, b: F(20, t, a, b, 0)
fmuls = lambda t, a, c: F(25, t, a, 0, c)
fcmpu = lambda a, b: 63 << 26 | a << 16 | b << 11
fmr = lambda t, b: 63 << 26 | t << 21 | b << 11 | 72 << 1
fneg = lambda t, b: 63 << 26 | t << 21 | b << 11 | 40 << 1
COND = {"beq": (12, 2), "bne": (4, 2), "blt": (12, 0), "bge": (4, 0), "bgt": (12, 1), "ble": (4, 1)}


def block(start, end, first, code):
    """Write code over [start, end); the rest becomes nop. first = the original first and last word (checked)."""
    assert (get(start), get(end - 4)) == first, "%x: %08x %08x" % (start, get(start), get(end - 4))
    lab, pc = {}, start
    for c in code:
        if isinstance(c, str):
            lab[c] = pc
        else:
            pc += 4
    assert pc <= end, "%x: %d words too many" % (start, (pc - end) // 4)
    pc = start
    for c in code:
        if isinstance(c, str):
            continue
        if isinstance(c, tuple):
            to = lab[c[1]] if isinstance(c[1], str) else c[1]
            rel = to - pc
            if c[0] in ("b", "bl"):
                c = 18 << 26 | (rel & 0x3FFFFFC) | (c[0] == "bl")
            else:
                assert -0x8000 <= rel < 0x8000
                c = 16 << 26 | COND[c[0]][0] << 21 | COND[c[0]][1] << 16 | (rel & 0xFFFC)
        put(pc, c)
        pc += 4
    while pc < end:
        put(pc, NOP)
        pc += 4


# 1. MS_Shadows = 1 ------------------------------------------------------------------------------------------------
one(0xFA538, NOP, li(6, 1))
one(0xFA55C, stw(3, 28, 0xA8), stw(6, 28, 0xA8))
one(0xFA8A0, li(4, 2), li(4, 1))

# 2. pedestrian (r26) ------------------------------------------------------------------------------------------------
YES, NO = 0x439198, 0x4391F8
block(0x438F08, 0x439198, (lis(25, 0x7E), 0x41860068 - 4), [
    lis(3, 0xA7), lhz(3, 3, 0x75B4), cmpwi(3, 0), ("beq", NO),
    lwz(3, 26, 0x480), rlwinm(3, 3, 9, 31, 31), cmpwi(3, 0), ("beq", YES),
    lwz(3, 26, 0x448), cmpwi(3, 58), ("beq", YES), cmpwi(3, 61), ("beq", YES),
    ("b", NO)])

# 3. ped distance and interior rule ------------------------------------------------------------------------------------
fconst(0x5F1F48, 15.0, 13.0)
one(0x5EF648, 0x41820050, 0x48000050)

# 4. cutscene objects (r31) ------------------------------------------------------------------------------------------
END = 0x3E39EC
block(0x3E396C, END, (lis(3, 0xBD), NOP), [
    lha(5, 31, 0x22), cmplwi(5, 300), ("bge", END),
    lis(9, 0xA7), lwz(3, 9, 0x7B4C), slwi(3, 3, 2), add(9, 9, 3),
    lfs(1, 9, 0x7D10), lfs(2, 9, 0x7D50), lfs(3, 9, 0x7C10), lfs(4, 9, 0x7C50), lfs(5, 9, 0x7C90), lfs(6, 9, 0x7CD0),
    mr(3, 31), ("bl", 0x5EF460)])

# 5. drawing -----------------------------------------------------------------------------------------------------------
fconst(0x344B18, 1 / 255, 2.0 ** -16)          # used only by the call removed below
fconst(0x344B1C, 0.45, 0.25)
CAM = lwz(3, 30, 4)                            # Scene.camera (0xb892bc)
BEGIN, STOP, SETNEAR = 0x5D0B0, 0x5D078, 0x5D20C
block(0x344D70, 0x344E20, (0x482AD1E1, NOP), [
    lis(30, 0xB9), addi(30, 30, -0x6D48), CAM, lfs(30, 3, 0x80), lfs(29, 3, 0x84),
    lis(4, 0xA6), lbz(5, 4, -0x14E9), mulli(5, 5, 0x210), add(4, 4, 5), lfs(0, 4, -0x1260),   # Cams[ActiveCam].Front.z
    lis(5, 0x34), addi(5, 5, 0x4B10), lfs(1, 5, 8), lfs(2, 5, 0xC), lfs(4, 5, 0),
    fcmpu(0, 4), ("bgt", "up"), fneg(4, 0), "up",
    fmuls(2, 2, 1), fsubs(2, 2, 1), fmuls(2, 4, 2), fadds(1, 1, 2), fsubs(29, 29, 30), fmuls(29, 1, 29),
    ("bl", STOP), CAM, fadds(1, 30, 29), ("bl", SETNEAR), CAM, ("bl", BEGIN),
    ("bl", 0x5F1F50), li(3, 1), ("bl", 0x5F1978), li(3, 1), ("bl", 0x5F10A8),
    CAM, ("bl", STOP), CAM, fmr(1, 30), ("bl", SETNEAR), CAM, ("bl", BEGIN)])
one(0x5F1B5C, 0x7FA3E810, li(29, 0))           # static: every shadow in the one pass
one(0x5F12E0, 0x7FE52010, li(31, 0))           # stored: the same
one(0x344904, 0x482AD075, NOP)                 # 0x3443c0 (no caller found): one pass there too
one(0x344920, 0x482AC789, NOP)
fconst(0x5F1970, 0.06, 0.0)
fconst(0x5EC058, 0.06, 0.0)

open(dst, "wb").write(d)
print("patch_ps2shadow: ok")
