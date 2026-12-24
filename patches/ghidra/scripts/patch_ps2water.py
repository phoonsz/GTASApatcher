"""PS2 water near the camera (2026-12-23). Args: IN.ELF OUT.ELF.

CWaterLevel draws the water in a square around the camera with waves (2 m cells) and the rest flat. From high up the square
could be seen on the PS3, for reasons the PS2 (SLUS_209.46 v1.03) does not have:
  1. Layers. The PS2 draws every piece twice, layer 0 (texture 0.08 a metre) and layer 1 (0.04 a metre, alpha 90): the lists at
     0x189080 call 0x1849d0, 0x185390 and 0x184550 with 0 and then 1, and 0x185d78 / 0x185da4 do the same. The PS3 kept that for
     flat rectangles only (0x5bb07c, 0x5bb100); the near ones and all triangles get layer 0, though their code still has layer 1.
  2. Brightness. PS2 VU1 program 0x5e3820 (pairs 0x139-0x153): int(0.577 * colour) * (1 + 1.5 * clamp(0.75 * wave height, 0, 1)),
     at most 255; 0.577 is also the flat water's factor, so there is no step where the waves end. The PS3 has the PC's
     0.27 + 0.65 * max(0, normal . (0.577, 0.577, 0.577)) = 0.645 on still water. Its near triangles already use 0.577.
  3. Shader. The PS3 draws water with the mobile effect (key bits 0x80000 water, 0x10000 detail texture): alpha + distance / 90
     per vertex, a second texture and a highlight. The far pieces are large, so their corners made them opaque up to the edge of
     the square. The PS2 has texture * colour / 255 and the vertex alpha (VU constant 0x3fc = 128 / 255 / 255, 0x3c5fdc).
  4. Fog. PS2 VU (pairs 0x6a-0x7a): from the depth of the vertex. PS3: from its straight distance to the camera, which is not
     linear, so the fog of the far corners spread over the large pieces (dark square, bright line at its edge).
  5. Opacity (1.2.0). PS2, each frame (0x182f70..0x182fe0), from the time cycle's water alpha A: layer 1 = int(A / 2), layer 0 =
     (layer 1 * 256) / (256 - layer 1); together they cover A. Its texture waterclear256 is opaque (alpha 255). The PS3 has A and a
     fixed 90, and its texture has alpha 179, made for the mobile effect that adds opacity with the distance.

Changes (in place, no new code area):
  - 0x5ba710, 0x5bd0ec, 0x5bf398, 0x5bf4c8: the calls for layer 0 go through code that calls again with layer 1. That code takes
    the place of 0x5bef80, a copy of RenderFlatWaterTriangle nothing calls. The near pieces' layer 1 has no positions of its own:
    it reuses those that layer 0 left in the buffer, as the game's own code expects.
  - 0x5b8e20 (CalculateWavesForCoordinate; only the two near functions call it): returns the PS2 brightness factor. The normal and
    the highlight it also made fed only the PC formula and a layer 2 nobody asks for.
  - 0x5b9844, 0x5bbca4: the waves fade with 1 - (distance / 48)^2, as the PS2 (0x183330..0x183398: A = 48 * 48, B = 0; VU pairs
    0x117-0x136). The PS3 kept them full up to 0.75 of the 48 m and then dropped them fast. Wave heights are the same on both.
  - 0x3cb60 (choice of the shader): a draw with the water bit gets the game's shader 0x631 (0x231 without fog): texture * colour,
    alpha = the vertex alpha alone, so the texture counts as opaque, as on the PS2.
  - 0x5c0050 (after the frame's water alpha is stored): layer 0 and 1 as on the PS2; layer 1 is kept in 0xc0685c, and the four places
    with the fixed 90 (0x5b99ec, 0x5ba9b8, 0x5bbe74, 0x5becc4) read it.
  - 0x5bfab0, 0x5c0d78 (start and end of RenderWater): the shader's camera point goes back 65536 m along the view and the fog start
    grows by the same: the distance to that point is the depth + 65536. At the end both get their old values back (kept in the
    32 bytes left over behind the last whole vertex of the water's vertex buffer, 0xc06848).
  - 0x5b98e4 (near rectangles): colour = the PS2 formula above, with its limit of 255.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
NOP = 0x60000000


def get(va):
    return struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]


D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | (i & 0xFFFF)
lis = lambda t, i: D(15, t, 0, i)
addi = lambda t, a, i: D(14, t, a, i)
li = lambda t, i: D(14, t, 0, i)
lwz = lambda t, a, i: D(32, t, a, i)
stw = lambda t, a, i: D(36, t, a, i)
stb = lambda t, a, i: D(38, t, a, i)
lfs = lambda t, a, i: D(48, t, a, i)
stfs = lambda t, a, i: D(52, t, a, i)
lfd = lambda t, a, i: D(50, t, a, i)
stfd = lambda t, a, i: D(54, t, a, i)
ld = lambda t, a, i: D(58, t, a, i)
std = lambda t, a, i: D(62, t, a, i)
cmpwi = lambda a, i: D(11, 0, a, i)
X = lambda xo, t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | xo << 1
lbzx = lambda t, a, b: X(87, t, a, b)
stbx = lambda t, a, b: X(215, t, a, b)
extsw = lambda a, s: X(986, s, a, 0)
A = lambda op, xo, t, a, b, c: op << 26 | t << 21 | a << 16 | b << 11 | c << 6 | xo << 1
fsubs = lambda t, a, b: A(59, 20, t, a, b, 0)
fmuls = lambda t, a, c: A(59, 25, t, a, 0, c)
fmadds = lambda t, a, c, b: A(59, 29, t, a, b, c)                  # a * c + b
fsub = lambda t, a, b: A(63, 20, t, a, b, 0)
fsel = lambda t, a, c, b: A(63, 23, t, a, b, c)                    # t = a >= 0 ? c : b
fctidz = lambda t, b: 63 << 26 | t << 21 | b << 11 | 815 << 1
fadds = lambda t, a, b: A(59, 21, t, a, b, 0)
fnmsubs = lambda t, a, c, b: A(59, 30, t, a, b, c)                 # b - a * c
oris = lambda a, s, i: D(25, s, a, i)
rlwinm = lambda a, s, sh, mb, me, rc=0: 21 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1 | rc
BLR = 0x4E800020
fcfid = lambda t, b: 63 << 26 | t << 21 | b << 11 | 846 << 1


def assemble(start, end, code):
    """code: words, "label:", (branch, target). Returns the words for start..end, nops at the end."""
    n, lab = 0, {}
    for x in code:
        if isinstance(x, str):
            lab[x[:-1]] = start + 4 * n
        else:
            n += 1
    out = []
    for x in code:
        if isinstance(x, str):
            continue
        va = start + 4 * len(out)
        if isinstance(x, tuple):
            t = lab[x[1]] if isinstance(x[1], str) else x[1]
            x = ({"bne": 0x40820000, "beq": 0x41820000}[x[0]] | ((t - va) & 0xFFFC)) if x[0] in ("bne", "beq") else \
                18 << 26 | ((t - va) & 0x3FFFFFC) | (x[0] == "bl")
        out.append(x)
    room = (end - start) // 4
    assert len(out) <= room, "%d words, room for %d" % (len(out), room)
    return out + [NOP] * (room - len(out))


# ---- 1. both layers: r3..r10 are kept in their places of the caller's parameter area, the layer is the word at 0x94 -------
DEAD, DEAD_END = 0x5BEF80, 0x5BF144
HOME = {r: 0x30 + 8 * (r - 3) for r in range(3, 11)}
SITES = [(0x5BA710, 0x5B91D8, 0x5BA714), (0x5BD0EC, 0x5BB780, 0x5BD0F0),      # near: rectangle, triangle
         (0x5BF398, 0x5BEAA0, 0x5BF710), (0x5BF4C8, 0x5BEAA0, 0x5BF710)]      # far: triangle
twice, calls, done = [], [], {}
for site, draw, back in SITES:
    calls.append((site, done.setdefault((draw, back), DEAD + 4 * len(twice))))
    if calls[-1][1] != DEAD + 4 * len(twice):
        continue                                                   # the two far triangle calls share their code
    twice += [std(r, 1, HOME[r]) for r in HOME] + [("bl", draw)] + [ld(r, 1, HOME[r]) for r in HOME]
    twice += [li(11, 1), std(11, 1, 0x90), ("bl", draw), ("b", back)]

# ---- 5. shader and fog of the water: 0x7d9938 = shader key, 0x7d6a1c = camera point, 0x77ec40 = fog start ------------------
KEY_SITE, ON_SITE, OFF_SITE = 0x3CB60, 0x5BFAB0, 0x5C0D78
KEY = DEAD + 4 * len(twice)
twice += [rlwinm(4, 31, 0, 12, 12, 1), ("beq", "plain"), rlwinm(31, 31, 0, 21, 21), D(24, 31, 31, 0x231), "plain:",
          lis(3, 0x78), ("b", KEY_SITE + 4)]
ON = DEAD + 4 * (len(twice) - 1)                                   # the label is no word
SAVE = [lis(6, 0x7D), addi(6, 6, 0x6A1C), lis(7, 0xC0), addi(7, 7, 0x6848), lis(9, 0x78)]
DIRTY = [li(8, 1), stb(8, 9, -0x13C4), stb(8, 9, -0x13A8), BLR]
twice += [lis(4, 0x7E), lwz(3, 4, -0x66C8), oris(3, 3, 8), stw(3, 4, -0x66C8),        # water bit on
          lis(5, 0x78), lwz(5, 5, 0x6FB0), lwz(5, 5, 0), lwz(5, 5, 4)] + SAVE + [     # RwEngine, current camera, its frame
          lis(8, 0x4780), stw(8, 7, 0x10), lfs(0, 7, 0x10)]                           # 65536.0
for i in range(3):
    twice += [lfs(4, 6, 4 * i), stfs(4, 7, 4 * i), lfs(1, 5, 0x70 + 4 * i), fnmsubs(4, 0, 1, 4), stfs(4, 6, 4 * i)]
twice += [lfs(4, 9, -0x13C0), stfs(4, 7, 0xC), fadds(4, 4, 0), stfs(4, 9, -0x13C0)] + DIRTY
TWICE = assemble(DEAD, DEAD_END, twice)

# ---- 2. CalculateWavesForCoordinate: r28 = constants 0x5b8db8, r29 = brightness, f2 = height with the waves ---------------
T0, T1 = 0x5B90E4, 0x5B9188
tail = [lfs(1, 1, 0x70), lfs(3, 28, 0x50), fsubs(1, 2, 1), fmuls(1, 1, 3),                 # 0.75 * wave height
        lfs(4, 28, 0x14), lfs(5, 28, 0x3F0), fsub(2, 1, 5), fsel(1, 2, 5, 1), fsel(1, 1, 1, 4),   # 0 .. 1
        lfs(3, 28, 0x54), fmadds(1, 1, 3, 5), stfs(1, 29, 0), ("b", T1)]
OFF = T0 + 4 * len(tail)
tail += [lis(4, 0x7E), lwz(3, 4, -0x66C8), rlwinm(3, 3, 0, 13, 11), stw(3, 4, -0x66C8)] + SAVE   # water bit off
for i in range(3):
    tail += [lwz(8, 7, 4 * i), stw(8, 6, 4 * i)]
tail += [lwz(8, 7, 0xC), stw(8, 9, -0x13C0)] + DIRTY
TAIL = assemble(T0, T1, tail)

# ---- 3. near rectangles: r9 = vertex, r3 = its offset, r17 = water colour, r18 = colours for layer 1 (r, g, b 0x800 apart) --
C0, C1 = 0x5B98E4, 0x5B99D4
colour = [0x7C63A814, 0x78630020,                                  # stock words: r3 = the vertex's colour
          li(4, 255), std(4, 1, 0x18), lfd(5, 1, 0x18), fcfid(5, 5),
          lfs(1, 1, 0x74), lis(5, 0x5C), lfs(6, 5, 0x8E04),        # factor, 0.577
          lis(5, 0xBA), lwz(6, 5, 0x3FBC), extsw(7, 6), addi(6, 6, 1), stw(6, 5, 0x3FBC),
          li(10, 0),
          "loop:",
          lbzx(4, 17, 10), std(4, 1, 0x18), lfd(2, 1, 0x18), fcfid(2, 2),
          fmuls(2, 2, 6), fctidz(2, 2), fcfid(2, 2),               # int(0.577 * colour), as the flat water
          fmuls(2, 2, 1), fsub(3, 2, 5), fsel(2, 3, 5, 2),
          fctidz(2, 2), stfd(2, 1, 0x18), lwz(4, 1, 0x1C),
          stbx(4, 3, 10), stbx(4, 18, 7),
          addi(7, 7, 0x800), addi(10, 10, 1), cmpwi(10, 3), ("bne", "loop"),
          lis(5, 0x7D), lwz(4, 5, -0x7944), stb(4, 3, 3), ("b", C1)]

# ---- 6. opacity of the layers: r7 + r9 = 0x7c86bc (stock) --------------------------------------------------------------------
A_SITE, NEAR_R, NEAR_T = 0x5C0050, 0x5B99EC, 0x5BBE74
LAYER1 = 0x685C                                                    # 0xc0685c, behind the values RenderWater keeps
AT = lambda: C0 + 4 * sum(not isinstance(x, str) for x in colour)
ALPHA = AT()
colour += [0x7C47498E, X(23, 4, 7, 9), rlwinm(5, 4, 31, 1, 31), D(8, 6, 5, 256), rlwinm(8, 5, 8, 0, 23), X(491, 8, 8, 6),
           X(151, 8, 7, 9), lis(6, 0xC0), stw(5, 6, LAYER1), BLR]
FROM_R = AT()
colour += [lis(6, 0xC0), lwz(6, 6, LAYER1), ("b", NEAR_R + 4)]
FROM_T = AT()
colour += [lis(8, 0xC0), lwz(8, 8, LAYER1), ("b", NEAR_T + 4)]
FAR = [(0x5BA9B4, 0x5BA9B8, 7), (0x5BECBC, 0x5BECC4, 5)]           # nop after a call, li r, 90
COLOUR = assemble(C0, C1, colour)

# ---- 4. fade of the waves: f4 = distance / 48 (<= 1 here), f6 = result, f28 / f26 = 1.0 ------------------------------------
FADE = [(0x5B9844, 28), (0x5BBCA4, 26)]

# ---- the stock code must be there -----------------------------------------------------------------------------------------
F = lambda v: struct.unpack(">I", struct.pack(">f", v))[0]
for va, w in {0x5B8E38: 0x613E0000, 0x5B8E40: 0xC0670000, 0x5B8EB8: 0x3B888DB8, 0x5B90E0: 0xD0470000, 0x5B913C: 0xD05D0000,
              0x5B9188: 0xE80100B0, 0x5B8DCC: 0, 0x5B8E04: F(0.577), 0x5B8E08: F(0.65), 0x5B8E0C: F(0.27), 0x5B91A8: F(1.0),
              0x5B9908: 0x7C63A814, 0x5B990C: 0x78630020, 0x5B98E0: 0xD0460008, 0x5B99D0: 0x7CD421AE,
              KEY_SITE: 0x3C600078, A_SITE: 0x7C47498E, NEAR_R: li(6, 90), NEAR_T: li(8, 90), ON_SITE - 4: 0x38600001, OFF_SITE - 12: 0x38600000,
              0x5BEF7C: 0x4E800020, 0x5BF140: 0x4E800020}.items():
    assert get(va) == w, "%x: %08x, expected %08x" % (va, get(va), w)
for site, draw, back in SITES:
    assert get(site) == 18 << 26 | ((draw - site) & 0x3FFFFFC) | 1, "%x is not the call" % site
for site, draw, back in SITES[2:]:
    assert get(site + 4) == 18 << 26 | ((back - site - 4) & 0x3FFFFFC)

edits = [(0x5B8E38, [0xC0670000]), (0x5B8E40, [stfs(3, 1, 0x70)]),  # keep the height without waves
         (0x5B8E08, [F(0.75), F(1.5)]), (T0, TAIL), (C0, COLOUR), (DEAD, TWICE)]
for va, one in FADE:
    assert get(va) == 0x4085000C and get(va + 4) == fsubs(6, one, 4), "%x" % va
    edits.append((va, [NOP, fmuls(6, 4, 4), fsubs(6, one, 6)]))
for va, to in ((ON_SITE, ON), (OFF_SITE, OFF)):
    assert get(va) == 18 << 26 | ((0x2BEDC - va) & 0x3FFFFFC) | 1, "%x" % va
    edits.append((va, [18 << 26 | ((to - va) & 0x3FFFFFC) | 1]))
edits += [(A_SITE, [18 << 26 | ((ALPHA - A_SITE) & 0x3FFFFFC) | 1]), (NEAR_R, [18 << 26 | ((FROM_R - NEAR_R) & 0x3FFFFFC)]),
          (NEAR_T, [18 << 26 | ((FROM_T - NEAR_T) & 0x3FFFFFC)])]
for nop, va, reg in FAR:
    assert get(nop) == NOP and get(va) == li(reg, 90), "%x" % va
    edits += [(nop, [lis(reg, 0xC0)]), (va, [lwz(reg, reg, LAYER1)])]
edits.append((KEY_SITE, [18 << 26 | ((KEY - KEY_SITE) & 0x3FFFFFC)]))
edits += [(site, [18 << 26 | ((t - site) & 0x3FFFFFC)]) for site, t in calls]
for start, words in edits:
    for i, w in enumerate(words):
        struct.pack_into(">I", d, cavelib.fileoff(d, start + 4 * i), w)
open(dst, "wb").write(d)
print("ps2water: both layers near and in triangles, PS2 brightness, shader, fog and opacity (%s)" % ", ".join("0x%x" % s for s, _ in edits))
