"""Help texts of the shops in the PS3's streamed scripts, as the PS2 has them.

usage: shop_scripts.py PS3_SCRIPTPS3.IMG OUT.IMG PS3_MAINPS3.SCM OUT.SCM

Shops. PS2: every list has its help text, made with the list and shown again after each choice. PS3: the text is cleared after a
choice but shown again only when the list is made new, which it is not (food, barber); the second list of the clothes shop, two of
the wardrobe and one of the garage have none; tattoo and barber clear it even when CJ cannot pay. The PS3's own texts (all
languages) are used, those that say the same.
Arcade machines: the script asks for DUAL_A, which the PS3 lost, so no text comes; GYM181X says "press ... to use this machine"."""
import struct, sys

u = struct.unpack_from
JUMPS = (0x02, 0x4D, 0x50)                                  # GOTO, GOTO_IF_FALSE, GOSUB
H = bytes.fromhex
IF, ANSWER = H("d6000400"), H("e603")                       # one condition; CLEAR_HELP is 03E6
ELSE = lambda to: ("jump", 0x4D, to)
AT = lambda name: ("label", name)
is_global = lambda n, v: H("3800") + struct.pack("<BHBb", 2, n, 4, v)
set_global = lambda n, v: H("0400") + struct.pack("<BHBb", 2, n, 4, v)


def tidy(name, s):
    """{script: list of (offset, number of old bytes, new parts)}; the old bytes are checked against the listing's commands"""
    def shown(at, key):                                     # PRINT_HELP_FOREVER_CONDITIONAL_HID key 0, taken from the script
        assert s[at + 2:at + 3] == b"\x09" and s[at + 11:at + 13] == b"\x04\0", (name, at, s[at:at + 13])
        return s[at:at + 2] + b"\x09" + key.encode().ljust(8, b"\0") + b"\x04\0"

    def first(guard, end, out):                             # the text before the question "is there a list already"
        assert s[guard:guard + 4] == IF and s[guard + 11:guard + 14] == H("4d0001") and s[end:end + 2] != s[end - 13:end - 11]
        return (guard, end - guard, [s[guard + 18:end], s[guard:guard + 11], ELSE(out)])

    def cleared(at):
        assert s[at:at + 2] == ANSWER, (name, at)
        return (at, 2, [])

    def with_help(at, like, key):                           # after CREATE_SHOP_WIDGET
        assert s[at + 2:at + 3] == b"\x09", (name, at)
        return (at + 11, 0, [shown(like, key)])

    if name == "arcade":
        assert s[624:634] == b"\x09DUAL_A\0\0\x04"
        return [(625, 8, [b"GYM181X\0"])]
    if name == "junkfud":
        return [first(11777, 11821, 11947)]
    if name == "barber":
        return [first(8366, 8410, 8523), cleared(5778),
                (3509, 0, [IF, is_global(44432, 1), ELSE("no"), shown(5557, "BARHID"), set_global(15232, 0), AT("no")])]
    if name == "clothes":
        return [with_help(8729, 8567, "CLOTHID")]
    if name == "wardrobe":
        return [with_help(8123, 9407, "MODHID2"), with_help(8523, 9407, "CLOTHID"), with_help(10886, 9407, "TATHID3")]
    if name == "carmod1":
        return [with_help(14476, 14354, "MODHID")]
    if name == "tattoo":
        return [cleared(5278), (5676, 0, [ANSWER]), cleared(6956), (7159, 0, [ANSWER])]
    raise AssertionError(name)


SIZES = {"arcade": 791, "junkfud": 11965, "barber": 8534, "clothes": 9189, "wardrobe": 10959, "carmod1": 22276, "tattoo": 13530}

SAME = {"arcade": (625, b"DU"), "junkfud": (11777, IF[:2]), "tattoo": (5278, ANSWER)}   # as long as before: what stands there in the PS3's


def edited(s, edits):
    """the script with its changes in; every jump goes to the same command as before, or to what was put before it"""
    edits, jumps, size = sorted(edits, key=lambda e: e[0]), [], len(s)
    out, at, moved, asks = bytearray(), 0, [], []
    for o, n, parts in edits:
        assert o >= at
        out += s[at:o]
        names, start = {}, len(out)
        mine = []
        for p in parts:
            if isinstance(p, bytes): out += p
            elif p[0] == "label": names[p[1]] = len(out)
            else:
                mine.append((len(out), p[2]))
                out += struct.pack("<HBi", p[1], 1, 0)
        asks += [(a, names[t]) if isinstance(t, str) else (a, -t) for a, t in mine]
        moved.append((o, o + n, start, len(out) - o - n))
        at = o + n
    out += s[at:]

    def to(a):
        by = 0
        for o, end, start, d in moved:
            if a == o: return start                         # the new commands come first
            if a >= end: by = d
            elif a > o: raise AssertionError("a jump into a changed part: %d" % a)
        return a + by

    def place(o):                                           # of an old command that stays
        by = 0
        for _, end, _, d in moved:
            if o >= end: by = d
        return o + by
    for o in range(size - 6):
        op, kind, t = u("<HBi", s, o)
        if op in JUMPS and kind == 1 and -size < t < 0 and not any(a <= o < e for a, e, _, _ in moved):
            struct.pack_into("<i", out, place(o) + 3, -to(-t))
            jumps.append(o)
    for head, skip in ((H("7108"), 3), (H("7208"), 1)):     # SWITCH_START: value, count, default?, default, 7 x (number, place);
        o = -1                                              # its continuation: 9 x (number, place)
        while (o := s.find(head, o + 1)) >= 0:
            p, vals = o + 2, []
            while len(vals) < 18 and p < size and s[p] in (1, 2, 3, 4, 5):
                vals.append((s[p], p))
                p += {1: 5, 2: 3, 3: 3, 4: 2, 5: 3}[s[p]]
            if len(vals) < 18 or any(k != 1 for k, _ in vals[skip::2]):
                continue
            for _, p in vals[skip::2]:
                t = u("<i", s, p + 1)[0]
                assert -size < t < 0
                struct.pack_into("<i", out, place(p) + 1, -to(-t))
                jumps.append(p)
    for a, t in asks:
        struct.pack_into("<i", out, a + 3, -t if t >= 0 else -to(-t))
    return bytes(out), len(jumps)


def rows(m):
    """{script: place of its size} in the main script's table of streamed scripts (28 bytes each: name, place, size)"""
    o = m.find(b"GYMBENCH\0")
    assert o > 0
    while 32 <= m[o - 28] < 127: o -= 28
    out = {}
    while 32 <= m[o] < 127:
        out[m[o:o + 20].split(b"\0")[0].decode().lower()] = o + 24
        o += 28
    return out


def main(img, img_out, scm, scm_out):
    d, m = bytearray(open(img, "rb").read()), bytearray(open(scm, "rb").read())
    assert d[:4] == b"VER2"
    files = {d[16 + 32 * i:40 + 32 * i].split(b"\0")[0].lower().decode(): 8 + 32 * i for i in range(u("<I", d, 4)[0])}
    table = rows(m)
    for name, size in SIZES.items():
        o, sectors, _ = u("<IHH", d, files[name + ".scm"])
        o, have = o * 2048, u("<I", m, table[name])[0]
        s = bytes(d[o:o + size])
        if have != size or (name in SAME and s[SAME[name][0]:SAME[name][0] + 2] != SAME[name][1]):
            print("%s: already done" % name)
            continue
        new, n = edited(s, tidy(name, s))
        assert len(new) <= sectors * 2048, "%s: %d bytes" % (name, len(new))
        d[o:o + sectors * 2048] = new.ljust(sectors * 2048, b"\0")
        struct.pack_into("<I", m, table[name], len(new))
        print("%s: %d jumps, %d -> %d bytes" % (name, n, size, len(new)))
    open(img_out, "wb").write(d)
    open(scm_out, "wb").write(m)


if __name__ == "__main__":
    main(*sys.argv[1:])
