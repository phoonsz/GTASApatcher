"""Distance fog by depth, as on the PS2, in every vertex program of PS3Cache.dat. Args: IN.dat OUT.dat. Input is never changed.
Runs after every other script that changes the cache; together with patch_depthfog.py (EBOOT).

PS2 (VU1, every world, car and ped program): F = clamp(zs * w - wOff * zs, 0, 255), w = depth, the metres straight ahead of the camera.
PS3: clamp((length(WorldPos - CameraPosition) - FogDistances.x) * FogDistances.z), the metres to the point itself. At the side of a wide picture
that is 1.3 to 1.5 times the depth: the sides were mistier than the middle, and haze moved over the walls as the camera turned.
One operand changes in each program with fog:   ADD R.x, -c9.xxxx, Rdistance   ->   ADD R.x, -c9.xxxx, -Rview.zzzz
Rview = the vertex in camera space, which every program computes before (its z is minus the depth). No instruction more.
The programs that draw the cars' reflection picture (flag 0x800000, a mirror ball without a depth) keep the straight distance."""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rsxfp as R
from rsxfp import VEC

IN, OUT = sys.argv[1:3]
F = lambda v, s, n: v >> s & (1 << n) - 1
vop, sop = lambda w: F(w[1], 22, 5), lambda w: F(w[1], 27, 5)
const, temp, vmask = lambda w: F(w[1], 12, 10), lambda w: F(w[0], 15, 6), lambda w: F(w[3], 13, 4)      # mask: x 8, y 4, z 2, w 1
typ, reg, swz, neg = lambda s: s & 3, lambda s: F(s, 2, 6), lambda s: F(s, 8, 8), lambda s: F(s, 16, 1)
XXXX, ZZZZ, XYZW = 0, 0b10101010, 0b00011011
uses = lambda w, c: const(w) == c and any(typ(R.vp_src(w, n)) == 3 for n in range(3))
to_temp = lambda w: not F(w[0], 30, 1)

random.seed(7)
cache = R.Cache(open(IN, "rb").read())
done = mirror = plain = 0
worst = 0.0
for rec in cache.recs:
    p = R.Prog(bytearray(rec[2]))
    if p.profile != 0x1B5B:
        continue
    old = R.vp_parse(p.b, p)
    if not any(uses(w, 9) for w in old):
        plain += 1
        continue
    if not any(uses(w, 7) for w in old):
        assert rec[1] & 0x800000, "no camera space in %x" % rec[1]
        mirror += 1
        continue
    assert not rec[1] & 0x800000, hex(rec[1])
    a = [k for k, w in enumerate(old) if uses(w, 9) and vop(w) == VEC["ADD"]]
    v = [k for k, w in enumerate(old) if uses(w, 7)]
    assert len(a) == len(v) == 1 and v[0] < a[0], "another fog code in %x" % rec[1]
    a, v = a[0], v[0]
    w, view = old[a], temp(old[v])
    s0, s2 = R.vp_src(w, 0), R.vp_src(w, 2)
    assert (typ(s0), swz(s0), neg(s0)) == (3, XXXX, 1) and typ(s2) == 1 and not neg(s2) and to_temp(w) and not sop(w), hex(rec[1])
    m = old[v]
    assert vop(m) == VEC["MAD"] and to_temp(m) and vmask(m) == 15 and swz(R.vp_src(m, 1)) == XYZW, "not the view matrix in %x" % rec[1]
    for w1 in old[v + 1:a]:                                          # still there when the fog is computed
        assert not (vop(w1) and to_temp(w1) and temp(w1) == view and vmask(w1) & 2), "view z is gone in %x" % rec[1]
        assert not (sop(w1) and F(w1[3], 7, 6) == view and F(w1[3], 17, 4) & 2), "view z is gone in %x" % rec[1]
    new = [list(x) for x in old]
    R.vp_set_src(new[a], 2, R.vp_enc_src(1, view, (2, 2, 2, 2), 1))
    end = [w for w in old if vop(w) == VEC["MIN"] and not to_temp(w) and F(w[3], 2, 5) == 8 and vmask(w) == 1]
    assert len(end) == 1 and typ(R.vp_src(end[0], 1)) == 3, hex(rec[1])
    end = end[0]
    for _ in range(3):
        cs = {r: [random.uniform(.1, 1) for _ in range(4)] for r in range(468)}
        cs[9] = [random.uniform(-3, 3), 0, random.uniform(.05, .3), 0]
        inp = {i: [random.uniform(0, 1) for _ in range(4)] for i in range(16)}
        cs[0], cs[1], cs[2], cs[3] = [1.5, 0, 0, 0], [0, 2, 0, 0], [0, 0, -1.1, -1], [0, 0, -.2, 0]      # the game's projection: w = -z
        for r in range(4):
            cs[12 + r][3] = cs[4 + r][3] = float(r == 3)
        cs.update({r: [.5, .5, .5, .5] for r in range(50, 200)})
        try:
            x, y = R.vp_run(old, inp, cs)[1], R.vp_run(new, inp, cs)[1]
        except (KeyError, OverflowError, ZeroDivisionError):
            continue
        for o in x:
            for q in range(4):
                if (o, q) != (8, 3):
                    assert x[o][q] == y[o][q] or x[o][q] != x[o][q], "more than the fog changed in %x" % rec[1]
        top = cs[const(end)][F(R.vp_src(end, 1), 14, 2)]                # the most fog: 0.9, or 1 after patch_fogcache.py
        worst = max(worst, abs(y[8][3] - max(0.0, min((y[0][3] - cs[9][0]) * cs[9][2], top, 1.0))))
        done += 1e-6
    R.vp_set_ucode(p, new)
    rec[2] = p.b
    done += 1
runs, done = round((done % 1) * 1e6), int(done)
assert done >= 90 and worst < 1e-6 and runs > 2 * done, (done, worst, runs)
open(OUT, "wb").write(cache.tobytes())
print("fog by depth in %d vertex programs (%d mirror ball, %d without fog; %d runs, largest error %.1e)" % (done, mirror, plain, runs, worst))
