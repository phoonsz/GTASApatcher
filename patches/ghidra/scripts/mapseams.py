"""The joints of the map (2027-01-02). Args: IN.img OUT.img (texdb/gta3.img of the player's own game).

The pieces of the map, hills, streets, pavements, were made one by one: where two of them meet, their edges do not have the same corners, or end a few
centimetres apart. The sky showed through: rows of bright dots along the joints, seen from the air, and pale strips beside a pavement. The PS2 has the same
pieces; in its small picture one hardly sees it.
Here each edge that meets another piece gets a narrow flap which begins at the edge and goes on under the neighbour (25 cm wide, 1.2 cm deep at its end; the far
copies 1 m and 5 cm; narrower where the neighbour is narrow), with the picture, the light and the colours of the edge itself. Nothing that was there moves, no
collision changes.
Which edges, and how the flaps lie, was worked out beforehand over the whole map of the PS3 (tools/mapseams in the workshop: every open edge of 45,161 places against those beside it; a flap is
only taken when a surface lies over it at five places along it): mapseams/flaps.txt, numbers of corners and distances only, nothing of the game's.
A model whose corners are not those of the PS3's own (another map, a mod) stays as it is."""
import base64, collections, math, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))


def flaps(path=os.path.join(HERE, "mapseams", "flaps.txt")):
    """{model: (corners, crc of where they are, [(a, b, third corner, from, to, offset at from x y z, at to x y z)])}"""
    b = zlib.decompress(base64.b64decode("".join(l for l in open(path) if l[0] != "#")))
    assert b[:4] == b"SEAM"
    out, p = {}, 8
    for _ in range(struct.unpack_from("<I", b, 4)[0]):
        k = b[p]; name = b[p + 1:p + 1 + k].decode(); p += 1 + k
        nv, crc, n = struct.unpack_from("<III", b, p); p += 12; cols = []
        for kind in "HHHBBhhhhhh":
            f = "<%d%s" % (n, kind); cols.append(struct.unpack_from(f, b, p)); p += struct.calcsize(f)
        out[name] = nv, crc, list(zip(*cols))
    return out


def chunk(b, want, at, end):
    while at + 12 <= end:
        kind, size, _ = struct.unpack_from("<III", b, at)
        if kind == want: return at
        at += 12 + size
    raise ValueError("no chunk %x" % want)


def under(a, c, f):
    """from the edge a c of a triangle 3 cm towards its third corner and 4 mm below it, in 1/256 m"""
    d, g = [y - x for x, y in zip(a, c)], [y - x for x, y in zip(a, f)]
    cross = lambda u, v: [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    unit = lambda v: [x / (math.hypot(*v) or 1) for x in v]
    n = unit(cross(d, g)); into = unit(cross(n, d))
    return tuple(round((x * .03 - y * .004) * 256) for x, y in zip(into, n))


def sew(b, nv, crc, rows):
    """the model with its flaps, or None when it is not the one they were made for"""
    top = 12 + struct.unpack_from("<I", b, 4)[0] if b[:4] == b"\x2b\0\0\0" else 0
    clump = chunk(b, 0x10, top, len(b)); end = lambda c: c + 12 + struct.unpack_from("<I", b, c + 4)[0]
    glist = chunk(b, 0x1A, clump + 12, end(clump)); geom = chunk(b, 0xF, glist + 12, end(glist)); head = chunk(b, 1, geom + 12, end(geom))
    ext = chunk(b, 3, geom + 12, end(geom)); split = chunk(b, 0x50E, ext + 12, end(ext)); nat = chunk(b, 0x510, ext + 12, end(ext))
    if struct.unpack_from("<I", b, glist + 12 + 12)[0] != 1 or struct.unpack_from("<I", b, head + 12 + 8)[0] != nv: return None
    count, = struct.unpack_from("<I", b, nat + 12); kinds = [struct.unpack_from("<6I", b, nat + 16 + 24 * i) for i in range(count)]
    step = kinds[0][4]; first = nat + 16 + 24 * count; last = first + step * nv
    if kinds[0][:4] != (0, 0, 0, 3) or kinds[0][5] or any(k[4] != step for k in kinds): return None
    if zlib.crc32(b"".join(b[i:i + 12] for i in range(first, last, step))) != crc: return None
    parts = []                                          # (format, offset) of what goes over evenly from one corner to the other
    for what, kind, _, n, _, off in kinds[1:]: parts.append((("<%dh" if kind == 3 else "<%db" if what == 2 else "<%dB") % n, off))
    if any(k[1] not in ((3,) if k[0] == 1 else (1, 2)) for k in kinds[1:]): return None
    night = next((k[5] for k in kinds if k[0] == 6), None); dark = None        # the night colours stand there and once more in a block of their own, behind the corners
    at = last
    while True:
        kind, size, _ = struct.unpack_from("<III", b, at)
        if kind in (3, 0x14): break
        if kind >> 8 != 0x253F2: return None            # not what the game's own files have there
        if kind == 0x253F2F9 and size > 4:
            if size != 4 + 4 * nv: return None
            dark = at
        at += 12 + size
    if (night is None) != (dark is None): return None
    strip, meshes, _ = struct.unpack_from("<3I", b, split + 12); p = split + 24; mesh = []
    for _ in range(meshes):
        n, mat = struct.unpack_from("<2I", b, p); mesh.append((mat, list(struct.unpack_from("<%dH" % n, b, p + 8)))); p += 8 + 2 * n
    if p != end(split): return None
    where = collections.defaultdict(set)
    for i, (_, l) in enumerate(mesh):
        for v in set(l): where[v].add(i)
    new = bytearray(); made = {}; added = 0

    def corner(a, c, t, off):
        key = a, c, t, off
        if key in made: return made[key]
        va, vc, u = first + step * a, first + step * c, t / 255
        out = bytearray(b[va:va + step]); pa, pc = struct.unpack_from("<3f", b, va), struct.unpack_from("<3f", b, vc)
        struct.pack_into("<3f", out, 0, *(x + (y - x) * u + o / 256 for x, y, o in zip(pa, pc, off)))
        for f, o in parts: struct.pack_into(f, out, o, *(round(x + (y - x) * u) for x, y in zip(struct.unpack_from(f, b, va + o), struct.unpack_from(f, b, vc + o))))
        made[key] = nv + len(new) // step; new.extend(out)
        return made[key]
    for a, c, far, t0, t1, *o in rows:
        home = where[a] & where[c]
        if not home or nv + len(new) // step > 65000: continue
        l = mesh[min(home)][1]; still = (0, 0, 0)
        if t0 or t1 < 255:                              # begins within the edge: a little under its own piece, or there would be a new joint
            A, C, F = (struct.unpack_from("<3f", b, first + step * v) for v in (a, c, far)); still = under(A, C, F)
        p0 = a if t0 == 0 else corner(a, c, t0, still); p2 = c if t1 == 255 else corner(a, c, t1, still)
        p1, p3 = corner(a, c, t0, tuple(o[:3])), corner(a, c, t1, tuple(o[3:]))
        if strip: l += [l[-1]] * (1 + len(l) % 2) + [p0, p0, p1, p2, p3]
        else: l += [p2, p0, p1, p2, p1, p3]
        added += 1
    if not added: return None
    lists = b"".join(struct.pack("<2I", len(l), m) + struct.pack("<%dH" % len(l), *l) for m, l in mesh)
    body = struct.pack("<3I", strip, meshes, sum(len(l) for _, l in mesh)) + lists
    more = len(new) // step; wide = step - (4 if any(k[0] == 6 for k in kinds) else 0)       # the sizes leave the night colours out, as in the game's own files
    grown = len(body) - struct.unpack_from("<I", b, split + 4)[0] + more * wide + (4 * more if dark else 0)
    tail = b[last:]
    if dark:
        e = dark + 12 + 4 + 4 * nv
        tail = b[last:dark + 4] + struct.pack("<I", 4 + 4 * (nv + more)) + b[dark + 8:e] + b"".join(new[i + night:i + night + 4] for i in range(0, len(new), step)) + b[e:]
    out = bytearray(b[:split] + struct.pack("<II", 0x50E, len(body)) + b[split + 8:split + 12] + body + b[end(split):last] + new + tail)
    moved = lambda c: c if c < split else c + len(body) - struct.unpack_from("<I", b, split + 4)[0]
    for c, by in ((clump, grown), (glist, grown), (geom, grown), (ext, grown), (nat, more * wide)): struct.pack_into("<I", out, moved(c) + 4, struct.unpack_from("<I", b, c + 4)[0] + by)
    tris, = struct.unpack_from("<I", b, head + 12 + 4); struct.pack_into("<2I", out, head + 12 + 4, tris + 2 * added, nv + more)
    return bytes(out)


def main(src, dst):
    want, done, other = flaps(), 0, 0
    with open(src, "rb") as f, open(dst, "wb") as o:
        magic, n = struct.unpack("<4sI", f.read(8)); table = bytearray(f.read(32 * n))
        rows = [(*struct.unpack_from("<IH", table, 32 * i), i) for i in range(n)]; at = min(r[0] for r in rows if r[1])
        f.seek(0); o.write(f.read(at * 2048))
        for pos, size, i in sorted(rows):
            f.seek(pos * 2048); b = f.read(size * 2048); name = table[32 * i + 8:32 * i + 32].split(b"\0")[0].decode("latin1").lower()
            if name.endswith(".dff") and name[:-4] in want:
                try: new = sew(b, *want[name[:-4]])
                except (ValueError, struct.error): new = None
                if new:
                    new = new.rstrip(b"\0") if len(new) % 2048 else new      # the sectors' padding
                    b = new + bytes(-len(new) % 2048); done += 1
                else: other += 1
            assert len(b) // 2048 < 65536, name
            struct.pack_into("<IH", table, 32 * i, at, len(b) // 2048); o.write(b); at += len(b) // 2048
        o.seek(0); o.write(struct.pack("<4sI", magic, n) + table)
    print("joints of the map closed in %d models%s" % (done, "; %d are not the game's own and stay as they are" % other if other else ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
