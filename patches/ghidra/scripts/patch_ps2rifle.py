"""The country rifle is aimed over CJ's shoulder, as on the PS2 (2027-01-01). Args: IN.ELF OUT.ELF

CTaskSimplePlayerOnFoot::ProcessPlayerWeapon 0x529898: the mobile version added "or the country rifle" to the test for first-person weapons (weapon.dat
flag 4: sniper, rocket launchers, camera), so aiming it went to camera mode 34, first person. The PS2's function (0x4630xx to 0x4655xx) tests the flag
alone, and the PC's too; weapon.dat has the rifle without it. The aiming camera (0x314560) still has the PS2's view angle for the rifle, 35 degrees.
  0x529ae0  first-person weapons: the rifle does not go in
  0x52b020  over the shoulder while CJ burns: the rifle as every other gun"""
import struct, sys
import cavelib

EDITS = {0x529ADC: (0x2C1D0021, 0x2C1D0021), 0x529AE0: (0x408201C0, 0x480001C0),       # bne -> b 0x529ca0
         0x52B01C: (0x2C1D0021, 0x2C1D0021), 0x52B020: (0x4182071C, 0x60000000)}       # beq 0x52b73c -> nop


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    for va, (old, new) in EDITS.items():
        o = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, o)[0] == old, hex(va)
        struct.pack_into(">I", d, o, new)
    open(dst, "wb").write(d)
    print("ps2rifle: 2 words")


if __name__ == "__main__":
    main(*sys.argv[1:3])
