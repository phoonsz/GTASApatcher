"""Put the PS2's "cut the parachute loose with Triangle" back into player_parachute.scm.

usage: chute_script.py PS3_SCRIPTPS3.IMG OUT.IMG PS3_MAINPS3.SCM OUT.SCM

PS2, parachute open (script state 3): IS_BUTTON_PRESSED 0 15 -> CLEAR_CHAR_TASKS player, state 6 (which drops the canopy and takes
the parachute away), flag 3. The mobile version removed these six commands. They go back at the same place, 36 bytes;
the button number is 35, the pad's Triangle, which patch_ps2chute.py adds to the EBOOT (without it: never pressed).
Jumps past that place move by 36. The game reads as many bytes of a streamed script as the table in the main script says,
so that number (a 32 bit value) grows by 36 too; nothing else changes in main.scm. The WAITs, where a saved script stops, are all
before the new commands: saved games stay right.

Landing (2027-01-01; the PS2's script does the same, on purpose not as the PS2): the normal fall under the canopy is 5 m/s, and from 4 m/s on the script
plays FALL_FRONT: CJ lies flat in the air for 0.7 s, then gets up. PARA_LAND (parachute.ifp: knees bend, he takes the harness off, stands) was made for
it and no script plays it. Here it takes the place of those five commands, in the same bytes. Slow landings (stick back) still run, over 10 m/s still kills."""
import struct, sys

NAME, AT, SIZE = b"player_parachute.scm", 4322, 5599
PLAYER, STATE, FLAG = 12, 11600, 11540                     # the PS3 script's variables ($12, PS2 $6052, PS2 $5992)
u = struct.unpack_from


def var(op, v, n):
    return struct.pack("<HBHBb", op, 2, v, 4, n)


def new_script(s):
    """The script (SIZE bytes) with the block in; every local jump past AT moved."""
    assert s[AT - 7:AT + 6] == bytes.fromhex("06000300000407" "d6000400" "ca03"), "not the PS3 player_parachute.scm"
    size = 36
    block = bytes.fromhex("d6000400") + bytes.fromhex("e10004000423")
    block += struct.pack("<HBi", 0x4D, 1, -(AT + size)) + struct.pack("<HBH", 0x687, 2, PLAYER)
    block += var(4, STATE, 6) + var(4, FLAG, 3)
    assert len(block) == size
    s, moved = bytearray(s), 0
    for o in range(len(s) - 6):
        op, kind, to = u("<HBi", s, o)
        if op in (2, 0x4D, 0x50) and kind == 1 and -SIZE < to < -AT:       # GOTO, GOTO_IF_FALSE, GOSUB
            struct.pack_into("<i", s, o + 3, to - size)
            moved += 1
    return bytes(s[:AT] + block + s[AT:]), moved


def landing(s):
    """FALL_FRONT + GETUP_FRONT -> PARA_LAND; the size stays."""
    if s.count(b"\x0e\x09PARA_LAND\x0e\x09PARACHUTE"): return s, False
    a = s.index(b"\x0e\x0aFALL_FRONT") - 9                         # OPEN_SEQUENCE_TASK 14@, TASK_PLAY_ANIM_NON_INTERRUPTABLE -1
    e = s.index(b"\x1b\x06\x03\x0e\x00", a) + 5                   # CLEAR_SEQUENCE_TASK 14@, then the GOTO past the slow landing
    assert s[a:a + 5] == bytes.fromhex("1506030e00"), "the landing"
    assert s[e:e + 3] == bytes.fromhex("020001") and e - a == 97, "the landing's end"
    new = struct.pack("<HBH", 0x812, 2, PLAYER) + b"\x0e\x09PARA_LAND\x0e\x09PARACHUTE" + b"\x06" + struct.pack("<f", 8)
    new += bytes.fromhex("0400" * 4 + "04fe") + s[e:e + 7]          # once, no lock, to its end; GOTO
    return s[:a] + new + bytes(e - a - len(new)) + s[e:], True


def main(img, img_out, scm, scm_out):
    d, m = bytearray(open(img, "rb").read()), bytearray(open(scm, "rb").read())
    n = u("<I", d, 4)[0]
    hit = [i for i in range(n) if d[16 + 32 * i:40 + 32 * i].split(b"\0")[0].lower() == NAME]
    row = m.find(b"PLAYER_PARACHUTE\0")
    assert d[:4] == b"VER2" and len(hit) == 1 and row > 0
    o, sectors, _ = u("<IHH", d, 8 + 32 * hit[0])
    size = u("<I", m, row + 24)[0]
    if size == SIZE + 36:
        s = bytes(d[o * 2048:o * 2048 + size])
    else:
        assert size == SIZE, size
        s, moved = new_script(bytes(d[o * 2048:o * 2048 + SIZE]))
        assert len(s) <= sectors * 2048
        struct.pack_into("<I", m, row + 24, len(s))
        print("player_parachute.scm: Triangle back, %d jumps moved, %d -> %d bytes" % (moved, SIZE, len(s)))
    s, done = landing(s)
    d[o * 2048:o * 2048 + len(s)] = s
    print("landing: %s" % ("PARA_LAND" if done else "already done"))
    open(img_out, "wb").write(d)
    open(scm_out, "wb").write(m)


if __name__ == "__main__":
    main(*sys.argv[1:])
