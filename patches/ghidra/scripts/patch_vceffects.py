"""The fluffy clouds of GTA Vice City (2026-12-29). Args: IN.ELF OUT.ELF. NOT as San Andreas on the PS2: optional.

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
Explosions: up to 1.5.0 they had Vice City's ring and flash (0x616a68, 0x616ae0). Gone since 1.6.0, the workspace owner's choice: it did not
suit the game. Explosions are San Andreas's own again.
Texture: name 7 of the list of coronas (0x7c8f38), empty in San Andreas, becomes "cloudhilit", which CCoronas::Init 0x5cbac0 loads. It comes
from the player's own Vice City disc (MODELS/PARTICLE.TXD) and goes in texdb/txd without alphamode; without it the clouds only miss the
reddish light.
The C code is PPC32 (clang)."""
import os, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib
from patch_ps2hud import TOOLS, checked, BLR, ENTER, LEAVE, asm, link32, mr, stub

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vceffects")
FLUSH = 0x5FEE04                                         # CSprite::FlushSpriteBuffer
LOOP = 0x5C5C78                                          # twelve low clouds of the game, up to 0x5c5d44; r19 (the camera), which the rainbow needs, is ready here
NAMES = 0x7C8F38                                         # ten names of 26 letters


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


STUBS = [
    *stub("on_screen", 0x5FD3F8), *stub("render_state", 0x73D2C), *stub("flush", FLUSH), *stub("sine", 0x62E2BC, [mr(4, 3)]),
    *stub("atan2_", 0x62BFA4)]


def glue(c):
    return ["clouds:", *ENTER, mr(3, 31), mr(4, 29), mr(5, 27), ("bl", c["clouds"]), *LEAVE, BLR]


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
    off = cavelib.fileoff(d, 0x5C5D44)
    assert struct.unpack_from(">I", d, off)[0] == call(0x5C5D44, FLUSH), "the flush after the low clouds"
    struct.pack_into(">I", d, off, call(0x5C5D44, lab["clouds"]))
    ph = cavelib._hdr(d, 1)
    off = ph[2] + NAMES - ph[3]
    assert d[off:off + 11] == b"coronastar\0" and not any(d[off + 7 * 26:off + 8 * 26]), "the list of corona names is not there"
    d[off + 7 * 26:off + 7 * 26 + 10] = b"cloudhilit"
    open(dst, "wb").write(d)
    print("vceffects: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
