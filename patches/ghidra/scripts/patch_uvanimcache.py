"""UV animations on buildings, shader side (2026-12-17): PS3Cache.dat gets a texture-matrix copy of every vertex program
a building can draw with. Input is never changed. Args: IN.dat OUT.dat (the stock file, or one already changed by
patch_carfxcache.py / patch_fogcache.py / patch_ps2bldcache.py). Pairs with patch_uvanimbld.py (EBOOT).

Why: the game animates UVs (water, neon, signs) through MatFX: CEntity::PreRender moves the material's UV matrix each
frame, and the MatFX draw (openglUVAnimRender, PS3 0x41808) passes it to emu_SetTextureMatrixEnabled (0x2bf6c),
which sets shader flag SHADERFLAG_TEXMATRIX 0x2000000. The building pipelines never do, so on the PS3 a model drawn
as a building (night colours, or the building pipeline id) shows a still picture. The PS2 building pipeline animates
them. patch_uvanimbld.py makes both building pipelines set the matrix like the MatFX draw; the programs for
"building flags | TEXMATRIX" were never compiled into the cache, so this file adds them.

How the game finds them (lookup 0x53824): a record with the same (type, flags) and another text hash is loaded anyway
(0x538c0..0x538d0 hand that record to the loader 0x53230), so a new record only needs the right flags. Fragment
programs are found by text hash, and the fragment text does not depend on TEXMATRIX (no stock fragment record has it).

The copy: the stock program writes the texture coordinate output o7 (MOV/MUL of v8, the /512 for fixed-point UVs);
the copy writes that value into a new temp T.xy, sets T.z = 1 (SGE T.z, v8.x, v8.x: x >= x), and
o7.x = DP3(T, c16), o7.y = DP3(T, c17), as the stock TEXMATRIX programs do (NormalMatrix c16..c18: mat3 of
emu_SetTextureMatrixEnabled). The NormalMatrix parameters become used (resource 0x882, registers 16..18). Checked
here: the copy of each stock program that has a stock TEXMATRIX twin gives the twin's outputs, and every copy gives
the stock outputs with only o7 transformed."""
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rsxcheck
import rsxfp
from rsxfp import VEC

TEXMATRIX = 0x2000000
CUSTOM = 0xFFFFFFFF
HASHKEY = 0x55564D58                 # "UVMX": new records' hash = source hash ^ HASHKEY (only needs to be unique)
O_TEX, IN_UV = 7, 8
NM = ("NormalMatrix", "NormalMatrix[0]", "NormalMatrix[1]", "NormalMatrix[2]")

src_path, dst_path = sys.argv[1:3]
assert os.path.abspath(src_path) != os.path.abspath(dst_path)
data = open(src_path, "rb").read()
rsxcheck.start(__file__, data)
u = lambda a: struct.unpack_from(">I", data, a)[0]
recs, pos = [], 4
for _ in range(u(0)):
    typ, h, flags, size = u(pos), u(pos + 4), u(pos + 8), u(pos + 12)
    recs.append((typ, h, flags, data[pos + 16:pos + 16 + size]))
    pos += 16 + size
assert pos == len(data), "unexpected cache"
assert not any(t == 1 and f != CUSTOM and f & TEXMATRIX for t, _, f, _ in recs), "fragment record with TEXMATRIX"
have = {(t, f) for t, _, f, _ in recs if f != CUSTOM}


def writes_out(w):
    return (w[0] >> 30) & 1 and (w[1] >> 22) & 0x1F


def tex_copy(blob):
    """The TEXMATRIX copy of a vertex program blob, or None when the program has no vertex colour / UV or has bones."""
    p = rsxfp.Prog(bytearray(blob))
    assert p.profile == 0x1B5B
    pd = p.pdict()
    if "input.vUV" not in pd or "input.vColor" not in pd or "input.vBoneWeight" in pd or "main.UV" not in pd:
        return None
    assert pd["input.vUV"][1] == 0x841 + IN_UV
    for n in NM:
        assert pd[n][1] == 0xCB8 and pd[n][3] == 0xFFFFFFFF, "NormalMatrix already used"
    stock = rsxfp.vp_parse(p.b, p)
    for w in stock:                                  # the copy owns c16..c18: the stock code must not read them
        if any(rsxfp.vp_src(w, n) & 3 == 3 for n in range(3)):
            assert not 16 <= (w[1] >> 12) & 0x3FF <= 18, "stock code reads c%d" % ((w[1] >> 12) & 0x3FF)
    texw = [i for i, w in enumerate(stock) if writes_out(w) and (w[3] >> 2) & 0x1F == O_TEX]
    assert len(texw) == 1, "o7 written %d times" % len(texw)
    w = stock[texw[0]]
    assert (w[1] >> 27) & 0x1F == 0, "scalar op beside the o7 write"
    assert (w[3] >> 13) & 0xF == 0xC, "o7 write is not .xy"
    assert (w[1] >> 22) & 0x1F in (VEC["MOV"], VEC["MUL"]) and (w[1] >> 8) & 0xF == IN_UV
    used = set()
    for x in stock:
        if not (x[0] >> 30) & 1:
            used.add((x[0] >> 15) & 0x3F)
        if (x[3] >> 7) & 0x3F != 0x3F:
            used.add((x[3] >> 7) & 0x3F)
        for n in range(3):
            s = rsxfp.vp_src(x, n)
            if s & 3 == 1:
                used.add((s >> 2) & 0x3F)
    used.discard(0x3F)
    T = max(used) + 1
    words = [list(x) for x in stock]
    t = words[texw[0]]                               # same op and sources, destination temp T instead of o7
    t[0] = (t[0] & ~((1 << 30) | (0x3F << 15))) | (T << 15)
    t[3] = (t[3] & ~(0x1F << 2)) | (0x1F << 2)
    words[-1][3] &= ~1
    E = rsxfp.vp_enc_src
    tz = E(1, T, [0, 1, 2, 0])                       # T.xyzx
    v8x = E(2, 0, [0, 0, 0, 0])
    words += [rsxfp.vp_ins(VEC["SGE"], T, "z", [v8x, v8x, v8x], inp=IN_UV),
              rsxfp.vp_ins(VEC["DP3"], O_TEX, "x", [tz, E(3, 0, [0, 1, 2, 0]), tz], const=16, out=True),
              rsxfp.vp_ins(VEC["DP3"], O_TEX, "y", [tz, E(3, 0, [0, 1, 2, 0]), tz], const=17, out=True)]
    words[-1][3] |= 1
    nreg = T + 1
    assert nreg <= 32, nreg
    consts = {f[3]: list(struct.unpack(">4f", bytes(p.b[f[5]:f[5] + 16]))) for nm, f in pd.items()
              if nm.startswith("internal-constant")}
    for r in consts:
        assert not 16 <= r <= 18, "internal constant in c16..c18"
    verify(stock, words, consts)
    rsxfp.vp_set_ucode(p, words)
    struct.pack_into(">I", p.b, p.pstruct + 8, max(nreg, p.u(p.pstruct + 8)))
    verify(stock, rsxfp.vp_parse(p.b, p), consts)    # read back what was written
    base = p.u(16)
    for i, (name, f) in enumerate(p.params()):       # NormalMatrix used: resource 0x882, c16..c18, referenced
        if name in NM:
            reg = 16 + max(0, NM.index(name) - 1)
            a = base + 48 * i
            struct.pack_into(">I", p.b, a + 4, 0x882)
            struct.pack_into(">I", p.b, a + 12, reg)
            struct.pack_into(">I", p.b, a + 40, 1)
            struct.pack_into(">I", p.b, a + 44, 1)
    return bytes(p.b)


def rnd4():
    return [random.uniform(-4, 4) for _ in range(4)]


@rsxcheck.check
def verify(stock, words, consts):
    """Every output the same as the stock program's, except o7 = (dot(c16, (uv, 1)), dot(c17, (uv, 1)))."""
    random.seed(7)
    for _ in range(64):
        inputs = {i: rnd4() for i in range(16)}
        cs = {i: rnd4() for i in range(468)}
        cs.update(consts)
        _, os_ = rsxfp.vp_run(stock, inputs, cs)
        _, on = rsxfp.vp_run(words, inputs, cs)
        assert set(os_) == set(on), "outputs differ"
        for k in os_:
            if k == O_TEX:
                uv = os_[k][:2] + [1.0]
                want = [sum(a * b for a, b in zip(uv, cs[16][:3])), sum(a * b for a, b in zip(uv, cs[17][:3]))]
                assert all(abs(a - b) <= 1e-9 * max(1, abs(b)) for a, b in zip(on[k][:2], want)), "o7"
            else:
                assert on[k] == os_[k], "o%d changed" % k


@rsxcheck.check
def same_outputs(a, ca, b, cb):
    """Same outputs for the same inputs and uniforms; each program with its own internal constants."""
    random.seed(11)
    for _ in range(64):
        inputs = {i: rnd4() for i in range(16)}
        cs = {i: rnd4() for i in range(468)}
        _, oa = rsxfp.vp_run(a, inputs, {**cs, **ca})
        _, ob = rsxfp.vp_run(b, inputs, {**cs, **cb})
        assert set(oa) == set(ob)
        for k in oa:
            assert all(abs(x - y) <= 1e-9 * max(1, abs(y)) for x, y in zip(oa[k], ob[k])), "o%d" % k


# the copy matches the game's own TEXMATRIX programs wherever the stock file has both
by = {(t, f): b for t, _, f, b in recs if f != CUSTOM}
pairs = 0
for (t, f), b in by.items():
    if t == 0 and f & TEXMATRIX and (0, f & ~TEXMATRIX) in by:
        c = tex_copy(by[(0, f & ~TEXMATRIX)])
        if c is None:
            continue
        pc, ps = rsxfp.Prog(bytearray(c)), rsxfp.Prog(bytearray(b))
        own = lambda q: {g[3]: list(struct.unpack(">4f", bytes(q.b[g[5]:g[5] + 16]))) for nm, g in q.pdict().items()
                         if nm.startswith("internal-constant")}
        same_outputs(rsxfp.vp_parse(pc.b, pc), own(pc), rsxfp.vp_parse(ps.b, ps), own(ps))
        cp, sp = pc.pdict(), ps.pdict()
        for n in NM:
            assert cp[n][1] == sp[n][1] and cp[n][3] == sp[n][3] and cp[n][10:] == sp[n][10:], n
        pairs += 1
assert pairs >= 8 or not any(f & TEXMATRIX for t, f in have if t == 0), "stock TEXMATRIX pairs not checked"

hashes = {h for _, h, _, _ in recs}
new = []
for typ, h, flags, blob in recs:
    if typ != 0 or flags == CUSTOM or flags & TEXMATRIX or (0, flags | TEXMATRIX) in have:
        continue
    c = tex_copy(blob)
    if c is None:
        continue
    nh = h ^ HASHKEY
    assert nh not in hashes, "hash clash"
    hashes.add(nh)
    new.append((0, nh, flags | TEXMATRIX, c))

out = bytearray(struct.pack(">I", len(recs) + len(new)))
for typ, h, flags, blob in recs + new:
    out += struct.pack(">IIII", typ, h, flags, len(blob)) + blob
rsxcheck.finish(out)
open(dst_path, "wb").write(out)
print("uv animation programs: %d stock pairs checked, %d texture-matrix copies, %d -> %d records, %d -> %d bytes" % (
    pairs, len(new), len(recs), len(recs) + len(new), len(data), len(out)))
