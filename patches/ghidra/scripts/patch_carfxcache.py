"""PS2 car FX in the compiled shader file PS3Cache.dat (2026-12-11, v6: GS integer maths 2026-12-24). Input is never changed. Args: IN.dat OUT.dat
(IN = the stock cache). Install as USRDIR/mods/PS3Cache.dat with an EBOOT that has patch_carfxps2.py (it sends the
PS2 values: c28 = (UV2 switch s, scaleX, scaleY, 2 NSCALE^2), c29 = (envmat col1, speccolour), c23 = (envmat col0,
envcolour), c30 = (envXform.x, envXform.y, m, 1); every other env draw: c28 = (coefficient, 0, 0, 0), c23 = c29 =
c30 = 0). env1: s = 0, m = 1. env2 ("x" map): uv = ((envNormal.xy - envXform.xy) * (1, envXform.y) + UV2) * -scale
with UV2 from input v1 (ATTR1, the bone weight attribute where gtatool --uv2-in-weights stores the second UV set). Plan and formulas: ghidra\\CARFX-PS2-PLAN.md.

PS2 (SkyGfx ps2CarFxVS / ps2EnvSpecFxPS), added on top of the car:
    env  = tex(envmap, (envNormal.xy - envXform.xy) * -envXform.zw) * envcolour
    spec = tex(vehiclespecdot64, (V.xy + 1) / 2) * speccolour (only where V.z < 0), V = L - 2N(N.L) in view space
    vehiclespecdot64 (PS2 VEHICLE.TXD, 256x256): white disc, centre (126.47, 127.97) px, radius 88.39 px, 1 px edge.
Vertex programs (the 15 with float2 EnvTex, normals and Spec): the stock writes of EnvTex (o11) and Effects (o13) go
to temps; appended code computes the PS2 values and writes  out = stock + c30.w * (PS2 - stock), Spec = PS2 * c30.w.
The view matrix of the mobile renderer is RenderWare's with x and z negated (baintogl.cpp), undone here.
Fragment programs (the 13 with float2 EnvTex): lerp -> add (v2); the 7 with Spec: the PS2 disc from Spec.xy times
Spec.z. Buildings that share these programs get c30 = 0: stock UV, no spec.
v6: each FX layer in whole numbers as the GS makes it (PS2 0x506cf0: MODULATE, then ALPHA_2 = 0x68 with FIX 0x7f):
    layer = floor(min(floor(T * C / 128), 255) * 127 / 128)     T texel byte, C vertex colour byte
    pixel = base + env layer + spec layer
The vertex programs send the car's env colour NEGATIVE (Effects.x = -envcolour), which tells it from the coefficient of
every other env draw (never negative): those keep  base + env * coefficient. Only the 7 programs with Spec ever meet
these vertex programs (both exist only with a directional light, flag 0x2000); the 6 others stay as in v5.
The fog of the whole pixel comes after, in float as before; without fog the pixel is the PS2's, byte for byte."""
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rsxcheck
import rsxfp
from rsxfp import OP, Ins, VEC

DISC_U, DISC_V, DISC_R = (126.474 + 0.5) / 256, (127.965 + 0.5) / 256, 88.390 / 256
EPS = 1e-8

src_path, dst_path = sys.argv[1:3]
assert src_path != dst_path
data = open(src_path, "rb").read()
rsxcheck.start(__file__, data)
cache = rsxfp.Cache(data)
assert len(cache.recs) == 313, "unexpected cache"


def semantic_attr(p, name):
    f = p.pdict()[name]
    sem = bytes(p.b[f[7]:p.b.index(b"\0", f[7])]).decode()
    if sem.startswith("COLOR"):
        return 1 + int(sem[5:] or 0)
    assert sem.startswith("TEXCOORD"), sem
    return 4 + int(sem[8:])


def src_eq(d, reg, half, neg=None):
    return d["type"] == 0 and d["reg"] == reg and d["half"] == half and (neg is None or d["neg"] == neg)


def set_src(w, typ, reg, half, swz, neg=0):
    return (w & ~0x3FFFF) | rsxfp.enc_src(typ, reg, half, swz, neg)


def additive(ins):
    """lerp -> add: returns index of the edited ADD."""
    texk = [k for k, i in enumerate(ins) if i.op == OP["TEX"] and i.unit == 1]
    assert len(texk) == 1, "%d env texture reads" % len(texk)
    e = ins[texk[0]]
    assert e.dhalf == 0
    er = e.dest
    for k in range(texk[0] + 1, len(ins)):
        i = ins[k]
        if i.op == OP["ADD"] and i.mask == 7:
            a, b = i.src(0), i.src(1)
            for n, (x, y) in enumerate(((a, b), (b, a))):
                if src_eq(x, er, 0, 0) and y["type"] == 0 and y["neg"]:
                    t, c = (i.dest, i.dhalf), (y["reg"], y["half"])
                    for m in ins[k + 1:]:
                        if m.op == OP["MAD"]:
                            s0, s1, s2 = m.src(0), m.src(1), m.src(2)
                            if src_eq(s2, c[0], c[1], 0) and any(src_eq(s, t[0], t[1], 0) for s in (s0, s1)):
                                i.w[0] = (i.w[0] & ~(0x3F << 24)) | (OP["MOV"] << 24)
                                i.w[1] = (i.w[1] & ~0x3FFFF) | (i.w[1 + n] & 0x3FFFF)     # keep the condition
                                i.w[2] = i.w[3] = 0x0001C800
                                return k
        if i.dest == er and i.dhalf == 0 and i.op not in (OP["TEX"],) and i.mask & 7:
            break
    raise AssertionError("env lerp not found")




COND_TR = 0x1C9C0000                      # word 1, condition TR.xyzw: always. 0 there = FL: the RSX never writes the result


def fxop(op, dest, mask, srcs, const=None, sat=0, attr=0):
    """srcs: (type, reg, swizzle[, neg]); type 0 temp, 1 input, 2 the inline constant"""
    w = [rsxfp.enc_w0(OP[op], dest, mask, attr=attr, sat=sat)]
    for s in srcs + [(0, 0, "xyzw")] * (3 - len(srcs)):
        w.append(set_src(0x0001C800 & ~0x3FFFF, s[0], s[1], 0, ["xyzw".index(c) for c in s[2]], s[3] if len(s) > 3 else 0))
    w[1] |= COND_TR
    return Ins(w, const)


C_EPS = 1.0 / 256                                            # the colour byte comes back through the interpolator


def layer(t, mask, c):
    """t.mask = texel byte, t.c = colour byte -> t.mask = floor(min(floor(T C / 128), 255) * 127 / 128)"""
    f = "xyzw"
    return [fxop("MUL", t, mask, [(0, t, f), (0, t, c * 4)]),
            fxop("MUL", t, mask, [(0, t, f), (2, 0, "xxxx")], [1 / 128, 0.0, 0.0, 0.0]),
            fxop("FLR", t, mask, [(0, t, f)]),
            fxop("MIN", t, mask, [(0, t, f), (2, 0, "xxxx")], [255.0, 0.0, 0.0, 0.0]),
            fxop("MUL", t, mask, [(0, t, f), (2, 0, "xxxx")], [127 / 128, 0.0, 0.0, 0.0]),
            fxop("FLR", t, mask, [(0, t, f)])]


def env_ps2(ins, t):
    """After the env MAD  dst = k * T + cur :  k -> max(k, 0), then dst += env layer / 255 with C = byte of -k."""
    texk = [k for k, i in enumerate(ins) if i.op == OP["TEX"] and i.unit == 1]
    tr, m = {ins[texk[0]].dest}, []                                # registers that hold the texel; the MADs that read one
    for q in range(texk[0] + 1, len(ins)):
        i = ins[q]
        a = [i.src(n) for n in range(3)]
        tx = [x["type"] == 0 and not x["half"] and x["reg"] in tr and x["swz"][:3] == [0, 1, 2] for x in a]
        if i.op == OP["MAD"] and i.mask == 7:
            m += [(q, n) for n in range(2) if tx[n] and len(set(a[1 - n]["swz"])) == 1]
        if not i.dhalf and i.mask & 7 and i.op not in (OP["FENCT"], OP["FENCB"], OP["KIL"]):
            (tr.add if i.op == OP["MOV"] and i.mask & 7 == 7 and tx[0] else tr.discard)(i.dest)
    assert len(m) == 1, "env MAD found %d times" % len(m)
    at, n = m[0]
    i = ins[at]
    assert not i.sat and not i.dhalf and i.const is None and not i.w[0] & 1
    ks, ts = i.src(1 - n), i.src(n)
    assert not ks["neg"] and not ts["neg"] and not ks["half"] and ks["type"] in (0, 1)
    k = (ks["type"], ks["reg"], "".join("xyzw"[c] for c in ks["swz"]))
    pre = [fxop("MAD", t, 7, [(0, ts["reg"], "xyzw"), (2, 0, "xxxx"), (2, 0, "yyyy")], [255.0, 0.5, 0.0, 0.0]),
           fxop("FLR", t, 7, [(0, t, "xyzw")]),                                                          # T
           fxop("MAD", t, 8, [k, (2, 0, "xxxx"), (2, 0, "yyyy")], [-128.0, C_EPS, 0.0, 0.0], attr=i.attr),
           fxop("FLR", t, 8, [(0, t, "wwww")]),
           fxop("MAX", t, 8, [(0, t, "wwww"), (2, 0, "xxxx")], [0.0, 0.0, 0.0, 0.0])]                    # C, 0 when k >= 0
    pre += layer(t, 7, "w")
    pre += [fxop("MAX", t, 8, [k, (2, 0, "xxxx")], [0.0, 0.0, 0.0, 0.0], attr=i.attr)]                   # k of other draws
    i.w[1 + (1 - n)] = set_src(i.w[1 + (1 - n)], 0, t, 0, [3, 3, 3, 3])
    post = [fxop("MAD", i.dest, 7, [(0, t, "xyzw"), (2, 0, "xxxx"), (0, i.dest, "xyzw")], [1 / 255, 0.0, 0.0, 0.0])]
    ins[at + 1:at + 1] = post
    ins[at:at] = pre


def spec_ps2(ins, p, attr_spec):
    """Replace the single read of In.Spec by: cur += layer(disc(Spec.xy), Spec.z) / 255."""
    reads = [k for k, i in enumerate(ins) if any(i.src(n)["type"] == 1 for n in range(3))
             and i.attr == attr_spec and i.op not in (OP["FENCT"], OP["FENCB"])]
    assert len(reads) == 1, "Spec read %d times" % len(reads)
    k = reads[0]
    i = ins[k]
    t = p.regcount()
    assert t < 40
    base = i.w
    inp = lambda swz, neg=0: rsxfp.enc_src(1, 0, 0, swz, neg)
    tmp = lambda swz, neg=0: rsxfp.enc_src(0, t, 0, swz, neg)
    cst = lambda swz, neg=0: rsxfp.enc_src(2, 0, 0, swz, neg)
    X, Y, Z, W = 0, 1, 2, 3

    def mk(op, mask, s0, s1=None, s2=None, const=None, sat=0, attr=0):
        w = [rsxfp.enc_w0(op, t, mask, attr=attr, sat=sat),
             set_src(base[1], s0 & 3, (s0 >> 2) & 0x3F, 0, [(s0 >> (9 + 2 * q)) & 3 for q in range(4)], (s0 >> 17) & 1),
             set_src(base[2], 0, 0, 0, [0, 1, 2, 3]) if s1 is None else
             set_src(base[2], s1 & 3, (s1 >> 2) & 0x3F, 0, [(s1 >> (9 + 2 * q)) & 3 for q in range(4)], (s1 >> 17) & 1),
             set_src(base[3], 0, 0, 0, [0, 1, 2, 3]) if s2 is None else
             set_src(base[3], s2 & 3, (s2 >> 2) & 0x3F, 0, [(s2 >> (9 + 2 * q)) & 3 for q in range(4)], (s2 >> 17) & 1)]
        return Ins(w, const)

    new = [
        mk(OP["ADD"], 0b0011, inp([X, Y, Z, W]), cst([X, Y, Z, W], 1), const=[2 * DISC_U, 2 * DISC_V, 0.0, 0.0],
           attr=attr_spec),                                                         # t.xy = 2 (uv - centre)
        mk(OP["MAD"], 0b0100, tmp([X, X, X, X]), tmp([X, X, X, X]), cst([X, X, X, X]), const=[4 * EPS, 0, 0, 0]),
        mk(OP["MAD"], 0b0100, tmp([Y, Y, Y, Y]), tmp([Y, Y, Y, Y]), tmp([Z, Z, Z, Z])),   # t.z = |t.xy|^2 + eps
        mk(OP["DIVSQ"], 0b0100, tmp([Z, Z, Z, Z]), tmp([Z, Z, Z, Z])),               # t.z / sqrt(t.z) = distance
        mk(OP["MAD"], 0b0100, tmp([Z, Z, Z, Z]), cst([X, X, X, X]), cst([Y, Y, Y, Y]),
           const=[-128.0, DISC_R * 256 + 0.5, 0.0, 0.0], sat=1),                     # t.z = disc
        fxop("MAD", t, 4, [(0, t, "zzzz"), (2, 0, "xxxx"), (2, 0, "yyyy")], [255.0, 0.5, 0.0, 0.0]),
        fxop("FLR", t, 4, [(0, t, "zzzz")]),                                         # T
        fxop("MAD", t, 8, [(1, 0, "zzzz"), (2, 0, "xxxx"), (2, 0, "yyyy")], [128.0, C_EPS, 0.0, 0.0], attr=attr_spec),
        fxop("FLR", t, 8, [(0, t, "wwww")]),                                         # C
    ] + layer(t, 4, "w") + [
        fxop("MOV", t, 8, [(2, 0, "xxxx")], [1 / 255, 0.0, 0.0, 0.0]),
    ]
    spz = tmp([W, W, W, W])
    if i.op == OP["ADD"]:                                    # cur += Spec   ->  cur = layer / 255 + cur
        ds = [n for n in range(2) if i.src(n)["type"] == 1]
        assert len(ds) == 1
        other = i.w[1 + (1 - ds[0])]
        assert other & 3 == 0, "ADD other source is not a temp"
        i.w[0] = (i.w[0] & ~(0x3F << 24)) | (OP["MAD"] << 24)
        i.w[1] = set_src(i.w[1], 0, t, 0, [Z, Z, Z, Z])
        i.w[2] = (i.w[2] & ~0x3FFFF) | spz
        i.w[3] = (i.w[3] & ~0x3FFFF) | (other & 0x3FFFF)
    elif i.op == OP["MOV"]:                                  # Rk = Spec     ->  Rk = layer / 255
        i.w[0] = (i.w[0] & ~(0x3F << 24)) | (OP["MUL"] << 24)
        i.w[1] = set_src(i.w[1], 0, t, 0, [Z, Z, Z, Z])
        i.w[2] = (i.w[2] & ~0x3FFFF) | spz
    else:
        raise AssertionError("Spec used by op %x" % i.op)
    ins[k:k] = new
    return t + 1


def disc(u, v):
    d = ((u - DISC_U) ** 2 + (v - DISC_V) ** 2 + EPS) ** 0.5
    return min(max((DISC_R - d) * 256 + 0.5, 0.0), 1.0)


def gs_layer(T, C):
    """Python model of one PS2 FX layer (bytes in, byte out)"""
    return ((min((T * C) >> 7, 255)) * 127) >> 7


@rsxcheck.check
def verify_fp(name, stock, new, has_spec, a_spec, a_eff):
    cur_tex, env_tex = [0.6, 0.5, 0.4, 0.9], [0.3, 0.7, 0.9, 1.0]
    tex = lambda unit, c: list(env_tex if unit == 1 else cur_tex)

    def attrs_for(k, spec):
        d = {a: [0.0] * 4 for a in range(16)}
        d[1] = [0.8, 0.7, 0.6, 1.0]
        d[4] = [0.2, 0.3, 0.0, 0.0]
        d[8] = [0.25, 0.75, 0.0, 0.0]
        d[a_eff] = [k, 0.5, 1.0, 0.0]
        if has_spec:
            d[a_spec] = [2 * spec[0], 2 * spec[1], spec[2], 0.0]
        return d

    base = rsxfp.run(stock, attrs_for(0.0, (0, 0, 0)), tex)[("R", 0)]
    rnd = random.Random(7)
    for k in (0.0, 0.05, 0.13, 0.4):
        for _ in range(40):
            sp = (rnd.uniform(0, 1), rnd.uniform(0, 1), rnd.uniform(0, 0.8))
            if rnd.random() < 0.3:                          # near the disc edge
                a = rnd.uniform(0, 6.283)
                rr = DISC_R + rnd.uniform(-3, 3) / 256
                sp = (DISC_U + rr * __import__("math").cos(a), DISC_V + rr * __import__("math").sin(a), sp[2])
            r = rsxfp.run(new, attrs_for(k, sp), tex)[("R", 0)]
            s = gs_layer(int(disc(sp[0], sp[1]) * 255 + 0.5), int(sp[2] * 128 + C_EPS)) / 255 if has_spec else 0.0
            for c in range(3):
                want = base[c] + env_tex[c] * k + s
                assert abs(r[c] - want) < 1e-4, "%s k=%s spec=%s ch%d: got %.5f want %.5f" % (name, k, sp, c, r[c], want)
            assert abs(r[3] - base[3]) < 1e-4, "%s alpha changed" % name
    if not has_spec:
        return
    cut = 0
    for trial in range(1500):                                # car draws: whole numbers, exact to the byte
        TB = [rnd.randrange(256) for _ in range(3)]
        env_tex[:3] = [x / 255 for x in TB]
        CE, CS = rnd.choice([rnd.randrange(256), rnd.randrange(40)]), rnd.choice([0, rnd.randrange(256), rnd.randrange(80)])
        jit = lambda: 1 + rnd.uniform(-2e-6, 2e-6)           # error of the interpolator
        sp = (rnd.uniform(0, 1), rnd.uniform(0, 1), CS / 128 * jit())
        r = rsxfp.run(new, attrs_for(-CE / 128 * jit(), sp), tex)[("R", 0)]
        s = gs_layer(int(disc(sp[0], sp[1]) * 255 + 0.5), CS)
        for c in range(3):
            e = gs_layer(TB[c], CE)
            cut += abs(e - TB[c] * CE / 128) > 0.5
            assert abs(r[c] - base[c] - (e + s) / 255) < 1e-6, "%s car env %d x %d spec %d" % (name, TB[c], CE, CS)
        assert abs(r[3] - base[3]) < 1e-6, "%s alpha changed" % name
    assert cut > 500


tr_flags = lambda flags: flags & 0x2000                      # SHADERFLAG_DIRLIGHT1


# ---------------- fragment ----------------
fp_env = fp_spec = 0
for key, kind, blob, tr in cache.recs:
    p = rsxfp.Prog(blob)
    if p.profile != 0x1B5C:
        continue
    pd = p.pdict()
    if "In.EnvTex" not in pd or pd["In.EnvTex"][0] != 0x416:
        continue
    stock = rsxfp.parse_ucode(bytes(blob[p.ucoff:p.ucoff + p.ucsize]))
    new = rsxfp.parse_ucode(bytes(blob[p.ucoff:p.ucoff + p.ucsize]))
    additive(new)
    has_spec = "In.Spec" in pd
    regs = p.regcount()
    a_spec = semantic_attr(p, "In.Spec") if has_spec else None
    a_eff = semantic_attr(p, "In.Effects")
    assert has_spec == bool(tr_flags(kind)), "Spec without a directional light"
    if has_spec:
        env_ps2(new, regs + 1)
        regs = max(spec_ps2(new, p, a_spec), regs + 2)
        fp_spec += 1
    assert all(i.w[1] >> 18 & 7 for i in new if i.op not in (OP["FENCT"], OP["FENCB"])), "an instruction that never runs"
    verify_fp("%x" % key, stock, new, has_spec, a_spec, a_eff)
    p.set_ucode(rsxfp.build_ucode(new), max(regs, p.regcount()))
    fp_env += 1


# ---------------- vertex ----------------
E = rsxfp.vp_enc_src
SW = dict(x=0, y=1, z=2, w=3)
sw4 = lambda s: [SW[c] for c in (s + s[-1] * 4)[:4]]


def T(reg, s="xyzw", neg=0): return E(1, reg, sw4(s), neg)
def C(s="xyzw", neg=0): return E(3, 0, sw4(s), neg)
def I(s="xyzw", neg=0): return E(2, 0, sw4(s), neg)


FILL = I()
TE, TF, TA, TB, TC, TD = 7, 8, 9, 10, 11, 12            # stock EnvTex, stock Effects, scratch
O_ENV, O_SPEC, O_EFF = 11, 12, 13
UV2IN = 1                                               # ATTR1 = BLENDWEIGHT (bone weight attribute)


def ins(vop, dst, mask, s0, s1=FILL, s2=FILL, c=0, inp=0, out=False):
    return rsxfp.vp_ins(VEC[vop], dst, mask, [s0, s1, s2], const=c, inp=inp, out=out)


def ps2_tail(nin):
    """nin = input index of the normal."""
    w = [
        ins("DP3", TA, "x", I("xyz"), C("xyz"), c=23, inp=nin),           # envN.x = N . envmat col0
        ins("DP3", TA, "y", I("xyz"), C("xyz"), c=29, inp=nin),           # envN.y = N . envmat col1
        ins("ADD", TA, "xy", T(TA), FILL, C("xyxy", 1), c=30),            # - envXform.xy
        ins("MUL", TA, "y", T(TA), C("z"), c=30),                         # env2: .y * envXform.y (env1: * 1)
        ins("MAD", TA, "xy", I("xyxy"), C("x"), T(TA), c=28, inp=UV2IN),  # env2: + UV2 (env1: s = 0)
        ins("MUL", TA, "xy", T(TA), C("yzyz", 1), c=28),                  # * -scale
        ins("ADD", TB, "xy", T(TA), FILL, T(TE, neg=1)),
        ins("MAD", O_ENV, "xy", T(TB), C("w"), T(TE), c=30, out=True),    # EnvTex = stock + f (ps2 - stock)
        ins("ADD", TB, "x", C("w", 1), FILL, T(TF, "x", 1), c=23),        # -envcolour: the fragment's sign of a car
        ins("MAD", O_EFF, "x", T(TB, "x"), C("w"), T(TF, "x"), c=30, out=True),
        ins("MOV", O_EFF, "yz", T(TF), out=True),
        # spec: n = N . Obj . View(GL), L(GL) = -(c22 . View(GL))
        ins("MUL", TC, "xyz", I("y"), C(), c=13, inp=nin),
        ins("MAD", TC, "xyz", I("x"), C(), T(TC), c=12, inp=nin),
        ins("MAD", TC, "xyz", I("z"), C(), T(TC), c=14, inp=nin),
        ins("MUL", TD, "xyz", T(TC, "y"), C(), c=5),
        ins("MAD", TD, "xyz", T(TC, "x"), C(), T(TD), c=4),
        ins("MAD", TD, "xyz", T(TC, "z"), C(), T(TD), c=6),               # TD = n (GL view)
        ins("MOV", TC, "xyz", C(), c=22),
        ins("MUL", TB, "xyz", T(TC, "y"), C(), c=5),
        ins("MAD", TB, "xyz", T(TC, "x"), C(), T(TB), c=4),
        ins("MAD", TB, "xyz", T(TC, "z"), C(), T(TB), c=6),               # TB = -L (GL view)
        ins("DP3", TC, "x", T(TD), T(TB)),                                 # s = n . (-L)
        ins("MUL", TC, "x", T(TC, "x"), C("w"), c=28),                     # 2 s NSCALE^2: the PS2's longer normal
        ins("MAD", TC, "xyz", T(TD), T(TC, "x"), T(TB, neg=1)),            # V(GL) = L - 2n(n.L)
        ins("ADD", TB, "x", T(TC, "x", 1), FILL, C("w"), c=30),            # RW V.x = -V(GL).x
        ins("ADD", TB, "y", T(TC, "y"), FILL, C("w"), c=30),               # V.xy + 1 = 2 uv; the fragment program halves
        ins("SLT", TB, "z", T(TC, "z", 1), T(TC, "z")),                    # RW V.z < 0  <=>  -V(GL).z < V(GL).z
        ins("MUL", TB, "z", T(TB, "z"), C("w"), c=29),                     # speccolour
        ins("MUL", O_SPEC, "xyz", T(TB), C("w"), c=30, out=True),
    ]
    w[-1][3] |= 1
    return w


def redirect(words, out_reg, tmp):
    n = 0
    for w in words:
        if (w[0] >> 30) & 1 and (w[3] >> 2) & 0x1F == out_reg:          # vector result to the output
            w[0] = (w[0] & ~(1 << 30) & ~(0x3F << 15)) | (tmp << 15)
            if (w[3] >> 7) & 0x3F != 0x3F:
                w[3] = (w[3] & ~(0x1F << 2)) | (0x1F << 2)
            n += 1
        if (w[3] >> 7) & 0x3F == 0x3F and (w[1] >> 27) & 0x1F and (w[3] >> 2) & 0x1F == out_reg:   # scalar result
            w[3] = (w[3] & ~(0x3F << 7) & ~(0x1F << 2)) | (tmp << 7) | (0x1F << 2)
            n += 1
    return n


def rw_view(view_gl):                                   # undo baintogl's x / z negation
    return [[r[0] * -1, r[1], r[2] * -1] for r in view_gl]


def ps2_model(N, obj, view_gl, c22, c23, c28, c29, c30, uv2):
    env = [sum(N[k] * c23[k] for k in range(3)), sum(N[k] * c29[k] for k in range(3))]
    t = [env[0] - c30[0], (env[1] - c30[1]) * c30[2]]
    uv = [(t[0] + c28[0] * uv2[0]) * -c28[1], (t[1] + c28[0] * uv2[1]) * -c28[2]]
    V3 = [r[:3] for r in rw_view([v[:3] for v in view_gl])]
    vm = lambda v, M: [sum(v[k] * M[k][j] for k in range(3)) for j in range(3)]
    n = vm(vm(N, [o[:3] for o in obj]), V3)
    L = vm([-x for x in c22[:3]], V3)
    d = sum(a * b for a, b in zip(n, L))
    V = [L[k] - c28[3] * n[k] * d for k in range(3)]
    return uv, -c23[3], [V[0] + 1, V[1] + 1, c29[3] if V[2] < 0 else 0.0]


@rsxcheck.check
def verify_vp(name, stock, new, pd, nin):
    rnd = random.Random(11)
    consts = {f[3]: list(struct.unpack(">4f", bytes(blobs[name][f[5]:f[5] + 16]))) for nm, f in pd.items()
              if nm.startswith("internal-constant")}
    for trial in range(300):
        cs = dict(consts)
        for r in range(0, 36):
            if r not in cs:
                cs[r] = [rnd.uniform(-1, 1) for _ in range(4)]
        ang = [rnd.uniform(0, 6.28) for _ in range(3)]
        import math
        def rot(a, b, c):
            ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
            return [[cb * cc, cb * sc, -sb], [sa * sb * cc - ca * sc, sa * sb * sc + ca * cc, sa * cb],
                    [ca * sb * cc + sa * sc, ca * sb * sc - sa * cc, ca * cb]]
        Ro, Rv = rot(*ang), rot(*[rnd.uniform(0, 6.28) for _ in range(3)])
        for k in range(3):
            cs[12 + k] = Ro[k] + [0.0]
            cs[4 + k] = Rv[k] + [0.0]
        cs[15] = [rnd.uniform(-500, 500) for _ in range(3)] + [1.0]
        cs[7] = [rnd.uniform(-500, 500) for _ in range(3)] + [1.0]
        lv = [rnd.uniform(-1, 1) for _ in range(3)]
        ln = math.sqrt(sum(x * x for x in lv))
        cs[22] = [x / ln for x in lv] + [0.0]
        flag = trial % 2
        if flag:
            env2 = rnd.random() < 0.5
            cs[28][0] = float(rnd.random() < 0.7) if env2 else 0.0
            cs[28][3] = 2 * (1 + 1 / 255) ** 2
            xy = [rnd.uniform(0, 1), rnd.uniform(0, 1)]
            cs[30] = xy + [xy[1] if env2 else 1.0, 1.0]
        else:
            cs[28] = [cs[28][0], 0.0, 0.0, 0.0]
            cs[23] = cs[29] = cs[30] = [0.0] * 4
        inputs = {k: [rnd.uniform(-1, 1) for _ in range(3)] + [1.0] for k in range(16)}
        nv = inputs[nin][:3]
        nl = math.sqrt(sum(x * x for x in nv))
        inputs[nin] = [x / nl for x in nv] + [0.0]
        _, os_ = rsxfp.vp_run(stock, inputs, cs)
        _, on = rsxfp.vp_run(new, inputs, cs)
        for o in os_:
            if o in (O_ENV, O_EFF, O_SPEC):
                continue
            assert all(abs(a - b) < 1e-5 for a, b in zip(os_[o], on[o])), (name, "output", o, "changed")
        if not flag:
            assert all(abs(on[O_ENV][k] - os_[O_ENV][k]) < 1e-5 for k in range(2)), (name, "stock EnvTex")
            assert all(abs(on[O_EFF][k] - os_[O_EFF][k]) < 1e-5 for k in range(3)), (name, "stock Effects")
            assert all(abs(on[O_SPEC][k]) < 1e-6 for k in range(3)), (name, "stock spec not 0")
            continue
        uv, ec, sp = ps2_model(inputs[nin], [cs[12], cs[13], cs[14]], [cs[4], cs[5], cs[6]], cs[22], cs[23], cs[28],
                               cs[29], cs[30], inputs[UV2IN])
        for k in range(2):
            assert abs(on[O_ENV][k] - uv[k]) < 1e-4, (name, "env uv", k, on[O_ENV][k], uv[k])
        assert abs(on[O_EFF][0] - ec) < 1e-5 and all(abs(on[O_EFF][k] - os_[O_EFF][k]) < 1e-5 for k in (1, 2))
        for k in range(3):
            assert abs(on[O_SPEC][k] - sp[k]) < 1e-4, (name, "spec", k, on[O_SPEC][k], sp[k])


vp_done = 0
blobs = {}
for key, kind, blob, tr in cache.recs:
    p = rsxfp.Prog(blob)
    if p.profile != 0x1B5B:
        continue
    pd = p.pdict()
    if "main.Spec" not in pd or "main.EnvTex" not in pd or pd["main.EnvTex"][0] != 0x416 or "input.vNormal" not in pd:
        continue
    assert tr_flags(kind)
    sem = lambda nm: bytes(p.b[pd[nm][7]:p.b.index(b"\0", pd[nm][7])]).decode()
    assert (sem("main.EnvTex"), sem("main.Spec"), sem("main.Effects")) == ("TEXCOORD4", "TEXCOORD5", "TEXCOORD6")
    for nm, r in (("EnvMapCoefficient", 28), ("ObjMatrix[0]", 12), ("ViewMatrix[0]", 4), ("DirLightDirection", 22)):
        assert pd[nm][3] == r, (nm, pd[nm][3])
    stock = rsxfp.vp_parse(blob, p)
    used = set()
    for w in stock:
        if not (w[0] >> 30) & 1:
            used.add((w[0] >> 15) & 0x3F)
        if (w[3] >> 7) & 0x3F != 0x3F:
            used.add((w[3] >> 7) & 0x3F)
    assert max(used) < TE, "temps %s" % sorted(used)
    # c28.x is now the env2 switch on car draws: in the stock code it may only feed outputs this patch replaces
    rnd0 = random.Random(5)
    for _ in range(20 if rsxcheck.on else 0):
        ins_ = {k: [rnd0.uniform(-1, 1) for _ in range(4)] for k in range(16)}
        cs0 = {r: [rnd0.uniform(-1, 1) for _ in range(4)] for r in range(0, 468)}
        cs1 = {r: list(v) for r, v in cs0.items()}
        cs1[28][0] += 0.37
        _, o0 = rsxfp.vp_run(stock, ins_, cs0)
        _, o1 = rsxfp.vp_run(stock, ins_, cs1)
        for o in o0:
            if o not in (O_ENV, O_SPEC, O_EFF):
                assert all(abs(a - b) < 1e-6 for a, b in zip(o0[o], o1[o])), ("c28.x feeds output", o)
    inmask = struct.unpack_from(">I", blob, p.pstruct + 12)[0]
    assert not (inmask >> UV2IN) & 1, "program already reads ATTR1"
    nin = 2                                                     # NORMAL = attribute 2
    assert (struct.unpack_from(">I", blob, p.pstruct + 12)[0] >> nin) & 1
    words = [list(w) for w in stock]
    words[-1][3] &= ~1
    assert redirect(words, O_ENV, TE) >= 1 and redirect(words, O_EFF, TF) >= 1
    words += ps2_tail(nin)
    blobs["%x" % key] = blob
    verify_vp("%x" % key, stock, words, pd, nin)
    rsxfp.vp_set_ucode(p, words)
    struct.pack_into(">I", p.b, p.pstruct + 8, TD + 1)                   # register count
    struct.pack_into(">I", p.b, p.pstruct + 12, inmask | 1 << UV2IN)     # input mask: + ATTR1
    vp_done += 1

assert fp_env == 13 and fp_spec == 7 and vp_done == 15, (fp_env, fp_spec, vp_done)
out = cache.tobytes()
rsxcheck.finish(out)
open(dst_path, "wb").write(out)
print("PS2 car fx v6: %d fragment programs additive, %d with the PS2 spec disc, %d vertex programs with the PS2 env/spec; "
      "%d -> %d bytes" % (fp_env, fp_spec, vp_done, len(data), len(out)))
