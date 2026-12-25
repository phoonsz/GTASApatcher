"""The arcade games' screens (missions 3..6 of the main script) as the PS2 has them.

usage: arcade_scripts.py PS3_MAINPS3.SCM OUT.SCM

PS2: the television's dark corners are TVCORN, one corner drawn four times, and the scores stand near the edges. PS3: one picture of an
arcade cabinet (CABCORN) covers the edges and the scores, bars and counters were moved inside it. Here every place is the PS2's
again and the picture is TVCORN4, the PS2's four corners in one (made by the patcher's step). No command changes its length."""
import struct, sys

OLD, NEW = b"CABCORN", b"TVCORN4"
# mission: [(place of the command in the mission, number of its first float, the PS3's numbers, the PS2's)]
MOVED = {
    3: [(9396, 0, (130, 45), (95, 45)), (9436, 0, (130, 60), (95, 70)), (9479, 0, (520, 45), (550, 45)),
        (9500, 1, (495, 80, 58, 24), (527.253, 84.2723, 48, 24)), (9559, 0, (524, 70), (554.728, 70)),
        (9602, 0, (95, 295), (95, 350)), (9642, 0, (95, 315), (95, 375)), (9685, 0, (535, 295), (550, 350)),
        (9725, 0, (535, 315), (550, 375))],
    4: [(10374, 1, (320,), (400,)), (10392, 1, (70, 270), (50, 350)), (10425, 1, (70,), (50,)), (10475, 1, (320,), (400,)),
        (10493, 1, (90, 270), (70, 350)), (10526, 1, (90,), (70,))],
    5: [(5505, 0, (510, 48), (560, 48)), (5556, 0, (130, 48), (80, 48)), (12106, 0, (320, 50), (320, 64))],
    6: [(4622, 0, (550, 60), (560, 390)), (4646, 1, (550, 60), (560, 390)), (4687, 1, (550, 60), (560, 390)),
        (4735, 0, (500, 60), (90, 390)), (4759, 1, (500, 60), (90, 390)), (4800, 1, (500, 60), (90, 390)),
        (4920, 0, (300, 60), (320, 390)), (4954, 0, (300, 60), (320, 390)), (4981, 1, (300, 60), (320, 390)),
        (5029, 0, (350, 60), (320, 70)), (5053, 1, (350, 60), (320, 70))]}
SIZE = {1: 4, 2: 2, 3: 2, 4: 1, 5: 2, 6: 4, 7: 6, 8: 6}      # bytes after the kind of a parameter; 9: text of 8


def missions(m):
    a = 0
    for _ in range(2):
        a = struct.unpack_from("<i", m, a + 3)[0]
    main, _, n = struct.unpack_from("<IIH", m, a + 8)
    return struct.unpack_from("<%dI" % n, m, m.index(struct.pack("<I", main), a + 12))


def main(scm, out):
    m = bytearray(open(scm, "rb").read())
    at, done = missions(m), 0
    for k, moves in MOVED.items():
        start, end = at[k], at[k + 1]
        if m.count(NEW, start, end):
            continue
        assert m.count(OLD, start, end) == 1, k
        p = m.index(OLD, start, end)
        m[p:p + 7] = NEW
        for o, first, old, new in moves:
            p = start + o + 2
            for _ in range(first):
                p += 1 + SIZE[m[p]]
            for a, b in zip(old, new):
                assert m[p] == 6 and struct.unpack_from("<f", m, p + 1)[0] == a, (k, o, a)
                struct.pack_into("<f", m, p + 1, b)
                p += 5
        done += 1
    open(out, "wb").write(m)
    print("arcade screens: %s" % ("%d games" % done if done else "already done"))


if __name__ == "__main__":
    main(*sys.argv[1:])
