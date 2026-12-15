"""PS2 rain grain (2026-12-11). Input is never changed. Args: IN.ELF OUT.ELF   (after patch_grain.py)

PS2 CPostEffects::Render (SLUS_209.46 0x515fc8..0x5160ec):
    if (m_bRainEnable || counter) {
        if (counter < 128 * CWeather::Rain) counter++;
        if (counter > 128 * CWeather::Rain) counter--;
        counter = max(counter, 0);
        if (!CCullZones::CamNoRain() && !CCullZones::PlayerNoRain() && CWeather::UnderWaterness <= 0
            && CGame::currArea == 0 && TheCamera.GetPosition().z <= 900)
            Grain(counter / 4, true);
    }
PS3 (0x5e6670..0x5e6720) keeps the counter and the two cull zone calls but the Grain call and the other tests were
removed (mobile Grain was empty). This patch: `bl PlayerNoRain` at 0x5e6718 goes to a cave that calls it, then does
the rest of the PS2 test and calls the grain routine of patch_grain.py (r3 = strength) with counter / 4.
PS3 addresses: counter 0x7c9d24, UnderWaterness 0xc09754, currArea 0xa66068, TheCamera matrix pointer 0xa5ead4
(position +0x30) / placement position 0xa5eac4.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
bl = lambda frm, to: b(frm, to) | 1
target = lambda at: at + (((word(at) & 0x03FFFFFC) ^ 0x02000000) - 0x02000000)

SITE, PLAYER_NO_RAIN, BACK = 0x5E6718, 0x60A020, 0x5E6720
CAM_NO_RAIN = 0x609FFC
COUNTER, UNDERWATER, AREA, CAM_MAT, CAM_POS = 0x7C9D24, 0xC09754, 0xA66068, 0xA5EAD4, 0xA5EAC4
NV_CALL, NIGHT_VISION = 0x5E653C, 0x5E44B0
assert word(SITE) == bl(SITE, PLAYER_NO_RAIN) and word(SITE + 4) == 0x60000000, "not bl PlayerNoRain at 0x5e6718"
assert word(SITE - 0x10) == bl(SITE - 0x10, CAM_NO_RAIN), "not bl CamNoRain at 0x5e6708"

# the grain routine: the night vision wrapper of patch_grain.py calls NightVision and then it
nv = target(NV_CALL)
assert nv != NIGHT_VISION, "needs patch_grain.py"
calls = []
pc = nv
while word(pc) != 0x4E800020:
    if word(pc) & 0xFC000003 == 0x48000001:
        calls.append(target(pc))
    pc += 4
GRAIN = [c for c in calls if c != NIGHT_VISION][0]

ha = lambda a: ((a + 0x8000) >> 16) & 0xFFFF
lo = lambda a: a & 0xFFFF
D = lambda op, rt, ra, imm: op << 26 | rt << 21 | ra << 16 | (imm & 0xFFFF)
lis = lambda r, v: D(15, r, 0, v)
lwz = lambda r, off, a: D(32, r, a, off)
cmpwi = lambda r, v: D(11, 0, r, v)
cmpw = lambda a, c: 31 << 26 | a << 16 | c << 11
li = lambda r, v: D(14, r, 0, v)
addi = lambda r, a, v: D(14, r, a, v)
srawi = lambda a, s, n: 31 << 26 | s << 21 | a << 16 | n << 11 | 824 << 1
def bc(frm, to, bo, bi): return 16 << 26 | bo << 21 | bi << 16 | ((to - frm) & 0xFFFC)
BNE, BGT, BEQ = (4, 2), (12, 1), (12, 2)        # (bo, bi) on cr0
NOP = 0x60000000

A = cavelib.cave(d)
w = []
def emit(x): w.append(x)
def br(kind, to): w.append((kind, to))
emit(("bl", PLAYER_NO_RAIN)); emit(NOP)
emit(cmpwi(3, 0)); br(BNE, "out")
emit(lis(11, ha(UNDERWATER))); emit(lwz(12, lo(UNDERWATER), 11)); emit(cmpwi(12, 0)); br(BGT, "out")  # > 0.0
emit(lis(11, ha(AREA))); emit(lwz(12, lo(AREA), 11)); emit(cmpwi(12, 0)); br(BNE, "out")
emit(lis(11, ha(CAM_MAT))); emit(lwz(12, lo(CAM_MAT), 11)); emit(cmpwi(12, 0)); br(BEQ, "placement")
emit(lwz(12, 0x38, 12)); br("b", "havez")                                                           # matrix pos.z
w.append(("label", "placement"))
emit(lis(11, ha(CAM_POS + 8))); emit(lwz(12, lo(CAM_POS + 8), 11))
w.append(("label", "havez"))
emit(lis(11, 0x4461)); emit(cmpw(12, 11)); br(BGT, "out")          # z <= 900.0 (bit compare, also right for z < 0)
emit(lis(11, ha(COUNTER))); emit(lwz(3, lo(COUNTER), 11)); emit(srawi(3, 3, 2)); emit(li(4, 1))
emit(("bl", GRAIN)); emit(NOP)
w.append(("label", "out"))                       # conditional branches stay local (16-bit range)
br("b", BACK)

labels, pc = {}, A
for x in w:
    if isinstance(x, tuple) and x[0] == "label":
        labels[x[1]] = pc
    else:
        pc += 4
out, pc = [], A
for x in w:
    if isinstance(x, tuple):
        if x[0] == "label":
            continue
        kind, to = x
        to = labels.get(to, to)
        if kind == "bl":
            out.append(bl(pc, to))
        elif kind == "b":
            out.append(b(pc, to))
        else:
            out.append(bc(pc, to, *kind))
    else:
        out.append(x)
    pc += 4
cavelib.commit(d, A, b"".join(struct.pack(">I", x) for x in out))
struct.pack_into(">I", d, cavelib.fileoff(d, SITE), b(SITE, A))
open(dst, "wb").write(d)
print("rain grain: cave %x, grain routine %x" % (A, GRAIN))
