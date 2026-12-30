"""The size of the sun in the areas of the PS2's map. Input is never changed. Args: IN.ELF OUT.ELF. After patch_coronaz.py.

The sun is drawn at 0.95 * the distance of timecyc.dat (up to 1500), so a shorter distance makes it larger. The PS2's map has eight areas that shorten
it (section tcyc of DATA/MAPS/LEVELDES/SEABED.IPL: 450 over Los Santos, 550 over San Fierro and Las Venturas, ...); the PS3's map has none of them, so its
sun was up to 3.3 times too small there: in the prologue the glow did not reach the sides of the picture (PCSX2 picture and RPCS3 frame capture of
2026-12-30). The areas count for the sun only, by the rule of CTimeCycle::FindTimeCycleBox and CalcColoursForPoint; the world is drawn as far as before.
With the PS2's map (more than the PS3's eight areas loaded, 0xa77b48) the game's own value is right and stays."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
D = lambda op, t, a, imm: op << 26 | t << 21 | a << 16 | (imm & 0xFFFF)
lfs, lwz = (lambda t, o, a: D(48, t, a, o)), (lambda t, o, a: D(32, t, a, o))
addi, lis, cmpwi = (lambda t, a, i: D(14, t, a, i)), (lambda t, i: D(15, t, 0, i)), (lambda a, v: 11 << 26 | a << 16 | (v & 0xFFFF))
A = lambda op, xo: lambda t, a, b: op << 26 | t << 21 | a << 16 | b << 11 | xo << 1
fsub, fadds, fsubs, fdivs = A(63, 20), A(59, 21), A(59, 20), A(59, 18)
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
fsel = lambda t, a, c, e: 63 << 26 | t << 21 | a << 16 | e << 11 | c << 6 | 23 << 1          # t = a >= 0 ? c : e
fsqrts, fmr = (lambda t, a: 59 << 26 | t << 21 | a << 11 | 22 << 1), (lambda t, a: 63 << 26 | t << 21 | a << 11 | 72 << 1)
fcmpu = lambda a, c: 63 << 26 | a << 16 | c << 11
hi, lo = (lambda v: (v + 0x8000) >> 16), (lambda v: v & 0xFFFF)
NOP, BLR = 0x60000000, 0x4E800020
BNE, BLE, BGT, BLELR, BGTLR = (4, 2), (4, 1), (12, 1), 0x4C810020, 0x4D810020

TC_FAR, CAMPOS, CAMMAT, NBOXES = 0xA775BC, 0xA5EAC4, 0xA5EAD4, 0xA77B48      # timecyc's distance; TheCamera: position, matrix or 0; areas loaded
# min x y z, max x y z, distance, range; the wider one of two that overlap first, as the game takes them
BOXES = ((6.2478, -2892.36, -158.185, 2997.18, -766.354, 141.815, 450, 350), (532.768, 742.559, -39.3255, 2932.84, 2803.39, 260.674, 550, 350),
         (-2969.91, -980.713, -133.391, -1675.44, 1555.12, 140.909, 550, 250), (-1451.74, -1842.4, -11.5075, -811.741, -760.216, 180.992, 1000, 100),
         (2103.31, -12.2417, 0, 2583.41, 309.758, 100, 850, 250), (1029.24, -23.6125, 0, 1509.34, 298.388, 100, 850, 250),
         (-2110.79, -84.827, -96.3997, -1910.79, 675.173, 52.6743, 450, 150), (-2836.4, 860.261, -92.9883, -2636.4, 1342.18, 56.0855, 450, 150))



def _off(v):
    try:
        return cavelib.fileoff(d, v)
    except Exception:
        return -1


# where patch_coronaz.py reads timecyc's distance for the sun's size: lis r12 / lfs f2 / fsub f3,f3,f3 / fcmpu f2,f3
find = struct.pack(">4I", lis(12, hi(TC_FAR)), lfs(2, lo(TC_FAR), 12), fsub(3, 3, 3), fcmpu(2, 3))
at = d.find(find)
assert at > 0 and at % 4 == 0 and d.find(find, at + 4) < 0, "patch_coronaz.py 1.2.0 is not in this file"

VA = cavelib.cave(d)
code = [struct.unpack(">I", struct.pack(">f", x))[0] for x in (1.0, 3.0) + sum(BOXES, ())]
lab, fix = {}, []
e = lambda *w: code.extend(w)
L = lambda n: lab.__setitem__(n, len(code))


def bc(cond, n):
    fix.append((len(code), cond, n)); code.append(0)


# leaf: f2 = the distance on the PS2. Changes r10..r12, f0, f2, f3, f6, f8..f13 (f1, f4, f5, f7 are in use where it is called)
ENTRY = VA + 4 * len(code)
e(lis(12, hi(TC_FAR)), lfs(2, lo(TC_FAR), 12), lis(12, hi(NBOXES)), lwz(12, lo(NBOXES), 12), cmpwi(12, 8), BGTLR)
e(lis(12, hi(CAMMAT)), lwz(12, lo(CAMMAT), 12), cmpwi(12, 0), addi(12, 12, 0x30)); bc(BNE, "place")
e(lis(12, hi(CAMPOS)), addi(12, 12, lo(CAMPOS)))
L("place")
e(lfs(8, 0, 12), lfs(9, 4, 12), lfs(10, 8, 12), fsub(13, 13, 13), lis(11, hi(VA)), addi(11, 11, lo(VA)), addi(12, 11, 8), D(14, 10, 0, len(BOXES)))
L("area")
e(fmr(12, 13))
for i in range(3):                                            # how far outside; the height counts three times
    e(lfs(0, 4 * i, 12), lfs(3, 12 + 4 * i, 12), fsubs(0, 0, 8 + i), fsubs(3, 8 + i, 3), fsub(6, 0, 3), fsel(0, 6, 0, 3), fsel(0, 0, 0, 13))
    if i == 2:
        e(lfs(3, 4, 11), fmuls(0, 0, 3))
    e(fmuls(0, 0, 0), fadds(12, 12, 0))
e(fsqrts(12, 12), lfs(3, 28, 12), fdivs(12, 12, 3), lfs(11, 0, 11), fsubs(11, 11, 12), fcmpu(11, 13)); bc(BLE, "next")   # strength 1 - outside / range
e(lfs(0, 24, 12), fsub(6, 2, 0), fsel(0, 6, 0, 2), fsubs(0, 0, 2), fmuls(0, 0, 11), fadds(2, 2, 0))     # towards min(distance, the area's)
L("next")
e(addi(12, 12, 32), addi(10, 10, -1), cmpwi(10, 0)); bc(BGT, "area")
e(BLR)
for i, (bo, bi), n in fix:
    code[i] = 16 << 26 | bo << 21 | bi << 16 | (4 * (lab[n] - i) & 0xFFFC)
cavelib.commit(d, VA, struct.pack(">%dI" % len(code), *code))

# address of the call: patch_coronaz.py's code lies in the text segment or, in the patcher, in the section for new code
first = _off(cavelib.NEWBASE) if cavelib.NEW else None
va = cavelib.NEWBASE + at - first if first is not None and at >= first else at + 0x10000
assert _off(va) == at, "the call's address"
struct.pack_into(">2I", d, at, 0x48000001 | ((ENTRY - va) & 0x03FFFFFC), NOP)
open(dst, "wb").write(d)
print("sun areas of the PS2: %d areas, called at %x, code %x, %d bytes" % (len(BOXES), va, VA, 4 * len(code)))
