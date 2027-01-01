"""Weapons, held items, pickups and gym objects black on a real PS3 (diechrist, 2026-12-31; RPCS3 draws them right).
Args: IN.dat OUT.dat [folder of rsxfp.py]. Input is never changed.
The unskinned copies of patch_ps2pedcache.py (PEDBIT) differ from the car copies, which are right on the console, only in
patch_ps2carcache.normal(): an RSQ without a vector operation that writes a temporary, and an RSQ
beside an operation that reads the vertex. None of the game's own programs has either. Here the same value,
N * |n| / |N| * (1 + 1/255) with N = n * ObjMatrix, as N * n.n / sqrt(N.N * n.n), with the game's own forms only;
and the scalar MOV beside a MAX (no program of the game has a scalar MOV) becomes a MOV of its own."""
import math, os, random, sys
sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.abspath(__file__)))
import rsxfp as R
from rsxfp import VEC, SCA
from patch_ps2bldcache import T, I, C, ins
import patch_ps2carcache as cc
IN, OUT = sys.argv[1:3]
F = lambda v, s, n: v >> s & (1 << n) - 1
vop, sop = lambda w: F(w[1], 22, 5), lambda w: F(w[1], 27, 5)

def new_normal(A, B, D):
    return [ins("MUL", A, "xyz", I("y"), C(), c=13, inp=2), ins("MAD", A, "xyz", I("x"), C(), T(A), c=12, inp=2),
            ins("MAD", A, "xyz", I("z"), C(), T(A), c=14, inp=2), ins("DP3", A, "w", T(A), T(A)),
            ins("DP3", B, "z", I(), I(), inp=2), ins("MUL", D, "y", T(A, "w"), T(B, "z")),
            cc.with_sca(ins("MUL", A, "xyz", T(A), T(B, "z")), "RSQ", D, "x", T(D, "y")),
            ins("MUL", A, "xyz", T(A), T(D, "x")), ins("MAD", A, "xyz", T(A), C("y"), T(A), c=cc.C_K)]

def run(words, inp, cs):
    return R.vp_run(words, inp, cs)[1]

raw = open(IN, "rb").read()
cache = R.Cache(raw)
done, worst, longest, recs = 0, 0.0, 0, []
rnd = random.Random(5)
for rec in cache.recs:
    rec = tuple(rec)
    p = R.Prog(bytearray(rec[2]))
    if p.profile != 0x1B5B:
        recs.append(rec); continue
    old = [list(w) for w in R.vp_parse(p.b, p)]
    at = [k for k, w in enumerate(old) if sop(w) == SCA["RSQ"] and not vop(w) and F(w[3], 7, 6) != 63]
    if not at:
        recs.append(rec); continue
    assert len(at) == 1 and rec[1] & 0x08000000 and not rec[1] & 0x180, hex(rec[1])
    k = at[0] - 5
    A, B, D = F(old[k][0], 15, 6), F(old[k + 4][0], 15, 6), F(old[k + 4][3], 7, 6)
    assert old[k:k + 10] == cc.normal(A, B, D), "another normal code in %x" % rec[1]
    new = old[:k] + new_normal(A, B, D)
    for w in old[k + 10:]:
        if sop(w) == SCA["MOV"]:
            assert vop(w) == VEC["MAX"] and F(w[3], 17, 4) == 1
            to = F(w[3], 7, 6)
            v = list(w); v[1] &= ~(31 << 27)
            v = ins("MAX", F(w[0], 15, 6), "".join(c for c, b in zip("xyzw", (8, 4, 2, 1)) if F(w[3], 13, 4) & b),
                    R.vp_src(w, 0), R.vp_src(w, 1), c=F(w[1], 12, 10))
            new += [ins("MOV", to, "w", C("x"), c=cc.C_K), v]
        else:
            new.append(w)
    assert not any(sop(w) and not vop(w) and F(w[3], 7, 6) != 63 or sop(w) == SCA["MOV"] for w in new)
    longest = max(longest, len(new))
    assert len(new) <= 128
    for _ in range(40):
        cs = {r: [rnd.uniform(-1, 1) for _ in range(4)] for r in range(468)}
        s = rnd.choice([1, 1, rnd.uniform(.5, 2)])
        a, b, c = [rnd.uniform(-3, 3) for _ in range(3)]
        ca, sa, cb, sb, cg, sg = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
        M = [[ca * cb, ca * sb * sg - sa * cg, ca * sb * cg + sa * sg], [sa * cb, sa * sb * sg + ca * cg, sa * sb * cg - ca * sg], [-sb, cb * sg, cb * cg]]
        for r in range(3): cs[12 + r] = [x * s for x in M[r]] + [0]
        cs[36] = [rnd.uniform(0, 200) for _ in range(3)] + [rnd.uniform(100, 170)]
        cs[37] = [rnd.uniform(0, .5) for _ in range(3)] + [.5]
        cs[38] = [255.0, 1 / 255, .5, 0.0]
        inp = {i: [rnd.uniform(-1, 1) for _ in range(4)] for i in range(16)}
        x, y = run(old, inp, cs), run(new, inp, cs)
        assert set(x) == set(y)
        for o in x:
            for q in range(4):
                if x[o][q] is not None: worst = max(worst, abs(x[o][q] - y[o][q]) / max(1, abs(x[o][q])))
    p.b = bytearray(p.b)
    R.vp_set_ucode(p, new)
    assert R.vp_parse(p.b, p) == new
    recs.append((rec[0], rec[1], bytes(p.b)) + rec[3:]); done += 1
cache.recs = recs
assert longest <= 128
print("programs changed", done, "longest", longest, "largest difference", worst)
assert done == 45
open(OUT, "wb").write(cache.tobytes())
