"""Triangle for the parachute script (goes with chute_script.py, which puts the PS2's "cut the parachute loose" back).

PS2: player_parachute.scm asks IS_BUTTON_PRESSED 0 15 (Triangle) while the parachute is open. On the PS3 the pad's buttons
no longer reach the state that command reads (CPad NewState is filled from the keyboard's actions only), so it is always
0; the mobile scripts ask touch widgets instead. Turning button 15 back on would also wake 15 old checks of main.scm.
Here CRunningScript::GetPadState (0x249ee4) gets new button numbers: 32 + n = the pad's button n held now, read by the
game's own OS_GamepadButton (0x169b4; n: 0 Cross 1 Circle 2 Square 3 Triangle ...). Numbers above 19 gave 0 before, and no
script of the game uses 32 and up. In place: cases 18 and 19 share one indexed load (button * 2), which frees the room."""
import struct, sys
from cavelib import fileoff

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())


def b(at, to, link=0):
    return 0x48000000 | (to - at) & 0x3FFFFFC | link


def bc(at, to, op):
    return op | (to - at) & 0xFFFC


EDITS = {
    0x249FCC: (0x2C1F0012, 0x2C1F0013),                                  # cmpwi r31,19
    0x249FD0: (bc(0x249FD0, 0x24A0B8, 0x40810000), bc(0x249FD0, 0x24A0B8, 0x41810000)),   # bgt new
    0x249FD4: (0x2C1F0013, 0x57FF083C),                                  # slwi r31,r31,1
    0x249FD8: (bc(0x249FD8, 0x24A0C4, 0x40810000), 0x7C63FAAE),          # lhax r3,r3,r31
    0x249FDC: (b(0x249FDC, 0x24A0D0), b(0x249FDC, 0x24A0D4)),
    0x24A0B8: (0xA0630024, 0x38600000),                                  # new: li r3,0 (pad 0)
    0x24A0BC: (0x7C630734, 0x389FFFE0),                                  # addi r4,r31,-32 (its own test refuses < 0, > 13)
    0x24A0C0: (b(0x24A0C0, 0x24A0D4), b(0x24A0C0, 0x169B4, 1)),          # bl OS_GamepadButton
    0x24A0C4: (0xA0630026, b(0x24A0C4, 0x24A0D4)),
}
for va, (old, new) in EDITS.items():
    o = fileoff(d, va)
    got = struct.unpack_from(">I", d, o)[0]
    assert got == old, "%x: %08x, expected %08x" % (va, got, old)
    struct.pack_into(">I", d, o, new)
open(dst, "wb").write(d)
print("ps2chute: script buttons 32.. read the pad (0x249fcc, 0x24a0b8)")
