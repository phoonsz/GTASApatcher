"""UV animations on buildings, EBOOT side (2026-12-17). Input is never changed. Args: IN.ELF OUT.ELF
Pairs with the cache patch patch_uvanimcache.py (the texture-matrix vertex programs the building draws need).

The PS3 animates UVs only in the MatFX draw: openglUVAnimRender 0x41808 takes the material's UV matrix (MatFX data
pass 0 = rpSECONDPASS, baseTransform at +0), and unless it is missing or flagged identity (RwMatrix flags +0xc, bit
0x20000) calls emu_SetTextureMatrixEnabled(matrix, 1) 0x2bf6c, draws (DrawStored 0xce8dc), then
emu_SetTextureMatrixEnabled(0, 0). CEntity::PreRender moves that matrix every frame for any atomic with MatFX on.
The two building pipelines (CustomBuildingDNPipeline CB 0x1287d0, CustomBuildingPipeline CB 0x129b18) draw with
`ori r3,r26,0; bl 0xce8dc` and never set the matrix, so a model drawn as a building (night colours, or the building
pipeline id) keeps a still picture. The PS2 building pipeline animates them (PS2 triad_lights2, vegaswaterfall02).

Patch: both `bl 0xce8dc` (0x128a88, 0x129cfc) call uvdraw instead, a drop-in DrawStored(r3 = mesh instance data):
for a textured mesh (geometry flags r28 & 0x84, as both pipelines test, and material->texture) whose material has
MatFX effect 5 (rpMATFXEFFECTUVTRANSFORM, MatFX data +0x30; plugin offset at 0x7d9ac0 as RpMatFXMaterialGetEffects
0x45f80 reads it) it does what openglUVAnimRender does around the draw. Every other mesh draws exactly as before.
patch_ps2bld.py (later in the order) replaces the `ori` before each call with its own glue, which calls whatever
function this `bl` names, so the two stack. Registers: r30/r31 saved here; r28 is the caller's (both callers keep
it as the geometry flags).

0.2.0, the matrix layout (the stripes of 0.1.0): the game sends NormalMatrix (id 3) as a packed 3x3, 9 floats of the
4x4 texture matrix T (T[0,1,2, 4,5,6, 8,9,10], 0x4ef28) loaded one after another from c16 (0x63b378 =
cellGcmSetVertexProgramConstants), so c16 = (T0,T1,T2,T4) and c17 = (T5,T6,T8,T9). Every program that reads it (only
the texture-matrix ones) does o7.x = dot((u,v,1), c16.xyz), o7.y = dot((u,v,1), c17.xyz). With the stock copy
(T0,T1 = right, T4,T5 = up, T8,T9 = pos, GL column order) that is u' = u*right.x + v*right.y, v' = u*up.y + pos.x:
v is lost (diagonal stripes) and the scroll lands on the wrong axis, on the stock MatFX draw too. RenderWare (PS2,
PC) is u' = u*right.x + v*up.x + pos.x, v' = u*right.y + v*up.y + pos.y. So 0x2bf6c (called only by
openglUVAnimRender and uvdraw; T is read only by the upload at 0x3ae14) now stores right.x, up.x, pos.x at T0,T1,T2
and right.y, up.y, pos.y at T5,T6,T8. The count of the upload is shared state (0x50240 writes 16, 0x504e8 writes 9
for id 3 after queueing it, the render thread reads it later), so 0x4ef28 now packs by entry (id 3 = 0x7db590,
the only entry with low byte 0x90) instead of by the count: always the 9-float layout."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
assert os.path.abspath(src) != os.path.abspath(dst)
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
bl = lambda frm, to: b(frm, to) | 1


def li(r, v): return 14 << 26 | r << 21 | (v & 0xFFFF)
def lis(r, v): return 15 << 26 | r << 21 | (v & 0xFFFF)
def addi(rt, ra, v): return 14 << 26 | rt << 21 | ra << 16 | (v & 0xFFFF)
def ori(ra, rs, v): return 24 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def andi_(ra, rs, v): return 28 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def andis_(ra, rs, v): return 29 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def lwz(rt, off, ra): return 32 << 26 | rt << 21 | ra << 16 | (off & 0xFFFF)
def lwzx(rt, ra, rb): return 31 << 26 | rt << 21 | ra << 16 | rb << 11 | 23 << 1
def ld(rt, off, ra): return 58 << 26 | rt << 21 | ra << 16 | (off & 0xFFFC)
def std(rs, off, ra): return 62 << 26 | rs << 21 | ra << 16 | (off & 0xFFFC)
def stdu(rs, off, ra): return 62 << 26 | rs << 21 | ra << 16 | (off & 0xFFFC) | 1
def cmpwi(ra, v): return 11 << 26 | ra << 16 | (v & 0xFFFF)
def stfs(fs, off, ra): return 52 << 26 | fs << 21 | ra << 16 | (off & 0xFFFF)
def lfs(ft, off, ra): return 48 << 26 | ft << 21 | ra << 16 | (off & 0xFFFF)
def clrlwi(ra, rs, n): return 21 << 26 | rs << 21 | ra << 16 | n << 6 | 31 << 1
MFLR0, MTLR0, NOP, BLR = 0x7C0802A6, 0x7C0803A6, 0x60000000, 0x4E800020
BEQ, BNE = (12, 2), (4, 2)                            # (BO, BI) on cr0

DRAW, TEXMAT, UVRENDER, GETFX = 0xCE8DC, 0x2BF6C, 0x41808, 0x45F80
CALLS = (0x128A88, 0x129CFC)                          # bl 0xce8dc in the DN and the plain building pipeline

# ---- every assumption, checked on the input
for a in CALLS:
    assert word(a - 4) == ori(3, 26, 0), "not ori r3,r26,0 before %x" % a
    assert word(a) == bl(a, DRAW) and word(a + 4) == NOP, "not bl 0xce8dc at %x" % a
assert word(0x1287FC) == 0x60DC0000 and word(0x129B30) == 0x60DC0000, "r28 is not the flags argument"
assert word(0x1289FC) == 0x82FA0030 and word(0x129C70) == 0x831A0030, "material is not at instance + 0x30"
# openglUVAnimRender: matrix = *uvdata, identity bit 0x20000 of its flags, SetTextureMatrix(m, 1), draw, (0, 0)
assert [word(UVRENDER + 4 * i) for i in (8, 13, 14, 17, 18)] == [
    lwz(3, 0, 6), lwz(4, 0xC, 3), 0x5484039C, li(4, 1), bl(UVRENDER + 0x48, TEXMAT)]
assert word(0x418C0) == bl(0x418C0, DRAW) and word(0x418D0) == bl(0x418D0, TEXMAT)
assert word(0x418C8) == li(3, 0) and word(0x418CC) == li(4, 0)
# emu_SetTextureMatrixEnabled: with r4 != 0 sets flag 0x2000000 and copies m[0,1,4,5,12,13]
assert word(TEXMAT + 0x2C) == 0x64840200 and word(TEXMAT + 0x5C) == 0xC03F0000 and word(TEXMAT + 0x84) == 0xC03F0034
# RpMatFXMaterialGetEffects: data = *(material + *(s32*)0x7d9ac0), effects at +0x30
assert [word(GETFX + 4 * i) for i in range(4)] == [lis(4, 0x7E), lwz(4, -0x6540, 4), 0x7C8407B4, 0x7C63202E]
assert word(GETFX + 0x20) == lwz(3, 0x30, 3)


# emu_SetTextureMatrixEnabled copy: (load m+src, store T+dst) pairs from 0x2bfc8; RwMatrix right +0, up +0x10, pos +0x30
TMCOPY = 0x2BFC8
STOCK_COPY = [(0, 0), (4, 4), (0x10, 0x10), (0x14, 0x14), (0x30, 0x20), (0x34, 0x24)]
ROWS_COPY = [(0, 0), (4, 0x14), (0x10, 4), (0x14, 0x18), (0x30, 8), (0x34, 0x20)]   # T0..2 = x row, T5,6,8 = y row
for i, (s_, t_) in enumerate(STOCK_COPY):
    assert word(TMCOPY + 8 * i) == lfs(1, s_, 31) and word(TMCOPY + 8 * i + 4) == stfs(1, t_, 30), "0x2bf6c copy"
assert word(TMCOPY - 8) == li(3, 1) and word(TMCOPY - 4) == 0x987E0040 and word(TMCOPY + 0x30) == 0x48000018
# matrix upload: 0x4ef38 lwz r4,0x4c(r3); cmpwi r4,9 (9 = packed 3x3); entries 0x50 apart from 0x7db4a0
PACK = 0x4EF38
assert word(PACK) == lwz(4, 0x4C, 3) and word(PACK + 4) == cmpwi(4, 9) and word(PACK + 8) == 0x40820078
assert word(0x4F1A4) == 0x33DEB4A0, "matrix table not at 0x7db4a0"
assert [(0x7DB4A0 + 0x50 * i) & 0xFF for i in range(4)] == [0xA0, 0xF0, 0x40, 0x90]


def asm(items, at):
    labels, pc = {}, at
    for x in items:
        if isinstance(x, tuple) and x[0] == "label":
            labels[x[1]] = pc
        else:
            pc += 4
    out, pc = [], at
    for x in items:
        if isinstance(x, tuple) and x[0] == "label":
            continue
        if isinstance(x, tuple) and x[0] == "bc":
            (bo, bi), t = x[1], labels[x[2]]
            assert -0x8000 <= t - pc < 0x8000
            out.append(16 << 26 | bo << 21 | bi << 16 | ((t - pc) & 0xFFFC))
        elif isinstance(x, tuple):
            out.append(bl(pc, x[1]))
        else:
            out.append(x)
        pc += 4
    return out


UVDRAW = [stdu(1, -0x80, 1), MFLR0, std(0, 0x90, 1), std(31, 0x78, 1), std(30, 0x70, 1),
          ori(31, 3, 0), li(30, 0),
          andi_(0, 28, 0x84), ("bc", BEQ, "draw"),                        # no texture coordinates
          lwz(4, 0x30, 31), cmpwi(4, 0), ("bc", BEQ, "draw"),             # material
          lwz(0, 0, 4), cmpwi(0, 0), ("bc", BEQ, "draw"),                 # material->texture
          lis(5, 0x7E), lwz(5, -0x6540, 5), lwzx(5, 4, 5), cmpwi(5, 0), ("bc", BEQ, "draw"),   # MatFX data
          lwz(0, 0x30, 5), cmpwi(0, 5), ("bc", BNE, "draw"),             # rpMATFXEFFECTUVTRANSFORM
          lwz(3, 0, 5), cmpwi(3, 0), ("bc", BEQ, "draw"),                 # baseTransform
          lwz(0, 0xC, 3), andis_(0, 0, 2), ("bc", BNE, "draw"),           # rwMATRIXINTERNALIDENTITY
          li(4, 1), ("bl", TEXMAT), li(30, 1),
          ("label", "draw"), ori(3, 31, 0), ("bl", DRAW),
          cmpwi(30, 0), ("bc", BEQ, "out"), li(3, 0), li(4, 0), ("bl", TEXMAT),
          ("label", "out"), ld(0, 0x90, 1), MTLR0, ld(30, 0x70, 1), ld(31, 0x78, 1), addi(1, 1, 0x80), BLR]

A = cavelib.cave(d)
code = asm(UVDRAW, A)
cavelib.commit(d, A, b"".join(struct.pack(">I", w) for w in code))
for a in CALLS:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, A))
for i, (s_, t_) in enumerate(ROWS_COPY):
    struct.pack_into(">I", d, cavelib.fileoff(d, TMCOPY + 8 * i + 4), stfs(1, t_, 30))
struct.pack_into(">II", d, cavelib.fileoff(d, PACK), clrlwi(4, 3, 24), cmpwi(4, 0x90))
open(dst, "wb").write(d)
print("uv animations on buildings: uvdraw %x (%d words), calls %s" % (A, len(code), " ".join("%x" % a for a in CALLS)))
