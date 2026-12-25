"""CJ keeps the drowning pose until the end (2026-12-25). Args: IN.ELF OUT.ELF. NOT as on the PS2: a fault of the original game, optional.

After CJ drowned, his breath stays at 0. Near the surface his head is still under water, so the game gives him drowning damage in every
frame (0x46cfd8, called at 0x435260), and CWeapon::GenerateDamageEvent (0x61ab70; PS2 0x136640, the same) plays the reaction of a dead body
that is hit: animation 0x24 or 0x27, from its start each time. He leaves the drowning pose for one of a man lying on the floor.
Change: 0x61ac38 `bl 0x343720` (blood allowed: always 1) -> `xori r3, r28, 0x35` (r28 = weapon, 0x35 = drowning). 0 skips the reaction;
the code that follows returns at once for a dead ped. Every other weapon gives non-zero, as before."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda a: struct.unpack_from(">I", d, cavelib.fileoff(d, a))[0]
assert word(0x61ab94) == 0x60bc0000, "the weapon is not in r28"                                  # ori r28, r5, 0
assert word(0x343720) == 0x38600001 and word(0x343724) == 0x4e800020, "0x343720 does not give 1"
assert word(0x61ac38) == 0x48000001 | (0x343720 - 0x61ac38) & 0x3fffffc, "damage of a dead ped not found"
assert word(0x61ac40) == 0x2c030000 and word(0x61ac44) == 0x418200f4, "test after the call not found"  # cmpwi r3, 0; beq 0x61ad38
struct.pack_into(">I", d, cavelib.fileoff(d, 0x61ac38), 0x6b830035)
open(dst, "wb").write(d)
print("drownpose: a drowned body no longer reacts to drowning damage")
