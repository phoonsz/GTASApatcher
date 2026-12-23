"""PS2 point lights in PS3Cache.dat (2026-12-23). Input is never changed. Args: IN.dat OUT.dat
Pairs with patch_ps2lights.py. Runs after patch_ps2carcache.py / patch_ps2pedcache.py: their vertex copies (CARBIT,
PEDBIT) that use three directional lights (shader flag 0x8000) get four more, in c400..c407 (colour, direction x 4):
nine instructions right after the third light (four DP3, one MAX, four MAD), so the sum is still clamped once at the
end like the PS2 (VU1 light loop). Their colours arrive already times c36.w (the EBOOT patch multiplies). Records keep their keys;
every other record stays byte-identical. Unused lights are black (written by the EBOOT patch).
Checks per program: no program of the cache uses c400..c407; with black extra lights the result is the same as
before; each new light, alone, gives what the third light gave; four random lights give the PS2 sum."""
import os, random, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rsxfp
from rsxfp import VEC
import patch_ps2bldcache as bc
from patch_ps2bldcache import C, I, T, ins
from patch_ps2carcache import C_AMB, C_MAT, C_K, LIGHTS, O_COL, CARBIT, CUSTOM
from patch_ps2pedcache import PEDBIT, model

REG0 = 400
EXTRA = tuple((REG0 + 2 * k, REG0 + 2 * k + 1) for k in range(4))
cidx = lambda w: (w[1] >> 12) & 0x3FF
vop = lambda w: (w[1] >> 22) & 0x1F
reads_c = lambda w: any(rsxfp.vp_src(w, n) & 3 == 3 for n in range(3))


def extend(words):
    """(new words, index of the light code's first instruction, normal's temp register). Nine instructions for four
    lights: the game keeps four vertex programs in the RSX's 512 instruction slots, 128 each (0x4ed6c), so a longer one
    overwrites its neighbour (ps2lights1, 2026-12-23: ground and colour filter broken by programs of 129..131)."""
    k = max(i for i, w in enumerate(words) if vop(w) == VEC["MUL"] and reads_c(w) and cidx(w) == 26)
    g = words[k - 2:k + 2]
    assert vop(g[0]) == VEC["DP3"] and cidx(g[0]) == 27 and vop(g[1]) == VEC["MAX"] and cidx(g[1]) == C_K \
        and vop(g[3]) == VEC["MAD"] and not g[3][3] & 1, "third light code not found"
    tn = [s for s in (rsxfp.vp_src(g[0], n) for n in range(2)) if s & 3 == 1]
    assert len(tn) == 1
    tn, tb, tc = (tn[0] >> 2) & 0x3F, (g[0][0] >> 15) & 0x3F, (g[3][0] >> 15) & 0x3F
    new = [ins("DP3", tb, "xyzw"[j], T(tn), C(), c=cd) for j, (_, cd) in enumerate(EXTRA)]
    new += [ins("MAX", tb, "xyzw", T(tb), C("w"), c=C_K)]                       # max(N.L, 0), four at once
    new += [ins("MAD", tc, "xyz", C(), T(tb, "xyzw"[j]), T(tc), c=cc) for j, (cc, _) in enumerate(EXTRA)]
    start = max(i for i in range(k) if vop(words[i]) == VEC["MOV"] and reads_c(words[i]) and cidx(words[i]) == C_AMB)
    after = words[k + 2:]
    assert not any(vop(w) != VEC["NOP"] and any(rsxfp.vp_src(w, n) & 3 == 1 and (rsxfp.vp_src(w, n) >> 2) & 0x3F == tb
                   for n in range(3)) for w in after[:1]), "the dot register is read after the lights"
    return words[:k + 2] + new + after, start, tn


def run(words, start, tn, n, cs):
    prog = [ins("MOV", tn, "xyz", I(), inp=2)] + [list(w) for w in words[start:]]
    _, o = rsxfp.vp_run(prog, {k: ([*n, 0.0] if k == 2 else [0.0] * 4) for k in range(16)}, cs)
    return o[O_COL][:4]


def verify(old, new, start, tn, rnd):
    unit = lambda: (lambda v, l: [x / l for x in v])(*(lambda v: (v, sum(x * x for x in v) ** 0.5 or 1.0))(
        [rnd.uniform(-1, 1) for _ in range(3)]))
    lit = 0
    for _ in range(12):
        cs = {r: [0.0] * 4 for r in range(468)}
        cs[C_AMB] = [rnd.uniform(0, 90) for _ in range(3)] + [170.0]
        cs[C_MAT] = [rnd.uniform(.1, .5) for _ in range(3)] + [.5]
        cs[C_K] = [255.0, bc.f32(1 / 255), 0.5, 0.0]
        for c, dd in LIGHTS:
            cs[c], cs[dd] = [rnd.uniform(0, .4) for _ in range(3)] + [1.0], unit() + [0.0]
        for c, dd in EXTRA:
            cs[dd] = [0.0, 0.0, 1.0, 1.0]
        n = unit()
        base = run(old, start, tn, n, cs)
        assert run(new, start, tn, n, cs) == base, "black extra lights change the colour"
        c3, d3 = cs[26], cs[27]
        for c, dd in EXTRA:                          # the third light moved to a new slot
            t = dict(cs)
            t[26], t[c], t[dd] = [0.0] * 4, [x * cs[C_AMB][3] for x in c3], d3
            assert run(new, start, tn, n, t) == base, "new light differs from the third"
        for c, dd in EXTRA:
            cs[c], cs[dd] = [rnd.uniform(0, .4) for _ in range(3)] + [1.0], unit() + [0.0]
        up = dict(cs)
        for c, _ in EXTRA:
            up[c] = [x * cs[C_AMB][3] for x in cs[c]]
        got, want = run(new, start, tn, n, up), model(n, cs, LIGHTS + EXTRA)
        assert max(abs(a - b) for a, b in zip(got, want)) < 1e-6, (got, want)
        lit += got[:3] != base[:3]
    assert lit


def main():
    src, dst = sys.argv[1:3]
    assert os.path.abspath(src) != os.path.abspath(dst)
    data, recs = bc.load(src)
    longest = 0
    rnd, out, n = random.Random(23), bytearray(struct.pack(">I", len(recs))), [0, 0]
    for typ, h, flags, blob in recs:
        if typ == 0:
            p = rsxfp.Prog(bytearray(blob))
            words = rsxfp.vp_parse(p.b, p)
            assert not any(reads_c(w) and REG0 <= cidx(w) < REG0 + 8 for w in words), "c400..c407 in use"
            if flags != CUSTOM and flags & (CARBIT | PEDBIT) and flags & 0x8000:
                new, start, tn = extend(words)
                assert len(new) <= 128, len(new)
                longest = max(longest, len(new))
                verify(words, new, start, tn, rnd)
                rsxfp.vp_set_ucode(p, new)
                assert rsxfp.vp_parse(p.b, p) == new
                blob = bytes(p.b)
                n[0 if flags & CARBIT else 1] += 1
        out += struct.pack(">IIII", typ, h, flags, len(blob)) + blob
    assert sum(n), "no ped / car copies with three lights: run the car / ped cache steps first"
    open(dst, "wb").write(out)
    print("PS2 point lights: %d car and %d ped / object vertex programs with 7 lights (longest %d of 128), %d records" % (
        *n, longest, len(recs)))


if __name__ == "__main__":
    main()
