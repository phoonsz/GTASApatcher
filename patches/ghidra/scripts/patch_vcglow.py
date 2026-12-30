"""The light of pickups as in GTA Vice City (2026-12-30). Args: IN.ELF OUT.ELF. NOT as on the PS2's San Andreas: optional.

San Andreas kept the code's place and the colours by weapon (Android CPickups::DoPickUpEffects: aWeaponDisplay, bDoLightEffect never read)
but draws no light. Vice City (SLUS-20552, functions 0x314340 and 0x313d80, called from CEntity::PreRender 0x25db30) draws, and
vcglow/vcglow.c does the same:
  weapons and armour: two round rings of light that take turns, a light on the floor, a point light, four soft points along the weapon
  (1.0.1: along its real length; Vice City's stand beside it, see ENDS in vcglow.c);
  other icons (health, information, bribe, save, clothes...): one pink star; money: a green ring and floor light that swell and fade.
Hooks: the calls in CEntity::PreRender (PS3 0x335e30) to DoPickUpEffects 0x20a528 (0x336720) and DoMoneyEffects 0x20b158 (0x336170): the
game's function first, then ours. Mines and hidden packages already glow and stay.
The ring is the texture "coronaringa", which the PS3 has and never uses (64 x 64, Vice City's is 128 x 128): it goes into the empty place 5
of the list of coronas (0x7c8fba) and CCoronas::Init 0x5cbac0 loads it. Star and floor light are the same pictures in both games. No file
of Vice City is needed.
Left out: the short streak Vice City draws behind the star when the camera turns (San Andreas's coronas have no trails).
The C code is PPC32 (clang)."""
import os, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib
from patch_ps2hud import TOOLS, checked, BLR, D, ENTER, LEAVE, MFLR, NOP, addi, asm, link32, mr, std, stdu, stub

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vcglow")
ITEM, MONEY = 0x20A528, 0x20B158
NAME = 0x7C8FBA                                          # tenth of ten names of 26 letters from 0x7c8f38: number 5
li = lambda t, v: D(14, t, 0, v)
lwz = lambda t, o, a: D(32, t, a, o)
stw = lambda t, o, a: D(36, t, a, o)
ld = lambda t, o, a: D(58, t, a, o)
W = 0x120


def compiled():
    """vcglow.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="vcglow_"), "vcglow.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Oz", "-fno-inline-functions", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-c",
                    os.path.join(HERE, "vcglow.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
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
    # StoreStaticShadow(id, 2 = additive, texture, position, front x y, side x y, 0, R, G, B, depth, scale, range, water, up)
    *wide("shadow", 0x5EDF90, [std(0, 0x70, 1), std(6, 0x78, 1), std(7, 0x80, 1), std(8, 0x88, 1), std(0, 0xA8, 1), mr(6, 5), mr(5, 4),
                               li(4, 2)]),
    # AddLight(0 = point, position and direction by value, range, R, G, B, no fog, shines on people and cars, nobody's)
    *wide("light", 0x5DF278, [lwz(4, 0, 3), stw(4, 0x100, 1), lwz(4, 4, 3), stw(4, 0x104, 1), lwz(4, 8, 3), stw(4, 0x108, 1),
                              stw(0, 0x10C, 1), ld(4, 0x100, 1), ld(5, 0x108, 1), li(6, 0), li(7, 0), std(0, 0x78, 1), li(3, 1),
                              std(3, 0x80, 1), std(0, 0x88, 1), li(3, 0)]),
    *stub("rand_", 0x645DFC), *stub("weapon_for_model", 0x2060DC), *stub("sine", 0x62E2BC, [mr(4, 3)])]


def glue(c):
    after = lambda name, game, ours: [name + ":", *ENTER, mr(31, 3), ("bl", game), NOP, mr(3, 31), ("bl", c[ours]), *LEAVE, BLR]
    return after("item", ITEM, "item_glow") + after("money", MONEY, "money_glow")


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    stubs, at = asm(base, STUBS)
    blob, c = link32(compiled(), base + len(stubs), at)
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(stubs) + len(blob), glue(c))
    blob = stubs + blob + code
    cavelib.commit(d, base, blob)
    for va, old, new in ((0x336720, ITEM, lab["item"]), (0x336170, MONEY, lab["money"])):
        off = cavelib.fileoff(d, va)
        call = lambda to: 0x48000001 | (to - va) & 0x3FFFFFC
        assert struct.unpack_from(">I", d, off)[0] == call(old), hex(va)
        struct.pack_into(">I", d, off, call(new))
    ph = cavelib._hdr(d, 1)
    off = ph[2] + NAME - ph[3]
    assert d[off - 130:off - 119] == b"coronastar\0" and not any(d[off:off + 26]), "the list of corona names is not there"
    d[off:off + 12] = b"coronaringa\0"
    open(dst, "wb").write(d)
    print("vcglow: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
