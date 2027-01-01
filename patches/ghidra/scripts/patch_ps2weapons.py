"""Weapons and the parachute on the back are drawn with their owner, as on the PS2 (2026-12-31). Args: IN.ELF OUT.ELF   (after patch_weaponlight.py)

PS2: CPed::Render 0x19b990 draws the weapon's model itself (0x19bdd4 and 0x19bf10 jal 0x379388), so grass, water, glass and shadows that are drawn later
lie over it like over the ped.
PS3 (from PC / mobile): CPed::Render 0x43a398 only puts the ped in a list (0xc10658); RenderWeaponPedsForPC 0x613958 draws the list after the whole
scene (0x345aa0). Grass writes no depth, so the weapon was drawn over all the grass in front of it: clear rifle, CJ behind wheat (seen by diechrist).
Now the end of RenderOneNonRoad (0x36b7c4), which draws each ped and each vehicle with the people in it, draws the list and empties it when somebody is in it. The later
places find an empty list. patch_weaponlight.py must be there: without it the ped's lights would stay on for what is drawn next."""
import struct, sys
import cavelib

LIST, DRAW, SITE = 0xC10658, 0x613958, 0x36B7C4         # list: head +0, tail +0xc, free entries +0x18
FIRST, LAST = 0x5FC418, 0x5FC474                        # ResetWeaponPedsForPC as the game has it (inlined): r3..r8 only, no call


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    b = lambda at, to: 0x48000000 | (to - at) & 0x3FFFFFC
    assert word(SITE) == 0xE8010090 and word(SITE + 4) == 0x7C0803A6, "end of RenderOneNonRoad"
    assert word(DRAW) == 0xF821FF21, "RenderWeaponPedsForPC"
    assert word(0x613D54) != b(0x613D54, 0x4366BC) | 1, "patch_weaponlight.py must be there first"
    reset = [word(a) for a in range(FIRST, LAST, 4)]
    assert reset[:3] == [0x3CA000C1, 0x30A50658, 0x30C5000C] and reset[5] == 0x41820000 | LAST - (FIRST + 20), "the game's reset of the list"
    assert all(w >> 26 not in (18, 19) for w in reset)
    at = cavelib.cave(d)
    code = [0x3C6000C1, 0x38630658, 0x80830008, 0x3863000C, 0x7C041840, 0]      # r4 = first entry, r3 = tail; equal = nobody
    code += [b(at + 4 * len(code), DRAW) | 1, 0x60000000] + reset
    code[5] = 0x41820000 | 4 * (len(code) - 5)
    code += [0xE8010090]; code += [b(at + 4 * len(code), SITE + 4)]
    cavelib.commit(d, at, struct.pack(">%dI" % len(code), *code))
    struct.pack_into(">I", d, cavelib.fileoff(d, SITE), b(SITE, at))
    open(dst, "wb").write(d)
    print("ps2weapons: %d words at %x" % (len(code), at))


if __name__ == "__main__":
    main(*sys.argv[1:3])
