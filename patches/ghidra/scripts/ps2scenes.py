"""Parts the PS3's mission script lost against the PS2's, and scenes that both games have but the makers switched off, back in a
mainPS3.scm / scriptps3.img that other patches may have changed.

usage: GTASATOOL=... ps2scenes.py MAINPS3.SCM SCRIPTPS3.IMG OUT.SCM OUT.IMG      (GTASAtool with the `scm` command)
       ps2scenes.py --text AMERICAN.GXT OUT.GXT                                  (the score that Life's a Beach asks for)

Run it after ps2missions.py, help_scripts.py and the dates, and BEFORE ps2script.py: that one has the PS2's difficulty (164 numbers,
16 gifts) and leaves empty commands that the reader here does not know. ps2scenes/values.txt has only the numbers it does not have.
Not touched on purpose: values the PS3 changed because it draws more frames in a second (moving objects, fuel, cameras), places it
corrected, its own numbers of sounds, pictures and colours, and every trophy (0xa8e) and checkpoint command: ps2scenes/check.py counts them.

A script of the same length is changed in its place. A longer mission goes to the end of the file and the table of missions points
there, as in ps2missions.py. The main script never moves (saves remember places in it).
Ten zero bytes are five empty commands (help_scripts.py leaves them); GTASAtool cannot read them, so they get a mark for the trip."""
import os, re, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
u = struct.unpack_from
MARK, EMPTY = bytes.fromhex("d6000407d6000407e603"), bytes(10)
KEEP = "0A8E:"
GOTO, CLEAR = b"\x02\0\x01", b"\xe6\x03"


def table(m):
    """(size of the main script, place of the table, places of the missions)"""
    a = 0
    for _ in range(2):
        a = u("<i", m, a + 3)[0]
    size, _, n = u("<IIH", m, a + 8)
    at = m.index(struct.pack("<I", size), a + 12)
    return size, at, list(u("<%dI" % n, m, at))


def room(m, t, i):
    return min(x for x in t[2] + [len(m)] if x > t[2][i]) - t[2][i]


def body(m, i):
    t = table(m)
    return bytes(m[t[2][i]:t[2][i] + room(m, t, i)])


def streamed(d):
    """name -> (place, room)"""
    return {d[16 + 32 * i:40 + 32 * i].split(b"\0")[0].lower().decode("latin1").rsplit(".", 1)[0]:
            (u("<I", d, 8 + 32 * i)[0] * 2048, u("<H", d, 12 + 32 * i)[0] * 2048) for i in range(u("<I", d, 4)[0])}


def unhook(m, a, n):
    """help_scripts.py (clears) put some commands behind the end of a mission, to have room for one more, and filled up with zero
    bytes: the commands go back to their place in the copy that is read. -> how many"""
    k = 0
    for i in range(a, a + n - 7):
        if m[i:i + 3] == GOTO and not m[i + 7]:
            to = a - u("<i", m, i + 3)[0]
            size = 7
            while not m[i + size]:
                size += 1
            for size in (size, size - 1):           # the next command may start with a zero byte: no, but its size is checked
                if a <= to < a + n and m[to:to + 2] == CLEAR and m[to + 2 + size:to + 9 + size] == GOTO + struct.pack("<i", -(i - a + size)):
                    m[i:i + size] = m[to + 2:to + 2 + size]
                    k += 1
                    break
    return k


def hook(t, n):
    """the same in the text: the command (the box goes) before them, now that there is room"""
    for old, back in re.findall(r"(?<=\n)03E6:\n((?:[0-9A-F]{4}:.*\n)+?)0002: @(L\d+)\n(?=\n|03E6|$)", t):
        here = "\n" + old + "\n:" + back + "\n"
        if t.count(here) == 1:
            t = t.replace(here, "\n03E6:" + here)
            n -= 1
    assert not n, "%d boxes not found" % n
    return t


def tool(*a):
    r = subprocess.run([os.environ["GTASATOOL"], "scm", *a], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout + r.stderr


def once(t, old, new, n=1, k=0):
    """the k-th of exactly n places"""
    old, new = "\n" + old + "\n", "\n" + new + "\n"
    assert t.count(old) == n, "%d places instead of %d: %s" % (t.count(old), n, old)
    a = -1
    for _ in range(k + 1):
        a = t.index(old, a + 1)
    return t[:a] + new + t[a + len(old):]


# ---- what the PS2 has and the PS3 has not -----------------------------------------------------------------------------------------
def m020(t):
    """the parked car at the start, the way one of the three mourners faces; two men of Grove Street who go into the cemetery with CJ and Sweet"""
    ped = "009A: 7 102 2262.7969 -1348.5397 22.985 297@"
    t = once(t, ped, "00A5: 543 2491.9124 -1681.3718 12.345 900@\n0175: 900@ 87.9\n0229: 900@ 113 8\n" + ped + "\n0173: 297@ 312.0")
    # switched off by the makers: created only when 61@ is -999, which never happens; all that they do later is still there
    return once(t, "0039: 61@ -999", "0039: 61@ 1")


def m022(t):
    """the fire engine that comes to the burning house"""
    return once(t, ":L31931\n0051:", ":L31931\n085A: 407 2340.6372 -1152.7217 25.9686\n0051:")


def m026(t):
    """the far camera while the player drives"""
    t = once(t, "0006: 51@ 1\n0002: @L19807", "0006: 51@ 1\n09AD: 3\n0002: @L19807")
    return once(t, ":L41615", ":L41615\n09AD: 2")


def m029(t):
    """the same"""
    t = once(t, "0164: 133@\n0006: 120@ 1", "0164: 133@\n09AD: 3\n0006: 120@ 1")
    return once(t, "0004: $1632 0\n02EB:", "0004: $1632 0\n02EB:\n09AD: 2")


def m077(t):
    """four men come down the ropes of the helicopter, not two"""
    man = """
:%(at)s
00D6: 0
0039: 120@ %(state)d
004D: @%(next)s
00D6: 0
0019: 143@ %(ms)d
004D: @%(next)s
00D6: 0
0118: %(ped)s
004D: @%(gone)s
0407: 83@ %(place)s $288 $292 $296
009B: %(ped)s
0859: 25 %(model)d $288 $292 $296 %(ped)s
0223: %(ped)s %(health)d
060B: %(ped)s 74@
01B2: %(ped)s 30 9999
0006: %(way)s 0
0006: %(rope)s 1

:%(gone)s
0006: 143@ 0
000A: 120@ 1
"""
    rope = re.search(r"\n([0-9A-F]{4}): 25 165 \$288 \$292 \$296 92@\n", t)[1]
    men = [dict(at="PS2ROPE4", state=4, ms=0, ped="93@", gone="PS2ROPE4A", next="PS2ROPE5", place="1.1 -0.3 -0.1", model=166, health=100, way="132@", rope="124@"),
           dict(at="PS2ROPE5", state=5, ms=2000, ped="94@", gone="PS2ROPE5A", next="L20498", place="-1.0 1.25 -0.1", model=165, health=125, way="133@", rope="125@")]
    t = once(t, "0006: 120@ 6\n\n:L20498", "000A: 120@ 1\n" + "".join(man % m for m in men).replace("0859:", rope + ":") + "\n:L20498")
    end = "00D6: 21\n0039: 126@ 2\n0118: 95@\n004D: @L20766"
    return once(t, end, "".join("00D6: 21\n0039: %s 2\n0118: %s\n004D: @L20766\n" % x for x in (("124@", "93@"), ("125@", "94@"))) + end)


def m091(t):
    """the men in the plane come at the player, they do not only shoot at a place (the same length: ps2script.py has places behind it)"""
    ped = "116@[153@*4i]"
    return once(t, "0668: %s 188@ 189@ 190@ 1500" % ped, "0687: %s\n05E2: %s $12" % (ped, ped))


def m094(t):
    """after the scene cars can be damaged again: the PS3 forgot it"""
    end = "03BF: $8 0\n02A3: 0\n0373:"
    return once(t, end, "03BF: $8 0\n02A3: 0\n03F4: 1\n0373:")


def m116(t):
    """the third pupil in the gym of Las Venturas; his sequence 73@ is still made"""
    t = once(t, "0618: 45@ 72@", "0618: 45@ 72@\n009A: 4 80 770.4339 -69.5049 999.6562 46@\n0173: 46@ 91.3393\n0618: 46@ 73@")
    a = t.index("0618: 46@ 73@")
    return t[:a] + t[a:].replace("\n009B: 45@\n", "\n009B: 45@\n009B: 46@\n", 2)


# ---- switched off by the makers in both games -------------------------------------------------------------------------------------
def m080(t):
    """two scenes that were jumped over: the plane rolls off with the cars behind it; the guard who takes the parachute, with the
    two hints that belong to it"""
    move = "00AB: 44@ 331.2219 2504.9424 15.4766"
    t = once(t, "000A: 94@ 2500\n0006: 79@ 8", "000A: 94@ 2500\n0006: 79@ 7")
    t = once(t, move, "05EC: 44@\n05EC: 45@\n05EC: 46@\n" + move)      # they still follow a recording there
    # the PS3 put the scene's other cameras at this place 2 units higher
    t = once(t, "015F: 413.1315 2533.2974 15.8551 0.0 0.0 0.0\n0160: 412.508 2532.5188 15.9255 2",
             "015F: 413.1315 2533.2974 17.8551 0.0 0.0 0.0\n0160: 412.508 2532.5188 17.9255 2")
    return once(t, "0006: 79@ 11\n00BE:", "0006: 79@ 7\n00BE:")


def m102(t):
    """the plane shakes in the air before CJ jumps (picture and pad): the code was there, nothing called it"""
    t = once(t, "0050: @L18875", "0050: @L18875\n0050: @PS2TREMBLE")
    a = re.search(r"\n0871: 229@ 3 0 @L19272 ", t).start()
    assert t[:a].endswith("\n0051:")
    return t[:a] + "\n\n:PS2TREMBLE" + t[a:]


PARTS = {20: m020, 22: m022, 26: m026, 29: m029, 77: m077, 80: m080, 91: m091, 94: m094, 102: m102, 116: m116}


def values():
    for l in open(os.path.join(HERE, "ps2scenes", "values.txt"), encoding="utf-8"):
        if l[0] != "#":
            f, k, old, new = l.rstrip("\n").split(" | ")
            k, n = map(int, k.split(" of "))
            yield f, k, n, old, new


def edit(folder, hooks):
    texts, done, right = {}, 0, 0
    get = lambda f: texts.setdefault(f, open("%s/%s.txt" % (folder, f), encoding="utf-8").read())
    lines = {}
    for f, k, n, old, new in values():              # all places first: two lines may trade values
        L = lines.setdefault(f, get(f).split("\n"))
        at = [i for i, x in enumerate(get(f).split("\n")) if x == old]
        assert len(at) == n, "%s: %d lines instead of %d: %s" % (f, len(at), n, old)
        L[at[k - 1]] = new
        done += 1
    for f, L in lines.items():
        texts[f] = "\n".join(L)
    for i, part in PARTS.items():
        f = "missions/%03d" % i
        texts[f] = part(hook(get(f), hooks[i]) if hooks[i] else get(f))
    for f, t in texts.items():
        assert t.count("\n" + KEEP) == open("%s/%s.txt" % (folder, f), encoding="utf-8").read().count("\n" + KEEP)
        open("%s/%s.txt" % (folder, f), "w", encoding="utf-8", newline="\n").write(t)
    print("%d values, parts of %d missions; %d help boxes put in again" % (done, len(PARTS), sum(hooks.values())))
    return texts


def main(scm, img, scm_out, img_out):
    assert len({os.path.abspath(p) for p in (scm, img, scm_out, img_out)}) == 4
    w = tempfile.mkdtemp(prefix="ps2scenes_")
    p = lambda n: os.path.join(w, n)
    m, d = open(scm, "rb").read(), open(img, "rb").read()
    marked, t = bytearray(m), table(m)
    hooks = {i: unhook(marked, t[2][i], room(m, t, i)) for i in PARTS}
    while True:                                     # a mark for the empty commands in the missions of PARTS
        open(p("in.scm"), "wb").write(marked)
        shutil.rmtree(p("w"), ignore_errors=True)
        said = tool("export", p("in.scm"), p("w"), img)
        todo = [(int(a), int(b)) for a, b in re.findall(r"mission (\d+): not read from byte (\d+)", said) if int(a) in PARTS]
        if not todo:
            break
        for i, at in todo:
            a = t[2][i] + at
            assert marked[a:a + 10] == EMPTY and marked[a + 10:a + 12] != b"\0\0", "mission %d: other bytes at %d" % (i, at)
            marked[a:a + 10] = MARK
    tool("build", p("w"), p("a.scm"), p("a.img"))
    texts = edit(p("w"), hooks)
    tool("build", p("w"), p("b.scm"), p("b.img"))
    a, b = open(p("a.scm"), "rb").read(), open(p("b.scm"), "rb").read()
    ia, ib = open(p("a.img"), "rb").read(), open(p("b.img"), "rb").read()
    out, img_new = bytearray(m), bytearray(d)
    size = t[0]
    assert table(a)[0] == table(b)[0] == size, "the main script has another length"

    def lay(dst, at, old, new, name):
        """only the bytes of ours; what is there must be what was read"""
        ch = [i for i in range(len(old)) if old[i] != new[i]]
        assert ch and all(dst[at + i] == old[i] for i in ch), name
        for i in ch:
            dst[at + i] = new[i]
        print("  %s: %d bytes in place" % (name, len(ch)))
    if "main" in texts:                             # not the tables in front
        first = 0
        while a[first:first + 3] == b"\x02\0\x01" and u("<i", a, first + 3)[0] > first:
            first = u("<i", a, first + 3)[0]
        lay(out, first, a[first:size], b[first:size], "main")
    for f in sorted(texts):
        if f.startswith("missions/"):
            i = int(f[-3:])
            x, y, z = body(a, i), body(b, i), body(marked, i)
            assert x == z, "%s: not the same after reading and writing" % f
            if len(x) == len(y):
                lay(out, t[2][i], x.replace(MARK, EMPTY), y.replace(MARK, EMPTY), f)
                continue
            assert x.count(MARK) == y.count(MARK) and len(y) <= 69000, (f, len(y))
            y = y.replace(MARK, EMPTY)
            struct.pack_into("<I", out, t[1] + 4 * i, len(out))
            out += y
            print("  %s: %d -> %d bytes, at the end" % (f, len(x), len(y)))
        elif f.startswith("streamed/"):
            n = f[9:]
            (oa, ra), (ob, rb), (o, r) = streamed(ia)[n], streamed(ib)[n], streamed(d)[n]
            assert ra == rb
            lay(img_new, o, ia[oa:oa + ra], ib[ob:ob + rb], f)
    open(scm_out, "wb").write(out)
    open(img_out, "wb").write(img_new)
    shutil.rmtree(w)


def text(src, dst):
    """the PS2 asks for 4000 points and says so"""
    d = open(src, "rb").read()
    for code in ("latin1", "utf-16le", "utf-16be"):
        old, new = ("Get a score of %d or greater" % n for n in (2500, 4000))
        old, new = old.encode(code), new.encode(code)
        if d.count(old) == 1:
            open(dst, "wb").write(d.replace(old, new))
            return print("4000 points in the text")
    raise SystemExit("no such text, or changed already")


if __name__ == "__main__":
    text(*sys.argv[2:4]) if sys.argv[1] == "--text" else main(*sys.argv[1:5])
