"""Jump and climb as on the PS2, no "auto climb" (2026-12-30). Args: IN.ELF OUT.ELF.

The mobile version added the option MOB_ATC (setting 35, value 0x7e5830, on from the start), read in two places:
- CPad::GetAutoClimb 0x34dcb0: stick forward pulls a hanging CJ up (CTaskSimpleClimb::ProcessPed 0x51cf98, calls 0x51da9c and 0x51db0c);
- CTaskSimplePlayerOnFoot::PlayerControlZelda 0x52c138: a sprinting CJ jumps at walls by himself (0x52c74c to 0x52c858).
Its row in the controls menu is made at 0x669464. The PS2 has none of this. A hanging CJ asks CPad::GetJump there (0x4c864c, 0x4c86a8):
GetJump 0x24a680 = Square is held. The PS3's GetJump 0x34de3c answers only in the frame the button is let go.
Changes:
- 0x34dcb0 becomes the PS2's GetJump (controls on, jump allowed, CHID::IsPressed(JUMP)); both places of the climb ask only this;
- the sprinting CJ skips the wall test, as with the option off;
- the row of the menu is not made. The saved value stays in the settings file, and nobody reads it.
GetJump 0x34de3c itself stays: another function (0x554a48) uses it.
1.1.0: CJ jumps when the button goes down, not when it is let go. The PS2's CPad::JumpJustDown 0x24a6c0 = controls on, jump allowed, Square
down in this frame and not in the last; on foot (0x467438), ducked (0x466cd4), climbing (0x4c8710), swimming (0x467fa8) and in scripted
walks (0x474cf4) all ask it. The PS3's 0x34e04c asked the touch buttons, which answer CHID::IsReleased(JUMP), and never while aiming (the PS2's
callers look at the aim themselves, and so do the PS3's). Swimming had its own copy 0x34e0f4 with the same fault.
Now 0x34e04c asks CHID::IsJustPressed(JUMP) and 0x34e0f4 goes to it. Kept from the mobile version: no jump while CJ works a crane.
1.2.0: a hanging CJ lets go with Triangle. The PS2 asks CPad::GetExitVehicle 0x2499d0 there (0x4c8748) = Triangle held, controls on, leaving
vehicles allowed. The mobile version put CPad::GetAbortClimb 0x34ddb8 in its place (call 0x51dbac, its only one): left stick pulled back. Now
0x34ddb8 = CHID::IsPressed(ENTER_CAR) with the four switches of the PS3's own GetExitVehicle 0x34bbc4 (which asks a touch button that is not
there without a car); the stick no longer lets go, as on the PS2."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda a: struct.unpack_from(">I", d, cavelib.fileoff(d, a))[0]
b = lambda at, to, link=0: 0x48000000 | (to - at) & 0x3fffffc | link
NOP, AUTO, JUMP, PRESSED = 0x60000000, 0x34dcb0, 0x34de3c, 0xdeb94


def put(at, old, new):
    for i, (o, n) in enumerate(zip(old, new)):
        assert word(at + 4 * i) == o, "0x%x: found %08x, not %08x" % (at + 4 * i, word(at + 4 * i), o)
        struct.pack_into(">I", d, cavelib.fileoff(d, at + 4 * i), n)


# the PS2's GetJump in the place of GetAutoClimb: the same function as its neighbour 0x34ded4, for action 3 (JUMP) instead of 0x5f
assert word(AUTO) == 0xf821ff81 and word(0x34dcc8) == 0x80840468, "GetAutoClimb not found"
new = [word(0x34ded4 + 4 * i) for i in range(19)]
assert new[0] == 0xf821ff91 and new[11] == 0x3860005f and new[13] == b(0x34df08, PRESSED, 1) and new[18] == 0x4e800020, "0x34ded4 changed"
new[11] = 0x38600003
new[13] = b(AUTO + 13 * 4, PRESSED, 1)
new += [NOP] * (65 - len(new))
put(AUTO, [word(AUTO + 4 * i) for i in range(65)], new)
# hanging, and at the end of the grab: only that question
put(0x51da88, [b(0x51da88, JUMP, 1)], [b(0x51da88, AUTO, 1)])
put(0x51da98, [0x63c30000, b(0x51da9c, AUTO, 1)], [b(0x51da98, 0x51dba0), NOP])
put(0x51daf8, [b(0x51daf8, JUMP, 1)], [b(0x51daf8, AUTO, 1)])
put(0x51db08, [0x63c30000, b(0x51db0c, AUTO, 1)], [b(0x51db08, 0x51db40), NOP])
# sprinting: as with the option off
assert word(0x52c774) == 0x80630468 and word(0x52c77c) == 0x418200e0, "test of the option not found"
put(0x52c74c, [0x63a30000], [b(0x52c74c, 0x52c85c)])
# the menu: from the end of the row before to the row after ("Restore defaults": 0x10 bytes, then 0x669610)
assert word(0x66948c) == 0x38c00023 and word(0x669600) == 0x38600010 and word(0x669608) == 0x633f0000, "row of the menu not found"
put(0x669464, [0x3860001c, 0x633f0000, b(0x66946c, 0x65aa0c, 1)], [0x38600010, 0x633f0000, b(0x66946c, 0x669610)])
# the jump: 0x34e088 to 0x34e0e0 are the aim and the two touch buttons
assert word(0x34e0b0 - 4) == b(0x34e0ac, 0x101e48, 1) and word(0x34e0e0) == 0x38600000, "JumpJustDown not found"
JUST = 0xdeb10
put(0x34e088, [word(0x34e088 + 4 * i) for i in range(22)], [0x38600003, b(0x34e08c, JUST, 1), NOP, b(0x34e094, 0x34e0e4)] + [NOP] * 18)
assert word(0x34e148) == 0x38600003 and word(0x34e14c) == b(0x34e14c, 0xdec1c, 1), "SwimJumpJustDown not found"
put(0x34e0f4, [0xf821ff91], [b(0x34e0f4, 0x34e04c)])
# letting go: the head of GetExitVehicle (its switches), then the button itself, in the place of GetAbortClimb
DROP, EXIT = 0x34ddb8, 0x34bbc4
assert word(DROP) == 0xf821ff81 and word(DROP + 0x14) == 0x2c030040 and word(DROP + 0x80) == 0x4e800020 and word(0x51dbac) == b(0x51dbac, DROP, 1), "GetAbortClimb not found"
new = [word(EXIT + 4 * i) for i in range(17)]
assert new[0] == 0xf821ff91 and new[3] == 0xa0830110 and new[15] == 0x38600000 and new[14] == 0x4182000c, "GetExitVehicle changed"
new[16] = b(DROP + 16 * 4, DROP + 21 * 4)
new += [0x38600005, 0x38800000, b(DROP + 19 * 4, PRESSED, 1), NOP] + [word(0x34bc5c + 4 * i) for i in range(4)]
assert new[-1] == 0x4e800020
put(DROP, [word(DROP + 4 * i) for i in range(33)], new + [NOP] * (33 - len(new)))
open(dst, "wb").write(d)
print("noautoclimb: CJ jumps when the button goes down and climbs while it is held, as on the PS2; auto climb is out of the game and the menu")
