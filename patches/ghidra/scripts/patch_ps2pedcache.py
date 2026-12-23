"""PS2 ped light in PS3Cache.dat (2026-12-21). Input is never changed. Args: IN.dat OUT.dat
Pairs with patch_ps2ped.py (EBOOT: sets shader flag PEDBIT while a skinned lit mesh draws and XORs the shader text
hashes with PEDKEY). Runs on a cache that already has the car / building twins; those are never twinned again.

The PS2 skinned ped VU1 program shares the car light code byte for byte (VU code 0x5ddc3c.. = car 0x5cecbc.. + 0xEF80,
see patch_ps2carcache.py): no x1.5 ambient, no x1.5 sun, no back light, FTOI0 truncation in the vertex and the GS
>>7 truncation in the pixel. So the twins carry patch_ps2carcache.car_tail and fp_car; the normal is the stock
skinned WorldNormal (copied right after the stock DP3 with DirLightDirection, since bones need ARL, which the
interpreter does not run). Verification: the appended light code against the Python model; the stock part of the
twin is the stock code with only the o1 writes redirected and one MOV inserted."""
import math
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rsxfp
from rsxfp import VEC
import patch_ps2bldcache as bc
from patch_ps2bldcache import T, I, ins, redirect, f32
import patch_ps2carcache as cc
from patch_ps2carcache import C_AMB, C_MAT, C_K, LIGHTS, O_COL, CARBIT, BLDBIT, CUSTOM

PEDKEY = 0x50533250                  # "PS2P"
PEDBIT = 0x08000000


def ped_flags(flags):
    """Lit (0x2), skinned (0x180), no camera-space normals (0x200), no byte normals (0x400000)."""
    return flags != CUSTOM and not flags & (CARBIT | BLDBIT | PEDBIT) and flags & 0x2 and flags & 0x180 \
        and not flags & 0x400200


def obj_flags(flags):
    """Unskinned meshes without vertex colours (0x10) that a ped callback draws: weapons, held items, pickups. The PS2
    draws them with the RenderWare default pipeline: v1.03 table 0x604990, programs 0x604c7c.. (light section VU 0x76
    in 0x60cf7c): ambient * d1020.x, sun * d1020.z * max(N . -L, 0), min 255, * d1019 = the car formula, so the
    twin is patch_ps2carcache.vp_twin under PEDKEY. Prelit meshes (0x8) stay stock."""
    return flags != CUSTOM and not flags & (CARBIT | BLDBIT | PEDBIT) and flags & 0x10 and not flags & 0x8 \
        and cc.car_flags(flags)


def model(N, cs, lights):
    acc = None
    for c_, d_ in lights:
        dot = max(sum(N[k] * cs[d_][k] for k in range(3)), cs[C_K][3])
        lc = [cs[c_][k] * cs[C_AMB][3] for k in range(3)]
        acc = [lc[k] * dot for k in range(3)] if acc is None else [lc[k] * dot + acc[k] for k in range(3)]
    col = [acc[k] + cs[C_AMB][k] for k in range(3)] if acc else list(cs[C_AMB][:3])
    col = [min(x, cs[C_K][0]) for x in col] + [cs[C_K][0]]
    return [math.floor(col[k] * cs[C_MAT][k]) * cs[C_K][1] for k in range(4)]


def verify_tail(tail, TN, lights):
    rnd = random.Random(17)
    prog = [ins("MOV", TN, "xyz", I(), inp=2)] + tail
    nonzero = 0
    for trial in range(300):
        cs = {r: [rnd.uniform(-1, 1) for _ in range(4)] for r in range(468)}
        K = f32(0.00197001) if rnd.random() < 0.5 else f32(1 / 255)
        mat = [rnd.choice([255, rnd.randrange(256)]) for _ in range(4)]
        sa, sd = rnd.choice([1.0, rnd.uniform(0, 1)]), rnd.choice([1.0, rnd.uniform(0, 1)])
        cs[C_AMB] = [f32(rnd.uniform(0, 1.2) * f32(sa * 255.00001)) for _ in range(3)] + \
            [f32(f32(sd * 255.00001) / 1.5)]
        cs[C_MAT] = [f32(m * K) for m in mat[:3]] + [f32(mat[3] * f32(0.00197001))]
        cs[C_K] = [255.0, f32(1 / 255), 0.5, 0.0]
        for c_, d_ in LIGHTS:
            cs[c_] = [rnd.uniform(0, 1.5) * 1.5 for _ in range(3)] + [1.0]
            d = [rnd.uniform(-1, 1) for _ in range(3)]
            ln = math.sqrt(sum(x * x for x in d)) or 1.0
            cs[d_] = [x / ln for x in d] + [0.0]
        n = [rnd.uniform(-1, 1) for _ in range(3)]
        ln = math.sqrt(sum(x * x for x in n)) or 1.0
        inputs = {k: [rnd.uniform(-1, 1) for _ in range(4)] for k in range(16)}
        inputs[2] = [x / ln for x in n] + [0.0]
        _, o = rsxfp.vp_run(prog, inputs, cs)
        want = model(inputs[2], cs, lights)
        for k in range(4):
            assert abs(o[O_COL][k] - want[k]) < 1e-6, ("colour", k, o[O_COL][k], want[k])
        nonzero += any(x > 0 for x in want[:3])
    assert nonzero > 100, nonzero


def vp_twin(blob, flags):
    p = rsxfp.Prog(bytearray(blob))
    assert p.profile == 0x1B5B
    pd = p.pdict()
    used = lambda nm: nm in pd and pd[nm][1] == 0x882
    assert "main.DiffColor" in pd and "input.vBoneWeight" in pd and used("MaterialDiffuse"), hex(flags)
    lights = []
    for (c_, d_), names, namd in zip(LIGHTS, ("DirLightDiffuseColor", "DirLight2DiffuseColor", "DirLight3DiffuseColor"),
                                     ("DirLightDirection", "DirLight2Direction", "DirLight3Direction")):
        assert used(names) == used(namd)
        if used(names):
            assert pd[names][3] == c_ and pd[namd][3] == d_
            lights.append((c_, d_))
    want = [l for l, bit in zip(LIGHTS, (0x2000, 0x4000, 0x8000)) if flags & bit]
    assert lights == want, (hex(flags), lights)
    stock = rsxfp.vp_parse(p.b, p)
    for w in stock:
        if any(rsxfp.vp_src(w, n) & 3 == 3 for n in range(3)):
            assert not C_AMB <= (w[1] >> 12) & 0x3FF <= C_K, "stock code reads c%d" % ((w[1] >> 12) & 0x3FF)
    for nm, f in pd.items():
        if nm.startswith("internal-constant"):
            assert not C_AMB <= f[3] <= C_K, "internal constant in c%d" % f[3]
    usedr = set()
    for w in stock:
        if not (w[0] >> 30) & 1:
            usedr.add((w[0] >> 15) & 0x3F)
        if (w[3] >> 7) & 0x3F != 0x3F:
            usedr.add((w[3] >> 7) & 0x3F)
    usedr.discard(0x3F)
    TS = max(usedr) + 1
    TN = TS + 6
    words = [list(w) for w in stock]
    words[-1][3] &= ~1
    assert redirect(words, O_COL, TS) >= 1
    if lights:                                       # WorldNormal: the temp the stock DP3 with c22 reads
        at = [k for k, w in enumerate(words) if (w[1] >> 22) & 0x1F == VEC["DP3"] and (w[1] >> 12) & 0x3FF == 22]
        assert at, hex(flags)                        # the first one; a later one is the specular reflection
        w = words[at[0]]
        srcs = [rsxfp.vp_src(w, n) for n in range(2)]
        tmp = [s for s in srcs if s & 3 == 1]
        assert len(tmp) == 1 and not (tmp[0] >> 16) & 1, hex(flags)
        swz = [(tmp[0] >> k) & 3 for k in (14, 12, 10)]
        assert swz == [0, 1, 2], (hex(flags), swz)
        words.insert(at[0] + 1, ins("MOV", TN, "xyz", T((tmp[0] >> 2) & 0x3F)))
    tail = cc.car_tail(TN, TS + 2, TS + 3, TS + 4, TS + 5, lights)
    if lights:
        tail = tail[6:]                              # drop the unskinned normal; TN holds the skinned one
    verify_tail(tail, TN, lights)
    words += tail
    words[-1][3] |= 1
    assert TN + 1 <= 32
    rsxfp.vp_set_ucode(p, words)
    struct.pack_into(">I", p.b, p.pstruct + 8, max(TN + 1, p.u(p.pstruct + 8)))
    again = rsxfp.vp_parse(p.b, p)
    assert again == words
    n_ins = len(stock) + (1 if lights else 0)
    assert again[n_ins:] == tail[:-1] + [again[-1]]
    return bytes(p.b)


def main():
    src_path, dst_path = sys.argv[1:3]
    assert os.path.abspath(src_path) != os.path.abspath(dst_path)
    data, recs = bc.load(src_path)
    assert not any(f != CUSTOM and f & PEDBIT for _, _, f, _ in recs), "PEDBIT already used"
    twins, nvp, nobj, nfp = [], 0, 0, 0
    for typ, h, flags, blob in recs:
        if typ == 0:
            if ped_flags(flags):
                t = vp_twin(blob, flags)
                nvp += 1
            elif obj_flags(flags):
                t = cc.vp_twin(blob, flags)
                t = t[0] if isinstance(t, tuple) else t
                assert t is not None, hex(flags)
                nobj += 1
            else:
                continue
        else:                                        # every fragment program: its text is shared by many flags
            if flags == CUSTOM or flags & (CARBIT | BLDBIT):
                continue
            t = cc.fp_car(blob)[0]
            nfp += 1
        twins.append((typ, h ^ PEDKEY, flags | PEDBIT, t))
    allrecs = recs + twins
    keys = [(t, h) for t, h, _, _ in allrecs]
    assert len(set(keys)) == len(keys), "hash collision"
    out = bytearray(struct.pack(">I", len(allrecs)))
    for typ, h, flags, blob in allrecs:
        out += struct.pack(">IIII", typ, h, flags, len(blob)) + blob
    assert bytes(out[4:len(data)]) == data[4:], "stock records changed"
    open(dst_path, "wb").write(out)
    print("PS2 ped light: %d ped and %d object vertex twins, %d fragment twins; %d -> %d records" % (
        nvp, nobj, nfp, len(recs), len(allrecs)))


if __name__ == "__main__":
    main()
