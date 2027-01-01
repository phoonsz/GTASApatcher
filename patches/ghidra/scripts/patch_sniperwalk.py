"""CJ walks while he aims with the sniper rifle: left stick walks, right stick aims, as on the PC (2027-01-01). Args: IN.ELF OUT.ELF

weapon.dat lets the sniper move while aiming (flag 0x10) in every version. The PC reads the walking stick there (CPad 0x540dc0 / 0x540e20, used by
PlayerControlZeldaWeapon 0x687c20); the PS2 gives 0, and the mobile version makes the left stick aim too. Only the sniper (CCamera::PlayerWeaponMode
0xa5eac0 + 0x7b4 = 7) changes; rocket launchers and the camera stay as they are. As on the PC, CJ stands still while a shot is fired (no flag 0x20).
  0x34ae34, 0x34af2c  CPad::GetPedWalkLeftRight / UpDown: "first-person weapon" answers no for the sniper, so the stick is read
  0x52c968  PlayerControlZeldaWeapon: the sniper takes the stick instead of 0
  0x316720  CCam::Process_M16_1stPerson: the walking stick does not turn the view"""
import struct, sys
import cavelib

FIRST, TOUCHED = 0x322B88, 0x102780                                # CCamera::Using1stPersonWeaponMode, CTouchInterface::IsTouched
LIS, LHZ, IS7 = 0x3C0000A6, 0xA000F274, 0x2C000007                 # mode = 0xa5eac0 + 0x7b4 = 0xa60000 - 0xd8c
bl = lambda a, b, link=1: 0x48000000 | (b - a) & 0x3FFFFFC | link


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    at = cavelib.cave(d)
    def unless(to, va):                                             # r3 = 0 for the sniper, else the game's function with its arguments
        w = [LIS | 11 << 21, LHZ | 11 << 21 | 11 << 16, IS7 | 11 << 16, 0x4182000C, 0, 0x60000000, 0x38600000, 0x4E800020]
        w[4] = bl(va + 16, to, 0)
        return w
    a, b = at, at + 32
    code = unless(FIRST, a) + unless(TOUCHED, b)
    cavelib.commit(d, at, struct.pack(">%dI" % len(code), *code))
    edits = {0x34AE34: (bl(0x34AE34, FIRST), bl(0x34AE34, a)), 0x34AF2C: (bl(0x34AF2C, FIRST), bl(0x34AF2C, a)),
             0x316720: (bl(0x316720, TOUCHED), bl(0x316720, b)),
             0x52C968: (0x3C6000A6, LIS | 3 << 21), 0x52C96C: (0x3063EAC0, LHZ | 3 << 21 | 3 << 16),
             0x52C970: (bl(0x52C970, FIRST), IS7 | 3 << 16), 0x52C974: (0x60000000, 0x41820020)}        # beq 0x52c994
    for va, (old, new) in edits.items():
        o = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, o)[0] == old, hex(va)
        struct.pack_into(">I", d, o, new)
    open(dst, "wb").write(d)
    print("sniperwalk: %d bytes at %#x" % (4 * len(code), at))


if __name__ == "__main__":
    main(*sys.argv[1:3])
