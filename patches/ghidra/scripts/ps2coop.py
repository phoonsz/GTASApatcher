"""Two players, the script's part: the second player chooses a character again; the five rampages can be played alone; a way out of both.

usage: GTASATOOL=... ps2coop.py MAINPS3.SCM SCRIPTPS3.IMG OUT.SCM OUT.IMG
       ps2coop.py --text AMERICAN.GXT OUT.GXT PS2_AMERICAN.GXT
Goes with patch_ps2coop.py. Uses ps2scenes.py's way of laying missions back; runs before or after ps2script.py.

Free roam (missions 140 to 144): the PS2's rule again: the second pad's stick or d-pad changes the character, Cross takes it (buttons
32 + n: patch_ps2chute.py); the PS2's help text RUN_XX, which the PS3 took out, stands there meanwhile. 145 to 150 have one girl each.
Rampages (135 to 139): $616 = 0 (from the EBOOT) means alone. Then no second player is made and $620, the second player's body, is
the first player's own, so every question about "both" is about one. NOT as on the PS2. Alone the best times ("2 Player ...") are not
written, and the police helicopter, whose pilot has no weapon, is a Sea Sparrow (447, which the mission loads anyway).
The second player's character in the rampages (2026-12-31): NOT as on the PS2, where each mission has model 63. The six of the free walk, chosen while the
first scene stands; Cross of either pad goes on. In a vehicle the second player gets out, changes and gets in again within one frame: no animation of the seat is lost.
Way out (135 to 150, 2026-12-31): NOT as on the PS2, where only a death, the clock or too great a distance ends these missions. The first player holds
Select for 1.5 seconds, a help box asks, d-pad Right ends the mission, d-pad Left or 8 seconds go on. FAIL_KILL_FRENZY then does what the game does when the
players are too far apart: dark picture, second player gone, weapons back (patch_ps2coop.py lets it do so in free roam, too)."""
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


# 907@ which one, 908@ its model, 901@ time of the last change, 902@ since then, 903@ to 906@ the sticks of pad 2
MODELS = (63, 106, 68, 102, 280, 105)                               # the free walk's, in its order
SKIN = "\n:COOPSKIN\n" + ALONE % "COOPSGO" + """0051:

:COOPSGO
00BE:
02A3: 0
0512: 'COOPS'
0006: 907@ 0
01BD: 901@

:COOPSLOOP
0001: 0
00D6: 1
8118: $12
8118: $620
004D: @COOPSEND
00D6: 21
00E1: 1 32
00E1: 0 32
004D: @COOPSMOVE

:COOPSEND
03E6:
0051:

:COOPSMOVE
01BD: 902@
0062: 902@ 901@
00D6: 0
0019: 902@ 250
004D: @COOPSLOOP
0494: 1 903@ 904@ 905@ 906@
00D6: 21
0019: 903@ 100
00E1: 1 43
004D: @COOPSLEFT
000A: 907@ 1
00D6: 0
0019: 907@ 5
004D: @COOPSNEW
0006: 907@ 0
0002: @COOPSNEW

:COOPSLEFT
00D6: 21
001B: -100 903@
00E1: 1 42
004D: @COOPSLOOP
000E: 907@ 1
00D6: 0
001B: 0 907@
004D: @COOPSNEW
0006: 907@ 5

:COOPSNEW
""" + "".join("00D6: 0\n0039: 907@ %d\n004D: @COOPS%d\n0006: 908@ %d\n\n:COOPS%d\n" % (i, i, m, i) for i, m in enumerate(MODELS)) + """0247: 908@

:COOPSLOAD
00D6: 0
8248: 908@
004D: @COOPSSET
0001: 0
0002: @COOPSLOAD

:COOPSSET
00D6: 1
8118: $12
8118: $620
004D: @COOPSEND
%s09C7: $616 908@
%s01BD: 901@
0002: @COOPSLOOP
"""


def skin(t):
    """after rampage(n): the choice between the first scene and the start"""
    two = t[t.index("\n0053: 1 "):]
    two = two[:two.index("\n\n:")]
    seat = re.search(r"\n(0430: \$620 \S+ 0)(?=\n)", two)
    place = re.search(r"\n00A1: \$12 (.*)", two)[1]
    t = once(t, "0001: 5000", "0001: 5000\n0050: @COOPSKIN")
    t = once(t, "0249: 63", "\n".join("0249: %d" % m for m in MODELS))
    return t.rstrip("\n") + "\n" + SKIN % (("0362: $620 %s\n" % place, seat[1] + "\n") if seat else ("", ""))


# 900@: 0 nothing, 4 Select is down, 1 the question is there, 2 out, 3 no (until Select is up); 901@ since when, 902@ how long
QUIT = """
:COOPQUIT
00D6: 0
0039: 900@ 1
004D: @COOPQASK
00D6: 0
00E1: 0 43
004D: @COOPQNO
0006: 900@ 2
03E6:
0051:

:COOPQNO
01BD: 902@
0062: 902@ 901@
00D6: 21
00E1: 0 42
0019: 902@ 8000
004D: @COOPQBACK
0006: 900@ 3
03E6:

:COOPQBACK
0051:

:COOPQASK
00D6: 0
00E1: 0 37
004D: @COOPQUP
00D6: 0
0039: 900@ 0
004D: @COOPQHOLD
0006: 900@ 4
01BD: 901@

:COOPQHOLD
01BD: 902@
0062: 902@ 901@
00D6: 1
0039: 900@ 4
0019: 902@ 1500
004D: @COOPQBACK
0006: 900@ 1
01BD: 901@
0512: 'COOPQ'
0051:

:COOPQUP
0006: 900@ 0
0051:
"""


def quit_(n):
    def part(t):
        first = re.match(r"03A4: '[^']*'\n0050: @(L\d+)\n", t)[1]
        t = once(t, "\n:%s" % first, "\n:%s\n0006: 900@ 0" % first)
        loop = r"(?m)^(:L\d+\n00D6: [12]\n8118: \$12\n8118: \$620\n(?:8119: \d+@\n)?004D: @L\d+\n0001: 0\n)"
        if n < 140:                                                 # the loop while the rampage runs; the word of failure behind it
            at = list(re.finditer(loop + r"(?=(?:.*\n){1,16}?01FA: )", t))
            fail, tail = re.search(r"\n\n:(L\d+)\n00BA: 'M_FAIL' 5000 1\n", t)[1], ""
        else:                                                       # the loop of the free walk (140 to 144 have one before it, which only waits)
            at = list(re.finditer(loop + r"(?=(?:0050: @L\d+\n)?00D6: 1\n8118: )", t))
            fail, tail = "COOPEND", "\n:COOPEND\n0110: $8\n0051:\n"
        assert len(at) == 1, "%d loops" % len(at)
        t = t[:at[0].end(1)] + "0050: @COOPQUIT\n00D6: 0\n0039: 900@ 2\n004D: @COOPGO\n09C2:\n0002: @" + fail + "\n\n:COOPGO\n" + t[at[0].end(1):]
        return t.rstrip("\n") + "\n" + QUIT + tail
    return part


def both(a, b):
    return lambda t: b(a(t))


PARTS = {**{n: both(rampage(n), skin) for n in range(135, 140)}, **{n: roam for n in range(140, 145)}}
PARTS = {n: both(PARTS[n], quit_(n)) if n in PARTS else quit_(n) for n in range(135, 151)}


def text(src, dst, ps2=None):
    d = open(src, "rb").read()
    ours, bits = q.tables(d)
    s = "Second player: move the left stick to change the character, press Cross to take it."
    if ps2:                                             # the PS2's own words
        his, b8 = q.tables(open(ps2, "rb").read())
        head, keys, data = next(t[1:] for t in his if t[0] == "RUN_2P")
        s = q.word(data, {h: a for a, h in keys}[q.key("RUN_XX")], b8)
        s = re.sub("~[A-Z]~", lambda m: m[0].lower(), s)
    add = {"RUN_2P": {"RUN_XX": s}, "MAIN": {"PU_2PLN": None, "COOPS": s, "COOPQ": "Leave this game?~n~~>~ Yes~n~~<~ No"}}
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
    print("RUN_XX, PU_2PLN, COOPS, COOPQ")


if __name__ == "__main__":
    if sys.argv[1] == "--text":
        text(*sys.argv[2:5])
    else:
        p.PARTS, p.values = PARTS, lambda: ()
        p.main(*sys.argv[1:5])
