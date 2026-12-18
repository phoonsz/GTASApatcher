"""PS2 car light in the compiled shader file PS3Cache.dat (2026-12-18). Input is never changed. Args: IN.dat OUT.dat
Pairs with patch_carfxps2.py (EBOOT: carfx\\carfx.c carlight_begin / carlight_end and the hash / lookup chain).

Like patch_ps2bldcache.py: the EBOOT sets shader flag 0x20000000 while a car mesh draws and XORs the shader text
hashes with CARKEY, so a car draw gets TWINS (type, hash ^ CARKEY, flags | 0x20000000) that carry the PS2 maths;
the stock records stay byte-identical and every other draw keeps them. A missing twin falls back to the stock
program. Runs after patch_carfxcache.py and patch_fogcache.py, so the twins carry the car FX and the fog too.

PS2 car VU1 code 0xce54 (ghidra\\CARFX-PS2-PLAN.md; light loop VU 0x2c0..0x323), per vertex:
    col   = toByte(min(sum_dir lightCol * d1020.z * max(N . -L, 0) + ambCol * d1020.x, 255) * d1019)
    alpha = toByte(255 * d1019.w)
    pixel = tex * col / 128 (GS modulate, 128 = 1.0) truncated; untextured: pixel = col
No prelit term, no back light, no x1.5. toByte truncates (FTOI0).

Values (game uniform table, carfx.c carlight_begin, restored after the draw):
    c36 (id 15) = (amb.r * d1020.x, amb.g * d1020.x, amb.b * d1020.x, d1020.z / 1.5)
    c37 (id 16) = d1019 = (matR*K, matG*K, matB*K, matA*0.00197001)
    c38 (id 20) = (255, 1/255, 0.5, 0)
The directional colours stay where the game puts them (c21, c24, c26 with directions c22, c25, c27): the PS3 light
setter stores colour * 1.5, hence d1020.z / 1.5. The normal is the stock one: normalize(vNormal * ObjMatrix).

Vertex twins: lit programs (MaterialDiffuse used) with a normal and no bones; the stock DiffColor write (o1) goes
to a temp and appended code writes o1 = PS2 bytes / 255. Fragment twins: patch_ps2bldcache.fp_twin (the colour
read x 255/128 and the GS integer modulate); untextured programs read the colour with (1, 1, 1, 255/128): rgb is
the byte itself on the PS2, alpha 128 = 1.0."""
import math
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rsxfp
from rsxfp import OP, VEC, SCA
import patch_ps2bldcache as bc
from patch_ps2bldcache import E, T, C, I, FILL, ins, redirect, f32

CARKEY = 0x50533243                  # "PS2C"; patch_carfxps2.py uses the same key
CARBIT = 0x20000000
BLDBIT = 0x10000000
CUSTOM = 0xFFFFFFFF
C_AMB, C_MAT, C_K = 36, 37, 38
O_COL = 1
IN_NRM = 2
LIGHTS = ((21, 22), (24, 25), (26, 27))   # (colour, direction) of DirLight 1..3
SCALE = 255.0 / 128.0


# ---------------- vertex ----------------
def rsq(dst, src_reg, comp):
    """Scalar RSQ dst.x = 1/sqrt(src.comp), vector NOP (encoding as the stock programs)."""
    w = rsxfp.vp_ins(VEC["NOP"], 0x3F, "", [T(src_reg, comp * 4), T(src_reg, comp * 4), T(src_reg, comp * 4)])
    w[1] |= SCA["RSQ"] << 27
    w[3] = (w[3] & ~(0x3F << 7)) | (dst << 7) | (1 << 20)
    return w


def car_tail(TA, TB, TC, TD, TE, lights):
    """The PS2 car light after the stock code; one constant per instruction, so c36 goes to a temp first."""
    w = [ins("MUL", TA, "xyz", I("y"), C(), c=13, inp=IN_NRM),
         ins("MAD", TA, "xyz", I("x"), C(), T(TA), c=12, inp=IN_NRM),
         ins("MAD", TA, "xyz", I("z"), C(), T(TA), c=14, inp=IN_NRM),
         ins("DP3", TA, "w", T(TA), T(TA)),
         rsq(TB, TA, "w"),
         ins("MUL", TA, "xyz", T(TB, "x"), T(TA))] if lights else []          # WorldNormal
    w += [ins("MOV", TE, "xyzw", C(), c=C_AMB)]                               # (amb * d1020.x, d1020.z / 1.5)
    for k, (cc, cd) in enumerate(lights):
        w += [ins("DP3", TB, "y", T(TA), C(), c=cd),
              ins("MAX", TB, "y", T(TB, "y"), C("w"), c=C_K),                 # max(N.L, 0)
              ins("MUL", TD, "xyz", C(), T(TE, "w"), c=cc)]                   # lightCol * d1020.z
        if k == 0:
            w += [ins("MUL", TC, "xyz", T(TD), T(TB, "y"))]
        else:
            w += [ins("MAD", TC, "xyz", T(TD), T(TB, "y"), T(TC))]
    if lights:
        w += [ins("ADD", TC, "xyz", T(TC), FILL, T(TE))]                     # + ambient * d1020.x
    else:
        w += [ins("MOV", TC, "xyz", T(TE))]
    w += [ins("MIN", TC, "xyz", T(TC), C("x"), c=C_K),                        # min(, 255)
          ins("MOV", TC, "w", C("x"), c=C_K),                                 # alpha 255
          ins("MUL", TC, "xyzw", T(TC), C(), c=C_MAT),                        # * d1019
          ins("FLR", TC, "xyzw", T(TC)),                                      # toByte (values >= 0)
          ins("MUL", O_COL, "xyzw", T(TC), C("y"), c=C_K, out=True)]         # / 255
    return w


def model(inp, cs, lights):
    """The PS2 formula from the same inputs (normal as the stock PS3 code makes it)."""
    if not lights:
        col = [min(x, cs[C_K][0]) for x in cs[C_AMB][:3]] + [cs[C_K][0]]
        return [math.floor(col[k] * cs[C_MAT][k]) * cs[C_K][1] for k in range(4)]
    n = inp[IN_NRM]
    m = [n[1] * cs[13][k] for k in range(3)]
    m = [n[0] * cs[12][k] + m[k] for k in range(3)]
    m = [n[2] * cs[14][k] + m[k] for k in range(3)]
    r = 1.0 / math.sqrt(abs(sum(x * x for x in m)))
    N = [r * x for x in m]
    acc = None
    for cc, cd in lights:
        dot = max(sum(N[k] * cs[cd][k] for k in range(3)), cs[C_K][3])
        lc = [cs[cc][k] * cs[C_AMB][3] for k in range(3)]
        acc = [lc[k] * dot for k in range(3)] if acc is None else [lc[k] * dot + acc[k] for k in range(3)]
    col = [(acc[k] if acc else 0.0) + cs[C_AMB][k] for k in range(3)] if acc else list(cs[C_AMB][:3])
    col = [min(x, cs[C_K][0]) for x in col] + [cs[C_K][0]]
    return [math.floor(col[k] * cs[C_MAT][k]) * cs[C_K][1] for k in range(4)]


def verify_vp(name, stock, new, lights, consts):
    rnd = random.Random(13)
    nonzero = 0
    for trial in range(300):
        cs = dict(consts)
        for r in range(0, 468):
            cs.setdefault(r, [rnd.uniform(-1, 1) for _ in range(4)])
        tex = rnd.random() < 0.5
        K = f32(0.00197001) if tex else f32(1 / 255)
        mat = [rnd.choice([255, rnd.randrange(256)]) for _ in range(4)]
        sa, sd = rnd.choice([1.0, rnd.uniform(0, 1)]), rnd.choice([1.0, rnd.uniform(0, 1)])
        amb = [rnd.uniform(0, 1.2) for _ in range(3)]
        cs[C_AMB] = [f32(a * f32(sa * 255.00001)) for a in amb] + [f32(f32(sd * 255.00001) / 1.5)]
        cs[C_MAT] = [f32(m * K) for m in mat[:3]] + [f32(mat[3] * f32(0.00197001))]
        cs[C_K] = [255.0, f32(1 / 255), 0.5, 0.0]
        for cc, cd in LIGHTS:
            cs[cc] = [rnd.uniform(0, 1.5) * 1.5 for _ in range(3)] + [1.0]
            d = [rnd.uniform(-1, 1) for _ in range(3)]
            ln = math.sqrt(sum(x * x for x in d)) or 1.0
            cs[cd] = [x / ln for x in d] + [0.0]
        inputs = {k: [rnd.uniform(-1, 1) for _ in range(4)] for k in range(16)}
        _, os_ = rsxfp.vp_run(stock, inputs, cs)
        _, on = rsxfp.vp_run(new, inputs, cs)
        assert set(os_) == set(on), (name, sorted(os_), sorted(on))
        for o in os_:
            if o == O_COL:
                continue
            for k in range(4):
                assert abs(os_[o][k] - on[o][k]) < 1e-5, (name, "output", o, k, "changed")
        want = model(inputs, cs, lights)
        for k in range(4):
            assert abs(on[O_COL][k] - want[k]) < 1e-6, (name, "colour", k, on[O_COL][k], want[k])
        nonzero += any(x > 0 for x in want[:3])
    assert nonzero > 100, "colour almost always 0: %d" % nonzero


def car_flags(flags):
    """The vertex programs that get a car twin, by shader flags; patch_carfxps2.py's hash wrapper XORs the key only
    for these, so a car draw never pairs a twin fragment program (colour x 255/128) with a stock vertex program.
    Lit (0x2), not skinned (0x180), no camera-space normals (0x200), no byte normals (0x400000)."""
    return flags != CUSTOM and flags & 0x2 and not flags & 0x400380


def vp_twin(blob, flags):
    p = rsxfp.Prog(bytearray(blob))
    assert p.profile == 0x1B5B
    pd = p.pdict()
    used = lambda nm: nm in pd and pd[nm][1] == 0x882
    if not car_flags(flags):
        return None
    assert "main.DiffColor" in pd and "input.vBoneWeight" not in pd and used("MaterialDiffuse"), hex(flags)
    res = {n: f[1] for n, f in pd.items()}
    if flags & 0x2000:                               # directional lights: the normal is needed
        assert res["input.vNormal"] == 0x841 + IN_NRM
        for k, r in enumerate((12, 13, 14)):
            assert pd["ObjMatrix[%d]" % k][3] == r
    lights = []
    for cc, cd in LIGHTS:
        names = {21: "DirLightDiffuseColor", 24: "DirLight2DiffuseColor", 26: "DirLight3DiffuseColor"}[cc]
        namd = {22: "DirLightDirection", 25: "DirLight2Direction", 27: "DirLight3Direction"}[cd]
        assert used(names) == used(namd)
        if used(names):
            assert pd[names][3] == cc and pd[namd][3] == cd
            lights.append((cc, cd))
    want = [(c, d) for (c, d), bit in zip(LIGHTS, (0x2000, 0x4000, 0x8000)) if flags & bit]
    assert lights == want, (hex(flags), lights)
    stock = rsxfp.vp_parse(p.b, p)
    assert not any((w[1] >> 22) & 0x1F == 13 for w in stock), "ARL in a colour program"
    for w in stock:                                  # the twin owns c36..c38: the stock code must not read them
        if any(rsxfp.vp_src(w, n) & 3 == 3 for n in range(3)):
            assert not C_AMB <= (w[1] >> 12) & 0x3FF <= C_K, "stock code reads c%d" % ((w[1] >> 12) & 0x3FF)
    usedr = set()
    for w in stock:
        if not (w[0] >> 30) & 1:
            usedr.add((w[0] >> 15) & 0x3F)
        if (w[3] >> 7) & 0x3F != 0x3F:
            usedr.add((w[3] >> 7) & 0x3F)
    usedr.discard(0x3F)
    TS = max(usedr) + 1
    words = [list(w) for w in stock]
    words[-1][3] &= ~1
    assert redirect(words, O_COL, TS) >= 1
    words += car_tail(TS + 1, TS + 2, TS + 3, TS + 4, TS + 5, lights)
    words[-1][3] |= 1
    nreg = TS + 6
    assert nreg <= 32, nreg
    consts = {f[3]: list(struct.unpack(">4f", bytes(p.b[f[5]:f[5] + 16]))) for nm, f in pd.items()
              if nm.startswith("internal-constant")}
    for r in consts:
        assert not C_AMB <= r <= C_K and r not in (12, 13, 14) and all(r not in l for l in LIGHTS), \
            "internal constant in c%d" % r
    verify_vp("vp", stock, words, lights, consts)
    rsxfp.vp_set_ucode(p, words)
    struct.pack_into(">I", p.b, p.pstruct + 8, max(nreg, p.u(p.pstruct + 8)))
    again = rsxfp.vp_parse(p.b, p)                                               # read back what was written
    verify_vp("vp readback", stock, again, lights, consts)
    return bytes(p.b)


# ---------------- fragment ----------------
def fp_untextured(blob):
    """No texture: the colour read MOV R, f[COL0] becomes MUL R, f[COL0], (1, 1, 1, 255/128)."""
    p = rsxfp.Prog(bytearray(blob))
    ins_ = rsxfp.parse_ucode(bytes(p.b[p.ucoff:p.ucoff + p.ucsize]))
    reads = [k for k, i in enumerate(ins_) if i.attr == rsxfp.ATTR_COL0 and i.op not in (OP["FENCT"], OP["FENCB"])
             and any(i.src(n)["type"] == 1 for n in range(3))]
    if len(reads) != 1 or ins_[reads[0]].op != OP["MOV"]:
        return bytes(p.b), False
    stock = rsxfp.parse_ucode(bytes(p.b[p.ucoff:p.ucoff + p.ucsize]))
    i = ins_[reads[0]]
    assert not i.sat and i.const is None and i.src(0)["type"] == 1
    keep = lambda w, s: (w & ~0x3FFFF) | s
    i.w[0] = (i.w[0] & ~(0x3F << 24)) | (OP["MUL"] << 24)
    i.w[2] = keep(i.w[2], rsxfp.enc_src(2, 0, 0, [0, 1, 2, 3]))
    i.const = [1.0, 1.0, 1.0, SCALE]
    rnd = random.Random(7)
    for trial in range(200):
        a = {n: [rnd.uniform(0, 1) for _ in range(4)] for n in range(16)}
        b = {n: list(v) for n, v in a.items()}
        b[rsxfp.ATTR_COL0] = a[rsxfp.ATTR_COL0][:3] + [a[rsxfp.ATTR_COL0][3] * f32(SCALE)]
        for prog in (ins_, rsxfp.parse_ucode(rsxfp.build_ucode(ins_))):
            rn = rsxfp.run(prog, a, lambda u, c: [0.0] * 4)
            rs = rsxfp.run(stock, b, lambda u, c: [0.0] * 4)
            for key in (("R", 0), ("H", 0)):
                if key in rs or key in rn:
                    x, y = rs.get(key, [0.0] * 4), rn.get(key, [0.0] * 4)
                    assert all(abs(p_ - q) < 1e-5 for p_, q in zip(x, y)), ("fp untextured", key, x, y)
    p.set_ucode(rsxfp.build_ucode(ins_), p.regcount())
    return bytes(p.b), True


def fp_car(blob):
    p = rsxfp.Prog(bytearray(blob))
    assert p.profile == 0x1B5C
    ins_ = rsxfp.parse_ucode(bytes(p.b[p.ucoff:p.ucoff + p.ucsize]))
    if any(i.op in (OP["TEX"], OP["TXB"], OP["TXP"]) for i in ins_):
        return bc.fp_twin(blob)[0], "tex"
    t, ok = fp_untextured(blob)
    return t, "untex" if ok else "copy"


def main():
    src_path, dst_path = sys.argv[1:3]
    assert os.path.abspath(src_path) != os.path.abspath(dst_path)
    data, recs = bc.load(src_path)
    assert not any(f != CUSTOM and f & (CARBIT | BLDBIT) for _, _, f, _ in recs), "a twin flag is already used"
    twins = []
    nvp, kinds = 0, {"tex": 0, "untex": 0, "copy": 0}
    for typ, h, flags, blob in recs:
        if flags == CUSTOM:
            continue
        if typ == 0:
            t = vp_twin(blob, flags)
            if t is None:
                continue
            nvp += 1
        else:
            t, kind = fp_car(blob)
            kinds[kind] += 1
        twins.append((typ, h ^ CARKEY, flags | CARBIT, t))
    allrecs = recs + twins
    keys = [(t, h) for t, h, _, _ in allrecs]
    assert len(set(keys)) == len(keys), "hash collision between a twin and another program"
    out = bytearray(struct.pack(">I", len(allrecs)))
    for typ, h, flags, blob in allrecs:
        out += struct.pack(">IIII", typ, h, flags, len(blob)) + blob
    assert bytes(out[4:len(data)]) == data[4:], "stock records changed"
    open(dst_path, "wb").write(out)
    print("PS2 car light: %d vertex twins, %d fragment twins (%d textured, %d of them without GS truncation, "
          "%d untextured, %d plain copies); %d -> %d records, %d -> %d bytes" % (
              nvp, sum(kinds.values()), kinds["tex"], len(bc.SKIPPED), kinds["untex"], kinds["copy"],
              len(recs), len(allrecs), len(data), len(out)))


if __name__ == "__main__":
    main()
