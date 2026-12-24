"""PS2 frame pacing (2026-12-23). Args: IN.ELF OUT.ELF.

The PS2 (SLUS_209.46 v1.03) shows a frame only when at least 2 screen refreshes passed since the last one (VBlank handler
0x34d598, count gp-14372 = 2 set by 0x34f8f8), in cutscenes too. The PS3 main loop (0x628398) starts a frame when more than
1000000 / 30 microseconds passed since the last CTimer::Update (1000000 / 25 while a cutscene runs). Two refreshes take 33367
microseconds and the loop always starts a little late, so the frames drift against the screen: now and then one stays for 3
refreshes, and at 25 fps they alternate between 2 and 3.

The picture itself goes to the screen whenever the render thread is done (0x18f7c), so a frame that takes 16 or 17 ms lands one
refresh earlier or later. (The VBlank handler has a label for such a lock, index 0x40, but the GPU never waits for it.)

Changes (in place):
 1. The VBlank handler the game already registers (0x198e8) counts refreshes: its last instruction 0x19940 goes to 0x581908,
    a function nothing calls or points to. The state is in the descriptors 0x777e88 and 0x777e90 of two such functions:
    count, count at the last frame start, count at the last flip command.
 2. 0x628804..0x6288b7: a frame starts when 2 refreshes passed since the last start. A late frame starts at once. If the count
    does not move at all for 33333 microseconds (no VBlank handler) the old time test decides, so the game cannot stop.
 3. 0x18fd8, before the flip command: wait until 2 refreshes passed since the last one (sleeping 30 microseconds at a time, as
    the stock loop behind it), at most 2 refreshes of time. A late picture does not wait.
 4. v1.1.0: the time a frame gives to the physics. CTimer::Update (0x37f3d0) measures it with a microsecond clock, so the time
    step moves with the wake-up time of the loop's sleep although every picture stays a whole number of refreshes. The frame
    start leaves the refreshes since the last start in 0x777e94 and Update takes them x 16683 microseconds (59.94 Hz): 33.37 ms
    per frame at 30 fps, 50.05 when a frame took 3. The clock stays in use when it differs by more than one refresh (loading,
    pause) and for every Update that does not follow a frame start."""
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
lwz = lambda t, a, i: D(32, t, a, i)
stw = lambda t, a, i: D(36, t, a, i)
cmpwi = lambda a, i: D(11, 0, a, i)
cmplwi = lambda a, i: D(10, 0, a, i)
cmplw = lambda a, b: 31 << 26 | a << 16 | b << 11 | 32 << 1
subf = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 40 << 1      # t = b - a
B = lambda at, to, link=0: 18 << 26 | ((to - at) & 0x3FFFFFC) | link
BC = lambda at, to, bo, bi: 16 << 26 | bo << 21 | bi << 16 | ((to - at) & 0xFFFC)

VBL, DEAD, COUNT, LAST, FLIP, STEPS = 0x19940, 0x581908, 0x777E88, 0x777E8C, 0x777E90, 0x777E94
T0, T1, SLEEP, ELAPSED = 0x628804, 0x6288B8, 0x6288D4, 0x37F818
HI, LO = COUNT >> 16, COUNT & 0xFFFF
assert get(VBL) == BLR and get(0x1993C) == 0x90C4E5FC
data = cavelib._hdr(d, 1)
dataoff = COUNT - data[3] + data[2]
assert struct.unpack_from(">I", d, dataoff)[0] == 0x581884 and struct.unpack_from(">I", d, dataoff + 8)[0] == DEAD
assert get(DEAD) == 0xF821FF71                        # the unused descriptor of the unused function
assert get(T0) == lis(4, 0xA5) and get(T0 + 4) == 0x3860001E and get(T1 - 4) == 0x41860020 and get(SLEEP) == 0x38600064
SITE = 0x18FD8
assert get(SITE) == lis(3, 0x7D) and get(SITE + 4) == lis(30, 0xC2) and get(0x18FF4) == lis(31, 0x7D)    # r30, r31 are free here
count = [lis(3, HI), lwz(4, 3, LO), addi(4, 4, 1), stw(4, 3, LO), BLR]
MFTB = lambda t: 0x7C0C42E6 | t << 21
GATE = DEAD + 4 * len(count)
count += [MFTB(31), lis(30, HI)]
again = DEAD + 4 * len(count)
count += [lwz(3, 30, LO), lwz(4, 30, LO + 8), subf(4, 4, 3), cmplwi(4, 2), 0]
count += [MFTB(5), subf(5, 31, 5), lis(6, 0x28), D(24, 6, 6, 0xA2D8), 0x7C253040, 0]          # 2663128 ticks = 33.37 ms
count += [addi(11, 0, 0x8D), addi(3, 0, 30), 0x44000002]
count += [B(DEAD + 4 * len(count), again)]
done = DEAD + 4 * len(count)
count[count.index(0)] = BC(again + 16, done, 4, 0)
i = count.index(0)
count[i] = BC(DEAD + 4 * i, done, 12, 1)
count += [lwz(3, 30, LO), stw(3, 30, LO + 8), get(SITE)]
count += [B(DEAD + 4 * len(count), SITE + 4)]
# CTimer::Update: r3 = clock now, r4 = clock at the last Update; the registers used here are loaded again after the return
UPD = 0x37F4A0
assert get(UPD) == 0x7C841810 and get(UPD - 8) == 0xE8847DD8 and get(0x37F1D0) == 0x388003E8         # 1000 ticks per ms
STEP = DEAD + 4 * len(count)
step = [get(UPD), lis(9, HI), lwz(7, 9, LO + 12), addi(8, 0, 0), stw(8, 9, LO + 12), 0x2F870000, 0]      # cmpwi cr7, r7, 0
step += [D(7, 7, 7, 16683), subf(8, 7, 4), addi(8, 8, 16683), 0x2BA80000 | 33366, 0, 0x7CE43B78]         # cmpldi cr7; mr r4, r7
back = STEP + 4 * len(step)
step[6], step[11] = BC(STEP + 24, back, 12, 30), BC(STEP + 44, back, 12, 29)
step += [B(back, UPD + 4)]
assert (len(count) + len(step)) * 4 <= 0x5819B0 - DEAD

loop, at = [], lambda: T0 + 4 * len(loop)
loop += [lis(31, 0xB9), 0x33FF927C, addi(3, 0, 30), stw(3, 31, 0xC)]         # frame limit 30, r31 as the stock code
loop += [lis(3, 0xC2), lwz(3, 3, 0x4CF0), cmpwi(3, 0)]
loop += [BC(at(), SLEEP, 12, 2)]                                             # as stock: not running
loop += [lis(6, HI), lwz(4, 6, LO), lwz(5, 6, LO + 4), subf(4, 5, 4), cmplwi(4, 2)]
go1 = len(loop); loop += [0]
loop += [cmpwi(4, 0)]
loop += [BC(at(), SLEEP, 4, 2)]                                              # 1 refresh: wait for the next
loop += [B(at(), ELAPSED, 1), NOP, addi(4, 0, 0x4111), addi(4, 4, 0x4124), cmplw(3, 4)]      # 33333
loop += [BC(at(), SLEEP, 4, 1)]
go = at()
loop[go1] = BC(T0 + 4 * go1, go, 4, 0)
loop += [lis(6, HI), lwz(4, 6, LO), lwz(5, 6, LO + 4), subf(5, 5, 4), stw(5, 6, LO + 12), stw(4, 6, LO + 4)]
if at() < T1:
    loop += [B(at(), T1)]
assert at() <= T1
loop += [NOP] * ((T1 - at()) // 4)
for start, words in ((VBL, [B(VBL, DEAD)]), (DEAD, count + step), (UPD, [B(UPD, STEP)]), (COUNT, [0, 0, 0, 0]), (T0, loop), (SITE, [B(SITE, GATE)])):
    for i, w in enumerate(words):
        if start == COUNT:
            struct.pack_into(">I", d, dataoff + 4 * i, w)
        else:
            struct.pack_into(">I", d, cavelib.fileoff(d, start + 4 * i), w)
open(dst, "wb").write(d)
print("ps2pace: a frame and a flip every 2 screen refreshes, cutscenes too; the physics gets whole refreshes")
