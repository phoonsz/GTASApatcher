"""The map's trees seen from far away (2027-01-01). Args: IN.ELF OUT.ELF GTA.DAT (DATA/GTA.DAT of the player's own PS2 folder). NOT as on the PS2: optional.

The game draws most trees up to 150 m, the largest up to 300 (times the camera's multiplier): from a tower or a plane the hills are bare, and trees
come up in front of a plane. Here each tree of 64 models (fartrees/trees.txt, 9 of 10 trees of the map) is one flat picture from there to the far
clip. Places: 4 bytes a tree, read from the player's map files (maplights.py). Pictures: "fartrees" in the database txd, 1024 x 512, made from the
player's own game by steps/treemods.py. Nothing comes from other mods.
  - drawn in the game's sprite buffer before the see-through objects: the call of CRenderer::RenderFadingInEntities in RenderScene (0x344d40);
  - taller and smaller through the view matrix, so they stand still on the ground; light and haze follow the game's buildings: fartrees.c;
  - a tree whose model is not loaded yet keeps its picture, so that a slow disk shows a flat tree and not a gap;
  - from the air the trees themselves end at 170 m, which spares the processor and the disk more than the pictures cost;
  - texture: name 8 of the list of coronas (0x7c8f38), empty in the game; without the picture nothing is drawn;
  - by day, from 40 m up, the far clip moves up to 200 m out, as patch_farlights.py does at night: the call at 0x37ebfc, after what stands there.
The C code is PPC32 (clang)."""
import collections, os, shutil, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cavelib, maplights
from patch_ps2hud import TOOLS, checked, BLR, ENTER, LEAVE, asm, link32, stub

SCENE, FADING = 0x344D40, 0x36BF44
CLOCK, COLOURS = 0x37EBFC, 0x37CF70
NAMES, NAME = 0x7C8F38 + 8 * 26, b"fartrees"
CELLS, CELL = 48, 128


def pictures():
    """{model: (cell, half width, low, top, day, night)}"""
    out = {}
    for l in open(os.path.join(HERE, "fartrees", "trees.txt")):
        if not l.startswith("#"):
            n, *v = l.split(); v = [float(x) for x in v]
            out[n] = (len(out), *v[:3], v[3:6], v[6:9])
    return out


def table(game):
    """(first tree of each cell, trees, types): see fartrees.c"""
    pics = pictures(); sub = {n.lower(): n for n in os.listdir(game)}
    m = os.path.join(game, sub["models"]); f, toc = maplights.img(os.path.join(m, next(n for n in os.listdir(m) if n.lower() == "gta3.img")))
    data = os.path.join(game, sub["data"]); ids = maplights.models(data)
    all_ = [p for p in maplights.places(data, f, toc) if p[0] in ids and p[1] & 0xFF in (0, 13)]
    lods = collections.defaultdict(float)                  # a tree's far copy of the game: the picture starts behind that
    for i, _, pos, _, _ in all_:
        if ids[i][0].startswith("lod") and maplights.drawn(ids[i][2]) > 300: lods[tuple(round(c / 2) for c in pos)] = max(lods[tuple(round(c / 2) for c in pos)], maplights.drawn(ids[i][2]))
    seen, types, cells = set(), collections.OrderedDict(), collections.defaultdict(list)
    for i, _, pos, _, _ in all_:
        name = ids[i][0]
        if name not in pics: continue
        q = [int((c + 3072) * 2) for c in pos[:2]] + [round((pos[2] + 32) / .75)]
        if not (0 <= min(q) and max(q[:2]) < CELLS * CELL * 2 and q[2] < 512): continue
        draw = max(maplights.drawn(ids[i][2]), lods.get(tuple(round(c / 2) for c in pos), 0))
        if (*q, name) in seen: continue
        seen.add((*q, name))
        n = types.setdefault((i, name, draw), len(types))
        cells[q[1] // 256 * CELLS + q[0] // 256].append((q[0] & 255) << 24 | (q[1] & 255) << 16 | q[2] << 7 | n)
    assert len(types) <= 128, len(types)
    first, out = [], []
    for i in range(CELLS * CELLS):
        first.append(len(out)); out += sorted(cells[i])
    kinds = []; far = {i for i, _, draw in types if draw > 300}     # models with a far copy of the game's own somewhere: no gap before that
    for i, name, draw in types:
        cell, wide, low, top, day, night = pics[name]
        kinds.append(struct.pack(">10f2H", wide, low, top, *(2 * c for c in day), *(2 * c for c in night), draw, i, cell | (i in far) << 8))
    return first + [len(out)], out, kinds


def compiled():
    obj = os.path.join(tempfile.mkdtemp(prefix="fartrees_"), "fartrees.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-O2", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic", "-fno-unroll-loops",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-c",
                    os.path.join(HERE, "fartrees", "fartrees.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    checked(o)
    return o


def main(src, dst, gta_dat):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    first, trees, kinds = table(os.path.dirname(os.path.dirname(os.path.abspath(gta_dat))))
    assert len(trees) > 4000, "your PS2 folder has only %d trees: is it the whole game?" % len(trees)
    blob, ext = b"", {}
    for name, b in (("TREES", struct.pack(">%dI" % len(trees), *trees)), ("TYPES", b"".join(kinds)), ("FIRST", struct.pack(">%dH" % len(first), *first))):
        ext[name] = base + len(blob); blob += b
    blob += bytes(-len(blob) % 16)
    call = lambda va, to: 0x48000001 | (to - va) & 0x3FFFFFC
    def called(va):
        w = struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
        assert w & 0xFC000003 == 0x48000001, hex(va)
        return va + ((w & 0x3FFFFFC) ^ 0x2000000) - 0x2000000
    clock = called(CLOCK)
    assert clock == COLOURS or clock >= cavelib.NEWBASE, "the far clip's call goes somewhere unknown"
    assert called(SCENE) == FADING, "the call of RenderFadingInEntities is taken"
    stubs, at = asm(base + len(blob), [*stub("render_state", 0x73D2C), *stub("flush", 0x5FEE04)])
    blob += stubs
    code, c = link32(compiled(), base + len(blob), dict(ext, KINDS=len(kinds), **at))
    blob += code + bytes(-len(code) % 4)
    entry, lab = asm(base + len(blob), ["scene:", *ENTER, ("bl", c["far_trees"]), ("bl", FADING), *LEAVE, BLR,
                                        "clock:", *ENTER, ("bl", clock), ("bl", c["far_day"]), *LEAVE, BLR])
    blob += entry
    cavelib.commit(d, base, blob)
    for va, new in ((SCENE, "scene"), (CLOCK, "clock")):
        struct.pack_into(">I", d, cavelib.fileoff(d, va), call(va, lab[new]))
    ph = cavelib._hdr(d, 1); off = ph[2] + NAMES - ph[3]
    assert not any(d[off:off + 26]), "name 8 of the coronas is taken"
    d[off:off + len(NAME)] = NAME
    open(dst, "wb").write(d)
    print("fartrees: %d trees of %d kinds, %d bytes at %#x, scene %#x, clock %#x, far_trees %#x" % (len(trees), len(kinds), len(blob), base, lab["scene"], lab["clock"], c["far_trees"]))


if __name__ == "__main__":
    main(*sys.argv[1:4])
