"""PS2 swimming speed (2026-12-23). Args: IN.ELF OUT.ELF.

CTaskSimpleSwim::ProcessSwimmingResistance (PS2 SLUS_209.46 v1.03 0x4699d0, PS3 0x52ebf0) makes the swimmer's speed from the
distance the animation moved in this frame (ped+0x4e0, +0x4e4). The PS2 uses that distance as it is and then smooths:
    k = pow(0.9, step);  moveSpeed = k * moveSpeed + (1 - k) * new          (0x469e14..0x469eb4, step = time step, 1.0 = 20 ms)
The mobile code, and so the PS3, divides the distance by the step (1.667 at 30 fps) and stores the result without smoothing:
CJ swims at 60% of the PS2's speed. All other constants and the vertical part are the same in both.

Changes (in place):
 1. 0x52ec6c: f25 = max(step, 0.001), used only as the divisor of the four divisions, becomes 1.0 (word 0xc of the constants).
 2. 0x52efac: the smoothing, with the game's own pow (0x62cda0). Its code is in 0x581884, a second copy of the
    cHandlingDataMgr constructor (0x58180c) that nothing calls or points to."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
NOP, BLR = 0x60000000, 0x4E800020
get = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | (i & 0xFFFF)
lis = lambda t, i: D(15, t, 0, i)
addi = lambda t, a, i: D(14, t, a, i)
lfs = lambda t, a, i: D(48, t, a, i)
A = lambda xo, t, a, b, c: 59 << 26 | t << 21 | a << 16 | b << 11 | c << 6 | xo << 1
fsubs = lambda t, a, b: A(20, t, a, b, 0)
fmuls = lambda t, a, c: A(25, t, a, 0, c)
fmadds = lambda t, a, c, b: A(29, t, a, b, c)
frsp = lambda t, b: 63 << 26 | t << 21 | b << 11 | 12 << 1
B = lambda at, to, link=0: 18 << 26 | ((to - at) & 0x3FFFFFC) | link

DIV, SITE, POW, DEAD, DEAD_END = 0x52EC6C, 0x52EFAC, 0x62CDA0, 0x581884, 0x581908
assert get(DIV) == 0xFF21CEEE, "%x" % get(DIV)
assert get(0x52EC28) == addi(5, 5, -0x146C) and get(0x52EB94 + 0xC) == 0x3F800000
assert [get(a) >> 1 & 31 for a in (0x52ED30, 0x52EE58, 0x52EF04, 0x52EFA0)] == [18] * 4       # the four fdivs by f25
assert get(SITE) == 0x307D0044 and get(SITE + 4) == lis(6, 0xA7)                              # addic r3, r29, 0x44
assert get(DEAD) == 0xF821FF71 and get(DEAD_END) == 0xF821FF71 and get(DEAD_END - 4) == NOP

code = [lis(3, 0xA7), lfs(2, 3, 0x7E1C), lis(3, (DEAD_END - 4 + 0x8000) >> 16), lfs(1, 3, (DEAD_END - 4) & 0xFFFF),
        B(DEAD + 16, POW, 1), NOP,                                                            # pow(0.9, step)
        frsp(1, 1), lis(3, 0x53), lfs(2, 3, 0xEBA0 - 0x10000), fsubs(2, 2, 1)]                # 1 - k
for new, off in ((31, 0x44), (30, 0x48), (29, 0x4C)):
    code += [lfs(3, 29, off), fmuls(new, 2, new), fmadds(new, 1, 3, new)]
code += [get(SITE)]
code += [B(DEAD + 4 * len(code), SITE + 4)]
room = (DEAD_END - DEAD) // 4 - 1
assert len(code) <= room
code += [NOP] * (room - len(code)) + [struct.unpack(">I", struct.pack(">f", 0.9))[0]]
for start, words in ((DIV, [lfs(25, 5, 0xC)]), (SITE, [B(SITE, DEAD)]), (DEAD, code)):
    for i, w in enumerate(words):
        struct.pack_into(">I", d, cavelib.fileoff(d, start + 4 * i), w)
open(dst, "wb").write(d)
print("ps2swim: animation distance undivided, pow(0.9, step) smoothing")
