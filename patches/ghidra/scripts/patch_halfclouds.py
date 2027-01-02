"""The clouds one flies through, in half the width and height (2026-12-31). Args: IN.ELF OUT.ELF
(after patch_weatherfx.py, which draws them, patch_postfx_render.py --gpu-copy, whose picture is borrowed, patch_moon.py, which gives the blend command its own alpha factors, and patch_alphadual.py)

CClouds::VolumetricCloudsRender 0x5c8490 is the PS2's code (0x2f0b40): up to 180 clouds of three see-through squares, up to 500 m wide, within 600 m.
By a simulation of a flight they cover the screen 23 times on average and up to 85 times inside a group. The PS2 paints 640x448 points, the PS3
1280x720, 3.2 times as many, and the RSX needs more than a frame for the worst places. They are soft pictures: here they go into a picture of
640x360 (a quarter of the points) that is laid over the scene.
  colour = sum of the clouds, each already times its alpha; alpha = the part of the scene that all of them let through (ZERO, ONE_MINUS_SRC_ALPHA,
  from 1). Scene * alpha + colour is then what drawing them one after the other gives, but for the smaller picture and rounding.
  What stands in front of a cloud hides it as before: the scene's depth, every second point, is copied into the small depth by the RSX's 2D part.
Not the same picture to the last point (diechrist agreed 2026-12-31): edges of planes and houses in front of a cloud have steps of two points.
 The picture is a corner of the one the screen effects have (1280x720 with depth, 0x7c9d1c): idle then, filled anew before each use. The first
 version made its own (1.8 MB of video memory, asked for on going outdoors); that build froze on the PS3 there (2026-12-31).
 0x5c8710 (last state set): begin. 0x5c8e24 (states given back): end.
 0x752ac0: the alpha test command with functions 0x110 / 0x111 / 0x112 are our three places in the render thread, all others go on as before.
Thick grass (2026-12-31, --with a patch_grassdraw_ps2.py that has the two words GRASS): the same, measured on a PS3 in the woods, where the plants cover the screen
 3 to 8 times and the RSX needed more than a frame. The PS2 paints it with 640x448 points. From 600 plants in the picture on, back under 400. Grass so
 solid that it hides what is behind it still does so for other grass, but not for what is drawn later (coronas, clouds).
 0x752a98: while the small picture is drawn on, the plain blend SRC_ALPHA / ONE_MINUS_SRC_ALPHA gets the alpha factors of above, whoever asks for it.
 0x54138: things drawn without blending (trunks) get alpha 0 in it; they came out bright and see-through (floresta_13 on the PS3).
Depth range: selecting a target (0x55938) sets depth = z / 2 + 1 / 2, the game's viewport command 0x1e sets depth = z. The first versions used that
 command: all drawn behind it counted as twice as near (wheat over a parked Hydra, its engine fire over the wings; seen by diechrist 2026-12-31).
Ferns and bushes (2026-12-31): measured on a PS3 in the woods, 22.8 of 37.7 ms of the chip went into what is see-through, 2.2 into the grass. The plants of
 procobj.dat have up to 1285 square metres of see-through leaves each. They are left out of the walk through the see-through things (0x36bf90; until floresta_9 it was 0x36bfc4, the things under water: no fern was ever caught) and drawn
 into the same small picture right before the grass (around the one call of it, by the scene or by patch_framelog.py's stub), so that ferns and grass still hide each other. Only when their
 leaves would cover the whole screen once, or when the grass is thick. Same order and states as before.
Trees (2026-12-31, second part): with the camera in a bush a PS3 still fell to 20 pictures a second. 10 ms went into leaves in full size: the small trees of procobj.dat
 (881 to 895) and the big trees near by (731, 735: 5600 to 6700 square metres of leaves, at 13 m ten screens full, each drawn in two passes). The small ones now go with the ferns; the
 big ones too, but only while the ferns would cover the screen 16 times (until under 10) and the tree itself once.
Outlines (2027-01-01): people in the grass had a bare outline, two points wide: the smooth laying over mixes points of the small picture that lie on the person, where
 there is no grass, into the points beside them. The grass is laid over by a program of ours (halfclouds/edges.py), that lets each of the four small points count by how near its
 depth is to the point's own. Its code goes into video memory once (928 bytes, the game's way, 0x53230); the scene's depth is read as a texture (unit 7).
 0x4f170: the fragment program is chosen; ours takes the place of the quad's between our commands 0x113 and 0x114. The clouds are laid over as before.
Mist that went away at once (2027-01-02): the eye flies through a sheet, and the yellow or white over the whole picture was gone from one picture to the next (the PS2's code does
 the same). 0x5c8c50: a sheet fades over its last 40 m. Not the PS2's, asked for by diechrist.
Without that picture, or when the scene is not in its own 1280x720 target, the clouds are drawn as before."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "halfclouds"))
import edges
from patch_ps2tabs import NOP, BLR, MFLR, MTLR, BR, ENTER, LEAVE, TOOLS, addi, asm, checked, cmpwi, ld, link32, lwz, std, stdu, stub

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "halfclouds")
STATE = 0xC2D280
RS_SET, STATES_BACK, ALPHA_OPD, BLEND_OPD = 0x73D2C, 0x5E1110, 0x752AC0, 0x752A98
OWN = STATE + 116                                                       # State.own
GRASS = 0xC33BE0                                                        # grass patch: "HALF", 0, then the two places it calls (0 = none)
GAME = {"mutex_lock": 0x1AEE4, "mutex_unlock": 0x1AF10, "queue_run": 0x56EEC, "queue_wrap": 0x57A70,
        "select_target": 0x5685C, "rs_set": RS_SET, "rs_get": 0x73DAC, "im2d": 0x60BF50, "ambient": 0x60D048, "no_sun": 0x60CF00, "walk_all": 0x6116B4,
        "video": 0x10A90, "copy": 0x643874, "offset": 0x6FD1EC, "program": 0x630A14, "texture": 0x630DD4, "tex_edges": 0x6387D8, "tex_on": 0x6388C8, "tex_filter": 0x638708}
STUBS = [w for n, a in GAME.items() for w in stub(n, a, toc=n == "offset")] + [
    "gcm_room:", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), std(2, 0x28, 1), lwz(9, 0xC, 3), lwz(0, 0, 9), 0x7C0903A6, lwz(2, 4, 9),
    0x4E800421, ld(2, 0x28, 1), ld(0, 0x80, 1), MTLR, addi(1, 1, 0x90), BLR,
    "draw:", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), std(2, 0x28, 1), lwz(9, 4, 3), 0xC0230008, lwz(0, 0, 9), 0x7C0903A6, lwz(2, 4, 9), lwz(3, 0, 3),   # as 0x6116dc
    0x4E800421, ld(2, 0x28, 1), ld(0, 0x80, 1), MTLR, addi(1, 1, 0x90), BLR]
WALK = 0x36BF90, 0x6116B4                                               # CRenderer::RenderFadingInEntities 0x36bf44: the only call of the walk (0x36bfa8 is the one for things under water)


MIST = 0x5C8C50                                                         # fmuls f1,f1,f18: how dense one of a cloud's three sheets is


def mist(at):
    """That times min(1, metres from the eye to the sheet / 40). x, y, z from the eye to the cloud: f22, f21, f20; the sheet's normal: r19 - 12 + 0x151c. The loop's end is decided in cr0: no compare here.
    at: 1 / 40 and 1. Free here: r5, f2 to f5, loaded again before they are used."""
    D = lambda o, t, a, d: o << 26 | t << 21 | a << 16 | d & 0xFFFF
    F = lambda t, a, b, c, x, o=59: o << 26 | t << 21 | a << 16 | b << 11 | c << 6 | x << 1
    return [D(48, 4, 19, 0x1510), D(48, 5, 19, 0x1514), F(2, 22, 0, 4, 25), D(48, 4, 19, 0x1518), F(2, 21, 2, 5, 29), F(2, 20, 2, 4, 29), 0xFC401210,     # fabs f2,f2
            D(15, 5, 0, at + 0x8000 >> 16), D(48, 3, 5, at), F(2, 2, 0, 3, 25), D(48, 3, 5, at + 4), F(4, 2, 3, 0, 20), F(2, 4, 2, 3, 23, 63), F(1, 1, 0, 18, 25), F(1, 1, 0, 2, 25)]


def compiled():
    tmp = tempfile.mkdtemp(prefix="halfclouds_"); obj = os.path.join(tmp, "h.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec", "-Os", "-ffreestanding",
                    "-fno-builtin", "-fno-pic", "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-msoft-float", "-DSTATE=%#xu" % STATE, *(["-DLOG=" + os.environ["HALF_LOG"]] if os.environ.get("HALF_LOG") else []),      # HALF_LOG=0xC2D080: with patch_framelog.py
                    "-c", os.path.join(HERE, "halfclouds.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read(); shutil.rmtree(tmp, ignore_errors=True); checked(o)
    return o


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    for va, to in ((0x5C8710, RS_SET), (0x5C8E24, STATES_BACK)): assert word(va) == call(va, to), hex(va)
    assert word(0x53D24) >> 26 == 18 and word(0x541A4) >> 26 == 18, "patch_moon.py must be there first"
    assert word(0x344FAC) != call(0x344FAC, 0x604510), "patch_weatherfx.py must be there first"
    assert word(WALK[0]) == call(*WALK) and word(0x77AD88) == 0x611250, "walk through what is see-through, RenderEntity"
    vas = [i + 0x10000 if i < 0x7BA820 else i - 0x7C0000 + 0xC30000 for i in range(0, len(d) & ~3, 4) if d[i] & 0xFC == 0x48 and d[i + 3] & 3 == 1 and not 0x7BA820 <= i < 0x7C0000]
    to = lambda va: va + ((word(va) & 0x3FFFFFC ^ 0x2000000) - 0x2000000)
    lawn = [va for va in vas if GRASS - 0xE0 <= to(va) < GRASS and not GRASS - 0xE0 <= va < GRASS + 0x12000] if word(GRASS) == 0x48414C46 else []
    assert len(lawn) == (word(GRASS) == 0x48414C46), "one call of the grass"
    old, blend = word(ALPHA_OPD), word(BLEND_OPD)
    grass = word(GRASS) == 0x48414C46
    base = cavelib.cave(d)
    stubs, at = asm(base, STUBS)
    prog = edges.blob(); stubs += bytes(-(base + len(stubs)) % 16)
    at |= {"EDGES": base + len(stubs), "EDGES_SIZE": base + len(stubs) + 24}      # +24: the size of the code
    stubs += prog
    stubs += bytes(-(base + len(stubs)) % 4); near = base + len(stubs); stubs += struct.pack(">2f", 1 / 40, 1.)
    blob, c = link32(compiled(), base + len(stubs), at)
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(stubs) + len(blob), [
        "begin:", *ENTER, ("bl", RS_SET), NOP, ("bl", c["begin"]), *LEAVE, BLR,
        "end:", *ENTER, ("bl", c["end"]), ("bl", STATES_BACK), NOP, *LEAVE, BLR,
        "alpha:", lwz(9, 0, 3), lwz(9, 0, 9), *[w for f in range(0x110, 0x115) for w in (cmpwi(9, f), ("beq", "ours"))], ("b", old),
        "ours:", *ENTER, ("bl", c["marker"]), *LEAVE, BLR,
        "blend:", 0x3D200000 | OWN + 0x8000 >> 16, lwz(0, OWN & 0xFFFF, 9), cmpwi(0, 0), ("beq", "plain"), lwz(9, 0, 3), lwz(0, 0, 9), cmpwi(0, 4), ("bne", "plain"),
        lwz(0, 4, 9), cmpwi(0, 5), ("bne", "plain"), 0x3C000006, 0x60000104, 0x90090000, "plain:", ("b", blend),
        "grass0:", *ENTER, ("bl", c["grass_begin"]), *LEAVE, BLR, "grass1:", *ENTER, ("bl", c["grass_end"]), *LEAVE, BLR,
        "chosen:", *ENTER, ("bl", c["chosen"]), *LEAVE, BLR,
        "fading:", *ENTER, ("bl", c["fading"]), *LEAVE, BLR,
        "blending:", *ENTER, ("bl", c["blending"]), *LEAVE, BLR,
        "mist:", *mist(near), ("b", 0x5C8C54),
        "lawn:", *ENTER, ("bl", c["ferns_begin"]), ("bl", to(lawn[0]) if lawn else 0x12F27C), NOP, ("bl", c["ferns_end"]), *LEAVE, BLR])
    blob = stubs + blob + code
    cavelib.commit(d, base, blob)
    for va, to in ((0x5C8710, "begin"), (0x5C8E24, "end")): struct.pack_into(">I", d, cavelib.fileoff(d, va), call(va, lab[to]))
    struct.pack_into(">I", d, cavelib.fileoff(d, ALPHA_OPD), lab["alpha"])
    assert word(MIST) == 0xEC2104B2 and [word(MIST - 0x2C + 4 * i) for i in (0, 1, 3)] == [0xC0830004, 0xC0A30000, 0xC0830008], "the clouds' sheets"
    struct.pack_into(">I", d, cavelib.fileoff(d, MIST), call(MIST, lab["mist"]) & ~1)
    assert word(0x4F170) == call(0x4F170, 0x630A14), "fragment program chosen"
    struct.pack_into(">I", d, cavelib.fileoff(d, 0x4F170), call(0x4F170, lab["chosen"]))
    if grass:
        struct.pack_into(">I", d, cavelib.fileoff(d, BLEND_OPD), lab["blend"])
        assert word(0x54138) == call(0x54138, 0x637EC4), "blending on or off"
        struct.pack_into(">I", d, cavelib.fileoff(d, 0x54138), call(0x54138, lab["blending"]))
        struct.pack_into(">2I", d, cavelib.fileoff(d, GRASS + 8), lab["grass0"], lab["grass1"])
        for va, to in ((WALK[0], "fading"), (lawn[0], "lawn")): struct.pack_into(">I", d, cavelib.fileoff(d, va), call(va, lab[to]))
    open(dst, "wb").write(d)
    print("halfclouds: %d bytes at %#x" % (len(blob), base), {k: hex(v) for k, v in lab.items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
