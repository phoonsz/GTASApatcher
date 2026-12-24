"""Remove the mobile aim assist (1.0.0 2026-12-23). Args: IN.ELF OUT.ELF (no options).

CPad::GetFreeAimAssistance (0x34edc8, not in the PS2 game) returns how far the crosshair is from the "magnetize" target;
AimWeaponLeftRight / AimWeaponUpDown (calls at 0x34f264 / 0x34f564) add it to the right stick while the aim or fire
button is held, so the view drifts to people and cars. Its result is now always (0, 0). The rest of the function stays:
it also drops a target that left the middle of the screen, and that target is what the recruit button and the hostage
"hands up" use. The lock-on (ped + 0x71c) is other code and is not changed."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
for va, new, old in ((0x34F018, 0x38800000, 0xD3DE0000),     # stfs f30,0(r30) -> li r4,0
                     (0x34F01C, 0xF89E0000, 0xD3FE0004)):    # stfs f31,4(r30) -> std r4,0(r30)
    o = cavelib.fileoff(d, va)
    have, = struct.unpack_from(">I", d, o)
    assert have == old, "%x: %08x, expected %08x" % (va, have, old)
    struct.pack_into(">I", d, o, new)
open(dst, "wb").write(d)
print("noaimassist: GetFreeAimAssistance returns 0, 0")
