"""Give parachute.dff its skin back (PS2 weights, PS3 mesh).

usage: parachute_ps2.py PS3_GTA3.IMG OUT.IMG PS2_GTA3.IMG [STOCK.dff]

PS2: parachute.dff is a skinned model: 31 bones, up to 2 per vertex. The parachute scripts play PARA_OPEN_O, PARA_FLOAT_O,
PARA_STEERL_O / R_O, PARA_DECEL_O, PARA_LAND_O... on it and the canopy, lines and harness follow the bones.
PS3: scripts, animations (parachute.ifp) and the skeleton in the DFF are the PS2's, but the mobile conversion lost the skin
of this one model (342 skinned models in the PS2's gta3.img, 341 in the PS3's): the bones move, the mesh stays stiff.
This keeps the PS3 file as it is (vertices, triangles, materials) and adds what the other skinned objects of the PS3 have
(bball_net.dff is the pattern): vertex attributes 4 (weights) and 5 (bones) and the skin chunk 0x116 with the matrices.
The weights are read from the PS2 model's DMA chain and matched by position (exact floats, same mesh).
With the PS2 map in the archive the model there is a conversion of the PS2 file: its weights are all 0 (stiff canopy) and it
has night colours, which put it in the building pipeline (no skinned building shader exists). STOCK.dff, the game's own
model, is used instead of it then, so the result is the same file with and without the map.
The archive keeps its entries and their order (MINFO.BIN stays right); the ones after it move by the sectors it grew."""
import collections, shutil, struct, sys

u = struct.unpack_from


def chunks(d, o, e):
    while o + 12 <= e:
        t, s, v = u("<III", d, o)
        assert o + 12 + s <= e, "chunk past its parent"
        yield t, o + 12, s, v
        o += 12 + s


def find(d, o, e, *path):
    """The first chunk down a path of types: (data offset, size)."""
    for t, p, s, _ in chunks(d, o, e):
        if t == path[0]:
            return (p, s) if len(path) == 1 else find(d, p, p + s, *path[1:])
    raise KeyError(hex(path[0]))


GEOEXT = (0x10, 0x1A, 0x0F, 0x03)


def img_entry(path, name):
    with open(path, "rb") as f:
        magic, n = u("<4sI", f.read(8))
        assert magic == b"VER2", path
        table = f.read(32 * n)
        for i in range(n):
            o, size, _ = u("<IHH", table, 32 * i)
            if table[32 * i + 8:32 * i + 32].split(b"\0")[0].decode("latin1").lower() == name:
                f.seek(o * 2048)
                d = f.read(size * 2048)
                return i, d[:12 + u("<I", d, 4)[0]]
    raise SystemExit("%s: no %s" % (path, name))


def ps2_skin(d):
    """{position: ((bone, weight), ...)} and the bone matrices of a PS2 native skinned model."""
    at, size = find(d, 0, len(d), *GEOEXT, 0x510)
    x = d[at:at + size]
    assert u("<I", x, 12)[0] == 4, "not PS2 native data"
    found, o = collections.defaultdict(set), 16
    while o + 8 <= len(x):
        size, base = u("<I", x, o)[0], o + 8
        for p in range(base + 12, base + size - 48, 16):
            code = u("<I", x, p)[0]                     # UNPACK V4-32 to slot 4: the weights
            tag, addr = u("<2I", x, p - 12)             # sent by a DMA "ref" tag: n quadwords at addr * 16
            n = code >> 16 & 0xFF
            if code & 0xFF00FFFF != 0x6C008004 or tag != 0x30000000 | n:
                continue
            pos = p + 48                                # then UNPACK V3-32 to slot 0: the positions
            assert u("<I", x, pos)[0] == 0x68008000 | n << 16
            for i in range(n):
                w = {}
                for bits in u("<4I", x, base + addr * 16 + 16 * i):
                    slot = (bits & 0x3FF) >> 2          # (bone + 1) * 4 in the low bits of each weight
                    if slot:
                        v = u("<f", struct.pack("<I", bits & ~0x3FF))[0]
                        w[slot - 1] = w.get(slot - 1, 0.0) + v
                found[u("<3f", x, pos + 4 + 12 * i)].add(tuple(sorted((b, v) for b, v in w.items() if v > 0)))
        o = base + size
    at, size = find(d, 0, len(d), *GEOEXT, 0x116)
    s = d[at:at + size]
    bones, used = s[16], s[17]                          # struct header 12, platform 4, then bones, used, max, pad
    m = 20 + used
    return found, [u("<16f", s, m + 64 * i) for i in range(bones)]


def quantise(ws):
    """Up to 4 (bone, weight) as bytes that add up to 255, the heaviest first."""
    ws = sorted(ws, key=lambda a: -a[1])
    assert 0 < len(ws) <= 4
    total = sum(v for _, v in ws)
    q = [int(v / total * 255 + 0.5) for _, v in ws]
    q[0] += 255 - sum(q)
    pad = [0] * (4 - len(ws))
    return bytes(q + pad), bytes([b for b, _ in ws] + pad)


def add_skin(d, found, mats):
    """The PS3 DFF d with attributes 4 and 5 and the skin chunk; every chunk above grows with them."""
    at, size = find(d, 0, len(d), *GEOEXT, 0x510)
    x = d[at:at + size]
    n = u("<I", x)[0]
    attrs = [u("<6I", x, 4 + 24 * i) for i in range(n)]
    stride, body = attrs[0][4], 4 + 24 * n
    assert not {4, 5} & {a[0] for a in attrs} and attrs[0][:4] == (0, 0, 0, 3) and attrs[0][5] == 0
    count = (len(x) - body) // stride
    assert count * stride + body == len(x)
    new = stride + 8
    attrs = [a[:4] + (new, a[5]) for a in attrs] + [(4, 2, 1, 4, new, stride), (5, 2, 0, 4, new, stride + 4)]
    out = struct.pack("<I", len(attrs)) + b"".join(struct.pack("<6I", *a) for a in attrs)
    for i in range(count):
        v = x[body + stride * i:body + stride * (i + 1)]
        ws = found.get(u("<3f", v))
        assert ws and len(ws) == 1, "vertex %d: no single PS2 vertex at its position" % i
        w, b = quantise(next(iter(ws)))
        out += v + w + b
    lib = u("<I", d, 8)[0]
    data = struct.pack("<2I", 2, len(mats)) + b"".join(
        struct.pack("<16f", *[(0.0, 0.0, 0.0, 1.0)[k // 4] if k % 4 == 3 else m[k] for k in range(16)]) for m in mats)
    skin = struct.pack("<3I", 1, len(data), lib) + data
    block = struct.pack("<3I", 0x510, len(out), lib) + out + struct.pack("<3I", 0x116, len(skin), lib) + skin
    d2 = bytearray(d[:at - 12] + block + d[at + size:])
    grow, o, e = len(d2) - len(d), 0, len(d)
    for t in GEOEXT:
        p, s = find(d, o, e, t)
        struct.pack_into("<I", d2, p - 8, s + grow)
        o, e = p, p + s
    return bytes(d2)


def mobile_skin(d):
    """Does the DFF hold weights and bones the way the PS3's own skinned models do (vertex attributes 4 and 5)?"""
    try:
        at, _ = find(d, 0, len(d), *GEOEXT, 0x510)
        find(d, 0, len(d), *GEOEXT, 0x116)
    except KeyError:
        return False
    return {4, 5} <= {u("<I", d, at + 4 + 24 * i)[0] for i in range(u("<I", d, at)[0])}


def main(ps3, out, ps2, stock=None, name="parachute.dff"):
    i, d = img_entry(ps3, name)
    if mobile_skin(d):
        shutil.copyfile(ps3, out)
        print("%s already has its skin: nothing changed" % name)
        return
    try:
        find(d, 0, len(d), *GEOEXT, 0x116)
        if not stock:
            raise SystemExit("%s is a converted model: the game's own one is needed" % name)
        d = open(stock, "rb").read()
        d = d[:12 + u("<I", d, 4)[0]]
        print("%s was a converted model: the game's own mesh is used" % name)
    except KeyError:
        pass
    new = add_skin(d, *ps2_skin(img_entry(ps2, name)[1]))
    pad = new + bytes(-len(new) % 2048)
    with open(ps3, "rb") as f:
        n = u("<I", f.read(8), 4)[0]
        table = bytearray(f.read(32 * n))
        at, old, _ = u("<IHH", table, 32 * i)
        more = len(pad) // 2048 - old
        for k in range(n):                              # the entries after it move by the sectors it grew
            o = u("<I", table, 32 * k)[0]
            if o > at:
                struct.pack_into("<I", table, 32 * k, o + more)
        struct.pack_into("<IH", table, 32 * i, at, old + more)
        with open(out, "wb") as g:
            g.write(struct.pack("<4sI", b"VER2", n) + table)
            g.write(f.read(at * 2048 - f.tell()) + pad)
            f.seek((at + old) * 2048)
            shutil.copyfileobj(f, g, 1 << 24)
    print("%s: skin added, %d -> %d bytes, entry %d" % (name, len(d), len(new), i))


if __name__ == "__main__":
    main(*sys.argv[1:])
