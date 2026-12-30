"""The fluffy clouds and the light of explosions of GTA Vice City (2026-12-29). Args: IN.ELF OUT.ELF. NOT as San Andreas on the PS2: optional.

Clouds: Vice City (PS2, SLUS-20552) CClouds::Render 0x32ae00 draws 37 clouds round the camera ("cloudmasked", lighter above than below,
reddish near the sun) and a reddish light on them ("cloudhilit"). San Andreas has the texture, the turning (0xbb054c, 0xbb0550) and
SunBlockedByClouds (0xbb2270), but no longer the loop. Ours runs between the low clouds and the rainbow (the flush at 0x5c5d44). Their
colours follow San Andreas's own sky (0xa77590, 0xa77596) in the proportions of Vice City's timecyc.dat, in every weather, since 1.1.0;
in fog and sandstorm there are none. Before: Vice City's own colours, and no clouds in extra sunny weather.
Since 1.2.0 they hang fixed over the map, 90 of them at 2000 to 2700 m, instead of in a ring round the camera: they do not follow the player,
do not turn with the camera and never lie below somebody in a plane.
Low clouds, San Andreas's own (loop 0x5c5c78..0x5c5d40, left out): since 1.3.0 ours draws them, fixed over the map as well. The game's lay in
a ring 800 m round the camera and vanished on the PS3 whenever that was beyond the far clip.
Since 1.4.0 no cloud is a sprite any more: each is a flat piece of 5 x 5 cells in the world, every corner through the view matrix, so it stays
where it is when the camera turns or its view opens with the speed.
Since 1.5.0 they move by the game's clock: carried by the wind (about 23 m/s; 4 m/s before looked still), turning as Vice City's do, and swaying.
Explosions: CExplosion::Update 0x146610 gives each explosion a flickering star and a ring as large as its growing radius.
Its seven lens flares (CCoronas::Render 0x2be3d4) are left out on purpose since 1.0.2, the star of cars and boats since 1.0.3 (ring only). Boats and helicopters get Vice City's radius and time.
San Andreas (PS3 0x616750) kept radius, growth and the point light, not the coronas: ours come first at 0x616a68 (cars, boats) and
0x616ae0 (grenades, rockets, helicopters, mines, barrels). Molotovs have none, as in Vice City.
Textures: names 6 and 7 of the list of coronas (0x7c8f38), empty in San Andreas, become "coronaringa" (the game has it, unused) and
"cloudhilit", which CCoronas::Init 0x5cbac0 loads. cloudhilit comes from the player's own Vice City disc (MODELS/PARTICLE.TXD) and goes in
texdb/txd without alphamode; without it the clouds only miss the reddish light.
The C code is PPC32 (clang)."""
import os, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib
from patch_ps2hud import TOOLS, checked, BLR, D, ENTER, LEAVE, MFLR, NOP, addi, asm, link32, mr, std, stdu, stub

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vceffects")
FLUSH = 0x5FEE04                                         # CSprite::FlushSpriteBuffer
LOOP = 0x5C5C78                                          # twelve low clouds of the game, up to 0x5c5d44; r19 (the camera), which the rainbow needs, is ready here
NAMES = 0x7C8F38                                         # ten names of 26 letters
li = lambda t, v: D(14, t, 0, v)
lis = lambda t, v: D(15, t, 0, v)
lwz = lambda t, o, a: D(32, t, a, o)
ld = lambda t, o, a: D(58, t, a, o)
W = 0x120


def compiled():
    """vceffects.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="vceffects_"), "vceffects.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Oz", "-fno-inline-functions", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-c",
                    os.path.join(HERE, "vceffects.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    checked(o)
    return o


def wide(name, to, before):
    """a call with more arguments than registers: they lie from r1 + 0x30, eight bytes each, the floats' places counted too. The return
    address stays in our own frame: the C code keeps its numbers right above r1"""
    return [name + ":", stdu(1, -W, 1), MFLR, std(0, W - 0x10, 1), li(0, 0), *before, ("bl", to), NOP, ld(0, W - 0x10, 1), 0x7C0803A6,
            addi(1, 1, W), BLR]


STUBS = [
    # RegisterCorona(id, entity, R, G, B, intensity, position, size, range, type, flare, reflection, sight, trails, angle, neon, pull, bright, fade,
    # from below, white)
    *wide("corona", 0x5CC124, [std(4, 0x78, 1), std(0, 0x80, 1), std(8, 0x88, 1), std(0, 0x90, 1), std(0, 0x98, 1), std(0, 0xA8, 1),
                               std(0, 0xB8, 1), std(0, 0xC8, 1), std(0, 0xD0, 1), li(4, 0), li(8, 255)]),
    *stub("on_screen", 0x5FD3F8), *stub("render_state", 0x73D2C), *stub("flush", FLUSH), *stub("sine", 0x62E2BC, [mr(4, 3)]),
    *stub("atan2_", 0x62BFA4)]


def glue(c):
    return ["clouds:", *ENTER, mr(3, 31), mr(4, 29), mr(5, 27), ("bl", c["clouds"]), *LEAVE, BLR,
            "car:", *ENTER, mr(3, 30), ("bl", c["explosion_car"]), *LEAVE, lis(3, 0xA7), BLR,
            "shell:", *ENTER, mr(3, 30), ("bl", c["explosion_shell"]), *LEAVE, lwz(3, 0, 30), lis(4, 0xA7), BLR]


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    stubs, at = asm(base, STUBS)
    blob, c = link32(compiled(), base + len(stubs), at)
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(stubs) + len(blob), glue(c))
    blob = stubs + blob + code
    cavelib.commit(d, base, blob)
    call = lambda va, to: 0x48000001 | (to - va) & 0x3FFFFFC
    off = cavelib.fileoff(d, LOOP)
    assert struct.unpack_from(">I", d, off)[0] == 0x2C040000, "the loop of the low clouds"           # cmpwi r4, 0
    struct.pack_into(">I", d, off, 0x48000000 | 0x5C5D44 - LOOP)
    for va, old, new in ((0x5C5D44, call(0x5C5D44, FLUSH), lab["clouds"]), (0x616A68, lis(3, 0xA7), lab["car"]),
                         (0x616AE0, lis(4, 0xA7), lab["shell"])):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == old, hex(va)
        struct.pack_into(">I", d, off, call(va, new))
    ph = cavelib._hdr(d, 1)
    off = ph[2] + NAMES - ph[3]
    assert d[off:off + 11] == b"coronastar\0" and not any(d[off + 6 * 26:off + 8 * 26]), "the list of corona names is not there"
    for i, name in ((6, b"coronaringa"), (7, b"cloudhilit")):
        d[off + i * 26:off + i * 26 + len(name)] = name
    open(dst, "wb").write(d)
    print("vceffects: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
