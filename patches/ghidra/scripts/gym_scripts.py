"""The PS2's effort in the gym: bench, dumbbells, bicycle and treadmill.

usage: gym_scripts.py PS3_SCRIPTPS3.IMG OUT.IMG PS3_MAINPS3.SCM OUT.SCM
       gym_scripts.py PS3_AMERICAN.GXT OUT.GXT --text PS2_AMERICAN.GXT

PS2 (gymbench.scm and the others): in every picture the power falls by the weight's number (1..10; 4 while the weight comes down;
bicycle 0.7; treadmill the level's own number), and each new press adds the player's strength. Weights want Cross and Circle in
turns, bicycle and treadmill Cross. The bar "power" shows it; at 100 the weight goes up once.
PS3: one touch of the "tap meter" sets the power to 100 at once, so 320 lbs are as light as 40; the weights halve the wrong
variable, the thumb circle replaces the pedals, the power bar is gone, and on the treadmill CJ falls only after a while.
What the PS2 has goes back in its place. The pad's Cross and Circle are the numbers 32 and 33 that patch_ps2chute.py adds to
IS_BUTTON_PRESSED (16 and 17 never see the pad). Jumps past a change move with it, and so does each script's size in the
table of the main script.
--text: the PS2's own words for the two weights (its language file has English only), with the PS3's names for the buttons."""
import struct, sys, zlib

u = struct.unpack_from
JUMPS = (0x02, 0x4D, 0x50)                                  # GOTO, GOTO_IF_FALSE, GOSUB
H = bytes.fromhex
V = lambda n: b"\x02" + struct.pack("<H", n)                # global variable
L = lambda n: b"\x03" + struct.pack("<H", n)                # local variable
F = lambda x: b"\x06" + struct.pack("<f", x)
clear = lambda n: H("5101") + V(n)
cross, circle = H("e10004000420"), H("e10004000421")
no_cross, no_circle = H("e18004000420"), H("e18004000421")


def counter(var, bar, place, text):
    return H("f704") + V(var) + bytes([4, bar, 4, place, 9]) + text.encode().ljust(8, b"\0")


def swap(var):                                             # what the mobile version does with half of a number
    return H("1500") + var + F(2)


def back(var):
    return H("1100") + var + F(2)


def weight(at, power, reps, shown, name, mark, drop, tap, tap_end, buttons, clears):
    """bench and dumbbells: (offset, old bytes or end, new bytes)"""
    number = V(40416 if mark == "bench" else 40520)
    now = L(19) if mark == "bench" else V(40536)
    timed, plain = (H("8200"), H("6500")) if mark == "bench" else (H("8000"), H("6100"))
    timed4, plain4 = (H("7f00"), H("0f00")) if mark == "bench" else (H("7e00"), H("0d00"))
    return [(at, H("8400") + V(shown) + V(name) + counter(reps, 0, 1, "GYM1_2") + counter(shown, 0, 2, "GYM1_72"),
             counter(power, 1, 1, "GYM1_1") + counter(reps, 0, 2, "GYM1_2")),
            (drop, swap(V(40520)) + timed + now + number + back(V(40520)), plain + now + number),
            (drop + 46, timed4 + now + F(2), plain4 + now + F(4)),
            (tap, tap_end, b"")] + buttons + [(o, clear(shown), clear(power)) for o in clears]


EDITS = {
    "gymbench": (8246, weight(3459, 12820, 40424, 12824, 40428, "bench", 3827, 4115, 4194,
                              [(3887, H("e18004000410"), no_cross), (3929, H("e18004000411"), no_circle),
                               (3996, H("e10004000410"), cross), (4013, H("e10004000411"), no_circle),
                               (4063, H("e10004000411"), circle), (4069, H("e18004000410"), no_cross),
                               (2841, H("1205") + b"\x09GYM1X37\0", H("1205") + b"\x09GYM1_37\0"),
                               (3670, H("1205") + b"\x09GYM1X37\0", H("1205") + b"\x09GYM1_37\0")], (3102, 7700, 8182))),
    "gymdumb": (7666, weight(3356, 12820, 40524, 12824, 40556, "dumb", 3559, 3847, 3926,
                             [(3619, H("e18004000411"), no_circle), (3661, H("e18004000410"), no_cross),
                              (3728, H("e10004000410"), cross), (3745, H("e18004000411"), no_circle),
                              (3795, H("e10004000411"), circle), (3801, H("e18004000410"), no_cross),
                              (2979, H("e503") + b"\x09GYM136X\0", H("e503") + b"\x09GYM1_36\0")], (7389, 7627))),
    "gymbike": (6333, [(2521, counter(40344, 0, 1, "GYM1_4") + counter(40348, 0, 2, "GYM1_3"),
                        counter(40340, 1, 1, "GYM1_1") + counter(40344, 0, 2, "GYM1_4") + counter(40348, 0, 3, "GYM1_3")),
                       (2734, H("7f00") + L(15) + F(.35), H("0f00") + L(15) + F(.7)),
                       (2748, H("520a05a300"), cross), (2793, 2825, b""), (2829, H("528a05a300"), no_cross),
                       (5710, clear(40344), clear(40340) + clear(40344))]),
    "gymtread": (5955, [(2138, counter(40472, 0, 1, "GYM1_4") + counter(40484, 0, 2, "GYM1_3"),
                         counter(40476, 1, 1, "GYM1_1") + counter(40472, 0, 2, "GYM1_4") + counter(40484, 0, 3, "GYM1_3")),
                        (2174, H("0700") + L(18) + F(0), H("0700") + L(18) + F(30)),
                        (2258, swap(L(20)) .replace(H("1500"), H("1700"), 1) + H("8100") + L(18) + L(20) + H("1300") + L(20) + F(2),
                         H("6300") + L(18) + L(20)),
                        (2286, 2343, b""), (2347, H("520a05a300"), cross), (2396, H("528a05a300"), no_cross),
                        (3330, H("1800") + V(40488) + H("0428"), H("2100") + L(18) + F(0)),       # the sound: when he runs
                        (3374, H("d6000402"), H("d6000401")), (3393, H("3800") + V(12896) + H("0401"), b""),   # falls at 0
                        (3830, clear(40472), clear(40476) + clear(40472)), (5702, clear(40472), clear(40476) + clear(40472))]),
}


def new_script(name, s):
    """the script with its changes in; every local jump goes to the same command as before"""
    size, edits = EDITS[name]
    edits, out, at, moved = sorted(edits), bytearray(), 0, []
    assert len(s) == size
    for o, old, new in edits:
        end = old if isinstance(old, int) else o + len(old)
        assert isinstance(old, int) or s[o:end] == old, "%s: not the PS3's script at %d: %s" % (name, o, s[o:end].hex())
        assert o >= at, o
        out += s[at:o] + new
        moved.append((o, end, len(out) - end))
        at = end
    out += s[at:]
    first = edits[0][0]

    def to(a):
        by = 0
        for o, end, d in moved:
            if a >= end: by = d
            elif a > o: raise AssertionError("%s: a jump into a changed part: %d" % (name, a))
        return a + by
    n = 0
    for o in range(size - 6):
        op, kind, t = u("<HBi", s, o)
        if op in JUMPS and kind == 1 and -size < t < -first and not any(a <= o < e for a, e, _ in moved):
            new = to(-t)
            if new != -t:
                struct.pack_into("<i", out, to(o) + 3, -new)
                n += 1
    return bytes(out), n


def scripts(img, img_out, scm, scm_out):
    d, m = bytearray(open(img, "rb").read()), bytearray(open(scm, "rb").read())
    assert d[:4] == b"VER2"
    rows = {d[16 + 32 * i:40 + 32 * i].split(b"\0")[0].lower().decode(): 8 + 32 * i for i in range(u("<I", d, 4)[0])}
    for name, (size, _) in EDITS.items():
        o, sectors, _ = u("<IHH", d, rows[name + ".scm"])
        row = m.find(name.upper().encode() + b"\0")
        assert row > 0 and m.find(name.upper().encode() + b"\0", row + 1) < 0
        have = u("<I", m, row + 24)[0]
        if have != size:
            a = o * 2048
            assert b"GYM1_1\0" in d[a:a + have], name
            print("%s: already done" % name)
            continue
        s, n = new_script(name, bytes(d[o * 2048:o * 2048 + size]))
        assert len(s) <= sectors * 2048, "%s: %d bytes" % (name, len(s))
        d[o * 2048:(o + sectors) * 2048] = s.ljust(sectors * 2048, b"\0")
        struct.pack_into("<I", m, row + 24, len(s))
        print("%s: %d changes, %d jumps moved, %d -> %d bytes" % (name, len(EDITS[name][1]), n, size, len(s)))
    open(img_out, "wb").write(d)
    open(scm_out, "wb").write(m)


# ---- the two help texts ----
def texts(d):
    """{hash: (place, text)} of the table MAIN; 8 or 16 bits a letter"""
    bits = u("<H", d, 2)[0]
    assert d[4:8] == b"TABL" and d[12:17] == b"MAIN\0"
    o = u("<I", d, 20)[0]
    assert d[o:o + 4] == b"TKEY"
    size, out = u("<I", d, o + 4)[0], {}
    data, step = o + 16 + size, bits // 8
    for k in range(size // 8):
        at, h = u("<II", d, o + 8 + 8 * k)
        a = e = data + at
        while d[e:e + step] != bytes(step): e += step
        out[h] = a, d[a:e].decode("utf-16le" if step == 2 else "latin-1")
    return out


BUTTONS = {"~x~": "~m~~widget_tap_meter_button~", "~o~": "~m~~widget_magnet~", "~t~": "~m~~widget_store_cancel~", "~w~": ""}


def text(gxt, out, ps2):
    key = lambda k: zlib.crc32(k.encode()) ^ 0xFFFFFFFF
    d, theirs = bytearray(open(gxt, "rb").read()), texts(open(ps2, "rb").read())
    ours, starts = texts(d), {}
    for k, more in (("GYM1_37", ()), ("GYM1_36", ("GYM1_25",))):       # the PS2 shows GYM1_25 after GYM1_36; the PS3's script does not
        s = "~n~".join(theirs[key(n)][1] for n in (k,) + more)
        for a, b in BUTTONS.items():
            s = s.replace(a, b)
        a, old = ours[key(k)]
        raw, room = s.encode("utf-16le"), len(old.encode("utf-16le"))
        if old == s:
            print("%s: already done" % k)
            continue
        assert sum(1 for p, _ in ours.values() if p == a) == 1
        assert len(raw) <= room, "%s: %d letters for %d" % (k, len(s), len(old))
        d[a:a + room] = raw.ljust(room, b"\0")
        print("%s = %s" % (k, s))
    open(out, "wb").write(d)


if __name__ == "__main__":
    text(*sys.argv[1:3], sys.argv[4]) if sys.argv[3] == "--text" else scripts(*sys.argv[1:])
