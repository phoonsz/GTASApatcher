"""The PS2's beat bar of the dance and lowrider games.

usage: dance_script.py PS3_SCRIPTPS3.IMG OUT.IMG PS3_MAINPS3.SCM OUT.SCM PS2_MAIN.SCM

The main script's BDISPLY draws the beats. PS2: Cross, Square, Triangle, Circle and the arrows run to a ring near the lower right
corner, and a flash shows a hit. PS3: another bar, on a dark band, with round icons and words like "Great".
The PS2's own commands take the place of the PS3's (they are shorter): jumps move to the new place, the global variables get the
PS3's numbers. The pictures' colours stay (patch_ps2menus.py draws them as the PS2 does). The script's two clocks are its variables 40
and 41 here, 32 and 33 on the PS2: the flash of a hit runs by the second one. The dance itself and the lowriders' contest:
ps2missions.py. The PS3's game has other pictures under the PS2's names of the ring and the arrows: the PS2's come in under the
names of PICTURES (gamesteps.py, dance), which are as long as the old ones."""
import struct, sys

u = struct.unpack_from
OLD, OLD_END, NEW, NEW_END = 127208, 132960, 120249, 122475
VARS = {4144: 4188, 4148: 4192, 4152: 4196, 4156: 4200, 4160: 4204, 4164: 4208, 4168: 4212, 4172: 4228, 4176: 4244, 4180: 4248,
        4184: 4252, 4188: 4256, 4192: 4260, 292: 288, 296: 292}
PICTURES = {"CRING": "2RING", "UP": "2U", "DOWN": "2DWN", "LEFT": "2LFT", "RIGHT": "2RGHT", "UPR": "2UR", "UPL": "2UL",
            "DOWNR": "2DWNR", "DOWNL": "2DWNL", "CROSS": "2CROS", "CIRCLE": "2CIRCL", "SQUARE": "2SQUAR", "TRIANG": "2TRIAN"}
HEAD = b"\xa4\x03\x09BDISPLY\0"
SIZE = {1: 4, 2: 2, 3: 2, 4: 1, 5: 2, 6: 4, 9: 8}
# the commands of this script by their number of values
COUNT = {n: k for k, v in {
    0: (0x4E, 0x51, 0x391, 0x9FA), 1: (1, 2, 0x4D, 0x50, 0xD6, 0x1BD, 0x390, 0x3A4, 0x3E3, 0x3F0, 0x953), 4: (0x7B1,), 9: (0x38D,), 18: (0x871,),
    2: (4, 5, 6, 7, 0xA, 0xB, 0xE, 0x12, 0x13, 0x18, 0x19, 0x1B, 0x1D, 0x1E, 0x2B, 0x38, 0x39, 0x3B, 0x5A, 0x5C, 0x5F, 0x60, 0x62, 0x6F, 0x72,
        0x73, 0x85, 0x86, 0x8B, 0x8F, 0x92, 0x93, 0x38F, 0x4A4)}.items() for n in v}


def body(p):
    """the PS2's script with the PS3's places and variables"""
    out, o, starts, jumps = bytearray(p[NEW:NEW_END]), 0, set(), []
    assert out.startswith(HEAD), "not the PS2's main script"
    while o < len(out):
        starts.add(o)
        op = u("<H", out, o)[0] & 0x7FFF
        o += 2
        for _ in range(COUNT[op]):
            k = out[o]
            if k == 1:
                t = u("<i", out, o + 1)[0]
                if op in (2, 0x4D, 0x50, 0x871):
                    assert NEW <= t < NEW_END, t
                    jumps.append(t - NEW)
                    struct.pack_into("<i", out, o + 1, t - NEW + OLD)
            elif k == 3:                                # its own variables: the PS3 has 40 before the two clocks, not 32
                n = u("<H", out, o + 1)[0]
                struct.pack_into("<H", out, o + 1, n + 8 if n >= 32 else n)
            elif k == 2:
                struct.pack_into("<H", out, o + 1, VARS[u("<H", out, o + 1)[0]])
            elif k == 14 and op == 0x38F:
                name = bytes(out[o + 2:o + 2 + out[o + 1]])
                new = PICTURES.get(name.rstrip(b"\0").decode(), "").encode()
                assert not new or len(new) == len(name.rstrip(b"\0"))
                out[o + 2:o + 2 + len(new)] = new
            o += 2 + out[o + 1] if k == 14 else 1 + SIZE[k]
    assert o == len(out) and all(j in starts for j in jumps), sorted(set(jumps) - starts)
    return bytes(out)


def main(img, img_out, scm, scm_out, ps2):
    d, m = bytearray(open(img, "rb").read()), bytearray(open(scm, "rb").read())
    new = body(open(ps2, "rb").read())
    if m[OLD:OLD + len(new)] == new:
        print("beat bar: already done")
    else:
        assert m[OLD:].startswith(HEAD) and m[OLD_END:].startswith(b"\xa4\x03\x09IMPEXPM\0"), "not the PS3's main script"
        assert not any(m[i + 1] == 0 and m[i + 2] == 1 and OLD < u("<i", m, i + 3)[0] < OLD_END
                       for i in (*range(OLD - 7), *range(OLD_END, len(m) - 7)) if m[i] in (2, 0x4D, 0x50, 0x4F)), "a jump into the beat bar"
        m[OLD:OLD_END] = new.ljust(OLD_END - OLD, b"\0")
        print("beat bar: %d bytes for %d" % (len(new), OLD_END - OLD))
    open(img_out, "wb").write(d)
    open(scm_out, "wb").write(m)


if __name__ == "__main__":
    main(*sys.argv[1:])
