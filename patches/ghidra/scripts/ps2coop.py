"""Two players, the script's part: the second player chooses a character again; the five rampages can be played alone.

usage: GTASATOOL=... ps2coop.py MAINPS3.SCM SCRIPTPS3.IMG OUT.SCM OUT.IMG
       ps2coop.py --text AMERICAN.GXT OUT.GXT PS2_AMERICAN.GXT
Goes with patch_ps2coop.py. Uses ps2scenes.py's way of laying missions back; runs before or after ps2script.py.

Free roam (missions 140 to 144): the PS2's rule again: the second pad's stick or d-pad changes the character, Cross takes it (buttons
32 + n: patch_ps2chute.py); the PS2's help text RUN_XX, which the PS3 took out, stands there meanwhile. 145 to 150 have one girl each.
Rampages (135 to 139): $616 = 0 (from the EBOOT) means alone. Then no second player is made and $620, the second player's body, is
the first player's own, so every question about "both" is about one. NOT as on the PS2. Alone the best times ("2 Player ...") are not
written, and the police helicopter, whose pilot has no weapon, is a Sea Sparrow (447, which the mission loads anyway)."""
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ps2scenes as p, ps2missions as q
once = p.once
ALONE = "00D6: 0\n0038: $616 0\n004D: @%s\n"                         # not alone: jump


def roam(t):
    t = once(t, "00BE:\n02A3: 0", "00BE:\n02A3: 0\n0512: 'RUN_XX'")
    for side in ("0018: $64 100", "001A: -100 $64"):               # the stick's own "button" 0 is one more dead question
        t = once(t, "00D6: 1\n00E1: 1 0\n" + side, "00D6: 0\n" + side)
    t = once(t, "00E1: 1 11", "00E1: 1 43")
    t = once(t, "00E1: 1 10", "00E1: 1 42")
    return once(t, "00D6: 21\n00E1: 1 16\n0A52: 54", "00D6: 0\n00E1: 1 32")


def rampage(n):
    def part(t):
        a = t.index("\n0053: 1 ") + 1
        b = t.index("\n\n:", a)                                     # the label behind the two players' start
        end = re.match(r"\n\n:(L\d+)\n", t[b:])[1]
        start = t[a:b]
        keep = [l for l in start.split("\n") if re.match(r"00A1: \$12 |0173: \$12 |036A: \$12 |08C6: \$12 ", l)]
        assert len(keep) == {135: 2, 136: 3}.get(n, 2), keep
        if n == 138:
            place = re.search(r"^00A1: \$12 (.*)$", start, re.M)[1]
            head = re.search(r"\n(0175: 42@ .*\n020A: 42@ 4)\n$", t[:a])[1]
            keep[:0] = ["00A6: 42@", "00A5: 447 %s 42@" % place, *head.split("\n")]
        alone = ALONE % "COOPTWO" + "0084: $620 $12\n" + "\n".join(keep) + "\n0002: @" + end + "\n\n:COOPTWO\n"
        t = t[:a] + alone + t[a:]
        if n == 135:                                                # the camera for two after the first scene
            t = once(t, "02EB:\n06E0: 2\n0051:", "02EB:\n" + ALONE % "COOPCAM" + "0051:\n\n:COOPCAM\n06E0: 2\n0051:")
        # killed: only the word of failure (WASTED says the rest)
        m = re.search(r"\n(00D6: 0\n0118: \$12\n004D: @L\d+\n00BC: 'MENU_47' 4000 1)\n", t)
        fail = re.search(r"\n\n:(L\d+)\n00BA: 'M_FAIL' 5000 1\n", t)[1]
        t = t[:m.start(1)] + ALONE % "COOPDEAD" + "0002: @" + fail + "\n\n:COOPDEAD\n" + t[m.start(1):]
        # the best time
        m = re.search(r"\n(0016: (\d+@) 1000\n0652: (24[6-9]|250) (\d+@)\n00D6: 0\n001D: \2 \4\n004D: @(L\d+)\n0629: \3 \2)\n", t)
        t = t[:m.start(1)] + ALONE % "COOPTIME" + "0002: @" + m[5] + "\n\n:COOPTIME\n" + t[m.start(1):]
        if n == 136:                                                # with two players the game itself takes this back
            t = once(t, "0004: $1632 0\n00D8:", "0004: $1632 0\n" + ALONE % "COOPBIKE" + "08C6: $12 0\n\n:COOPBIKE\n00D8:")
        assert t.count("\n06E0: ") == 1 + (n == 135)
        return t
    return part


PARTS = {**{n: rampage(n) for n in range(135, 140)}, **{n: roam for n in range(140, 145)}}


def text(src, dst, ps2=None):
    d = open(src, "rb").read()
    ours, bits = q.tables(d)
    s = "Second player: move the left stick to change the character, press Cross to take it."
    if ps2:                                             # the PS2's own words
        his, b8 = q.tables(open(ps2, "rb").read())
        head, keys, data = next(t[1:] for t in his if t[0] == "RUN_2P")
        s = q.word(data, {h: a for a, h in keys}[q.key("RUN_XX")], b8)
        s = re.sub("~[A-Z]~", lambda m: m[0].lower(), s)
    add = {"RUN_2P": {"RUN_XX": s}, "MAIN": {"PU_2PLN": None}}
    new = []
    for name, head, keys, data in ours:
        keys, data = {h: a for a, h in keys}, bytearray(data)
        for k, v in add.get(name, {}).items():
            if v is None:
                v = q.word(data, keys[q.key(k)], bits)
                v += "" if "~>~" in v else "~n~Rampage: hold ~>~ to play alone."
            if q.key(k) in keys and q.word(data, keys[q.key(k)], bits) == v:
                continue
            keys[q.key(k)] = len(data)
            data += v.encode("utf-16le") + b"\0\0"
        new.append((name, head, keys, data + bytes(-len(data) % 4)))
    at = d.index(b"TABL")
    rows, body, a = b"", b"", at + 8 + 12 * len(new)
    for name, head, keys, data in new:
        rows += struct.pack("<8sI", name.encode(), a + len(body))
        body += head + b"TKEY" + struct.pack("<I", 8 * len(keys)) + b"".join(struct.pack("<II", keys[h], h) for h in sorted(keys))
        body += b"TDAT" + struct.pack("<I", len(data)) + data
    open(dst, "wb").write(d[:at] + b"TABL" + struct.pack("<I", len(rows)) + rows + body)
    print("RUN_XX, PU_2PLN")


if __name__ == "__main__":
    if sys.argv[1] == "--text":
        text(*sys.argv[2:5])
    else:
        p.PARTS, p.values = PARTS, lambda: ()
        p.main(*sys.argv[1:5])
