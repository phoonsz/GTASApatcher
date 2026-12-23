"""PS2 propeller and rotor blur (2026-12-22). Args: IN.ELF OUT.ELF.

Aircraft models have two sets of blades: static_prop / static_rotor (the blades) and moving_prop / moving_rotor (the blurred
ones). The PS2 (SLUS_209.46 v1.03) fades from one to the other with the engine speed v; the mobile code, and so the PS3,
always gives 255 to the static ones and 0 to the moving ones.
  CHeli::Render 0x2fd400, v = this+2216 (PS3 0x85c, m_aWheelAngularVelocity[1]), MAX = 250 (0x667468):
    static = min(255, int(255 * (1.5 - min(1.5, 1.7 * max(0, v) / 0.22))))
    moving = min(MAX, int(MAX * max(0, 1.5 * v / 0.22 - 0.4)))
  CPlane::PreRender 0x31bc90 and 0x31c298..0x31c39c, v = this+2604 (PS3 0x9d4), 0.392699 = pi / 8 (0x6638bc):
    static = int(255 * (1 - min(1, 2 * v / 0.392699)));  moving = max(0, 150 - static)
Boats still have the plane formula on the PS3 (0x579d48).

Changes (in place, no new code area; the stock code repeats itself, a loop makes the room):
 1. CHeli::Render 0x5847e4..0x5848e7: the four SetComponentAtomicAlpha calls in a loop, with the PS2 values.
 2. CPlane::PreRender 0x58a9a4..0x58aaab: same rotations as before, with the PS2 values.
 3. (1.1.0) AssignShader 0x3c690: the blur was cut where the texture alpha is under 0.2. The game has two ways to do the alpha
    test: the RSX (byte 0x7db493 = 1: rqSetAlphaTest and the shader without bit 0) or KIL in the fragment shader (byte = 0, always
    on the PS3: 0x4e970). The PS2 blends every texel and the test only decides the Z write. Draws with the test (bit 0) and material
    alpha (bit 2), without the 0.5 / 0.8 references (0x200, 0x800), now take the RSX way, so that alphadual's second pass can draw
    the texels under the reference, blended, without Z. The byte becomes "the RSX test is on"; the next other draw turns it off.
    The reference 0.2 at 0x3c684 becomes 51.0: the handler 0x53fc8 converts it with fctidz, 0.2 gave 0.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
NOP = 0x60000000
ROTATE, FORALL, ALPHA = 0x5A3370, 0x61070, 0x5A32AC   # SetComponentRotation, RwFrameForAllObjects, SetComponentAtomicAlpha


def get(va):
    return struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]


D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | (i & 0xFFFF)
lis = lambda t, i: D(15, t, 0, i)
addi = lambda t, a, i: D(14, t, a, i)
li = lambda t, i: D(14, t, 0, i)
lwz = lambda t, a, i: D(32, t, a, i)
stw = lambda t, a, i: D(36, t, a, i)
lfs = lambda t, a, i: D(48, t, a, i)
stfd = lambda t, a, i: D(54, t, a, i)
subfic = lambda t, a, i: D(8, t, a, i)
cmpwi = lambda a, i: D(11, 0, a, i)
cmplw = lambda a, b: 31 << 26 | a << 16 | b << 11 | 32 << 1
lwzx = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 23 << 1
mr = lambda t, s: 24 << 26 | s << 21 | t << 16                     # ori t,s,0 as the stock code
rlwinm = lambda t, s, sh, mb, me: 21 << 26 | s << 21 | t << 16 | sh << 11 | mb << 6 | me << 1
A = lambda op, xo, t, a, b, c: op << 26 | t << 21 | a << 16 | b << 11 | c << 6 | xo << 1
fadds = lambda t, a, b: A(59, 21, t, a, b, 0)
fsubs = lambda t, a, b: A(59, 20, t, a, b, 0)
fdivs = lambda t, a, b: A(59, 18, t, a, b, 0)
fmuls = lambda t, a, c: A(59, 25, t, a, 0, c)
fsub = lambda t, a, b: A(63, 20, t, a, b, 0)
fsel = lambda t, a, c, b: A(63, 23, t, a, b, c)                    # t = a >= 0 ? c : b
fmr = lambda t, b: 63 << 26 | t << 21 | b << 11 | 72 << 1
fctiwz = lambda t, b: 63 << 26 | t << 21 | b << 11 | 15 << 1
BO = {"beq": (12, 2), "bne": (4, 2), "bge": (4, 0)}


def assemble(start, end, code, floats):
    """code: words, "label:", (branch, target). floats go behind the code. Returns the words for start..end."""
    n, lab = 0, {}
    for x in code:
        if isinstance(x, str):
            lab[x[:-1]] = start + 4 * n
        else:
            n += 1
    base = start + 4 * n
    out = []
    for x in code:
        if isinstance(x, str):
            continue
        va = start + 4 * len(out)
        if callable(x):
            x = x(base)
        if isinstance(x, tuple):
            t = lab[x[1]] if isinstance(x[1], str) else x[1]
            if x[0] in BO:
                bo, bi = BO[x[0]]
                x = 16 << 26 | bo << 21 | bi << 16 | ((t - va) & 0xFFFC)
            else:
                x = 18 << 26 | ((t - va) & 0x3FFFFFC) | (x[0] == "bl")
        out.append(x)
    out += [struct.unpack(">I", struct.pack(">f", f))[0] for f in floats]
    room = (end - start) // 4
    assert len(out) <= room, "%d words, room for %d" % (len(out), room)
    return out + [NOP] * (room - len(out))


HI = lambda v: (v + 0x8000) >> 16

# ---- 1. CHeli::Render: r31 = this, r30 free, stack 0x70 = atomic, 0x74 = static alpha, 0x7c = moving alpha --------------
H0, H1 = 0x5847E4, 0x5848E8
heli = [
    lambda k: lis(4, HI(k)),
    lambda k: lfs(2, 4, k), lambda k: lfs(3, 4, k + 4), lambda k: lfs(4, 4, k + 8),        # 1.7, 0.22, 1.5
    lambda k: lfs(5, 4, k + 12), lambda k: lfs(6, 4, k + 16), lambda k: lfs(7, 4, k + 20), # 255, 0.4, 250
    lfs(1, 31, 0x85C), fsubs(0, 2, 2),
    fsel(8, 1, 1, 0), fmuls(8, 2, 8), fdivs(8, 8, 3),            # 1.7 * max(0, v) / 0.22
    fsub(9, 4, 8), fsel(8, 9, 8, 4),                             # min(1.5, )
    fsubs(8, 4, 8), fmuls(8, 5, 8),
    fsub(9, 5, 8), fsel(8, 9, 8, 5),                             # min(255, )
    fctiwz(8, 8), stfd(8, 1, 0x70),
    fmuls(8, 4, 1), fdivs(8, 8, 3), fsubs(8, 8, 6), fsel(8, 8, 8, 0), fmuls(8, 7, 8),
    fsub(9, 7, 8), fsel(8, 9, 8, 7),                             # min(250, )
    fctiwz(8, 8), stfd(8, 1, 0x78),
    li(30, 0),                                                   # static_rotor, moving_rotor, static_rotor2, moving_rotor2
    "loop:",
    addi(3, 31, 0x688), lwzx(3, 3, 30), cmpwi(3, 0), ("beq", "next"),
    li(6, 0), lis(4, 0x77), addi(5, 1, 0x70), addi(4, 4, 0x6F60), stw(6, 1, 0x70), ("bl", FORALL),
    lwz(3, 1, 0x70), cmpwi(3, 0), ("beq", "next"),
    rlwinm(5, 30, 1, 28, 28), addi(4, 1, 0x74), lwzx(4, 4, 5), ("bl", ALPHA),
    "next:",
    addi(30, 30, 4), cmpwi(30, 16), ("bne", "loop"), ("b", H1)]
HELI = assemble(H0, H1, heli, [1.7, 0.22, 1.5, 255.0, 0.4, 250.0])

# ---- 2. CPlane::PreRender: r29 = this, r28 = 0, r23 = constants; r22, f27, f28 are used later; r21, r24..r27 free --------
P0, P1 = 0x58A9A4, 0x58AAAC
plane = [
    lfs(31, 23, 0), lfs(27, 23, 0x34), fmr(28, 31), addi(22, 29, 0x658),
    lambda k: lis(26, HI(k)), lambda k: addi(26, 26, k),
    lfs(1, 29, 0x9D4), lfs(2, 26, 16), lfs(3, 26, 20),
    fmuls(1, 27, 1), fdivs(1, 1, 2), fsub(4, 28, 1), fsel(1, 4, 1, 28),      # min(1, 2 v / (pi / 8))
    fsubs(1, 28, 1), fmuls(1, 3, 1), fctiwz(1, 1), stfd(1, 1, 0x18), lwz(21, 1, 0x1C),
    subfic(24, 21, 150), cmpwi(24, 0), ("bge", "ok"), li(24, 0),
    "ok:", addi(25, 29, 0x688),                                              # static, moving, static2, moving2
    "loop:",
    lwz(4, 25, 0), cmpwi(4, 0), ("beq", "next"),
    lfs(1, 26, 0), lfs(2, 29, 0x9D8), mr(3, 29), fmuls(1, 1, 2), li(5, 1), li(7, 1), ("bl", ROTATE),
    lwz(3, 25, 0), stw(28, 1, 0x80), addi(5, 1, 0x80), lis(4, 0x77), addi(4, 4, 0x6F60), ("bl", FORALL),
    lwz(3, 1, 0x80), cmpwi(3, 0), ("beq", "next"), mr(4, 21), ("bl", ALPHA),
    "next:",
    mr(27, 21), mr(21, 24), mr(24, 27), addi(25, 25, 4), addi(26, 26, 4),
    addi(4, 29, 0x698), cmplw(25, 4), ("bne", "loop"), ("b", P1)]
PLANE = assemble(P0, P1, plane, [2.0, -1.0, -2.0, 1.0, 0.39269909262657166, 255.0])

# ---- 3. AssignShader: r3 = 0x7db488, r30 = r31 = shader flags. 0x3c8a8 is kept (patch_moon.py checks it) -------------------
andi_ = lambda a, s, i: 28 << 26 | s << 21 | a << 16 | i
lbz = lambda t, a, i: D(34, t, a, i)
stb = lambda t, a, i: D(38, t, a, i)
S0, S1, QUEUE_ON, QUEUE_OFF, SELECT, MATALPHA = 0x3C89C, 0x3C8D8, 0x3C8D8, 0x3CA4C, 0x3CB60, 0x32C8C
shader = [
    andi_(4, 31, 0xA05), cmpwi(4, 5), ("bne", "other"),
    0x57E307FE,                                                  # stock word of 0x3c8a8, r3 not used below in this path
    lis(3, 0x7E), stb(4, 3, -0x4B78 + 0xB),                      # RSX test on (r4 = 5)
    rlwinm(31, 31, 0, 0, 30), ("bl", MATALPHA), ("b", QUEUE_ON), # shader without KIL; reference = material alpha * 51
    "other:",
    lbz(4, 3, 0xB), cmpwi(4, 0), ("beq", SELECT), li(4, 0), stb(4, 3, 0xB), ("b", QUEUE_OFF)]
SHADER = assemble(S0, S1, shader, [])
REF = 0x3C684

# ---- the stock code must be there ----------------------------------------------------------------------------------------
for va, w in {0x5847E4: 0x807F0688, 0x584828: 0x807F0690, 0x584868: 0x807F068C, 0x5848AC: 0x807F0694, 0x58481C: 0x388000FF,
              0x58485C: 0x388000FF, 0x58489C: 0x38800000, 0x5848DC: 0x38800000, 0x5848E8: 0x63E30000,
              0x58A9A4: 0xC3F70000, 0x58A9AC: 0xC3770034, 0x58AA20: 0x388000FF, 0x58AA88: 0x38800000,
              0x58A9BC: 0x32DD0658, 0x58AAAC: 0xC3570004,
              0x3C890: 0x3063B488, 0x3C898: 0x63FE0000, 0x3C89C: 0x8863000B, 0x3C8A4: 0x418202BC, 0x3C8A8: 0x57E307FE,
              0x3C8D8: 0x57C30528, 0x3C924: 0xEC2100B2, 0x3CB60: 0x3C600078, REF: 0x3E4CCCCD}.items():
    assert get(va) == w, "%x: %08x, expected %08x" % (va, get(va), w)


def target(va):
    w = get(va)
    assert w >> 26 == 18 and w & 1, "%x is not a call" % va
    return va + (((w & 0x3FFFFFC) ^ 0x2000000) - 0x2000000)


for va, t in {0x584808: FORALL, 0x584820: ALPHA, 0x584860: ALPHA, 0x5848A0: ALPHA, 0x5848E0: ALPHA,
              0x58A9F4: ROTATE, 0x58AA0C: FORALL, 0x58AA24: ALPHA, 0x58AA5C: ROTATE, 0x58AA8C: ALPHA,
              0x3C8D0: MATALPHA}.items():
    assert target(va) == t, "%x calls %x" % (va, target(va))
for off, v in ((0, 1.0), (0x34, 2.0), (0xC, -1.0)):
    assert struct.unpack(">f", struct.pack(">I", get(0x58A068 + off)))[0] == v

for start, words in ((H0, HELI), (P0, PLANE), (S0, SHADER), (REF, [0x424C0000])):
    for i, w in enumerate(words):
        struct.pack_into(">I", d, cavelib.fileoff(d, start + 4 * i), w)
open(dst, "wb").write(d)
print("rotorblur: 0x%x..0x%x, 0x%x..0x%x, 0x%x..0x%x, 0x%x" % (H0, H1, P0, P1, S0, S1, REF))
