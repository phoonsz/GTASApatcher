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
    c38 (id 20) = (255, 1/255, NM[2][2], 0)
    c39 (id 21) = (NM[0][0], NM[1][0], NM[2][0], NM[0][2])
    c40 (id 22) = (NM[0][1], NM[1][1], NM[2][1], NM[1][2])
The directional colours stay where the game puts them (c21, c24, c26 with directions c22, c25, c27): the PS3 light
setter stores colour * 1.5, hence d1020.z / 1.5.

Normal (2026-12-24): the PS2 uses the byte normal / 128 as it is, without making it unit length (v1.03 0x5da88c, VU pairs
0x36..0x46; the PS2 cars' normals are 0.974..0.993 long), and turns the sun into object space (0x391f08 / 0x3c3220):
L = d * inverse(LTM) * s, s = the length of the inverse's third row (1 / k for a wheel scaled by k, so its sun is times
1 / k^2). Car copies get that as the matrix NM (carfx.c clnormal), normal = vNormal * NM, NSCALE included; any scale is
exact and it costs 5 instructions instead of 10. The object copies of patch_ps2pedcache.py (weapons) have no NM: there it
is normalize(vNormal * ObjMatrix) * |vNormal| * NSCALE, right for unscaled objects. The models hold round(byte / 128 * 127) (GTASAtool), the
game turns that into the RSX's 11:11:10 bits (0x36a40, x 8.0235 / 8.0314 of 1023), so byte / 128 arrives as 0.9956..0.9966
of itself: NSCALE = 1 + 1/255 = 1.00392 puts it back. The PS3's own models have unit normals (127): nothing changes there.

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
import rsxcheck
import rsxfp
from rsxfp import OP, VEC, SCA
import patch_ps2bldcache as bc
from patch_ps2bldcache import E, T, C, I, FILL, ins, redirect, f32

CARKEY = 0x50533243                  # "PS2C"; patch_carfxps2.py uses the same key
CARBIT = 0x20000000
BLDBIT = 0x10000000
CUSTOM = 0xFFFFFFFF
C_AMB, C_MAT, C_K = 36, 37, 38
C_NX, C_NY = 39, 40                  # GreenGrade, BlueGrade: no program of the game reads them
O_COL = 1
IN_NRM = 2
LIGHTS = ((21, 22), (24, 25), (26, 27))   # (colour, direction) of DirLight 1..3
SCALE = 255.0 / 128.0


NSCALE = 1 + f32(1 / 255)            # c38.y


# ---------------- vertex ----------------
def with_sca(w, op, dst, comp, src):
    """w with a scalar operation next to its vector one: dst.comp = op(src.x). w must not use its third source. The two write DIFFERENT
    registers: a real RSX does not manage both in one (cars, weapons, the parachute's pack black on the console 2026-12-30, right in RPCS3)."""
    assert (w[1] >> 27) & 0x1F == SCA["NOP"]
    assert not (w[1] >> 22) & 0x1F or (w[0] >> 30) & 1 or (w[0] >> 15) & 0x3F != dst, "both operations write the same register"
    w = list(w)
    w[1] |= SCA[op] << 27
    w[2] = (w[2] & ~0x3F) | (src >> 11)
    w[3] = (w[3] & ~(0x7FF << 21 | 0x3F << 7 | 0xF << 17)) | (src & 0x7FF) << 21 | dst << 7 | 1 << (20 - "xyzw".index(comp))
    return w


def rsq(dst, src_reg, comp, to="x"):
    """Scalar RSQ dst.to = 1/sqrt(src.comp), vector NOP (encoding as the stock programs)."""
    s = T(src_reg, comp * 4)
    return with_sca(rsxfp.vp_ins(VEC["NOP"], 0x3F, "", [s, s, s]), "RSQ", dst, to, s)


def normal(TA, TB, TD):
    """TA = normalize(vNormal * ObjMatrix) * |vNormal| * NSCALE."""
    return [ins("MUL", TA, "xyz", I("y"), C(), c=13, inp=IN_NRM),
            ins("MAD", TA, "xyz", I("x"), C(), T(TA), c=12, inp=IN_NRM),
            ins("MAD", TA, "xyz", I("z"), C(), T(TA), c=14, inp=IN_NRM),
            ins("DP3", TA, "w", T(TA), T(TA)),
            with_sca(ins("DP3", TB, "z", I(), I(), inp=IN_NRM), "RSQ", TD, "x", T(TA, "w")),    # n.n, 1 / |N|
            rsq(TB, TB, "z", "y"),                                          # 1 / |n|
            ins("MUL", TB, "z", T(TB), T(TB, "y")),                         # |n|
            ins("MUL", TB, "x", T(TD), T(TB, "z")),                         # |n| / |N|
            ins("MAD", TB, "x", T(TB), C("y"), T(TB), c=C_K),               # * (1 + 1/255)
            ins("MUL", TA, "xyz", T(TB, "x"), T(TA))]


def normal_nm(TA):
    """TA = vNormal * NM (c39, c40 and c38.z, carfx.c clnormal)."""
    return [ins("DP3", TA, "x", I("xyz"), C("xyz"), c=C_NX, inp=IN_NRM),
            ins("DP3", TA, "y", I("xyz"), C("xyz"), c=C_NY, inp=IN_NRM),
            ins("MUL", TA, "z", I("x"), C("w"), c=C_NX, inp=IN_NRM),
            ins("MAD", TA, "z", I("y"), C("w"), T(TA), c=C_NY, inp=IN_NRM),
            ins("MAD", TA, "z", I("z"), C("z"), T(TA), c=C_K, inp=IN_NRM)]


def car_tail(TA, TB, TC, TD, TE, lights, own_normal=True, nm=False):
    """The PS2 car light after the stock code; one constant per instruction, so c36 goes to a temp first.
    own_normal: TA is made here from the vertex normal (nm: with the matrix NM), else the caller has put it there."""
    w = (normal_nm(TA) if nm else normal(TA, TB, TD)) if lights and own_normal else []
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


def short_min(tail):
    """The alpha 255 after the clamp goes next to the first light's MAX, which reads c38 too and writes another register: room for the four
    extra lights. (Until 2026-12-30 it was next to the clamp, in the clamp's own register: black on the real RSX, see with_sca.)"""
    k = [i for i, w in enumerate(tail) if (w[1] >> 22) & 0x1F == VEC["MIN"]]
    assert len(k) == 1
    k = k[0]
    tc = (tail[k][0] >> 15) & 0x3F
    assert tail[k + 1] == ins("MOV", tc, "w", C("x"), c=C_K)
    m = [i for i, w in enumerate(tail[:k]) if (w[1] >> 22) & 0x1F == VEC["MAX"] and (w[1] >> 12) & 0x3FF == C_K]
    if not m:
        return tail                                                          # no light, no need for room
    m = m[0]
    assert not any((w[0] >> 15) & 0x3F == tc and w[3] >> 13 & 1 for w in tail[m:k + 1]), "the alpha is written again before the clamp"
    return tail[:m] + [with_sca(tail[m], "MOV", tc, "w", C("x"))] + tail[m + 1:k + 1] + tail[k + 2:]


def N_of(inp, cs, nm=False):
    """The normal of the light sum: vNormal * NM, or the direction of vNormal * ObjMatrix with the vertex normal's length."""
    n = inp[IN_NRM]
    if nm:
        x, y = cs[C_NX], cs[C_NY]
        return [sum(n[k] * x[k] for k in range(3)), sum(n[k] * y[k] for k in range(3)),
                n[0] * x[3] + n[1] * y[3] + n[2] * cs[C_K][2]]
    ln = math.sqrt(sum(x * x for x in n[:3])) * NSCALE
    m = [n[1] * cs[13][k] for k in range(3)]
    m = [n[0] * cs[12][k] + m[k] for k in range(3)]
    m = [n[2] * cs[14][k] + m[k] for k in range(3)]
    r = 1.0 / math.sqrt(abs(sum(x * x for x in m)))
    return [r * x * ln for x in m]


def model(inp, cs, lights, nm=False):
    """The PS2 formula from the same inputs (normal: N_of)."""
    if not lights:
        col = [min(x, cs[C_K][0]) for x in cs[C_AMB][:3]] + [cs[C_K][0]]
        return [math.floor(col[k] * cs[C_MAT][k]) * cs[C_K][1] for k in range(4)]
    N = N_of(inp, cs, nm)
    acc = None
    for cc, cd in lights:
        dot = max(sum(N[k] * cs[cd][k] for k in range(3)), cs[C_K][3])
        lc = [cs[cc][k] * cs[C_AMB][3] for k in range(3)]
        acc = [lc[k] * dot for k in range(3)] if acc is None else [lc[k] * dot + acc[k] for k in range(3)]
    col = [(acc[k] if acc else 0.0) + cs[C_AMB][k] for k in range(3)] if acc else list(cs[C_AMB][:3])
    col = [min(x, cs[C_K][0]) for x in col] + [cs[C_K][0]]
    return [math.floor(col[k] * cs[C_MAT][k]) * cs[C_K][1] for k in range(4)]


@rsxcheck.check
def verify_vp(name, stock, new, lights, consts, nm=False):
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
        if nm:
            cs[C_K][2] = rnd.uniform(-1.6, 1.6)
            cs[C_NX], cs[C_NY] = ([rnd.uniform(-1.6, 1.6) for _ in range(4)] for _ in range(2))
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
        want = model(inputs, cs, lights, nm)
        for k in range(4):
            assert abs(on[O_COL][k] - want[k]) < 1e-6, (name, "colour", k, on[O_COL][k], want[k])
        nonzero += any(x > 0 for x in want[:3])
    assert nonzero > 100, "colour almost always 0: %d" % nonzero


def car_flags(flags):
    """The vertex programs that get a car twin, by shader flags; patch_carfxps2.py's hash wrapper XORs the key only
    for these, so a car draw never pairs a twin fragment program (colour x 255/128) with a stock vertex program.
    Lit (0x2), not skinned (0x180), no camera-space normals (0x200), no byte normals (0x400000)."""
    return flags != CUSTOM and flags & 0x2 and not flags & 0x400380


def vp_twin(blob, flags, nm=False):
    """nm: a car copy (c39 / c40 / c38.z hold NM); without it the copies of patch_ps2pedcache.py."""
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
    for w in stock:                                  # the twin owns c36..c40: the stock code must not read them
        if any(rsxfp.vp_src(w, n) & 3 == 3 for n in range(3)):
            assert not C_AMB <= (w[1] >> 12) & 0x3FF <= C_NY, "stock code reads c%d" % ((w[1] >> 12) & 0x3FF)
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
    words += short_min(car_tail(TS + 1, TS + 2, TS + 3, TS + 4, TS + 5, lights, nm=nm))
    words[-1][3] |= 1
    nreg = TS + 6
    assert nreg <= 32, nreg
    consts = {f[3]: list(struct.unpack(">4f", bytes(p.b[f[5]:f[5] + 16]))) for nm, f in pd.items()
              if nm.startswith("internal-constant")}
    for r in consts:
        assert not C_AMB <= r <= C_NY and r not in (12, 13, 14) and all(r not in l for l in LIGHTS), \
            "internal constant in c%d" % r
    verify_vp("vp", stock, words, lights, consts, nm)
    rsxfp.vp_set_ucode(p, words)
    struct.pack_into(">I", p.b, p.pstruct + 8, max(nreg, p.u(p.pstruct + 8)))
    again = rsxfp.vp_parse(p.b, p)                                               # read back what was written
    verify_vp("vp readback", stock, again, lights, consts, nm)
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
    verify_untextured(stock, ins_)
    p.set_ucode(rsxfp.build_ucode(ins_), p.regcount())
    return bytes(p.b), True


@rsxcheck.check
def verify_untextured(stock, ins_):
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
    rsxcheck.start(__file__, data)
    assert not any(f != CUSTOM and f & (CARBIT | BLDBIT) for _, _, f, _ in recs), "a twin flag is already used"
    twins = []
    nvp, kinds = 0, {"tex": 0, "untex": 0, "copy": 0}
    for typ, h, flags, blob in recs:
        if flags == CUSTOM:
            continue
        if typ == 0:
            t = vp_twin(blob, flags, nm=True)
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
    rsxcheck.finish(out)
    open(dst_path, "wb").write(out)
    print("PS2 car light: %d vertex twins, %d fragment twins (%d textured, %d of them without GS truncation, "
          "%d untextured, %d plain copies); %d -> %d records, %d -> %d bytes" % (
              nvp, sum(kinds.values()), kinds["tex"], len(bc.SKIPPED), kinds["untex"], kinds["copy"],
              len(recs), len(allrecs), len(data), len(out)))


if __name__ == "__main__":
    main()
