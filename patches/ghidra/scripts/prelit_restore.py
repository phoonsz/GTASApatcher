"""Puts the PC vertex colours back into the PS3 (mobile) map models: the mobile models' day and night colours are the PC
values + 18, capped at 255 (README "PS3 building lighting"). Input is never changed.
Args: PS3.img PC.img OUT.img
A model is changed only if every geometry has the same vertex count as the PC model and each colour set (day, night)
equals the PC set either exactly (left) or as min(255, PC + 18): then the PC bytes (RGB, alpha kept) are written in place. Anything else is left as it is and counted."""
import struct, sys, collections

ps3_path, pc_path, out_path = sys.argv[1:4]
assert out_path not in (ps3_path, pc_path)

def directory(f):
    f.seek(0); assert f.read(4) == b"VER2"
    n, = struct.unpack("<I", f.read(4))
    out = {}
    for _ in range(n):
        off, s1, s2, name = struct.unpack("<IHH24s", f.read(32))
        out[name.split(b"\0")[0].decode("latin1").lower()] = (off * 2048, (s1 or s2) * 2048)
    return out

def chunks(d, a, b):
    while a + 12 <= b:
        t, s, _ = struct.unpack_from("<III", d, a)
        if s > b - a - 12: return
        yield t, a, s
        a += 12 + s

def geometries(d):
    out = []
    def walk(a, b):
        for t, at, s in chunks(d, a, b):
            if t == 0x0F: out.append((at, s))
            elif t in (0x10, 0x1A): walk(at + 12, at + 12 + s)
    walk(0, len(d))
    return out

def mobile_colour_spots(d):
    """per geometry: list of byte offsets of RGB triples (day then night)"""
    res = []
    for g, size in geometries(d):
        flags, tris, verts = struct.unpack_from("<III", d, g + 24)
        spots = {}
        for t, at, s in chunks(d, g + 12, len(d)):   # the declared sizes of mobile files are not trusted
            if t == 0x03:
                for t2, at2, s2 in chunks(d, at + 12, len(d)):
                    if t2 == 0x510:
                        b = at2 + 12; n, = struct.unpack_from("<I", d, b)
                        if n > 16: break
                        buf = b + 4 + 24 * n
                        for i in range(n):
                            idn, typ, norm, comp, stride, off = struct.unpack_from("<6I", d, b + 4 + 24 * i)
                            if idn in (3, 6) and typ == 2:
                                spots[idn] = [buf + v * stride + off for v in range(verts)]
                        break
                break
            if t == 0x0F: break
        res.append((verts, spots.get(3), spots.get(6)))
    return res

def pc_colours(d):
    res = []
    for g, size in geometries(d):
        st = g + 12
        flags, tris, verts = struct.unpack_from("<III", d, st + 12)
        day = [d[st + 28 + 4 * v: st + 31 + 4 * v] for v in range(verts)] if flags & 8 else None
        night = None
        for t, at, s in chunks(d, g + 12, g + 12 + size):
            if t == 0x03:
                for t2, at2, s2 in chunks(d, at + 12, at + 12 + s):
                    if t2 == 0x253F2F9 and s2 >= 4 + 4 * verts:
                        night = [d[at2 + 16 + 4 * v: at2 + 19 + 4 * v] for v in range(verts)]
        res.append((verts, day, night))
    return res

stats = collections.Counter()
with open(ps3_path, "rb") as fa, open(pc_path, "rb") as fb:
    a_dir, b_dir = directory(fa), directory(fb)
    fa.seek(0); image = bytearray(fa.read())
    for name, (off, size) in a_dir.items():
        if not name.endswith(".dff"):
            continue
        if name not in b_dir:
            stats["no PC model"] += 1; continue
        d = bytes(image[off:off + size])
        fb.seek(b_dir[name][0]); p = fb.read(b_dir[name][1])
        try:
            m, c = mobile_colour_spots(d), pc_colours(p)
        except struct.error:
            stats["unreadable"] += 1; continue
        if len(m) != len(c) or any(mv != cv for (mv, _, _), (cv, _, _) in zip(m, c)):
            # rebuilt by the mobile conversion: no vertex match. Lower a colour set by 18 when its average is 16..20
            # above the PC model's average and none of its values is below 18; otherwise leave the model.
            def mean(vals): return [sum(v[k] for v in vals) / len(vals) for k in range(3)] if vals else None
            lowered = False; ok = True
            for idx in (1, 2):
                ours = [s for g in m if g[idx] for s in g[idx]]
                ref = [r for g in c if g[idx] for r in g[idx]]
                if not ours or not ref:
                    continue
                vals = [d[at:at + 3] for at in ours]
                lift = [a - b for a, b in zip(mean(vals), mean(ref))]
                if all(abs(x) < 2 for x in lift):
                    continue
                if not (all(16 <= x <= 20 for x in lift) and min(min(v) for v in vals) >= 18):
                    ok = False; break
                for at in ours:
                    for k in range(3):
                        image[off + at + k] = d[at + k] - 18
                lowered = True
            stats["different geometry, lowered by 18" if ok and lowered else
                  "different geometry, already PC" if ok else "different geometry (left)"] += 1
            continue
        writes, ok, any_colour = [], True, False
        for (verts, mday, mnight), (_, cday, cnight) in zip(m, c):
            for spots, ref in ((mday, cday), (mnight, cnight)):
                if spots is None and ref is None: continue
                if spots is None or ref is None: ok = False; break
                any_colour = True
                if all(d[at + k] == rgb[k] for at, rgb in zip(spots, ref) for k in range(3)):
                    continue   # this colour set has no lift (seen on some models: day plain, night lifted)
                for at, rgb in zip(spots, ref):
                    if any(d[at + k] != min(255, rgb[k] + 18) for k in range(3)): ok = False; break
                    writes.append((at, rgb))
                if not ok: break
            if not ok: break
        if not any_colour:
            stats["no colours"] += 1; continue
        if not ok:
            stats["colours not PC+18 (left)"] += 1; continue
        if not writes:
            stats["already PC colours"] += 1; continue
        for at, rgb in writes:
            image[off + at: off + at + 3] = rgb
        stats["restored"] += 1
open(out_path, "wb").write(image)
for k, v in sorted(stats.items()): print("%-28s %d" % (k, v))
