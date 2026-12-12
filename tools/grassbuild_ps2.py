"""The game files of the PS2 grass, from stock files: one mobile model per (slot, shape, texture) with white vertex
colours and only the triangles
the PS2 draws, put over unused procedural objects (same position in the IMG, so MINFO.BIN stays valid). Textures are the
txgrass{slot}_{uv} already in texdb txd (the PS2 images). Writes ../grass_ids_ps2.json.
Args: PS2_GRASS_DIR PS2_PLANTS.DAT STOCKDIR(extracted USRDIR files) OUTDIR(loose files) GTATOOL"""
import json, os, re, struct, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ghidra", "scripts"))
import grassvar_ps2

source_dir, plants, stock, out, tool = sys.argv[1:6]
read = lambda p: open(p, "rb").read()

def tuft(slot, model, uv):
    # The PS2 has two buffers for four slots (0x89cc30): slots 0 and 2 share one, 1 and 3 the other, loaded in order,
    # so grass2_x / grass3_x are what it draws for slots 0 / 1 (checked against its memory). grass0_2..4 are never drawn.
    assert slot < 2
    d = bytearray(read(os.path.join(source_dir, "grass%d_%d.dff" % (slot + 2, model + 1))))
    # grass1_x..grass3_x carry the 3.5 version stamp; same layout, so restamp the chunk headers as SA
    d = bytearray(bytes(d).replace(struct.pack("<I", 0x1400FFFF), struct.pack("<I", 0x1803FFFF)))
    new = b"txgrass%d_%d" % (slot, uv)
    names = [m for m in re.finditer(rb"gras07si|fuzzygrass2|veg_leaf", bytes(d), re.I)]
    assert names
    at = names[0].start()
    kind, size = struct.unpack_from("<II", d, at - 12)
    assert kind == 2 and size > len(new)
    d[at:at + size] = new.ljust(size, b"\0")
    def child(a, b, want):
        while a + 12 <= b:
            kind, size = struct.unpack_from("<II", d, a)
            if kind == want:
                return a
            a += 12 + size
        raise ValueError(want)
    path, a, b = [], 0, len(d)
    for want in (0x10, 0x1A, 0x0F):
        head = child(a, b, want)
        path.append(head)
        a, b = head + 12, head + 12 + struct.unpack_from("<I", d, head + 4)[0]
    st = child(a, b, 0x01)
    path.append(st)
    flags, _, verts = struct.unpack_from("<III", d, st + 12)
    assert not flags & 0x08
    colours = b"\xff" * (4 * verts)
    struct.pack_into("<I", d, st + 12, flags | 0x08)
    d[st + 28:st + 28] = colours
    for head in path:
        struct.pack_into("<I", d, head + 4, struct.unpack_from("<I", d, head + 4)[0] + len(colours))
    # the PS2 draws grass without lighting: drop the normals some of the files carry
    flags, tris, verts = struct.unpack_from("<III", d, st + 12)
    if flags & 0x10:
        sets = (flags >> 16) & 0xFF or (2 if flags & 0x80 else 1 if flags & 0x04 else 0)
        morph = st + 28 + 4 * verts + 8 * verts * sets + 8 * tris
        assert struct.unpack_from("<II", d, morph + 16) == (1, 1)
        struct.pack_into("<I", d, morph + 20, 0)
        at = morph + 24 + 12 * verts
        del d[at:at + 12 * verts]
        struct.pack_into("<I", d, st + 12, flags & ~0x10)
        for head in path:
            struct.pack_into("<I", d, head + 4, struct.unpack_from("<I", d, head + 4)[0] - 12 * verts)
    return cards(d)

def cards(d):
    """The PS2 (0x89c9e0) draws eight separate quads, indices [4k..4k+3] of the model's one strip; the strip as stored
    also joins them with triangles it never draws. Rewrites the geometry as a list of those 16 triangles."""
    def find(a, b, want):
        while a + 12 <= b:
            kind, size = struct.unpack_from("<II", d, a)
            if kind == want:
                return a
            a += 12 + size
        raise ValueError(want)
    end = lambda head: head + 12 + struct.unpack_from("<I", d, head + 4)[0]
    clump = find(0, len(d), 0x10)
    glist = find(clump + 12, end(clump), 0x1A)
    geo = find(glist + 12, end(glist), 0x0F)
    st = find(geo + 12, end(geo), 0x01)
    ext = find(geo + 12, end(geo), 0x03)
    mesh = find(ext + 12, end(ext), 0x50E)
    flags, tris, verts, morphs = struct.unpack_from("<IIII", d, st + 12)
    strip_flags, meshes, total = struct.unpack_from("<III", d, mesh + 12)
    count, material = struct.unpack_from("<II", d, mesh + 24)
    assert (strip_flags, meshes, total, count, tris, verts, morphs) == (1, 1, 32, 32, 30, 32, 1)
    s = struct.unpack_from("<32I", d, mesh + 32)
    triangles = []
    for k in range(0, 32, 4):
        a, b, c, e = s[k:k + 4]
        triangles += [(a, b, c), (c, b, e)]
    uv_sets = (flags >> 16) & 0xFF or (2 if flags & 0x80 else 1 if flags & 0x04 else 0)
    at = st + 28 + (4 * verts if flags & 0x08 else 0) + 8 * verts * uv_sets
    packed = b"".join(struct.pack("<4H", b, a, material, c) for a, b, c in triangles)
    listed = struct.pack("<5I", 0, 1, 48, 48, material) + b"".join(struct.pack("<3I", *t) for t in triangles)
    mesh_size = struct.unpack_from("<I", d, mesh + 4)[0]
    grow_mesh, grow_tris = len(listed) - mesh_size, len(packed) - 8 * tris

    def resize(head, by):
        struct.pack_into("<I", d, head + 4, struct.unpack_from("<I", d, head + 4)[0] + by)
    for head in (clump, glist, geo):
        resize(head, grow_mesh + grow_tris)
    resize(ext, grow_mesh)
    resize(mesh, grow_mesh)
    d[mesh + 12:mesh + 12 + mesh_size] = listed  # the later part of the file first, so the offsets before it hold
    d[at:at + 8 * tris] = packed
    resize(st, grow_tris)
    struct.pack_into("<II", d, st + 12, flags & ~1, len(triangles))
    return bytes(d)

def run(*args):
    done = subprocess.run([tool] + list(args), capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr

def entries_of(img):
    with open(img, "rb") as f:
        assert f.read(4) == b"VER2"
        return [f.read(32)[8:].split(b"\0")[0].decode("latin1").lower() for _ in range(struct.unpack("<I", f.read(4))[0])]

work = os.path.join(out, "..", "grass_work")
os.makedirs(work, exist_ok=True)
img = os.path.join(stock, "texdb", "gta3.img")
ide = os.path.join(stock, "data", "maps", "generic", "procobj.ide")
ids_by_name = {}
for line in read(ide).decode("latin1").splitlines():
    f = [x.strip() for x in line.split(",")]
    if len(f) >= 3 and f[0].isdigit():
        ids_by_name[f[1].lower()] = (int(f[0]), f[1])
used = {l.split()[1].lower() for l in read(os.path.join(stock, "data", "procobj.dat")).decode("latin1").splitlines()
        if len(l.split()) > 2 and not l.lstrip().startswith("#")}
held = set(entries_of(img))
wanted = re.compile(r"^(veg_|genveg_|sand_plant|procweegrs)")
free = sorted((m for m in ids_by_name if wanted.match(m) and m not in used and m + ".dff" in held),
              key=lambda m: ("bush" in m, m))
keys = grassvar_ps2.keys(plants)
assert len(keys) <= len(free), ("not enough unused models", len(keys), len(free))
files, ids = [], []
for n, key in enumerate(keys):
    ident, name = ids_by_name[free[n]]
    source, target = os.path.join(work, "src_" + name + ".dff"), os.path.join(work, name.lower() + ".dff")
    open(source, "wb").write(tuft(*key))
    if os.path.exists(target):
        os.remove(target)
    run("dff", "convert", source, target, "mobile")
    run("rw", "check", target)
    files.append(target)
    ids.append(ident)
new_img = os.path.join(out, "texdb", "gta3.img")
os.makedirs(os.path.dirname(new_img), exist_ok=True)
if os.path.exists(new_img):
    os.remove(new_img)
run("img", "replace", img, new_img, *files, "--allow-structure-change", "--force")
assert entries_of(new_img) == entries_of(img), "the order of the IMG changed: MINFO.BIN would be wrong"
taken, text = set(ids), []
for line in read(ide).decode("latin1").split("\n"):
    f = line.rstrip("\r").split(",")
    if len(f) >= 5 and f[0].strip().isdigit() and int(f[0]) in taken:
        f[-1] = " 132"
        line = ",".join(f) + ("\r" if line.endswith("\r") else "")
    text.append(line)
new_ide = os.path.join(out, "data", "maps", "generic", "procobj.ide")
os.makedirs(os.path.dirname(new_ide), exist_ok=True)
open(new_ide, "wb").write("\n".join(text).encode("latin1"))
json.dump(ids, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ghidra", "scripts", "grass_ids_ps2.json"), "w"))
print("variants", len(keys), "of", len(free), "unused models")
