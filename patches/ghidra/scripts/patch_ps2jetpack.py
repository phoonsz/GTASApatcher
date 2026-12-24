"""The PS2's rules for dropping the jetpack with Triangle.

PS2 (SLUS-20946): two places call CTaskSimpleJetPack::DropJetPack (0x4cc100).
 1. ProcessControlInput 0x4cbac4: CJ stands on something (bIsStanding), his move state is below WALK (4) and
    CPad::GetExitVehicle (0x2499d0) is true: drop, and nothing else of the function runs.
 2. CPlayerInfo::Process 0x262044: ExitVehicleJustDown, and FindClosestCar found a vehicle that can be driven
    (0x17b910): drop.
PS3/mobile: 1 is gone, and 2 moved out of the vehicle test (0x364c04..0x364c70), so Triangle drops it anywhere, also
in the air. Here the stock drop is skipped (0x364c40), 2 is back after CanBeDriven (0x364cbc) with the button test the
PS3 uses for getting into a vehicle (0x34bc6c), and 1 is back at its place in ProcessControlInput (0x51f3d0)."""
import struct, sys
from cavelib import cave, commit, fileoff

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
base = va = cave(d)
code, labels, fix = [], {}, []


def b(at, to, link=0):
    return 0x48000000 | (to - at) & 0x3FFFFFC | link


def emit(*words):
    code.extend(words)


def here():
    return base + 4 * len(code)


def bl(to):
    emit(b(here(), to, 1))


def jump(op, name):
    fix.append((len(code), op, name))
    emit(0)


lwz = lambda t, o, a: 0x80000000 | t << 21 | a << 16 | o
li = lambda t, v: 0x38000000 | t << 21 | v
mr = lambda a, s: 0x60000000 | s << 21 | a << 16
cmpwi = lambda a, v: 0x2C000000 | a << 16 | v
BEQ, BGE = 0x41820000, 0x40800000

# 2: r23 = &CPlayerInfo (its ped at +0), 0x9c(r1) = the vehicle; r27 and r28 are free here
near = here()
emit(lwz(3, 0, 23), lwz(3, 0x43C, 3)); bl(0x459E50)              # GetTaskJetPack
emit(mr(27, 3), cmpwi(27, 0)); jump(BEQ, "near_out")
emit(li(3, 0)); bl(0x3489E0)                                     # CPad::GetPad(0)
emit(mr(28, 3), lwz(3, 0x9C, 1)); bl(0x67B5E4)                   # vehicle GetPosition
emit(mr(7, 3), mr(3, 28), li(4, 1), lwz(5, 0x9C, 1), li(6, 1)); bl(0x34BC6C)   # ExitVehicleJustDown
emit(cmpwi(3, 0)); jump(BEQ, "near_out")
emit(mr(3, 27), lwz(4, 0, 23)); bl(0x520AD8)                     # DropJetPack
labels["near_out"] = here()
emit(lwz(5, 0x9C, 1)); emit(b(here(), 0x364CC0))

# 1: r28 = task, r27 = ped, r31 = pad
stand = here()
emit(lwz(3, 0x480, 27), cmpwi(3, 0)); jump(BGE, "normal")        # bIsStanding = top bit
emit(lwz(3, 0x44C, 27), cmpwi(3, 4)); jump(BGE, "normal")        # m_eMoveState < PEDMOVE_WALK
emit(mr(3, 31)); bl(0x34BBC4)                                    # GetExitVehicle
emit(cmpwi(3, 0)); jump(BEQ, "normal")
emit(mr(3, 28), mr(4, 27)); bl(0x520AD8)
emit(b(here(), 0x51FCC8))                                        # return
labels["normal"] = here()
emit(mr(3, 31)); emit(b(here(), 0x51F3D4))

for i, op, name in fix:
    code[i] = op | (labels[name] - (base + 4 * i)) & 0xFFFC
commit(d, base, struct.pack(">%dI" % len(code), *code))
for va, old, new in ((0x364C40, li(3, 0), b(0x364C40, 0x364C78)),
                     (0x364CBC, lwz(5, 0x9C, 1), b(0x364CBC, near)),
                     (0x51F3D0, mr(3, 31), b(0x51F3D0, stand))):
    o = fileoff(d, va)
    got = struct.unpack_from(">I", d, o)[0]
    assert got == old, "%x: %08x, expected %08x" % (va, got, old)
    struct.pack_into(">I", d, o, new)
open(dst, "wb").write(d)
print("ps2jetpack: %d bytes at %#x (0x364c40, 0x364cbc, 0x51f3d0)" % (4 * len(code), base))
