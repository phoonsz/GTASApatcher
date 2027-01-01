"""GPU tiled memory for the 3D screen. Input is never changed. Args: IN.ELF OUT.ELF   (needs patch_grassmem.py: order 99)

The PS3 game never makes a tiled region (cellGcmSetTileInfo / cellGcmBindTile are not even imported), so every blended
pixel is read from and written to linear video memory. Tiling only changes where the memory controller puts the bytes;
every GPU client sees the same linear picture.
Pool 0x7ccd60 (16 bytes each: size, align, used, address), made by 0x177e4: depth, then five screen buffers of 0x384000
(1280x720, pitch 0x1400). Two of them are the display, the 3D scene is drawn in the LAST one (seen on the console,
*0x7e4670: colour 0x14D0000, its depth is elsewhere in VRAM).
v1 (ps2_grass_9) hung the real GPU at the first game frame: its one region ended 16 KiB before the end of that last buffer,
so the scene's surface was half in, half out. v2 (ps2_grass_13): one region per buffer, but of 0x390000. On the console: blinking 256x16 rectangles, bottom right and top left.
v3: a tiled surface in video memory is made of blocks of 32 rows (CELL_GCM_TILE_LOCAL_ALIGN_HEIGHT), so 720 rows need 736 = 0x398000 bytes, a region
of 0x3A0000. The allocation is made that big (560 KiB more VRAM for the five), on 64 KiB. Render targets also take depth buffers of
0x384000, pitch 0x1400, from this pool (0x555c4): the same rule covers them. The pool's first entry (display depth, Zcull) and the scene's
own depth (overflow allocation) stay linear.
v3 works on the console (ps2_grass_14). v4: the game reserves five buffers but asks for six while playing (two display, colour + depth of
two render targets), so the scene's depth (*0x7e4670 + 0x3c = 0xA9B0700) was a plain allocation in linear memory. The table's count becomes 6, so
the depth comes from the pool, tiled like the rest. The stock counts add up to 105 of the pool's 106 places: there is room for exactly one more.
The two imports: the flip handler 0x19944 calls cellGcmGetLastFlipTime (0x19954) and cellGcmGetLastSecondVTime (0x19960)
only for statistics nothing reads (0x77e608 / 0x77e610). Their calls become li r3,0 and their import slots get the two
tile functions. Results for webMAN: 0xC2FF60 = all result codes ORed (0 = ok), 0xC2FF78 = regions set (6 expected)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
put = lambda va, w: struct.pack_into(">I", d, cavelib.fileoff(d, va), w)
D = lambda op, rt, ra, imm: op << 26 | rt << 21 | ra << 16 | (imm & 0xFFFF)
lis, li = (lambda r, v: D(15, r, 0, v)), (lambda r, v: D(14, r, 0, v))
ori, lwz, stw = (lambda a, s, v: D(24, s, a, v)), (lambda r, o, a: D(32, r, a, o)), (lambda r, o, a: D(36, r, a, o))
ld, std = (lambda r, o, a: D(58, r, a, o)), (lambda r, o, a: D(62, r, a, o))
bl = lambda at, to: 0x48000001 | ((to - at) & 0x03FFFFFC)
SETUP, SITES = 0x17410, (0x17E10,)
SETTILE, BINDTILE = 0x6FD2AC, 0x6FD20C                           # stubs of GetLastFlipTime / GetLastSecondVTime
for at, stub in ((0x19954, SETTILE), (0x19960, BINDTILE)):
    assert word(at) == bl(at, stub), "flip handler changed"
    assert word(at + 4) == ld(2, 0x28, 1), "flip handler changed"
    put(at, li(3, 0))
    put(at + 4, 0x60000000)                                      # the stub saved r2 there: without the call it is garbage
for fnid, old, new in ((0x6FDD2C, 0x63387071, 0xBD100DBC), (0x6FDD18, 0x23AE55A3, 0x4524CCCD)):
    assert word(fnid) == old, "import table changed"
    put(fnid, new)

CAVE = cavelib.cave(d)
code, skips = [], []
emit = code.extend
here = lambda: CAVE + 4 * len(code)


def call(to):
    code.append(bl(here(), to))


def load(r, v):
    emit([lis(r, v >> 16), ori(r, r, v & 0xFFFF)])


R = lambda off: 0xFF00 + off - 0x10000                           # state word, base 0xC30000
POOL = 0x7CCD60 - 0x7D0000
BUFFERS = 6
COUNT = 0x77E62C                                                 # table of 0x177e4: count, size, align; entry 1 = screen buffers
HD = word(0xFA420) == 0x3BE00780                                   # patch_hd1080.py: 1920 x 1080 with lines of 0x2000 bytes, or 1280 x 720 as before
REGION = (-(-720 // 32) * 32 * 0x1400 + 0xFFFF) & ~0xFFFF          # whole blocks of 32 rows, whole 64 KiB
assert REGION == 0x3A0000
BIG, BIGREGION = 1080 * 0x2000, 1088 * 0x2000                    # 1088 rows = 34 blocks, a whole number of 64 KiB too
assert BIGREGION == 0x880000


def branch_out(n):                                               # bne to a place filled in later
    skips.append((len(code), n))
    code.append(None)


marks = {}
emit([0x7C0802A6, std(0, 16, 1), 0xF821FF71])                    # mflr r0; save; stdu r1,-0x90(r1)
call(SETUP)
code.append(0x60000000)
emit([lis(3, 0x7D), lwz(4, 0x7CD494 - 0x7D0000, 3), lwz(5, 0x7CD498 - 0x7D0000, 3), D(11, 0, 4, 0x1400)])
if HD: emit([0x41820010, D(11, 0, 4, 0x2000)])                   # beq over this, the branch after it and one nop
branch_out("end")
if HD: code.append(0x60000000)
emit([0x7C052000] if HD else [D(11, 0, 5, 0x1400)])              # cmpw r5,r4: both of the same size
branch_out("end")
for i in range(BUFFERS):
    emit([lis(3, 0x7D), lwz(4, POOL + 16 * (i + 1), 3), lwz(5, POOL + 16 * (i + 1) + 12, 3)])
    load(6, 0x384000)
    if HD:                                                       # r7 = bytes of a line, r6 = the size that goes with it
        emit([lwz(7, 0x7CD498 - 0x7D0000, 3), D(11, 0, 7, 0x1400), 0x4182000C])
        load(6, BIG)
    emit([0x7C043040])                                           # cmplw r4,r6
    branch_out(i)
    emit([0x54A6043F])                                           # clrlwi. r6,r5,16
    branch_out(i)
    emit([0x54A5013E])                                           # clrlwi r5,r5,4: offset in video memory
    load(6, REGION)
    if HD:
        emit([D(11, 0, 7, 0x1400), 0x4182000C])
        load(6, BIGREGION)
    emit([li(3, i), li(4, 0), *([] if HD else [li(7, 0x1400)]), li(8, 0), li(9, 0), li(10, 0)])
    call(SETTILE)
    emit([ld(2, 0x28, 1), lis(6, 0xC3), lwz(5, R(0x60), 6), 0x7CA51B78, stw(5, R(0x60), 6), li(3, i)])   # or r5,r5,r3
    call(BINDTILE)
    emit([ld(2, 0x28, 1), lis(6, 0xC3), lwz(5, R(0x60), 6), 0x7CA51B78, stw(5, R(0x60), 6),
          lwz(5, R(0x78), 6), D(14, 5, 5, 1), stw(5, R(0x78), 6)])
    marks[i] = len(code)
marks["end"] = len(code)
emit([D(14, 1, 1, 0x90), ld(0, 16, 1), 0x7C0803A6, 0x4E800020])
for s, n in skips:
    code[s] = 0x40820000 | 4 * (marks[n] - s)
# allocation: the screen buffers on 64 KiB (r3 heap, r4 size, r5 align, r6 flag; the pool keeps the old numbers)
ALLOC_SITE, ALLOC = 0x178D8, 0x10A90
alloc = here()
load(7, 0x384000)
emit([0x7C043840, 0x4082000C, lis(4, REGION >> 16), lis(5, 1)])  # cmplw r4,r7; bne +3; room for the region, on 64 KiB
if HD:
    code[-3] = 0x40820010                                        # bne: the other size
    code.append(0x48000000 | ((ALLOC - here()) & 0x03FFFFFC))
    load(7, BIG)
    emit([0x7C043840, 0x4082000C, lis(4, BIGREGION >> 16), lis(5, 1)])
code.append(0x48000000 | ((ALLOC - here()) & 0x03FFFFFC))
cavelib.commit(d, CAVE, struct.pack(">%dI" % len(code), *code))
assert word(ALLOC_SITE) == bl(ALLOC_SITE, ALLOC), "not the buffer allocation"
put(ALLOC_SITE, bl(ALLOC_SITE, alloc))
assert word(COUNT) == 5 and 1 + sum(word(0x77E620 + 12 * i) for i in range(8)) == 106, "buffer table changed"
put(COUNT, BUFFERS)
for at in SITES:
    assert word(at) == bl(at, SETUP), "not the screen set-up call at %x" % at
    put(at, bl(at, CAVE))
open(dst, "wb").write(d)
print("tile set-up at %x (%d words), called from %s" % (CAVE, len(code), ", ".join("%x" % s for s in SITES)))
