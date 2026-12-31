"""Every light of the map (2dfx type 0 of the models x their places in the IPL files), from the player's own game files.
Usage: maplights.py GAME_DIR (a PS2 folder: MODELS/GTA3.IMG, DATA/)   -> list of dicts through all_lights()"""
import collections, glob, os, struct, sys

LIGHT = struct.Struct("<4B4f")


def img(path):
    f = open(path, "rb"); assert f.read(4) == b"VER2"; n, = struct.unpack("<I", f.read(4)); t = f.read(32 * n); out = {}
    for i in range(n):
        off, size, _, name = struct.unpack_from("<IHH24s", t, 32 * i)
        out[name.split(b"\0")[0].decode("latin1").lower()] = (off * 2048, size * 2048)
    return f, out


def effects(b):
    """the lights in one DFF: walks the chunks down to the 2dfx plugin 0x253f2f8 of the geometries"""
    out = []
    at = b.find(b"\xf8\xf2\x53\x02")
    while at >= 0:
        size, ver = struct.unpack_from("<II", b, at + 4)
        if size > 4 and at + 12 + size <= len(b) and (ver >> 16) in (0x1803, 0x1400, 0x1003, 0x0800):
            n, = struct.unpack_from("<I", b, at + 12); p = at + 16
            for _ in range(n):
                if p + 20 > at + 12 + size: break
                x, y, z, kind, sz = struct.unpack_from("<3f2I", b, p)
                if kind == 0 and sz >= 76:
                    r, g, bl, a, far, point, corona, shadow = LIGHT.unpack_from(b, p + 20)
                    mode, refl, flare, mult, flags = struct.unpack_from("<5B", b, p + 40)
                    out.append(dict(pos=(x, y, z), rgb=(r, g, bl), a=a, far=far, size=corona, mode=mode, flags=flags, tex=b[p + 45:p + 69].split(b"\0")[0].decode("latin1").lower()))
                p += 20 + sz
        at = b.find(b"\xf8\xf2\x53\x02", at + 4)
    return out


def models(data):
    ids = {}
    for f in glob.glob(data + "/**/*.[iI][dD][eE]", recursive=True):
        sec = None
        for l in open(f, encoding="latin1"):
            l = l.split("#")[0].strip()
            if l.lower() in ("objs", "tobj", "anim", "weap", "cars", "peds", "hier", "txdp", "2dfx", "path"): sec = l.lower(); continue
            if l.lower() == "end": sec = None; continue
            if sec in ("objs", "tobj", "anim") and l:
                c = [x.strip() for x in l.split(",")]
                ids[int(c[0])] = (c[1].lower(), sec, c)
    return ids


def drawn(line):
    """the draw distance in an IDE line: id, name, txd, [how many,] distance, ..., flags (some lines have names in between)"""
    v = []
    for x in line[3:]:
        try: v.append(float(x))
        except ValueError: pass
    if len(v) >= 3 and v[0] in (1, 2, 3): v = v[1:]
    return v[0]


def places(data, f, toc):
    for p in glob.glob(data + "/**/*.[iI][pP][lL]", recursive=True):
        sec = None
        for l in open(p, encoding="latin1"):
            l = l.split("#")[0].strip()
            if l.lower() == "inst": sec = 1; continue
            if l.lower() == "end": sec = None; continue
            if sec and l:
                c = [x.strip() for x in l.split(",")]
                yield int(c[0]), int(c[2]), tuple(map(float, c[3:6])), tuple(map(float, c[6:10])), os.path.basename(p).lower()
    for name, (off, size) in toc.items():
        if name.endswith(".ipl"):
            f.seek(off); b = f.read(size); assert b[:4] == b"bnry", name
            n, = struct.unpack_from("<I", b, 4); at, = struct.unpack_from("<I", b, 0x1C)
            for i in range(n):
                v = struct.unpack_from("<7f3i", b, at + 40 * i)
                yield v[7], v[8], v[:3], v[3:7], name


def turn(q, v):
    """the IPL's quaternion turns the other way round"""
    x, y, z, w = q[0], q[1], q[2], -q[3]
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx)


def all_lights(game):
    sub = {n.lower(): n for n in os.listdir(game)}
    m = game + "/" + sub["models"]; f, toc = img(m + "/" + next(n for n in os.listdir(m) if n.lower() == "gta3.img"))
    data = game + "/" + sub["data"]; ids = models(data); fx = {}; out = []
    for i, area, pos, q, src in places(data, f, toc):
        if i not in ids or area & 0xFF: continue            # interiors
        name = ids[i][0]
        if name not in fx:
            e = toc.get(name + ".dff"); fx[name] = []
            if e: f.seek(e[0]); fx[name] = effects(f.read(e[1]))
        for l in fx[name]:
            v = turn(q, l["pos"]); out.append(dict(l, pos=tuple(a + b for a, b in zip(pos, v)), base=pos, draw=drawn(ids[i][2]), model=name, src=src, sec=ids[i][1], id=i))
    return out


if __name__ == "__main__":
    L = all_lights(sys.argv[1]); C = collections.Counter
    print(len(L), "lights,", len({l["model"] for l in L}), "models,", len({tuple(round(x, 1) for x in l["pos"]) for l in L}), "places")
    for k in ("model", "mode", "tex", "far", "size", "rgb", "flags", "sec"): print(k, C(l[k] for l in L).most_common(18))
    for a in range(3): print("xyz"[a], min(l["pos"][a] for l in L), max(l["pos"][a] for l in L))
