"""Trees, buildings and textures are there before a plane arrives. Args: IN.ELF OUT.ELF. NOT as on the PS2 (its rules are the cause): made for the PS3's larger memory.

What the game does (found 2027-01-01 by reading the code and a simulated flight over the real map):
 1. CRenderer::ScanSectorList asks for no model at all while ms_bInTheSky is set (0xa6f899: player in a vehicle, over 50 m above the ground). Everything
    without a far copy, all trees among them, stays away and comes at once, in front of the plane, when it goes below 50 m. The PS2 had 13 MB for
    models; here it is 32 MB and 15 are enough. 0x36d72c: the test is taken out.
 2. CStreaming::RequestModelStream reads files together only when they lie side by side in gta3.img; each other one costs the disk a seek. Now it also reads
    over holes of up to 40 sectors (80 KB, 2 ms against about 9) when a wanted file lies behind: 0x19ca48. The place of each file in the buffer is kept by the
    game (0x89efac), the total stays within the buffer (0x89f0a4), at most 16 files as before. A next file that
    does not follow on the disk ends the reading: the game took it for the neighbour and loaded the wrong bytes (4 places in a gta3.img with replaced models).
 3. Textures: TextureDatabaseRuntime::UpdateStreaming makes 512000 texels a second sharp, two textures of 512 x 512. 2500000 while fewer than 12 models are
    waiting, as before otherwise, so that models come first at the disk: 0x80514. The memory limit for textures is not touched.
 4. The draw distance shrinks as the picture widens with speed (81 / angle with patch_widescreen.py). In a plane or helicopter it goes back to what it is on
    foot, from 25 m above the ground, in full at 50 m: the call at 0x36ae48 in ConstructRenderList.
5. A model is asked for only 54 m before it comes into view, half a second in a fast plane: SetupMapEntityVisibility 0x68e910, the 10 m added at 0x68ecdc are
    40 now, in the air (ms_bInTheSky) 70. In the simulated flights the buildings that came late fell from 6, 25 and 5 of 100 to 0, 14 and 0; 15 of 32 MB used.
6. Holes in the ground, far away, after a turn: under 50 m above what is below the camera (a roof counts) the game asks for far copies only within 40 degrees of the view's middle
    (0x36e050), and our wide picture shows more; above 50 m it asks for all around (AddLodsToRequestList 0x19e8f0), but not while a near thing in view is still on its way (0xa6f898), which
    in the air only happens since 1. Now: all around in the air, whatever is on its way, and on the ground while fewer than 20 files wait (0x19f268, in place of the call at 0x19f2f8); no 40
    degrees (0x36e1d8); and a far copy in view goes before everything else at the disk (flag 0x10, 0x36e1f0). Simulated flight: 37 missing at worst before, 1 now (tools/flysim/ground.py).
On foot and in cars only 2, 3, 5 and 6 act. Runs after patch_widescreen.py (reads its constant). Our own code."""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cavelib
import patch_ps2tabs
from patch_ps2tabs import asm, stdu, std, ld, li, lis, addi, cmpwi, mr, MFLR, MTLR, BLR, NOP

patch_ps2tabs.BR.update(blt=0x41800000, bge=0x40800000, bgt=0x41810000, bdnz=0x42000000)
HOLE, HOPS, WAITING, FAST, IDLE = 40, 16, 12, 2500000, 20
AHEAD, AHEAD_SKY = 40.0, 70.0
D = lambda op, r, a, v: op << 26 | r << 21 | a << 16 | v & 0xFFFF
lwz, lbz, lhz, lfs, stfs = (lambda r, o, a, op=op: D(op, r, a, o) for op in (32, 34, 40, 48, 52))
add = lambda d, a, b: 31 << 26 | d << 21 | a << 16 | b << 11 | 266 << 1
sub = lambda d, a, b: 31 << 26 | d << 21 | b << 16 | a << 11 | 40 << 1          # d = a - b
low = lambda r: 30 << 26 | r << 21 | r << 16 | 32                               # clrldi r, r, 32
extsh = lambda a, s: 31 << 26 | s << 21 | a << 16 | 922 << 1
cmpw = lambda a, b: 31 << 26 | a << 16 | b << 11
cmplwi = lambda a, v: 10 << 26 | a << 16 | v
mtctr = lambda r: 31 << 26 | r << 21 | 9 << 16 | 467 << 1
fl = lambda d, a, b, c, x: 59 << 26 | d << 21 | a << 16 | b << 11 | c << 6 | x << 1
fsubs, fmuls, fmadds = (lambda d, a, b: fl(d, a, b, 0, 20)), (lambda d, a, c: fl(d, a, 0, c, 25)), (lambda d, a, c, b: fl(d, a, b, c, 29))
fcmpu = lambda a, b: 63 << 26 | a << 16 | b << 11
fsel = lambda d, a, c, b: 63 << 26 | d << 21 | a << 16 | b << 11 | c << 6 | 23 << 1   # a >= 0 ? c : b


def main(src, dst):
    d = bytearray(open(src, "rb").read()); base = cavelib.cave(d)
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    real = lambda va: struct.unpack_from(">f", d, cavelib.fileoff(d, va))[0]
    angle = real(0x328298); assert angle in (70.0, 81.0), "the draw distance has other numbers"
    full = .8 * angle / (70.0 if angle == 70.0 else 86.0)                        # the multiplier on foot is this x the player's setting (menu, 0x7bcf7c)
    consts = struct.pack(">6f", full, 25.0, 1 / 25.0, 1.0, AHEAD, AHEAD_SKY); at = base + len(consts)
    hi, lo = (base + 0x8000) >> 16, base & 0xFFFF
    code, lab = asm(at, [
        # ground height as before; in a plane or helicopter TheCamera.LODDistMultiplier 0xa5ebac goes up
        "sky:", stdu(1, -0xA0, 1), MFLR, std(0, 0xB0, 1), ("bl", 0x2FFD28), D(54, 1, 1, 0x70), li(3, -1), li(4, 0), ("bl", 0x361354), cmpwi(3, 0), ("beq", "out"),
        low(3), lwz(4, 0x5A0, 3), addi(4, 4, -3), cmplwi(4, 1), ("bgt", "out"), lwz(5, 0x14, 3), cmpwi(5, 0), ("beq", "out"), low(5),
        lfs(2, 0x38, 5), D(50, 1, 1, 0x70), lis(6, hi), addi(6, 6, lo), lfs(5, 0, 6), lis(7, 0x7C), lfs(4, 0x7BCF7C - 0x7C0000, 7), fmuls(5, 5, 4), lfs(6, 4, 6), lfs(7, 8, 6), lfs(8, 12, 6),
        fsubs(2, 2, 1), fsubs(2, 2, 6), fmuls(2, 2, 7), fsubs(9, 8, 2), fsel(2, 9, 2, 8), fsubs(9, 8, 8), fsel(2, 2, 2, 9),
        lis(6, 0xA6), lfs(3, 0xA5EBAC - 0xA60000, 6), fsubs(4, 5, 3), fsel(4, 4, 4, 9), fmadds(3, 4, 2, 3), stfs(3, 0xA5EBAC - 0xA60000, 6),
        "out:", D(50, 1, 1, 0x70), ld(0, 0xB0, 1), MTLR, addi(1, 1, 0xA0), BLR,
        # r24 the file just taken, r26 its sectors, r28 the next file, r31 sectors so far, r22 the table 0x81e6fc
        "hole:", extsh(28, 28), lwz(6, 0xC, 24), cmpwi(6, 0), ("beq", "on"), lbz(4, 7, 24), lwz(5, 8, 24), add(5, 5, 6), mr(3, 28), li(7, HOPS), mtctr(7),
        "look:", cmpwi(3, 0), ("blt", "stop"), D(7, 8, 3, 20), add(8, 8, 22), low(8), lbz(9, 7, 8), cmpw(9, 4), ("bne", "stop"),
        lwz(9, 8, 8), sub(10, 9, 5), cmplwi(10, HOLE), ("bgt", "stop"), lbz(9, 0x10, 8), cmpwi(9, 2), ("beq", "want"), lhz(3, 4, 8), extsh(3, 3), ("bdnz", "look"), ("b", "stop"),
        "want:", lwz(9, 0xC, 8), cmpwi(9, 0), ("beq", "stop"), add(9, 9, 10), add(9, 9, 31), lis(7, 0x8A), lwz(7, -0xF5C, 7), cmpw(9, 7), ("bgt", "stop"), mr(28, 3), add(31, 31, 10), ("b", "on"), "stop:", li(28, -1),
        "on:", ("b", 0x19CA4C),
        # texels a second; r4 = the flag the next test reads, as before
        "texels:", lbz(4, 0xD, 30), lis(3, 0x8A), lwz(3, -0x10C4, 3), lis(30, 7), D(24, 30, 30, 0xD000), cmpwi(3, WAITING), ("bge", "slow"),
        lis(30, FAST >> 16), D(24, 30, 30, FAST), "slow:", ("b", 0x80520),
        # f1 = metres before a model is asked for; r3 and cr0 are written again behind
        "ahead:", lis(3, 0xA7), lbz(3, -0x767, 3), cmpwi(3, 0), lis(3, hi), addi(3, 3, lo), lfs(1, 20, 3), ("bne", "far"), lfs(1, 16, 3), "far:", ("b", 0x68ECE0),
        # CStreaming::Update: r29 the camera's place, r31 TheCamera, f31 metres over what is below; r4 is read again behind
        "around:", lis(3, 0xA6), lwz(3, 0x6068, 3), cmpwi(3, 0), ("bne", "done"), lis(3, hi), addi(3, 3, lo), lfs(1, 4, 3), fcmpu(31, 1), ("bge", "ask"),
        lis(3, 0x8A), lwz(3, -0x10C4, 3), cmpwi(3, IDLE), ("bge", "done"),
        "ask:", mr(3, 29), lwz(4, 0x14, 31), cmpwi(4, 0), ("beq", "call"), addi(3, 4, 0x30), low(3), "call:", li(4, 0), ("bl", 0x19E8F0),
        "done:", lwz(4, 0x14, 31), lis(3, 0xA7), ("b", 0x19F26C)])
    cavelib.commit(d, base, consts + code)
    put = lambda va, old, new: (_ for _ in ()).throw(AssertionError(hex(va))) if word(va) != old else struct.pack_into(">I", d, cavelib.fileoff(d, va), new)
    jump = lambda va, to, link=0: 0x48000000 | (to - va) & 0x3FFFFFC | link
    put(0x36D72C, 0x408201E0, NOP)
    put(0x36AE48, jump(0x36AE48, 0x2FFD28, 1), jump(0x36AE48, lab["sky"], 1))
    assert [word(a) for a in (0x19F258, 0x19F26C, 0x19F314)] == [0xEFFF0828, 0x8863F898, 0x809F0014], "CStreaming::Update has changed"
    put(0x19F268, 0x3C6000A7, jump(0x19F268, lab["around"]))
    put(0x19F2F8, jump(0x19F2F8, 0x19E8F0, 1), NOP)
    put(0x36E1D8, 0x2C9E0000, 0x2C9EFFFF); put(0x36E1F0, 0x38800000, 0x38800010)
    put(0x19CA48, 0x7F9C0734, jump(0x19CA48, lab["hole"]))
    assert [word(a) for a in (0x80518, 0x8051C, 0x80520)] == [0x889E000D, 0x607ED000, 0x2C040000], "the texture rate has changed"
    put(0x68ECDC, 0xC028000C, jump(0x68ECDC, lab["ahead"]))
    put(0x80514, 0x3C600007, jump(0x80514, lab["texels"]))
    open(dst, "wb").write(d); print("skyload: %d bytes at %#x, distance on foot %.4f x setting" % (len(consts + code), base, full))


if __name__ == "__main__":
    main(*sys.argv[1:3])
