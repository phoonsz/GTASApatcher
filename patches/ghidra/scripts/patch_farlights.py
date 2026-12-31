"""The city's lights from far away (2026-12-30). Args: IN.ELF OUT.ELF GTA.DAT (DATA/GTA.DAT of the player's own PS2 folder: tells where the game is). NOT as on the PS2: optional.

The game lights a lamp only while its model is near: CEntity::ProcessLightsForEntity registers a corona that fades out at 100 m for most lamps,
and only 64 coronas fit. From a tower the city is dark. Here all night lights of the map (2dfx of type light with the night flag, no traffic
lights, which go by another rule) lie in a table of 4 bytes each, read from the player's map files by maplights.py, and one
loop draws them in the game's own sprite buffer at the end of CCoronas::Render (the flush at 0x5cab40, called once a frame):
  - from half a lamp's range on, fading in as the game's corona fades out, up to 2000 m from high up, 1.25 x the far clip in the street;
  - with the depth test, set here: with patch_coronaz.py the sun's corona leaves it off (0.1 showed lamps through walls at sunrise);
    1.0.1: and with 0xc088ec cleared, which the lens flares set: then the flush itself turns the depth test off (0x5fee40);
  - outdoors, by night only (gone when the sun is up), weaker in fog; the size, haze and colour rules are in farlights.c.
The far clip: the call of CTimeCycle::CalcColoursForPoint in Update (0x37ebfc) goes through far_clip: at night and above 40 m up to 200 m more.
patch_farclip.py changes another place (0x37c894, the cap inside it), and by day or in the street its value is not touched.
The game's coronas, their 64 places and the point lights stay as they are. The C code is PPC32 (clang)."""
import collections, os, shutil, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cavelib, maplights
from patch_ps2hud import TOOLS, checked, BLR, ENTER, LEAVE, asm, link32, stub

HOOK, FLUSH = 0x5CAB40, 0x5FEE04
CLOCK, COLOURS = 0x37EBFC, 0x37CF70
BLINK = {3: 512, 4: 1024, 5: 2048}                      # once in 1, 2, 4 seconds; 0 steady, 1 now and then flickering, 11 to 13 slow cycle
CELLS, CELL = 48, 128


def table(game):
    """(first light of each cell, lights, types): see farlights.c"""
    seen, types, cells = set(), collections.OrderedDict(), collections.defaultdict(list)
    for l in maplights.all_lights(game):
        if not l["flags"] & 0x40 or l["mode"] not in (0, 1, 3, 4, 5, 6, 11, 12, 13) or l["tex"] != "coronastar": continue
        if not .05 < l["size"] < 50 or max(l["rgb"]) < 30: continue
        q = [int((c + 3072) * 2) for c in l["pos"][:2]] + [round((l["pos"][2] + 32) / .75)]
        assert 0 <= min(q) and max(q[:2]) < CELLS * CELL * 2 and q[2] < 512, l
        kind = (*l["rgb"], round(l["size"], 2), l["far"], BLINK.get(l["mode"], 0))
        if (*q, kind) in seen: continue
        seen.add((*q, kind))
        n = types.setdefault(kind, len(types))
        cells[q[1] // 256 * CELLS + q[0] // 256].append((q[0] & 255) << 24 | (q[1] & 255) << 16 | q[2] << 7 | n)
    assert len(types) <= 128, len(types)
    first, out = [], []
    for i in range(CELLS * CELLS):
        first.append(len(out)); out += sorted(cells[i])
    return first + [len(out)], out, list(types)


def compiled():
    obj = os.path.join(tempfile.mkdtemp(prefix="farlights_"), "farlights.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-O2", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic", "-fno-unroll-loops",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-c",
                    os.path.join(HERE, "farlights", "farlights.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    checked(o)
    return o


def main(src, dst, gta_dat):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    first, lights_, types = table(os.path.dirname(os.path.dirname(os.path.abspath(gta_dat))))
    assert len(lights_) > 5000, "your PS2 folder has only %d night lights: is it the whole game?" % len(lights_)
    parts = [("LIGHTS", struct.pack(">%dI" % len(lights_), *lights_)),
             ("TYPES", b"".join(struct.pack(">5fI", *t) for t in types)),
             ("FIRST", struct.pack(">%dH" % len(first), *first))]
    blob, ext = b"", {}
    for name, b in parts:
        ext[name] = base + len(blob); blob += b
    blob += bytes(-len(blob) % 16)
    stubs, at = asm(base + len(blob), [*stub("render_state", 0x73D2C), *stub("flush", FLUSH), *stub("colours", COLOURS)])
    blob += stubs
    code, c = link32(compiled(), base + len(blob), dict(ext, **at))
    blob += code + bytes(-len(code) % 4)
    entry, lab = asm(base + len(blob), ["entry:", *ENTER, ("bl", c["far_lights"]), *LEAVE, BLR,
                                          "clock:", *ENTER, ("bl", at["colours"]), ("bl", c["far_clip"]), *LEAVE, BLR])
    blob += entry
    cavelib.commit(d, base, blob)
    call = lambda va, to: 0x48000001 | (to - va) & 0x3FFFFFC
    for va, old, new in ((HOOK, FLUSH, "entry"), (CLOCK, COLOURS, "clock")):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == call(va, old), hex(va)
        struct.pack_into(">I", d, off, call(va, lab[new]))
    open(dst, "wb").write(d)
    print("farlights: %d lights of %d kinds, %d bytes at %#x, entry %#x, clock %#x" % (len(lights_), len(types), len(blob), base, lab["entry"], lab["clock"]))


if __name__ == "__main__":
    main(*sys.argv[1:4])
