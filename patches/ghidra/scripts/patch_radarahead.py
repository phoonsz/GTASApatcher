"""The map of the radar stays sharp at speed (2027-01-01). Args: IN.ELF OUT.ELF

CRadar::DrawRadarMap 0x3aacd8 asks for the 3 x 3 tiles of 500 m around the player and draws the same 3 x 3. A tile comes as a
tiny picture first; the real one waits at the end of the same list as the city's textures. At speed that list is long, the tile is under the player
before its turn comes, and the radar shows the tiny picture, blurred. The PS2 reads its tiles as models of their own.
Now 5 x 5 tiles are asked for, 500 m earlier, and they use the database's stream mode 2 (0x7eea8): a list of its own, read before the others
(0x804bc). The game never drops a tile it has read (0x3a9528 keeps it), so no more memory is used than after a ride through the map.
1.0.1: r28 to r31 (tile - 1, tile + 1) are also the tiles that are drawn. 1.0.0 made them -2 and +2, so the map had holes beside the player's own
tile. They keep their values now; only the test in the loop that asks (0x3aae40) is wider."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib
from patch_ps2tabs import BR, ENTER, LEAVE, BLR, TOOLS, asm, checked, link32, stub

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "radarahead")
# r23, r24 = column and row of the loop, r26, r27 = the player's tile: ask when both are at most 2 away
OLD = 0x7C97E800, 0x7C17E000, 0x4C402B82, 0x41820020, 0x7C98F800, 0x7C18F000, 0x4C402B82, 0x41820010
NEW = 0x7C7AB850, 0x38630002, 0x28030004, 0x41810020, 0x7C9BC050, 0x38840002, 0x28040004, 0x41810010
GET, FIND = 0x81EF0, 0x7ECC8


def compiled():
    tmp = tempfile.mkdtemp(prefix="radarahead_"); obj = os.path.join(tmp, "r.o")
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec", "-Os", "-ffreestanding", "-fno-builtin",
                    "-fno-pic", "-fno-jump-tables", "-msoft-float", "-c", os.path.join(HERE, "radarahead.c"), "-o", obj],
                   check=True, env=dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"]), capture_output=True, text=True)
    o = open(obj, "rb").read(); shutil.rmtree(tmp, ignore_errors=True); checked(o)
    return o


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    base = cavelib.cave(d)
    stubs, at = asm(base, [*stub("find", FIND), *stub("get_texture", GET)])
    blob, c = link32(compiled(), base + len(stubs), at); blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(stubs) + len(blob), ["tile:", *ENTER, ("bl", c["tile"]), *LEAVE, BLR])
    blob = stubs + blob + code; cavelib.commit(d, base, blob)
    edits = {0x3AAE40 + 4 * i: w for i, w in enumerate(zip(OLD, NEW))}
    edits[0x3A95F4] = call(0x3A95F4, GET), call(0x3A95F4, lab["tile"])
    for va, (old, new) in edits.items():
        o = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, o)[0] == old, hex(va)
        struct.pack_into(">I", d, o, new)
    open(dst, "wb").write(d)
    print("radarahead: %d bytes at %#x" % (len(blob), base))


if __name__ == "__main__":
    main(*sys.argv[1:3])
