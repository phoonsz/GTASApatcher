"""The map's trees seen from far away (2027-01-01). Args: IN.ELF OUT.ELF GTA.DAT (DATA/GTA.DAT of the player's own PS2 folder) PS3Data.obb (any name in the player's own PS3 game folder). NOT as on the PS2: optional.

The game draws most trees up to 150 m, the largest up to 300 (times the camera's multiplier): from a tower or a plane the hills are bare, and trees
come up in front of a plane. Here each tree of 119 models (fartrees/trees.txt) is one flat picture from there to the far
clip. Places: 4 bytes a tree, read from the player's map files, the PS2's and the PS3's (825 trees stand only in the latter). Pictures: "fartree7" in the database txd, 512 x 1024, colour x alpha, one by day and one by night (earlier names: fartrees, fartree2 to fartree6), made from the
player's own game by steps/treemods.py. Nothing comes from other mods.
  - drawn in the game's sprite buffer, in groups put into the game's list of see-through objects, far to near: the call of CRenderer::RenderFadingInEntities
    in RenderScene (0x344d40). Hills and houses that fade in go to the far end of that list, or they were painted over the trees before them;
  - a tree comes whole behind its picture, which then goes (0x36cee4): no half see-through trees, which cut holes into what was drawn after them, and no
    moment without a tree when its model comes from the disk;
  - the picture goes over about a second, and only once the model was really in the scene; a far copy is drawn before the model that takes its place;
  - a far copy shared by several models stays until all of them are whole;
  - small plants come in over a longer way, and those that the game makes near the player (AddObject, 0x3ce810) for a second (0x36cee4, 0x6112ec);
  - far towers go over into the sky behind them, not into a dark shape (0x36d200, 0x6112ec);
  - whatever fades in does so up to 1.0 and not to 0.8 with a jump (0x611160);
  - bushes and cacti of the map with a short draw distance (LOW) are drawn from 80 to 120 m on, before the camera's multiplier;
  - taller and smaller through the view matrix, so they stand still on the ground; light and haze follow the game's buildings: fartrees.c;
  - a tree whose model is not loaded yet keeps its picture, so that a slow disk shows a flat tree and not a gap;
  - from the air the trees themselves end at 170 m, which spares the processor and the disk more than the pictures cost;
  - texture: name 8 of the list of coronas (0x7c8f38), empty in the game; without the picture nothing is drawn;
  - by day, from 40 m up, the far clip moves up to 200 m out, as patch_farlights.py does at night, and at night, from 30 to 80 m up, out to 900 m (Los Santos: 400 by night, 800 by day): the call at 0x37ebfc, after what stands there.
  - while a tree is higher than some 56 points on the screen it is no picture: the game's own model with its own textures is drawn there, turned as on the
    map (TURNS: 4 bytes a tree), so that nothing changes when the game's tree takes its place. The textures come as the game's own streaming brings them, small
    ones first. At most about 45 trees a picture; with more in view the limit of 56 points goes up.
  - the same for the rest of the map (better() in fartrees.c, PAIRS: 4 bytes a far copy, read from the player's PS3 map): a far copy large on the screen gives way to the
    game's own model with its own textures. At most some 150 draws more; fewer when pictures take longer than 1/27 s.
The C code is PPC32 (clang)."""
import bisect, collections, math, os, re, shutil, struct, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cavelib, maplights
from patch_ps2hud import TOOLS, checked, BLR, D, ENTER, LEAVE, asm, link32, mr, stub

SCENE, FADING = 0x344D40, 0x36BF44
UNDER, WET = 0x344CD4, 0x36BFA8                         # the same for what has the mark "under water"
CLOCK, COLOURS = 0x37EBFC, 0x37CF70
LISTS, START = 0x36AF98, 0x5DE84C                       # ConstructRenderList, after the height's part of the draw distance
NAMES, NAME = 0x7C8F38 + 8 * 26, b"fartree7"
NEAR, FARS, VISIBLE = 0x36CEE4, 0x36D200, 0x68E910      # CRenderer::SetupEntityVisibility and SetupBigBuildingVisibility call SetupMapEntityVisibility
ALPHA, PLAIN, MOST = 0x6112EC, 0x611168, 0x611160       # CVisibilityPlugins::RenderEntity calls CalculateFadingAtomicAlpha; its 0.8
LIST = ((0x610A54, 0x38600FA0, 0x3C600001), (0x610A74, 0x390000C8, 0x39000258), (0x610A90, 0x38A00F8C, 0x38A02ECC),
        (0x610ADC, 0x386007D0, 0x38601770), (0x610AEC, 0x60000000, 0x3920012C), (0x610B10, 0x7FE903A6, 0x7D2903A6), (0x610B18, 0x38A007BC, 0x38A0175C))     # room for 600 see-through things, not 200, and 64 KB with what fartrees.c keeps behind them; 300 of what is under water, not 100 (r9: the next list counts with r31)
ENTITY = 0x611250                                       # CVisibilityPlugins::RenderEntity
MADE = 0x3CE810                                         # ProcSurfaceInfo_c::AddObject returns the new plant
# CEntity's constructor: the last byte of a new entity (0x37) is 1, "nothing of it is there yet", not what stood in that memory before
NEW = ((0x332528, 0x60000000, 0x38800001), (0x332538, 0x9BDF0034, 0xB3DF0034), (0x33253C, 0x9BDF0035, 0x989F0037))     # li r4,1; sth r30,0x34(r31); stb r4,0x37(r31)
CELLS, CELL = 48, 128
# shrubs of the map (and palms in tubs, cacti) that come up 46 to 105 m in front of the player: seen from here on instead, before the camera's multiplier
LOW = {100: "sand_combush02 sand_combush03 sand_combush1 sm_bush_large_1 sm_bush_small_1", 120: "sm_des_cactflr sm_des_cact_bsh sm_des_cactiigrp sm_descactiigrpb sm_des_josh_sm2 sm_des_josh_sml1 sjmcacti1",
       80: "genveg_bush07 kb_planter+bush2 sm_des_bush1 veg_palmkb1 veg_palmkb2 veg_palmkb3 veg_palmkb4 veg_palmkb5 veg_palmkb7 veg_palmkb13 veg_palmkbb11"}


def shrubs(data):
    want = {n: far for far, l in LOW.items() for n in l.split()}
    return [x for i, m in sorted(maplights.models(data).items()) if m[0].lower() in want for x in (i, want[m[0].lower()])] + [0, 0]


# small plants, to come into view over a longer way: fartrees.c, plant()
SMALL = re.compile("new_bush|sand_(comb|josh)|sm_|genveg|veg_|dead_tree|vgsn_(nitree|flwr)|sjm(palm|cacti)|pinetree|elm|kb_planter|sfx_(win)?plant|hazel|cj_bush|grass(plant|house)|pinebg|aw_streettree|vgs_palm|tree_hipoly")


def small(data, trees):
    """two bits a model: 1 a tree with a picture, 2 a small plant"""
    b = bytearray(5000)
    for i, m in maplights.models(data).items():
        k = 1 if i in trees else 2 if SMALL.match(m[0].lower()) and maplights.drawn(m[2]) <= 300 else 0
        if i < 20000: b[i >> 2] |= k << 2 * (i & 3)
    return bytes(b)


QUIET = ((0x3339F0, 0xF821FD41), (0x332580, 0xF821FF01))        # CEntity::CreateEffects, DestroyEffects: not for the entities of better() in fartrees.c
SLOTS, SLOT_BYTES = 12000 + 42272, 128 * 64             # from *0xc10558
FULL = 47                                               # so many lines of trees.txt have a whole cell, the others a quarter


WIDE = "vbg_fir_copse sm_veg_tree7vbig elmtreegrn2_hi sm_veg_tree4_vbig veg_bevtree1 sm_vegvbbig sm_vegvbbigbrn elmsparse_hi".split()      # the widest: 128 x 128 points each, in the last quarter, by day, by night and white side by side; as in steps/treemods.py


def pictures():
    """{model: (cell, half width, low, top, [brightness of its pictures by day and night, vertex colours' mean by day and night])}"""
    out = {}
    for l in open(os.path.join(HERE, "fartrees", "trees.txt")):
        if not l.startswith("#"):
            n, *v = l.split(); v = [float(x) for x in v]
            k = len(out); q = k - FULL                      # column in 32 points, row in 64, a quarter of a cell
            cell = (k % 16) * 2 | k // 16 * 2 << 5 if q < 0 else ((FULL + q // 4) % 16) * 2 + q % 2 | ((FULL + q // 4) // 16 * 2 + q % 4 // 2) << 5 | 0x200
            if n in WIDE: q = WIDE.index(n); cell = q % 2 * 12 | q // 2 * 2 << 5 | 0x400
            out[n] = (cell, *v[:3], [round(x) for x in v[3:7]])
    return out


def ps3_places(folder):
    """The places of the PS3's own map: it has some 800 trees more than the PS2's."""
    usr = next((d for d in (os.path.join(folder, "USRDIR"), os.path.join(folder, "PS3_GAME", "USRDIR"), folder) if os.path.isfile(os.path.join(d, "PS3Data.obb"))), None)
    assert usr, "no PS3Data.obb in your PS3 game folder"
    with zipfile.ZipFile(os.path.join(usr, "PS3DataMain.obb")) as z:
        for name in z.namelist():
            if not name.lower().endswith(".ipl"): continue
            on = False
            for l in z.read(name).decode("latin1").splitlines():
                l = l.split("#")[0].strip()
                if l.lower() in ("inst", "end"): on = l.lower() == "inst"
                elif on and l:
                    c = [x.strip() for x in l.split(",")]; yield int(c[0]), int(c[2]), tuple(map(float, c[3:6])), tuple(map(float, c[6:10]))
    with zipfile.ZipFile(os.path.join(usr, "PS3Data.obb")) as z, z.open("texdb/gta3.img") as f:
        n = struct.unpack("<4sI", f.read(8))[1]; t = f.read(32 * n); parts = []
        for i in range(n):
            if t[32 * i + 8:32 * i + 32].split(b"\0")[0].lower().endswith(b".ipl"): parts.append(struct.unpack_from("<IH", t, 32 * i))
        for at, size in sorted(parts):
            f.seek(at * 2048); b = f.read(size * 2048); k, = struct.unpack_from("<I", b, 4); first, = struct.unpack_from("<I", b, 28)
            for i in range(k):
                v = struct.unpack_from("<7f3i", b, first + 40 * i); yield v[7], v[8], v[:3], v[3:7]


def turned(rot, pos, q):
    """4 bytes: how the tree stands (x, y, z of the quaternion x 127, w not under 0) and what the 4 bytes of its place leave over. As the game's loader: a small
    tilt is dropped, the rest is a heading."""
    x, y, z, w = (c / (math.sqrt(sum(a * a for a in rot)) or 1) for c in rot)
    if abs(x) <= .05 and abs(y) <= .05: x = y = 0.; w = min(1., max(-1., w)); z = math.copysign(math.sqrt(1 - w * w), z)
    if w < 0: x, y, z, w = -x, -y, -z, -w
    fine = [min(3, max(0, int(((pos[i] + 3072) * 2 - q[i]) * 4))) for i in (0, 1)] + [min(7, max(0, int(((pos[2] + 32) / .75 - q[2] + .5) * 8)))]
    return struct.pack(">3bB", *(round(c * 127) for c in (x, y, z)), fine[0] << 5 | fine[1] << 3 | fine[2])


def table(game, ps3):
    """(first tree of each cell, trees, types, how they stand): see fartrees.c"""
    pics = pictures(); sub = {n.lower(): n for n in os.listdir(game)}
    m = os.path.join(game, sub["models"]); f, toc = maplights.img(os.path.join(m, next(n for n in os.listdir(m) if n.lower() == "gta3.img")))
    data = os.path.join(game, sub["data"]); ids = maplights.models(data)
    all_ = [p for p in maplights.places(data, f, toc) if p[0] in ids and p[1] & 0xFF in (0, 13)]
    lods = collections.defaultdict(float)                  # a tree's far copy of the game: the picture starts behind that
    for i, _, pos, _, _ in all_:
        if ids[i][0].startswith("lod") and maplights.drawn(ids[i][2]) > 300: lods[tuple(round(c / 2) for c in pos)] = max(lods[tuple(round(c / 2) for c in pos)], maplights.drawn(ids[i][2]))
    low = {n: far for far, l in LOW.items() for n in l.split()}
    have = collections.defaultdict(list)                   # the PS3 map's other trees; those that stand a little elsewhere go to where the PS3 has them
    for k, p in enumerate(all_):
        if ids[p[0]][0] in pics: have[p[0], int(p[2][0] // 4), int(p[2][1] // 4)].append((p[2], k))
    for i, area, pos, rot in ps3_places(ps3):
        if i not in ids or ids[i][0] not in pics or area & 0xFF not in (0, 13): continue
        x, y = int(pos[0] // 4), int(pos[1] // 4)
        near = [k for a in (-1, 0, 1) for b in (-1, 0, 1) for q, k in have.get((i, x + a, y + b), ()) if abs(q[0] - pos[0]) < 1 and abs(q[1] - pos[1]) < 1 and abs(q[2] - pos[2]) < 1.5]
        for k in near: all_[k] = (*all_[k][:2], pos, rot, None)
        if not near: have[i, x, y].append((pos, len(all_))); all_.append((i, area, pos, rot, None))
    seen, types, cells = set(), collections.OrderedDict(), collections.defaultdict(list)
    for i, _, pos, rot, _ in all_:
        name = ids[i][0]
        if name not in pics: continue
        q = [int((c + 3072) * 2) for c in pos[:2]] + [round((pos[2] + 32) / .75)]
        if not (0 <= min(q) and max(q[:2]) < CELLS * CELL * 2 and q[2] < 512): continue
        draw = max(maplights.drawn(ids[i][2]), low.get(name, 0), lods.get(tuple(round(c / 2) for c in pos), 0))
        if (*q, name) in seen: continue
        seen.add((*q, name))
        n = types.setdefault((i, name, draw), len(types))
        cells[q[1] // 256 * CELLS + q[0] // 256].append(((q[0] & 255) << 24 | (q[1] & 255) << 16 | q[2] << 7 | n, turned(rot, pos, q)))
    assert len(types) <= 128, len(types)
    first, out = [], []
    for i in range(CELLS * CELLS):
        first.append(len(out)); out += sorted(cells[i])
    kinds = []; far = {i for i, _, draw in types if draw > 300}     # models with a far copy of the game's own somewhere: no gap before that
    for i, name, draw in types:
        cell, wide, low, top, light = pics[name]
        kinds.append(struct.pack(">4f2H4B", wide, low, top, draw, i, cell | (i in far) << 8, *light))
    return first + [len(out)], [v for v, _ in out], kinds, b"".join(t for _, t in out)


def copies(folder):
    """Of the PS3's own map, the far copies that stand exactly where one ordinary model stands: [far copy << 17 | model << 2 | cost] for those whose every place has the same one, turned the same way,
    and [(x and y, far copy, model, turn, cost)] for single places. Not glass, doors of garages, things lit at night only, or models with other hours than their copy."""
    usr = next(d for d in (os.path.join(folder, "USRDIR"), os.path.join(folder, "PS3_GAME", "USRDIR"), folder) if os.path.isfile(os.path.join(d, "PS3Data.obb")))
    kinds, text, parts, files = {}, {}, [], {}
    def rows(t, *names):
        now = None
        for l in t.decode("latin1").splitlines():
            l = l.split("#")[0].strip(); k = l.lower()
            if k == "end" or re.fullmatch("[a-z0-9]{3,4}", k): now = k
            elif now in names and l: yield [x.strip() for x in l.split(",")]
    with zipfile.ZipFile(os.path.join(usr, "PS3DataMain.obb")) as z:
        for name in z.namelist():
            base = os.path.basename(name.lower())
            if base.endswith(".ide"):
                for c in rows(z.read(name), "objs"): kinds[int(c[0])] = (c[1].lower(), int(c[-1]), None)
                for c in rows(z.read(name), "tobj"): kinds[int(c[0])] = (c[1].lower(), int(c[-3]), (c[-2], c[-1]))
            elif base.endswith(".ipl"): text[base[:-4]] = [(int(c[0]), tuple(map(float, c[3:6])), tuple(map(float, c[6:10])), int(c[10]) if len(c) > 10 else -1) for c in rows(z.read(name), "inst")]
    with zipfile.ZipFile(os.path.join(usr, "PS3Data.obb")) as z, z.open("texdb/gta3.img") as f:
        n = struct.unpack("<4sI", f.read(8))[1]; t = f.read(32 * n)
        for i in range(n): files[t[32 * i + 8:32 * i + 32].split(b"\0")[0].decode("latin1").lower()] = struct.unpack_from("<IH", t, 32 * i)
        for name, (at, size) in sorted(files.items(), key=lambda x: x[1]):
            if name.endswith(".ipl"):
                f.seek(at * 2048); b = f.read(size * 2048); k, = struct.unpack_from("<I", b, 4); first, = struct.unpack_from("<I", b, 28)
                parts.append((name.split("_stream")[0], [(v[7], v[:3], v[3:7], v[9]) for v in (struct.unpack_from("<7f3i", b, first + 40 * i) for i in range(k))]))
        pairs, shared = collections.defaultdict(set), collections.Counter(); all_ = []
        for base, l in [*text.items(), *parts]:
            for e in l:
                if 0 <= e[3] < len(text.get(base, ())): all_.append((e, (base, e[3]))); shared[base, e[3]] += 1
        fits = lambda far, n: far in kinds and n in kinds and not kinds[n][1] & ~0x20E0CD and kinds[far][2] == kinds[n][2]
        single = collections.defaultdict(list)
        for e, k in all_:
            far = text[k[0]][k[1]]; one = shared[k] == 1 and math.dist(e[1], far[1]) <= .1
            pairs[far[0]].add(e[0] if one and abs(sum(a * b for a, b in zip(e[2], far[2]))) >= .9999 else -1)
            if one and fits(far[0], e[0]) and max(abs(e[2][0]), abs(e[2][1])) <= .05: single[far[0]].append((far[1], e[0], e[2]))
        good = {k: min(v) for k, v in pairs.items() if len(v) == 1 and min(v) >= 0 and fits(k, min(v))}
        single = {k: v for k, v in single.items() if k not in good}
        draws = {}
        for n, at, size in sorted((n, *files[kinds[n][0] + ".dff"]) for n in {*good, *good.values(), *single, *(p[1] for v in single.values() for p in v)} if kinds[n][0] + ".dff" in files): draws[n] = (at, size)
        for n, (at, size) in sorted(draws.items(), key=lambda x: x[1]):
            f.seek(at * 2048); b = f.read(size * 2048); i = b.find(b"\x0e\x05\0\0"); m = struct.unpack_from("<I", b, i + 16)[0] if i >= 0 else 1; draws[n] = m
    out, lone, cost = [], [], lambda more: 0 if more <= 2 else 1 if more <= 5 else 2 if more <= 11 else 3
    for far, n in sorted(good.items()):
        if draws.get(far) is None or draws.get(n) is None: continue
        out.append(far << 17 | n << 2 | cost(draws[n] - draws[far]))
    for far, l in single.items():
        for at, n, q in l:
            if draws.get(far) is None or draws.get(n) is None: continue
            turn = (-2 if q[2] >= 0 else 2) * math.acos(max(-1, min(1, q[3])))      # CFileLoader::LoadObjectInstance
            x, y = (int((c + 3072) * 4) for c in at[:2])
            lone.append((x << 16 | y, far, n, round(turn / math.tau * 65536) & 0xFFFF, cost(draws[n] - draws[far])))
    return out, sorted(lone)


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


def main(src, dst, gta_dat, ps3):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    first, trees, kinds, turns = table(os.path.dirname(os.path.dirname(os.path.abspath(gta_dat))), os.path.dirname(os.path.abspath(ps3)))
    pairs, lone = copies(os.path.dirname(os.path.abspath(ps3)))
    assert len(trees) > 4000, "your PS2 folder has only %d trees: is it the whole game?" % len(trees)
    blob, ext = b"", {}
    for name, b in (("TREES", struct.pack(">%dI" % len(trees), *trees)), ("TYPES", b"".join(kinds)), ("FIRST", struct.pack(">%dH" % len(first), *first)), ("CELL_OF", b"".join(struct.pack(">H", bisect.bisect_right(first, i) - 1) for i in range(0, len(trees), 16))), ("TURNS", turns), ("PAIRS", struct.pack(">%dI" % len(pairs), *pairs)), ("PLACES", b"".join(struct.pack(">I4H", *p) for p in lone))):
        blob += bytes(-len(blob) % 4); ext[name] = base + len(blob); blob += b
    blob += bytes(-len(blob) % 16)
    call = lambda va, to: 0x48000001 | (to - va) & 0x3FFFFFC
    def called(va):
        w = struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
        assert w & 0xFC000003 == 0x48000001, hex(va)
        return va + ((w & 0x3FFFFFC) ^ 0x2000000) - 0x2000000
    clock = called(CLOCK)
    assert clock == COLOURS or clock >= cavelib.NEWBASE, "the far clip's call goes somewhere unknown"
    assert called(LISTS) == START, "the call at the start of ConstructRenderList is taken"
    assert called(UNDER) == WET, "the call of RenderFadingInUnderwaterEntities is taken"
    assert called(SCENE) == FADING, "the call of RenderFadingInEntities is taken"
    low = shrubs(os.path.dirname(os.path.abspath(gta_dat)))
    ext["SHRUBS"] = base + len(blob); blob += struct.pack(">%dH" % len(low), *low) + bytes(-2 * len(low) % 4)
    ext["KIND"] = base + len(blob); blob += small(os.path.dirname(os.path.abspath(gta_dat)), {struct.unpack_from(">H", k, 16)[0] for k in kinds})
    stubs, at = asm(base + len(blob), [*stub("render_state", 0x73D2C), *stub("flush", 0x5FEE04), *stub("fading_in", FADING), *stub("under", WET), *stub("visible", VISIBLE), *stub("plain", PLAIN), *stub("draw_entity", ENTITY), *stub("request", 0x198B10), *stub("building", 0x1279B0), *stub("create", 0x33424C), *stub("destroy", 0x332814), *stub("add", 0x36A21C)])
    blob += stubs
    group = base + len(blob); blob += bytes(16)
    code, c = link32(compiled(), base + len(blob), dict(ext, KINDS=len(kinds), PAIRS_ALL=len(pairs), PLACES_ALL=len(lone), GROUP_DRAW=group, LEAF_DRAW=group + 8, **at))
    blob += code + bytes(-len(code) % 4)
    entry, lab = asm(base + len(blob), ["scene:", *ENTER, ("bl", c["far_trees"]), *LEAVE, BLR,
                                        "wet:", *ENTER, ("bl", c["far_under"]), *LEAVE, BLR,
                                        "group:", *ENTER, ("bl", c["draw_group"]), *LEAVE, BLR,
                                        "leaf:", *ENTER, ("bl", c["draw_leaf"]), *LEAVE, BLR,
                                        # r3 entity, r4 its model, r6 may load, f1 distance; alpha: r3 model, r4 entity, f1 distance
                                        "near:", *ENTER, ("bl", c["comes_near"]), *LEAVE, BLR,
                                        "far:", *ENTER, ("bl", c["comes_far"]), *LEAVE, BLR,
                                        "alpha:", *ENTER, ("bl", c["how_much"]), *LEAVE, BLR,
                                        # r31 the new EntityItem_c: its entity + 8; time in ms 0xa77df0
                                        "made:", D(32, 3, 31, 8), D(15, 4, 0, 0xA7), D(32, 4, 4, 0x7DF0), 0x5484D97E, D(24, 4, 4, 0x8000), D(44, 4, 3, 0x20), mr(3, 31), ("b", MADE + 4),

                                        # r3 an entity: one of ours has no effects. r12 = where it lies behind SLOTS
                                        *(w for i, (va, old) in enumerate(QUIET) for w in ("quiet%d:" % i, D(15, 12, 0, 0xC1), D(32, 12, 12, 0x558), 0x7D8C1850, D(15, 12, 12, -(SLOTS + 0x8000 >> 16) & 0xFFFF),
                                            D(14, 12, 12, -SLOTS & 0xFFFF), D(10, 0, 12, SLOT_BYTES), 0x4D800020, old, ("b", va + 4))),

                                        "clock:", *ENTER, ("bl", clock), ("bl", c["far_day"]), *LEAVE, BLR,
                                        "list:", *ENTER, ("bl", START), ("bl", c["shorter"]), *LEAVE, BLR])
    blob += entry
    blob = bytearray(blob); struct.pack_into(">4I", blob, group - base, lab["group"], 0x7855E8, lab["leaf"], 0x7855E8)
    cavelib.commit(d, base, blob)
    for va, new in ((SCENE, "scene"), (UNDER, "wet"), (CLOCK, "clock"), (LISTS, "list")):
        struct.pack_into(">I", d, cavelib.fileoff(d, va), call(va, lab[new]))
    for va, old, new in ((NEAR, call(NEAR, VISIBLE), call(NEAR, lab["near"])), (FARS, call(FARS, VISIBLE), call(FARS, lab["far"])),
                         (ALPHA, call(ALPHA, PLAIN), call(ALPHA, lab["alpha"])), (MOST, 0x3F4CCCCD, 0x3F800000), (MADE, 0x63E30000, call(MADE, lab["made"]) & ~1),
                         *((va, old, call(va, lab["quiet%d" % i]) & ~1) for i, (va, old) in enumerate(QUIET))):
        o = cavelib.fileoff(d, va); assert struct.unpack_from(">I", d, o)[0] == old, hex(va)
        struct.pack_into(">I", d, o, new)
    for va, old, new in LIST + NEW:
        o = cavelib.fileoff(d, va); assert struct.unpack_from(">I", d, o)[0] == old, hex(va)
        struct.pack_into(">I", d, o, new)
    ph = cavelib._hdr(d, 1); off = ph[2] + NAMES - ph[3]
    assert not any(d[off:off + 26]), "name 8 of the coronas is taken"
    d[off:off + len(NAME)] = NAME
    open(dst, "wb").write(d)
    print("fartrees: %d far copies with a model, %d places of others, %d trees of %d kinds, %d bytes at %#x, scene %#x, clock %#x, far_trees %#x" % (len(pairs), len(lone), len(trees), len(kinds), len(blob), base, lab["scene"], lab["clock"], c["far_trees"]))


if __name__ == "__main__":
    main(*sys.argv[1:5])
