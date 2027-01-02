"""The city's lights from far away (2026-12-30). Args: IN.ELF OUT.ELF GTA.DAT (DATA/GTA.DAT of the player's own PS2 folder: tells where the game is). NOT as on the PS2: optional.

The game lights a lamp only while its model is near: CEntity::ProcessLightsForEntity registers a corona that fades out at 100 m for most lamps,
and only 64 coronas fit. From a tower the city is dark. Here all night lights of the map (2dfx of type light with the night flag, no traffic
lights, which go by another rule) lie in a table of 4 bytes each, read from the player's map files by maplights.py, and one
loop draws them in the game's own sprite buffer at the end of CCoronas::Render (the flush at 0x5cab40, called once a frame):
  - from half a lamp's range on, fading in as the game's corona fades out, up to 2000 m from high up, 1.25 x the far clip in the street;
  - with the depth test, set here: with patch_coronaz.py the sun's corona leaves it off (0.1 showed lamps through walls at sunrise);
    1.0.1: and with 0xc088ec cleared, which the lens flares set: then the flush itself turns the depth test off (0x5fee40);
  - outdoors, in the hours of the game's own lamps (on from 20 to 21, off from 6 to 7; the few with the day flag always), nearer in fog;
    the size, haze and colour rules are in farlights.c.
1.1.0: - The call of CCoronas::Render in RenderEffects (0x344f84) goes through coronas(): the sprites' depth now uses the near clip the picture
    was drawn with. RenderScene moves the camera's by 2^-14 of the far clip, CDraw's 0xbb3190 stays: lamps, ours and the game's, lay behind
    the ground when seen from above and came and went with the camera's angle. The PS2 has no such shift.
  - A lamp's range is at most the draw distance of its model: the game lights it only while the model is drawn, so 1012 lamps (the railway
    bridge of San Fierro: range 800, drawn to 200) were dark between that and half their range.
1.1.1: a lamp behind a wall or under a floor no longer shines through it (bare() in farlights.c); CWorld::GetIsLineOfSightClear 0x382ef0.
1.1.2: the lamps of tall towers fade out where the drawn map ends: they stood in the sky without their tower.
The far clip: the call of CTimeCycle::CalcColoursForPoint in Update (0x37ebfc) goes through far_clip: at night and above 40 m up to 200 m more.
patch_farclip.py changes another place (0x37c894, the cap inside it), and by day or in the street its value is not touched.
The game's coronas, their 64 places and the point lights stay as they are. The C code is PPC32 (clang)."""
import collections, os, shutil, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cavelib, maplights
from patch_ps2hud import TOOLS, checked, BLR, ENTER, LEAVE, asm, link32, stub

HOOK, FLUSH = 0x5CAB40, 0x5FEE04
EFFECTS, RENDER = 0x344F84, 0x5CA148
CLOCK, COLOURS = 0x37EBFC, 0x37CF70
BLINK = {3: 512, 4: 1024, 5: 2048}                      # once in 1, 2, 4 seconds; 0 steady, 1 now and then flickering
CELLS, CELL = 48, 128


def blink(l):
    """see DAY and CYCLE in farlights.c; the cycle starts by the place of the model, as in CEntity::ProcessLightsForEntity"""
    if l["mode"] > 10: b = 1 << 30 | int((l["mode"] - 11) * 3333 + l["base"][0] * 20 + l["base"][1] * 10) % 10000
    else: b = BLINK.get(l["mode"], 0)
    if l["pos"][2] - l["base"][2] > 25 and l["pos"][2] > 60: b |= 1 << 29       # TOWER
    return b | (l["flags"] & 0x20) << 26


def table(game):
    """(first light of each cell, lights, types): see farlights.c"""
    seen, types, cells = set(), collections.OrderedDict(), collections.defaultdict(list)
    for l in maplights.all_lights(game):
        if not l["flags"] & 0x40 or l["mode"] not in (0, 1, 3, 4, 5, 6, 11, 12, 13) or l["tex"] != "coronastar": continue
        if not .05 < l["size"] < 50 or max(l["rgb"]) < 30: continue
        q = [int((c + 3072) * 2) for c in l["pos"][:2]] + [round((l["pos"][2] + 32) / .75)]
        assert 0 <= min(q) and max(q[:2]) < CELLS * CELL * 2 and q[2] < 512, l
        kind = (*l["rgb"], round(l["size"], 2), min(l["far"], l["draw"]), blink(l))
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
    stubs, at = asm(base + len(blob), [*stub("render_state", 0x73D2C), *stub("flush", FLUSH), *stub("colours", COLOURS), *stub("render_coronas", RENDER), *stub("clear", 0x382EF0)])
    blob += stubs
    code, c = link32(compiled(), base + len(blob), dict(ext, **at))
    blob += code + bytes(-len(code) % 4)
    entry, lab = asm(base + len(blob), ["entry:", *ENTER, ("bl", c["far_lights"]), *LEAVE, BLR,
                                          "clock:", *ENTER, ("bl", at["colours"]), ("bl", c["far_clip"]), *LEAVE, BLR,
                                          "effects:", *ENTER, ("bl", c["coronas"]), *LEAVE, BLR])
    blob += entry
    cavelib.commit(d, base, blob)
    call = lambda va, to: 0x48000001 | (to - va) & 0x3FFFFFC
    for va, old, new in ((HOOK, FLUSH, "entry"), (CLOCK, COLOURS, "clock"), (EFFECTS, RENDER, "effects")):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == call(va, old), hex(va)
        struct.pack_into(">I", d, off, call(va, lab[new]))
    open(dst, "wb").write(d)
    print("farlights: %d lights of %d kinds, %d bytes at %#x, entry %#x, clock %#x" % (len(lights_), len(types), len(blob), base, lab["entry"], lab["clock"]))


if __name__ == "__main__":
    main(*sys.argv[1:4])
