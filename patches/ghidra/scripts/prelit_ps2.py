"""Puts the PS2 vertex colours (day and night) into the PS3 (mobile) map models. Input is never changed.
Args: PS3.img PS2MODELS OUT.img
PS2MODELS = a folder of the PS2 models converted to PC style (GTASAtool: dff batch PS2.IMG FOLDER --target pc).
The PS2 cuts its models into strips, so its vertices are not those of the PS3: each PS3 vertex takes the colour of the
PS2 vertex of the same geometry at the same place (within 1/64 unit) with the nearest UV; a vertex with none that near
takes the nearest PS2 vertex of that geometry. A model is left as it is when it is missing on the PS2, has another
number of geometries, or one side has no colours."""
import collections, os, struct, sys

ps3_path, ps2_dir, out_path = sys.argv[1:4]
assert out_path != ps3_path


def directory(f):
    f.seek(0)
    assert f.read(4) == b"VER2"
    n, = struct.unpack("<I", f.read(4))
    out = {}
    for _ in range(n):
        off, s1, s2, name = struct.unpack("<IHH24s", f.read(32))
        out[name.split(b"\0")[0].decode("latin1").lower()] = (off * 2048, (s1 or s2) * 2048)
    return out


def chunks(d, a, b):
    while a + 12 <= b:
        t, s, _ = struct.unpack_from("<III", d, a)
        if s > b - a - 12:
            return
        yield t, a, s
        a += 12 + s


def geometries(d):
    out = []

    def walk(a, b):
        for t, at, s in chunks(d, a, b):
            if t == 0x0F:
                out.append((at, s))
            elif t in (0x10, 0x1A):
                walk(at + 12, at + 12 + s)
    walk(0, len(d))
    return out


def mobile(d):
    """per geometry: positions, uvs, offsets of the day (id 3) and night (id 6) RGB bytes"""
    res = []
    for g, size in geometries(d):
        flags, tris, verts = struct.unpack_from("<III", d, g + 24)
        attr = {}
        for t, at, s in chunks(d, g + 12, len(d)):   # declared sizes of mobile files are not trusted
            if t == 0x03:
                for t2, at2, s2 in chunks(d, at + 12, len(d)):
                    if t2 == 0x510:
                        b = at2 + 12
                        n, = struct.unpack_from("<I", d, b)
                        if n > 16:
                            break
                        buf = b + 4 + 24 * n
                        for i in range(n):
                            idn, typ, norm, comp, stride, off = struct.unpack_from("<6I", d, b + 4 + 24 * i)
                            attr[idn] = (typ, buf + off, stride)
                        break
                break
            if t == 0x0F:
                break
        if 0 not in attr:
            res.append(None)
            continue
        _, p, st = attr[0]
        pos = [struct.unpack_from("<3f", d, p + v * st) for v in range(verts)]
        uv = None
        if 1 in attr:
            _, u, st1 = attr[1]
            uv = [tuple(x / 512.0 for x in struct.unpack_from("<2h", d, u + v * st1)) for v in range(verts)]
        spots = {k: [attr[k][1] + v * attr[k][2] for v in range(verts)] for k in (3, 6) if k in attr and attr[k][0] == 2}
        res.append((pos, uv, spots.get(3), spots.get(6)))
    return res


def pc(d):
    """per geometry of a PC-style DFF: positions, uvs, day colours, night colours"""
    res = []
    for g, size in geometries(d):
        st = g + 12
        flags, tris, verts, morphs = struct.unpack_from("<IIII", d, st + 12)
        a = st + 28
        day = None
        if flags & 8:
            day = [d[a + 4 * v:a + 4 * v + 3] for v in range(verts)]
            a += 4 * verts
        nuv = (flags >> 16) & 0xFF or (2 if flags & 0x80 else 1 if flags & 4 else 0)
        uv = [struct.unpack_from("<2f", d, a + 8 * v) for v in range(verts)] if nuv else None
        a += 8 * verts * nuv + 8 * tris + 24
        pos = [struct.unpack_from("<3f", d, a + 12 * v) for v in range(verts)]
        night = None
        for t, at, s in chunks(d, g + 12, g + 12 + size):
            if t == 0x03:
                for t2, at2, s2 in chunks(d, at + 12, at + 12 + s):
                    if t2 == 0x253F2F9 and s2 >= 4 + 4 * verts:
                        night = [d[at2 + 16 + 4 * v: at2 + 19 + 4 * v] for v in range(verts)]
        res.append((pos, uv, day, night))
    return res


def match(m, p, stats):
    """for each PS3 vertex: index of its PS2 vertex"""
    grid = collections.defaultdict(list)
    for j, q in enumerate(p[0]):
        grid[tuple(round(x * 64) for x in q)].append(j)
    out = []
    for i, q in enumerate(m[0]):
        k = tuple(round(x * 64) for x in q)
        cand = [j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)
                for j in grid.get((k[0] + dx, k[1] + dy, k[2] + dz), ())]
        if not cand:
            cand = range(len(p[0]))
            stats["vertices with no PS2 vertex near (nearest taken)"] += 1
        else:
            stats["vertices matched"] += 1

        def cost(j):
            c = sum((q[t] - p[0][j][t]) ** 2 for t in range(3))
            if m[1] and p[1]:
                c += sum((m[1][i][t] - p[1][j][t]) ** 2 for t in (0, 1))
            return c
        out.append(min(cand, key=cost))
    return out


stats = collections.Counter()
ps2 = {n.lower(): os.path.join(ps2_dir, n) for n in os.listdir(ps2_dir)}
with open(ps3_path, "rb") as f:
    folder = directory(f)
    f.seek(0)
    image = bytearray(f.read())
for name, (off, size) in folder.items():
    if not name.endswith(".dff"):
        continue
    if name not in ps2:
        stats["no PS2 model (left)"] += 1
        continue
    d = bytes(image[off:off + size])
    try:
        ms, ps = mobile(d), pc(open(ps2[name], "rb").read())
    except struct.error:
        stats["unreadable (left)"] += 1
        continue
    if len(ms) != len(ps) or any(m is None for m in ms):
        stats["other geometry count (left)"] += 1
        continue
    writes = []
    for m, p in zip(ms, ps):
        if not p[0] or not m[0]:
            continue
        sets = [(spots, src) for spots, src in ((m[2], p[2]), (m[3], p[3])) if spots and src]
        if not sets:
            continue
        idx = match(m, p, stats)
        for spots, src in sets:
            writes += [(at, src[j]) for at, j in zip(spots, idx)]
    if not writes:
        stats["no colours (left)"] += 1
        continue
    for at, rgb in writes:
        image[off + at:off + at + 3] = rgb
    stats["PS2 colours written"] += 1
open(out_path, "wb").write(image)
for k, v in sorted(stats.items()):
    print("%-50s %d" % (k, v))
