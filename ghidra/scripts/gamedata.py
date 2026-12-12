"""The data of the PS2 grass that comes from the game's own files. The patcher ships no game data: the recorded grass
patches have these regions blanked, and they are rebuilt here from the user's PS2 files when the EBOOT is built.
No third-party content is in this file, only the file layouts.

blocks(folder) -> {name: bytes}. folder holds the PS2 files with their paths: DATA/PLANTS.DAT, DATA/SURFINFO.DAT,
MODELS/GRASS/GRASS2_1..4.DFF, GRASS3_1..4.DFF (names in any letter case)."""
import os, struct
import grassvar_ps2

FILES = ["DATA/PLANTS.DAT", "DATA/SURFINFO.DAT"] + ["MODELS/GRASS/GRASS%d_%d.DFF" % (s, v) for s in (2, 3) for v in (1, 2, 3, 4)]


def locate(folder, rel):
    """Path of rel under folder, ignoring letter case; None if missing."""
    p = folder
    for part in rel.split("/"):
        try:
            names = {n.lower(): n for n in os.listdir(p)}
        except OSError:
            return None
        if part.lower() not in names:
            return None
        p = os.path.join(p, names[part.lower()])
    return p


def missing(folder, files=FILES):
    return [f for f in files if not locate(folder, f)]


def _model(folder, slot, shape):
    """(32 x (x, y, z, u, v), 48 indices) of GRASS{slot+2}_{shape+1}.DFF (same reading as patch_grassdraw_ps2.py)."""
    g = open(locate(folder, "MODELS/GRASS/GRASS%d_%d.DFF" % (slot + 2, shape + 1)), "rb").read()

    def find(a, b, want):
        while a + 12 <= b:
            kind, size = struct.unpack_from("<II", g, a)
            if kind == want:
                return a
            a += 12 + size
        raise ValueError("chunk %#x not found" % want)
    end = lambda h: h + 12 + struct.unpack_from("<I", g, h + 4)[0]
    clump = find(0, len(g), 0x10)
    glist = find(clump + 12, end(clump), 0x1A)
    geo = find(glist + 12, end(glist), 0x0F)
    st = find(geo + 12, end(geo), 0x01)
    ext = find(geo + 12, end(geo), 0x03)
    mesh = find(ext + 12, end(ext), 0x50E)
    flags, tris, nverts, morphs = struct.unpack_from("<IIII", g, st + 12)
    sets = (flags >> 16) & 0xFF or (2 if flags & 0x80 else 1 if flags & 0x04 else 0)
    if not (nverts == 32 and morphs == 1 and sets >= 1 and not flags & 0x01000000):
        raise ValueError("not a PS2 grass model")
    at = st + 28 + (4 * nverts if flags & 0x08 else 0)
    uvs = [struct.unpack_from("<2f", g, at + 8 * i) for i in range(nverts)]
    morph = at + 8 * nverts * sets + 8 * tris
    pos = [struct.unpack_from("<3f", g, morph + 24 + 12 * i) for i in range(nverts)]
    s32 = struct.unpack_from("<32I", g, mesh + 32)
    indices = []
    for k in range(0, 32, 4):
        a, b, c, e = s32[k:k + 4]
        indices += [a, b, c, c, b, e]
    return [p + u for p, u in zip(pos, uvs)], indices


def _rows(path, comment):
    for line in open(path, encoding="latin1"):
        words = line.split()
        if words and not words[0].startswith(comment):
            yield words


def blocks(folder):
    miss = missing(folder)
    if miss:
        raise ValueError("PS2 game files missing in %s: %s" % (folder, ", ".join(miss)))
    plants, surfinfo = locate(folder, "DATA/PLANTS.DAT"), locate(folder, "DATA/SURFINFO.DAT")
    surfaces = [r[0].upper() for r in _rows(surfinfo, "#")]

    # patch_plants.py: surface id, slot, three densities
    table = {}
    for r in _rows(plants, ";"):
        sid, pcd, slot, density = surfaces.index(r[0].upper()), int(r[1]), int(r[2]), float(r[17])
        table.setdefault(sid, [slot, [0.0, 0.0, 0.0]])[1][pcd] = density
    records = b"".join(struct.pack(">BBH3f", sid, slot, 0, *d) for sid, (slot, d) in sorted(table.items()))

    # patch_grassdraw_ps2.py: the compiled table of surfaces (three plants each) as rustc lays it out
    ids = grassvar_ps2.variants(plants)
    drawn = {}
    for name, pcd, key, rgb, intensity, var, alpha, sizes in grassvar_ps2.entries(plants):
        e = drawn.setdefault(surfaces.index(name), [bytes(32)] * 3)
        e[pcd] = struct.pack(">6fH6B", *sizes, ids[key], *rgb, intensity, var, alpha)
    surf = b"".join(b"".join(ps) + bytes((sid, 0, 0, 0)) for sid, ps in sorted(drawn.items()))

    out = {"plants": records, "surfaces": surf}
    pattern = None
    for n, (key, ident) in enumerate(sorted(ids.items(), key=lambda kv: kv[1])):
        verts, indices = _model(folder, key[0], key[1])
        out["verts%d" % n] = b"".join(struct.pack(">5f", *v) for v in verts)
        out["indices%d" % n] = struct.pack(">48H", *indices)
        pattern = pattern or indices
    out["allindices"] = struct.pack(">%dH" % (113 * 48), *[32 * p + i for p in range(113) for i in pattern])
    out["allverts"] = b"".join(out["verts%d" % n] for n in range(len(ids)))     # the SPU program's table
    return out
