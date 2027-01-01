"""Two players: the second pad reaches the mission script, and one player can start a rampage alone. Args: IN.ELF OUT.ELF.
In place, no code cave. Runs after patch_ps2chute.py; goes with ps2coop.py (the script's part).

1. CRunningScript::GetPadState 0x249ee4 gives 0 for every pad but the first (0x249efc), so IS_BUTTON_PRESSED 1 n is never true and the
   second player cannot choose a character. The PS2 reads both pads. Now the button numbers of ps2chute (32 + n = the pad's button n,
   read by OS_GamepadButton 0x169b4) work with the pad that the script names. The old numbers stay 0 for the second pad: the main
   script still has the makers' own test there (buttons 7 and 14 of pad 1 make a second player anywhere).
2. CPickups, case PICKUP_2P (0x208e84, Android pickups.cpp:920): starts only when the second pad was touched in the last 500 ms. NOT as on
   the PS2: at a rampage (model 1313) the first player's d-pad Right (the PS2's button for "yes") starts it too. The script's variable
   $616, the number of the second player, says which: 0 = alone, 1 = two players (CREATE_PLAYER writes the same 1 there).
3. CDarkel::FailKillFrenzy 0x1e2ce4 (command 09C2) ends the game for two only in a rampage (status 4). Now whenever a second player is there, so
   that the way out of ps2coop.py works in free roam, too. In a rampage it is the same: its status is 4 exactly when there are two.
   The room comes from FindPlayerCoors writing to its place at once."""
import struct, sys
from cavelib import fileoff

START, HELP, OUT = 0x208E84, 0x208F48, 0x208F9C
SECOND = 0x8C9E98 + 616
D = lambda op, t, a, v: op << 26 | t << 21 | a << 16 | v & 0xFFFF
li = lambda t, v: D(14, t, 0, v)
addi = lambda t, a, v: D(14, t, a, v)
lis = lambda t, v: D(15, t, 0, v)
lwz, lhz, stw, stb, lfs, stfs = (lambda t, o, a, op=op: D(op, t, a, o) for op in (32, 40, 36, 38, 48, 52))
mr = lambda t, s: 24 << 26 | s << 21 | t << 16
hi = lambda x: x + 0x8000 >> 16
cmplwi = lambda r, v: D(10, 0, r, v)
cmpwi = lambda r, v: D(11, 0, r, v)
call = lambda to: ("bl", to)
NOP = 0x60000000
BLT, BGT, BEQ = 0x41800000, 0x41810000, 0x41820000


def asm(at, code):
    """words; ("bl" / "b" / a condition, address or label); a label is a string"""
    place, lab = at, {}
    for c in code:
        if isinstance(c, str): lab[c] = place
        else: place += 4
    out, place = [], at
    for c in code:
        if isinstance(c, str): continue
        if isinstance(c, tuple):
            to = lab.get(c[1], c[1]) - place
            c = 0x48000000 | to & 0x3FFFFFC | (c[0] == "bl") if c[0] in ("b", "bl") else c[0] | to & 0xFFFC
        out.append(c & 0xFFFFFFFF)
        place += 4
    return out


PICKUP = [
    li(3, 1), call(0x3489E0), call(0x67CADC),               # how long ago the second pad was touched
    cmplwi(3, 500), li(4, 1), (BLT, "start"),
    lwz(3, 4, 25), lhz(3, 0x22, 3), addi(3, 3, -1313),      # pad 0 at a rampage; at the other icon pad 1, which was asked already
    li(4, 11), call(0x169B4), cmpwi(3, 0), (BEQ, HELP),
    lwz(3, 4, 25), lhz(4, 0x22, 3), addi(4, 4, -1313),      # 0 at a rampage: alone
    "start",
    lis(3, hi(SECOND)), stw(4, SECOND, 3),
    li(31, 1), lis(3, 0xAA), stb(31, -0x173B, 3),           # from here on what was there
    lis(3, 0xA6), addi(3, 3, -0x4848), lis(6, 0x20), lfs(1, 0x7524, 6), lfs(2, 0x7558, 6), li(4, 7), call(0x2F8E20),
    mr(3, 25), call(0x206974),
    li(3, 0), li(4, 0), li(5, 1), li(6, 0), li(7, 0), li(8, 0), call(0x3A2BC8),
    lis(3, 0x8B), addi(3, 3, -0x1824), li(4, -1), call(0x361238),
    li(3, -1), call(0x361574), call(0x67CAF4), lis(3, 0x8B), stfs(1, -0x1818, 3), ("b", OUT)]
OLD = """38600001 b:3489e0 60000000 b:67cadc 60000000 280301f4 408000ac 3c800020 3c6000aa 3be00001 38c47518 3ca000a6 38800007 9be3e8c5
3065b7b8 c026000c c0460040 b:2f8e20 60000000 63230000 b:206974 38800000 38600000 38a00001 38c00000 38e00000 39000000 b:3a2bc8 60000000
3880ffff 30610130 b:361238 60000000 3c80008b c0210130 c0410134 3860ffff 30a4e7dc c0610138 d024e7dc d0450004 d0650008 b:361574 60000000
b:67caf4 60000000 3c60008b d023e7e8 b:208f9c""".split()
PAD = [D(36, 3, 1, 0x70), cmpwi(3, 0), (BEQ, "ok"), cmplwi(31, 32), (BLT, 0x24A0D0), "ok", call(0x3489E0)]
OLD_PAD = "2c030000 4182000c 38600000 480001cc b:3489e0 60000000".split()


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    get = lambda va: struct.unpack_from(">I", d, fileoff(d, va))[0]

    def put(at, old, code):
        for i, o in enumerate(old):
            w = get(at + 4 * i)
            if o[:2] == "b:":
                to = (w & 0x3FFFFFC ^ 0x2000000) - 0x2000000 + at + 4 * i
                assert w >> 26 == 18 and to == int(o[2:], 16), hex(at + 4 * i)
            else:
                assert "%08x" % w == o, "%x: %08x, expected %s" % (at + 4 * i, w, o)
        new = asm(at, code)
        assert len(new) <= len(old), (len(new), len(old))
        for i, w in enumerate(new + [NOP] * (len(old) - len(new))):
            struct.pack_into(">I", d, fileoff(d, at + 4 * i), w)
        return len(new)
    assert START + 4 * len(OLD) == HELP, len(OLD)
    n = put(START, OLD, PICKUP)
    put(0x249EFC, OLD_PAD, PAD)
    put(0x24A0B8, ["38600000"], [lwz(3, 0x70, 1)])          # ps2chute had pad 0 here
    put(0x1E2CF0, "3c60008b a063d7e8 2c030004 40820020".split(), [lis(3, 0xA8), lwz(3, 0xA7886C - 0xA80000, 3), cmpwi(3, 0), (BEQ, 0x1E2D1C)])
    open(dst, "wb").write(d)
    print("ps2coop: the second pad in the script (0x249efc, 0x24a0b8), rampages alone (0x208e84, %d of %d words)" % (n, len(OLD)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
