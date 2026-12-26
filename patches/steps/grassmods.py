"""Makes the files the PS2 grass needs in USRDIR/mods, from the user's own PS3 game and PS2 game, with gtatool:
  texdb/gta3.img                        the ten PS2 grass models over unused procedural objects (same ids)
  data/maps/generic/procobj.ide         their draw distance
  texdb/txd/txd.*                       the grass texture: the PS2 txgrassbig bands as one atlas, softened
A file already in mods/ is used as the base (other mods stay), else it is read from the game's archives.
No game data is in this file."""
import json, math, os, re, shutil, struct, subprocess, zipfile, zlib

NOWIN = 0x08000000 if os.name == "nt" else 0
SIGMA, FLOOR = 0.5, 16          # the softness the grass was approved with
IMG, IDE, PROCOBJ = "texdb/gta3.img", "data/maps/generic/procobj.ide", "data/procobj.dat"
TXD = ["texdb/txd/txd.txt", "texdb/txd/txd.ps3.dat", "texdb/txd/txd.ps3.sz", "texdb/txd/txd.ps3.tmb",
       "texdb/txd/txd.ps3.toc"]


class Game:
    """The user's PS3 game folder: read a game file (mods/ first, then the archives), name it as the archives do."""
    def __init__(self, usrdir):
        self.usrdir = usrdir
        self.zips = []
        for n in sorted(os.listdir(usrdir)):
            if n.lower().endswith((".obb", ".zip")):
                self.zips.append(zipfile.ZipFile(os.path.join(usrdir, n)))
        self.names = {}
        for z in self.zips:
            for n in z.namelist():
                self.names.setdefault(n.lower(), (z, n))

    def close(self):
        for z in self.zips:
            z.close()

    def spelling(self, rel):
        return self.names[rel.lower()][1] if rel.lower() in self.names else rel

    def modded(self, rel):
        return os.path.join(self.usrdir, "mods", *self.spelling(rel).split("/"))

    def fetch(self, rel, dest):
        """Copy the game file rel to dest."""
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.isfile(self.modded(rel)):
            shutil.copyfile(self.modded(rel), dest)
            return
        if rel.lower() not in self.names:
            raise RuntimeError("the game folder has no %s (mods or .obb / .zip)" % rel)
        z, n = self.names[rel.lower()]
        with z.open(n) as src, open(dest, "wb") as out:
            shutil.copyfileobj(src, out, 1 << 20)


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def _run(tool, *args):
    r = subprocess.run([tool] + list(args), capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError("gtatool %s failed (code %d):\n%s" % (" ".join(args[:2]), r.returncode,
                                                                (r.stdout + r.stderr)[-1500:]))
    return r.stdout


def _entries(img):
    with open(img, "rb") as f:
        if f.read(4) != b"VER2":
            raise RuntimeError("%s is not an IMG archive" % img)
        return [f.read(32)[8:].split(b"\0")[0].decode("latin1").lower() for _ in range(struct.unpack("<I", f.read(4))[0])]


# ---------- models ----------
def _tuft(ps2, slot, shape, uv):
    """A PS2 grass model as this game needs it: its texture name, white vertex colours, no normals, and only the 16
    triangles the PS2 draws (eight separate cards of the strip)."""
    d = bytearray(_read(os.path.join(ps2, "MODELS", "GRASS", "GRASS%d_%d.DFF" % (slot + 2, shape + 1))))
    d = bytearray(bytes(d).replace(struct.pack("<I", 0x1400FFFF), struct.pack("<I", 0x1803FFFF)))
    name = re.search(rb"gras07si|fuzzygrass2|veg_leaf", bytes(d), re.I)
    if not name:
        raise RuntimeError("GRASS%d_%d.DFF is not the PS2 grass model" % (slot + 2, shape + 1))
    at = name.start()
    size = struct.unpack_from("<I", d, at - 8)[0]
    d[at:at + size] = (b"txgrass%d_%d" % (slot, uv)).ljust(size, b"\0")

    def find(a, b, want):
        while a + 12 <= b:
            kind, size = struct.unpack_from("<II", d, a)
            if kind == want:
                return a
            a += 12 + size
        raise RuntimeError("unexpected grass model layout")
    end = lambda h: h + 12 + struct.unpack_from("<I", d, h + 4)[0]

    def resize(head, by):
        struct.pack_into("<I", d, head + 4, struct.unpack_from("<I", d, head + 4)[0] + by)
    clump = find(0, len(d), 0x10)
    glist = find(clump + 12, end(clump), 0x1A)
    geo = find(glist + 12, end(glist), 0x0F)
    st = find(geo + 12, end(geo), 0x01)
    flags, _, verts = struct.unpack_from("<III", d, st + 12)
    colours = b"\xff" * (4 * verts)
    struct.pack_into("<I", d, st + 12, flags | 0x08)
    d[st + 28:st + 28] = colours
    for head in (clump, glist, geo, st):
        resize(head, len(colours))
    flags, tris, verts = struct.unpack_from("<III", d, st + 12)
    sets = (flags >> 16) & 0xFF or (2 if flags & 0x80 else 1 if flags & 0x04 else 0)
    if flags & 0x10:                                   # normals: the PS2 draws grass unlit
        morph = st + 28 + 4 * verts + 8 * verts * sets + 8 * tris
        struct.pack_into("<I", d, morph + 20, 0)
        n = morph + 24 + 12 * verts
        del d[n:n + 12 * verts]
        struct.pack_into("<I", d, st + 12, flags & ~0x10)
        for head in (clump, glist, geo, st):
            resize(head, -12 * verts)
        flags &= ~0x10
    ext = find(geo + 12, end(geo), 0x03)
    mesh = find(ext + 12, end(ext), 0x50E)
    count, material = struct.unpack_from("<II", d, mesh + 24)
    s = struct.unpack_from("<32I", d, mesh + 32)
    triangles = []
    for k in range(0, 32, 4):
        a, b, c, e = s[k:k + 4]
        triangles += [(a, b, c), (c, b, e)]
    at = st + 28 + 4 * verts + 8 * verts * sets
    packed = b"".join(struct.pack("<4H", b, a, material, c) for a, b, c in triangles)
    listed = struct.pack("<5I", 0, 1, 48, 48, material) + b"".join(struct.pack("<3I", *t) for t in triangles)
    mesh_size = struct.unpack_from("<I", d, mesh + 4)[0]
    grow_mesh, grow_tris = len(listed) - mesh_size, len(packed) - 8 * tris
    for head in (clump, glist, geo):
        resize(head, grow_mesh + grow_tris)
    resize(ext, grow_mesh)
    resize(mesh, grow_mesh)
    d[mesh + 12:mesh + 12 + mesh_size] = listed        # the later part first, so the offsets before it hold
    d[at:at + 8 * tris] = packed
    resize(st, grow_tris)
    struct.pack_into("<II", d, st + 12, flags & ~1, len(triangles))
    return bytes(d)


def _keys(plants):
    keys = set()
    for line in open(plants, encoding="latin1"):
        f = line.split()
        if len(f) >= 18 and not f[0].startswith(";"):
            keys.add((int(f[2]), int(f[3]), int(f[4])))
    return sorted(keys)


# not sown by procobj.dat, but the map has 15 of them standing at fixed places
PLACED = {"genveg_tallgrass07", "genveg_tallgrass10", "genveg_bushy"}


def _models(tool, ps2, work, out, expected_ids):
    ide_in = os.path.join(work, "procobj.ide")
    ids = {}
    for line in _read(ide_in).decode("latin1").splitlines():
        f = [x.strip() for x in line.split(",")]
        if len(f) >= 3 and f[0].isdigit():
            ids[f[1].lower()] = (int(f[0]), f[1])
    used = {l.split()[1].lower() for l in _read(os.path.join(work, "procobj.dat")).decode("latin1").splitlines()
            if len(l.split()) > 2 and not l.lstrip().startswith("#")}
    img = os.path.join(work, "gta3.img")
    held = set(_entries(img))
    wanted = re.compile(r"^(veg_|genveg_|sand_plant|procweegrs)")
    free = sorted((m for m in ids if wanted.match(m) and m not in used | PLACED and m + ".dff" in held),
                  key=lambda m: ("bush" in m, m))
    keys = _keys(os.path.join(ps2, "DATA", "PLANTS.DAT"))
    files, taken = [], []
    for n, key in enumerate(keys[:len(free)]):
        ident, name = ids[free[n]]
        src, dst = os.path.join(work, "src_%s.dff" % name), os.path.join(work, name.lower() + ".dff")
        open(src, "wb").write(_tuft(ps2, *key))
        if os.path.exists(dst):
            os.remove(dst)
        _run(tool, "dff", "convert", src, dst, "mobile")
        _run(tool, "rw", "check", dst)
        files.append(dst)
        taken.append(ident)
    if taken != expected_ids:
        raise RuntimeError("the grass models would get other ids than the EBOOT patch expects (%s): the game files or "
                           "PLANTS.DAT differ from the original ones" % taken)
    new_img = os.path.join(out, IMG)
    os.makedirs(os.path.dirname(new_img), exist_ok=True)
    _run(tool, "img", "replace", img, new_img, *files, "--allow-structure-change", "--force")
    if _entries(new_img) != _entries(img):
        raise RuntimeError("the order of the IMG entries changed")
    text = []
    for line in _read(ide_in).decode("latin1").split("\n"):
        f = line.rstrip("\r").split(",")
        if len(f) >= 5 and f[0].strip().isdigit() and int(f[0]) in taken:
            f[-1] = " 132"
            line = ",".join(f) + ("\r" if line.endswith("\r") else "")
        text.append(line)
    new_ide = os.path.join(out, IDE)
    os.makedirs(os.path.dirname(new_ide), exist_ok=True)
    open(new_ide, "wb").write("\n".join(text).encode("latin1"))


# ---------- texture ----------
def _png_read(path):
    d = _read(path)
    pos, idat = 8, b""
    while pos < len(d):
        n = struct.unpack(">I", d[pos:pos + 4])[0]
        kind, body = d[pos + 4:pos + 8], d[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, colour = struct.unpack(">IIBB", body[:10])
            if depth != 8 or colour != 6:
                raise RuntimeError("unexpected PNG format")
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    raw, stride = zlib.decompress(idat), w * 4
    out, prev = bytearray(), bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b, c = prev[i], prev[i - 4] if i >= 4 else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += line
        prev = line
    return w, h, out


def _png_write(path, w, h, px):
    chunk = lambda t, c: struct.pack(">I", len(c)) + t + c + struct.pack(">I", zlib.crc32(t + c) & 0xffffffff)
    raw = b"".join(b"\0" + bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _soften(tile):
    """One 64x64 RGBA band: gaussian blur on premultiplied colour, edges repeated, faint alpha emptied."""
    r = int(math.ceil(3 * SIGMA))
    k = [math.exp(-x * x / (2 * SIGMA * SIGMA)) for x in range(-r, r + 1)]
    k = [x / sum(k) for x in k]

    def blur(a):
        pick = lambda i: min(63, max(0, i))
        first = [[sum(k[j] * a[pick(y + j - r)][x] for j in range(2 * r + 1)) for x in range(64)] for y in range(64)]
        return [[sum(k[j] * first[y][pick(x + j - r)] for j in range(2 * r + 1)) for x in range(64)] for y in range(64)]
    at = lambda x, y, c: tile[(y * 64 + x) * 4 + c]
    alpha = blur([[float(at(x, y, 3)) for x in range(64)] for y in range(64)])
    colour = [blur([[float(at(x, y, c) * at(x, y, 3)) for x in range(64)] for y in range(64)]) for c in range(3)]
    out = bytearray(64 * 64 * 4)
    for y in range(64):
        for x in range(64):
            a, o = alpha[y][x], (y * 64 + x) * 4
            for c in range(3):
                v = colour[c][y][x] / max(a, 1e-3) if a > 1e-3 else at(x, y, c)
                out[o + c] = min(255, max(0, int(round(v))))
            out[o + 3] = 0 if a < FLOOR else min(255, int(round(a)))
    return out


def _atlas(tool, ps2, work, gains):
    """The PNGs for the texture database. txgrass0_0 = a 128x256 atlas (column = PS2 slot, row = band, each band
    brightened by its gain and softened): the only one the EBOOT patch draws with. The other seven names get their
    band brightened, as in the approved files."""
    exported = os.path.join(work, "particle")
    _run(tool, "txd", "export", os.path.join(ps2, "MODELS", "PARTICLE.TXD"), exported)
    found = {}
    for root, _, names in os.walk(exported):
        found.update({n.lower(): os.path.join(root, n) for n in names})
    atlas = bytearray(128 * 256 * 4)
    pngs = []
    for slot in (0, 1):
        name = "txgrassbig%d.png" % slot
        if name not in found:
            raise RuntimeError("PARTICLE.TXD of your PS2 game has no txgrassbig%d" % slot)
        w, h, px = _png_read(found[name])
        if (w, h) != (64, 256):
            raise RuntimeError("txgrassbig%d has another size" % slot)
        for band in range(4):
            tile = bytearray(px[band * 64 * 64 * 4:(band + 1) * 64 * 64 * 4])
            top = max(max(tile[i:i + 3]) for i in range(0, len(tile), 4) if tile[i + 3])
            gain = 255.0 / top
            if abs(gain - gains["txgrass%d_%d" % (slot, band)]) > 1e-6:
                raise RuntimeError("your PS2 grass textures differ from the ones the EBOOT patch was made for")
            for i in range(0, len(tile), 4):
                for c in range(3):
                    tile[i + c] = min(255, int(tile[i + c] * gain + 0.5))
            if (slot, band) != (0, 0):
                pngs.append(os.path.join(work, "txgrass%d_%d.png" % (slot, band)))
                _png_write(pngs[-1], 64, 64, tile)
            soft = _soften(tile)
            for y in range(64):
                o = ((band * 64 + y) * 128 + slot * 64) * 4
                atlas[o:o + 256] = soft[y * 256:(y + 1) * 256]
    path = os.path.join(work, "txgrass0_0.png")
    _png_write(path, 128, 256, atlas)
    return [path] + pngs


def _texture(tool, ps2, work, out, gains):
    pngs = _atlas(tool, ps2, work, gains)
    db = os.path.join(work, "txd")
    txt = os.path.join(db, "txd.txt")
    lines = _read(txt).split(b"\n")
    for i, line in enumerate(lines):
        if line.startswith(b'"txgrass') and not line.startswith(b'"txgrassbig'):
            end = b"\r" if line.endswith(b"\r") else b""
            line = re.sub(rb" (alphamode|mipmode)=\d+", b"", line.rstrip(b"\r"))
            lines[i] = line + b" alphamode=3 mipmode=0" + end
    open(txt, "wb").write(b"\n".join(lines))
    done = os.path.join(work, "txd_new")
    _run(tool, "texdb", "replace", txt, done, *pngs)
    target = os.path.join(out, "texdb", "txd")
    os.makedirs(target, exist_ok=True)
    for rel in TXD:
        name = rel.rsplit("/", 1)[1]
        new = os.path.join(done, name)
        data = _read(new if os.path.exists(new) else os.path.join(db, name))
        if name == "txd.txt" and b"\r\n" not in b"".join(lines[:2]) + b"\n":
            data = data.replace(b"\r\n", b"\n")          # keep the line ends the game's file had
        open(os.path.join(target, name), "wb").write(data)


def build(game_usrdir, ps2, tool, gamedata_dir, work, log=lambda s: None):
    """Make the grass files and put them in game_usrdir/mods (an existing file is kept once as .bak).
    gamedata_dir = patches/ghidra/scripts (model ids and texture gains the EBOOT patch expects)."""
    for path, what in ((tool, "GTASAtool.exe"), (os.path.join(ps2, "MODELS", "PARTICLE.TXD"), "MODELS/PARTICLE.TXD of the PS2 game"),
                       (os.path.join(ps2, "DATA", "PLANTS.DAT"), "DATA/PLANTS.DAT of the PS2 game")):
        if not os.path.isfile(path):
            raise RuntimeError("missing: %s" % what)
    ids = json.load(open(os.path.join(gamedata_dir, "grass_ids_ps2.json")))
    gains = json.load(open(os.path.join(gamedata_dir, "grass_texgain_ps2.json")))
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    game = Game(game_usrdir)
    try:
        log("  reading the game files")
        game.fetch(IMG, os.path.join(work, "gta3.img"))
        game.fetch(IDE, os.path.join(work, "procobj.ide"))
        game.fetch(PROCOBJ, os.path.join(work, "procobj.dat"))
        for rel in TXD:
            game.fetch(rel, os.path.join(work, "txd", rel.rsplit("/", 1)[1]))
        out = os.path.join(work, "out")
        log("  converting the PS2 grass models")
        _models(tool, ps2, work, out, ids)
        log("  making the grass texture")
        _texture(tool, ps2, work, out, gains)
        made = []
        for rel in [IMG, IDE] + TXD:
            target = game.modded(rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.exists(target) and not os.path.exists(target + ".bak"):
                os.replace(target, target + ".bak")
            os.replace(os.path.join(out, *rel.split("/")), target)
            made.append(target)
            log("  wrote %s" % target)
    finally:
        game.close()
    shutil.rmtree(work, ignore_errors=True)
    return made
