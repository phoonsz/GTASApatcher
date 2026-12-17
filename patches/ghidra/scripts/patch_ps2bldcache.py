"""PS2 building lighting in the compiled shader file PS3Cache.dat (v4, 2026-12-17). Input is never changed.
Args: IN.dat OUT.dat. Pairs with patch_ps2bld.py v4 (EBOOT).

How the game finds a program (EBOOT): the shader text is generated from the shader flags (0x50bb8) and hashed
(0x7af44); the cache 0x53824 is searched by (type, flags, hash), then by (type, hash). File: count, then records
[type (0 vertex, 1 fragment), hash, flags, size, program].
v4 adds the shader flag 0x10000000 "PS2 building" (unused by the game; the generator never tests it). The EBOOT sets
it only while a prelit building mesh draws and, with it, XORs the text hashes with HASHKEY. This file therefore gets
a TWIN of each program a building can use, keyed (type, hash ^ HASHKEY, flags | 0x10000000), carrying the PS2
maths. Stock records stay byte-identical: every other draw keeps the stock programs, and the twins never run
outside building draws. The EBOOT falls back to the stock program when a twin is missing.

Values (game uniform table 0x7db5e0, set by the EBOOT for each building mesh, restored after it):
    c36 (id 15) = (A.r, A.g, A.b, 1)   A = trunc(min(255 * ambient * riotsMult, 255)) / 255.1 * surfAmb * 255.00001
    c37 (id 16) = (matR*K, matG*K, matB*K, matA*0.00197001)   K = 0.00197001 with a texture, 1/255 without;
                  material colour = white unless geometry flag 0x40 (rpGEOMETRYMODULATEMATERIALCOLOR)
    c38 (id 20) = (255, 1/255, 0.5, 0)

PS2 (VU1 building code, docs\\PS2-BUILDING-LIGHTING.md; SkyGfx ps2BuildingVS + simplePS):
    dn    = day/night blend of the prelit bytes (PS3 blend kept: lerp(day, night, ColorInterp.x))
    col   = trunc(min(A + dn * matCol * K, 255)),  alpha = trunc(min(dnA * matA * 0.00197001, 255))
    pixel = tex * col / 128 (GS modulate; 128 = 1.0)
No normals, no directional lights, no x1.5.

Vertex twins (programs with the day colour input ATTR3 and no bones): the stock DiffColor write (o1) goes to a
temp, appended code writes o1 = PS2 colour / 255. The prelit bytes are recovered exactly with floor(v * 255 + 0.5).
Fragment twins (every non-custom program): with a texture read, the DiffColor read MOV R, f[COL0] becomes
MUL R, f[COL0], 255/128 (inline constant); untextured ones are plain copies (PS2: no /128 without a texture,
K = 1/255 gives the byte directly)."""
import math
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rsxfp
from rsxfp import OP, VEC

HASHKEY = 0x50533242                 # "PS2B"; patch_ps2bld.py uses the same key
BIT = 0x10000000                     # shader flag "PS2 building"; patch_ps2bld.py uses the same bit
CUSTOM = 0xFFFFFFFF
C_AMB, C_MAT, C_K = 36, 37, 38       # uniform ids 15, 16, 20 (ContrastMult, ContrastAdd, RedGrade)
SCALE = 255.0 / 128.0
O_COL = 1
IN_COL, IN_COL2 = 3, 4

src_path, dst_path = sys.argv[1:3]
assert os.path.abspath(src_path) != os.path.abspath(dst_path)
data = open(src_path, "rb").read()
u = lambda a: struct.unpack_from(">I", data, a)[0]
recs, pos = [], 4
for _ in range(u(0)):
    typ, h, flags, size = u(pos), u(pos + 4), u(pos + 8), u(pos + 12)
    recs.append((typ, h, flags, data[pos + 16:pos + 16 + size]))
    pos += 16 + size
assert pos == len(data) and len(recs) == 313, "unexpected cache"
assert not any(f != CUSTOM and f & BIT for _, _, f, _ in recs), "flag bit already used"


def f32(x):
    return struct.unpack(">f", struct.pack(">f", x))[0]


# ---------------- fragment ----------------
def fp_patch(ins):
    reads = [k for k, i in enumerate(ins) if i.attr == rsxfp.ATTR_COL0 and i.op not in (OP["FENCT"], OP["FENCB"])
             and any(i.src(n)["type"] == 1 for n in range(3))]
    assert len(reads) == 1, "COL0 read %d times" % len(reads)
    i = ins[reads[0]]
    assert i.op == OP["MOV"] and not i.sat and i.const is None, "COL0 read is op %x" % i.op
    assert i.src(0)["type"] == 1
    keep = lambda w, s: (w & ~0x3FFFF) | s
    i.w[0] = (i.w[0] & ~(0x3F << 24)) | (OP["MUL"] << 24)
    i.w[2] = keep(i.w[2], rsxfp.enc_src(2, 0, 0, [0, 0, 0, 0]))
    i.const = [SCALE, 0.0, 0.0, 0.0]


def verify_fp(name, stock, new):
    rnd = random.Random(3)
    texc = [rnd.uniform(0, 1) for _ in range(4)]
    tex = lambda unit, c: list(texc)
    for trial in range(200):
        a = {n: [rnd.uniform(0, 1) for _ in range(4)] for n in range(16)}
        b = {n: list(v) for n, v in a.items()}
        b[rsxfp.ATTR_COL0] = [x * f32(SCALE) for x in a[rsxfp.ATTR_COL0]]
        rn = rsxfp.run(new, a, tex)
        rs = rsxfp.run(stock, b, tex)
        for key in (("R", 0), ("H", 0)):
            if key in rs or key in rn:
                x, y = rs.get(key, [0.0] * 4), rn.get(key, [0.0] * 4)
                assert all(abs(p - q) < 1e-5 for p, q in zip(x, y)), (name, key, x, y)


def fp_twin(blob):
    p = rsxfp.Prog(bytearray(blob))
    assert p.profile == 0x1B5C
    ins = rsxfp.parse_ucode(bytes(p.b[p.ucoff:p.ucoff + p.ucsize]))
    if not any(i.op in (OP["TEX"], OP["TXB"], OP["TXP"]) for i in ins) or \
            not any(i.attr == rsxfp.ATTR_COL0 and i.op == OP["MOV"] for i in ins):
        return bytes(p.b), False
    stock = rsxfp.parse_ucode(bytes(p.b[p.ucoff:p.ucoff + p.ucsize]))
    t = p.regcount()
    fp_patch(ins)
    verify_fp("fp", stock, ins)
    p.set_ucode(rsxfp.build_ucode(ins), t)
    again = rsxfp.parse_ucode(bytes(p.b[p.ucoff:p.ucoff + p.ucsize]))           # read back what was written
    verify_fp("fp readback", stock, again)
    return bytes(p.b), True


# ---------------- vertex ----------------
E = rsxfp.vp_enc_src
SW = dict(x=0, y=1, z=2, w=3)
sw4 = lambda s: [SW[c] for c in (s + s[-1] * 4)[:4]]
def T(reg, s="xyzw", neg=0): return E(1, reg, sw4(s), neg)
def C(s="xyzw", neg=0): return E(3, 0, sw4(s), neg)
def I(s="xyzw", neg=0): return E(2, 0, sw4(s), neg)
FILL = I()


def ins(vop, dst, mask, s0, s1=FILL, s2=FILL, c=0, inp=0, out=False):
    return rsxfp.vp_ins(VEC[vop], dst, mask, [s0, s1, s2], const=c, inp=inp, out=out)


def ps2_tail(TA, TB, col2):
    w = [ins("MAD", TA, "xyzw", I(), C("x"), C("z"), c=C_K, inp=IN_COL),       # day bytes + 0.5
         ins("FLR", TA, "xyzw", T(TA))]
    if col2:
        w += [ins("MAD", TB, "xyzw", I(), C("x"), C("z"), c=C_K, inp=IN_COL2),  # night bytes + 0.5
              ins("FLR", TB, "xyzw", T(TB)),
              ins("ADD", TB, "xyzw", T(TB), FILL, T(TA, neg=1)),
              ins("MAD", TA, "xyzw", T(TB), C("x"), T(TA), c=11)]              # lerp(day, night, ColorInterp.x)
    w += [ins("MUL", TB, "xyzw", T(TA), C(), c=C_MAT),                          # dn * matCol * K
          ins("ADD", TB, "xyz", T(TB), FILL, C(), c=C_AMB),                     # + ambient * surfAmb
          ins("MIN", TB, "xyzw", T(TB), C("x"), c=C_K),                         # min(, 255)
          ins("FLR", TB, "xyzw", T(TB)),                                         # trunc
          ins("MUL", O_COL, "xyzw", T(TB), C("y"), c=C_K, out=True)]           # / 255
    return w


def redirect(words, out_reg, tmp):
    n = 0
    for w in words:
        if (w[0] >> 30) & 1 and (w[3] >> 2) & 0x1F == out_reg:
            w[0] = (w[0] & ~(1 << 30) & ~(0x3F << 15)) | (tmp << 15)
            if (w[3] >> 7) & 0x3F != 0x3F:
                w[3] = (w[3] & ~(0x1F << 2)) | (0x1F << 2)
            n += 1
        if (w[3] >> 7) & 0x3F == 0x3F and (w[1] >> 27) & 0x1F and (w[3] >> 2) & 0x1F == out_reg:
            w[3] = (w[3] & ~(0x3F << 7) & ~(0x1F << 2)) | (tmp << 7) | (0x1F << 2)
            n += 1
    return n


def model(inp, cs, col2):
    day = [math.floor(x * 255 + 0.5) for x in inp[IN_COL]]
    if col2:
        ngt = [math.floor(x * 255 + 0.5) for x in inp[IN_COL2]]
        dn = [(n - d) * cs[11][0] + d for d, n in zip(day, ngt)]
    else:
        dn = day
    v = [dn[k] * cs[C_MAT][k] + (cs[C_AMB][k] if k < 3 else 0.0) for k in range(4)]
    return [math.floor(min(x, 255.0)) * cs[C_K][1] for x in v]


def verify_vp(name, stock, new, col2, consts):
    rnd = random.Random(11)
    for trial in range(300):
        cs = dict(consts)
        for r in range(0, 468):
            cs.setdefault(r, [rnd.uniform(-1, 1) for _ in range(4)])
        tex = rnd.random() < 0.5
        K = f32(0.00197001) if tex else f32(1 / 255)
        mat = [rnd.choice([255, rnd.randrange(256)]) for _ in range(4)]
        amb = [rnd.randrange(256) / 255.1 * rnd.choice([1.0, rnd.uniform(0, 1)]) * 255.00001 for _ in range(3)]
        cs[C_AMB] = [f32(a) for a in amb] + [1.0]
        cs[C_MAT] = [f32(m * K) for m in mat[:3]] + [f32(mat[3] * f32(0.00197001))]
        cs[C_K] = [255.0, f32(1 / 255), 0.5, 0.0]
        cs[11] = [rnd.uniform(0, 1)] + cs[11][1:]
        inputs = {k: [rnd.uniform(-1, 1) for _ in range(4)] for k in range(16)}
        for k in (IN_COL, IN_COL2):
            inputs[k] = [rnd.randrange(256) / 255.0 for _ in range(4)]
        _, os_ = rsxfp.vp_run(stock, inputs, cs)
        _, on = rsxfp.vp_run(new, inputs, cs)
        assert set(os_) == set(on), (name, sorted(os_), sorted(on))
        for o in os_:
            if o == O_COL:
                continue
            for k in range(4):
                assert abs(os_[o][k] - on[o][k]) < 1e-5, (name, "output", o, k, "changed")
        want = model(inputs, cs, col2)
        for k in range(4):
            assert abs(on[O_COL][k] - want[k]) < 1e-6, (name, "colour", k, on[O_COL][k], want[k])


def vp_twin(blob):
    p = rsxfp.Prog(bytearray(blob))
    assert p.profile == 0x1B5B
    pd = p.pdict()
    if "main.DiffColor" not in pd or "input.vColor" not in pd or "input.vBoneWeight" in pd:
        return None
    res = {n: f[1] for n, f in pd.items()}
    sem = lambda nm: bytes(p.b[pd[nm][7]:p.b.index(b"\0", pd[nm][7])]).decode()
    assert sem("main.DiffColor") == "COLOR0"
    assert res["input.vColor"] == 0x841 + IN_COL
    col2 = "input.vColor2" in pd
    if col2:
        assert res["input.vColor2"] == 0x841 + IN_COL2 and pd["ColorInterp"][3] == 11
    stock = rsxfp.vp_parse(p.b, p)
    assert not any((w[1] >> 22) & 0x1F == 13 for w in stock), "ARL in a colour program"
    for w in stock:                                  # the twin owns c36..c38: the stock code must not read them
        if any(rsxfp.vp_src(w, n) & 3 == 3 for n in range(3)):
            assert not C_AMB <= (w[1] >> 12) & 0x3FF <= C_K, "stock code reads c%d" % ((w[1] >> 12) & 0x3FF)
    used = set()
    for w in stock:
        if not (w[0] >> 30) & 1:
            used.add((w[0] >> 15) & 0x3F)
        if (w[3] >> 7) & 0x3F != 0x3F:
            used.add((w[3] >> 7) & 0x3F)
    used.discard(0x3F)
    TS = max(used) + 1
    words = [list(w) for w in stock]
    words[-1][3] &= ~1
    assert redirect(words, O_COL, TS) >= 1
    words += ps2_tail(TS + 1, TS + 2, col2)
    words[-1][3] |= 1
    nreg = TS + 3
    assert nreg <= 32, nreg
    consts = {f[3]: list(struct.unpack(">4f", bytes(p.b[f[5]:f[5] + 16]))) for nm, f in pd.items()
              if nm.startswith("internal-constant")}
    for r in consts:
        assert not C_AMB <= r <= C_K, "internal constant in c36..c38"
    verify_vp("vp", stock, words, col2, consts)
    rsxfp.vp_set_ucode(p, words)
    struct.pack_into(">I", p.b, p.pstruct + 8, max(nreg, p.u(p.pstruct + 8)))
    again = rsxfp.vp_parse(p.b, p)                                               # read back what was written
    verify_vp("vp readback", stock, again, col2, consts)
    return bytes(p.b)


twins = []
nvp = nfp = nfp_scaled = 0
for typ, h, flags, blob in recs:
    if flags == CUSTOM:
        continue
    if typ == 0:
        t = vp_twin(blob)
        if t is None:
            continue
        nvp += 1
    else:
        t, scaled = fp_twin(blob)
        nfp += 1
        nfp_scaled += scaled
    twins.append((typ, h ^ HASHKEY, flags | BIT, t))

allrecs = recs + twins
keys = [(t, h) for t, h, _, _ in allrecs]
assert len(set(keys)) == len(keys), "hash collision between a twin and another program"
dup = lambda lst: sorted(x for x in set(lst) if lst.count(x) > 1)
sdup = dup([(t, f) for t, _, f, _ in recs])
assert dup([(t, f) for t, _, f, _ in allrecs]) == sorted(sdup + [(t, f | BIT) for t, f in sdup
                                                                 if any(tt == t and ff == f | BIT for tt, _, ff, _ in twins)])

out = bytearray(struct.pack(">I", len(allrecs)))
for typ, h, flags, blob in allrecs:
    out += struct.pack(">IIII", typ, h, flags, len(blob)) + blob
assert bytes(out[4:len(data)]) == data[4:], "stock records changed"
open(dst_path, "wb").write(out)
print("PS2 building light v4: %d vertex twins, %d fragment twins (%d scaled); %d -> %d records, %d -> %d bytes" % (
    nvp, nfp, nfp_scaled, len(recs), len(allrecs), len(data), len(out)))
