"""Mission scripts as text and back, in Python: what GTASAtool's `scm export` and `scm build` do (same text, same bytes), for one script
at a time, so that SA_Patcher needs no newer GTASAtool. Command 0, which does nothing, is read too: other steps leave runs of it.

Game(scm, img, stock): a mainPS3.scm / scriptps3.img other steps may have changed. text(name) and put(name, text): name = "main", "missions/029" or
"streamed/gf_date". The main script must keep its length (saves remember places in it); a longer mission goes to the end of the file and the table points there;
a longer small script goes to the end of the archive. stock = the game's own mainPS3.scm: tells where a mission that was moved once began."""
import re, struct
from decimal import Decimal, ROUND_HALF_UP, Context

u = struct.unpack_from
# parameters of every command, a hundred to a row: 0-9 a-z = how many, * = a list closed by a 0 byte, . = not known
COUNTS = """
0111222222222222222222222222222222222222222222222222222222222.....22222......10*1065....222222222222
22222222222222222222222222222222222222222222222211111161....44.685141144.22268........333.0223400...
..............1102.2.2.1.23.........666666555.........88888866651222.222110.3..111........1......4..
...........2...................d2.21.1..2...3303.1.644..12.62320554a..222222.2.3....1...22222.424511
11...............6666688888686688.3.2110.2.441..211111.15..........................444.662212...1..1
1202.912......555666332141.....61123...2.....2.22.22.366.........324...221...12.32.111.....9...00.1.
...........................................................12.1131.5....1..1...552266............1..
...1664.......111.4611.41.6.2..2.5..16221..01000316...2...22222..5.6..77....9...11.........01.0..22.
.1.2.226..17....222..1.22b....32411111..11...4812.....7.....52.211462.1...2..5.....0..4..........42.
4.....60498210231512....2.23.4211..11032.1.111....61..6.51.22..334.1011331121117.11400..2.1.1..11101
...0.2111..312.......22.7......7....01......2..12.3..11....202..2..6122.3232000.....1....2...02.21.1
.......43..221450...2..381211...226.25556663..1.....2...2...12123..1.2..512...........622461.1.1.122
222222225c21.2..70..71..1.....5.2167.9122210.2.221232681.682.11111..8..4d21.7.2.32.6..3.157...21..12
...56222221.......2.....2.................62.1.....2..2.1.112....2.......22223.2142.2.0.111.5.1.22..
......1..122...22.6.1.......2011....211404415844222..22.a.....0..2232213321122.11243.2.5.9462.033464
641...2......202111..22226777777999999163940..22.512.233311.2231.71..5222222222...322211539822......
..22..212..61.111.222322...41222211222.557a7a7a...242.24.9779772285851114321133........32288......42
.2.95512222229118532.0437b232ab521.4117....1122..91160002221164223232111222221.1.4..8.1.12.2.0554221
29a211344..a2271.02...22...23.44.223168722110112...22.68.126.133.29a2332281.05....6111112211...2..22
33.0224...111.33221.52234.7.21342..21.100.2241...00041.4336112.22..214.22......2211211.55554.2.226..
1..2.722..44.21424..72263.....245114.5323002513201.1e.2...51..2.929.g423122.52111.14.112152.....6..1
2232.33.444222241111.....12.2322.52.3242..2.21..4.5111011....ii1228.21040222.2.32..324b2460.2..2...2
3..12.527.31223211.114.2.111222222222222222222242104....03219.32231f41155117952122172156242210041222
.10212..522222..10211.3*1022221076628.41202.35.3..4111.00.86.822.12.221.122352225121401100124441c143
22..912211100311004101112.4222..412127022113323..12.30211.213012a2116.12122211142.325222811241017106
21.202622..2111.06521033.11.52e1171121.21214021.21220.011213.120..1132241.10233011226192221222431202
211011711212.501.121217151.011201020.0...111111211233523222200033121221145.4121122222222222222222387
.1101
""".split()
SIZE = {1: 5, 6: 5, 2: 3, 3: 3, 5: 3, 10: 3, 11: 3, 16: 3, 17: 3, 4: 2, 7: 7, 8: 7, 12: 7, 13: 7, 18: 7, 19: 7, 9: 9, 15: 17}
BLOCK = {0x5B6, 0xA66, 0xA67, 0xA68, 0xA6E}             # 128 bytes of their own after the parameters
JUMPS = {2, 0x4C, 0x4D, 0x4F, 0x50, 0xD7, 0x707}


def takes(op):
    r, c = divmod(op, 100)
    c = COUNTS[r][c] if r < len(COUNTS) and c < len(COUNTS[r]) else "."
    return None if c == "." else -1 if c == "*" else int(c, 36)


def is_place(op, i):
    return i == 0 if op in JUMPS else i >= 3 and i % 2 == 1 if op == 0x871 else i % 2 == 1 if op == 0x872 else False


def size(d, p):
    n = 2 + d[p + 1] if d[p] == 14 else SIZE.get(d[p])
    return n if n and p + n <= len(d) else None


def command(d, at):
    """(places of the parameters, end of them, end of the command), or None"""
    try:
        op = u("<H", d, at)[0] & 0x7FFF
        n, p, out = takes(op), at + 2, []
        if n is None:
            return None
        while len(out) < n if n >= 0 else d[p] != 0:
            k = size(d, p)
            if not k:
                return None
            out.append((p, k))
            p += k
    except (struct.error, IndexError):
        return None
    end = p + (n < 0) + (128 if op in BLOCK else 0)
    return (out, p, end) if end <= len(d) else None


def quoted(b, q):
    return q + "".join(chr(c) if 32 <= c < 127 and chr(c) != q and c != 92 else "\\x%02x" % c for c in b) + q


def real(v):
    """the shortest number that gives the same four bytes back"""
    b = struct.pack("<f", v)
    for n in range(1, 10):
        s = "%.*e" % (n - 1, Context(prec=n, rounding=ROUND_HALF_UP).create_decimal(Decimal(v)))
        if struct.pack("<f", float(s)) == b:
            break
    a, e = s.split("e")
    if v and not 9.9999e-5 <= abs(v) < 1e16:
        return "%se%d" % (a, int(e))
    s = "%.*f" % (max(1, n - 1 - int(e)), float(s))
    return s


def written(p):
    k = p[0]
    w = u("<H", p, 1)[0] if len(p) > 2 else 0
    if k == 1: return str(u("<i", p, 1)[0])
    if k == 4: return str(u("<b", p, 1)[0])
    if k == 5: return str(u("<h", p, 1)[0])
    if k == 6:
        v = u("<f", p, 1)[0]
        return real(v) if v == v and abs(v) != float("inf") else ""
    if k in (2, 3, 10, 11, 16, 17):
        return {2: "$%d", 3: "%d@", 10: "s$%d", 11: "%d@s", 16: "v$%d", 17: "%d@v"}[k] % w
    if k in (7, 8, 12, 13, 18, 19):
        i, n, f = u("<HBB", p, 3)
        return "%s[%s*%d%s]" % (("$%d" if k in (7, 12, 18) else "%d@") % w, ("$%d" if f & 128 else "%d@") % i, n, "ifsv"[f & 3])
    if k in (9, 15):
        return quoted(p[1:].split(b"\0")[0], "'") + ("v" if k == 15 else "")
    return quoted(p[2:], '"') if k == 14 else ""


def shown(p):
    s = written(p)
    if s and packed(s) == p:
        return s
    if p[0] == 9 and b"\0" in p[1:]:
        s += "#" + p[1:].split(b"\0", 1)[1].hex()
        if packed(s) == p:
            return s
    return "#" + p.hex()


def variable(s):
    m = re.fullmatch(r"([sv]?)\$(\d+)|(\d+)@([sv]?)", s)
    if m:
        return int(m[2] or m[3]), m[2] is None, " sv".index((m[1] if m[2] else m[4]) or " ")


def unquoted(s):
    q, out, i = s[0], bytearray(), 1
    while s[i] != q:
        if s[i] == "\\":
            assert s[i + 1] == "x", s
            out.append(int(s[i + 2:i + 4], 16))
            i += 4
        else:
            out.append(ord(s[i]))
            i += 1
    return bytes(out), s[i + 1:]


def packed(s):
    """a parameter's bytes, or None"""
    if s[0] == "#":
        b = bytes.fromhex(s[1:])
        return b if size(b, 0) == len(b) else None
    if s[0] == '"':
        t, rest = unquoted(s)
        return None if rest or len(t) > 255 else bytes([14, len(t)]) + t
    if s[0] == "'":
        t, rest = unquoted(s)
        room = 16 if rest == "v" else 8
        if rest[:1] == "#":
            t += b"\0" + bytes.fromhex(rest[1:])
        elif rest not in ("", "v"):
            return None
        return bytes([15 if room == 16 else 9]) + t.ljust(room, b"\0") if len(t) <= room else None
    m = re.fullmatch(r"(.+)\[(.+)\*(\d+)([ifsv])\]", s)
    if m:
        (a, local, _), (i, il, _), kind = variable(m[1]), variable(m[2]), "ifsv".index(m[4])
        return struct.pack("<BHHBB", (7, 7, 12, 18)[kind] + local, a, i, int(m[3]), kind | (0 if il else 128))
    v = variable(s)
    if v:
        return struct.pack("<BH", (2, 10, 16)[v[2]] + v[1], v[0])
    try:
        n = int(s)
        return struct.pack("<Bb", 4, n) if -128 <= n < 128 else struct.pack("<Bh", 5, n) if -32768 <= n < 32768 else struct.pack("<Bi", 1, n)
    except (ValueError, struct.error):
        pass
    try:
        return struct.pack("<Bf", 6, float(s))
    except (ValueError, OverflowError, struct.error):
        return None


def to_text(d, base, main_starts, is_main=False):
    """base = where the main script starts in the file; main_starts = places of its commands"""
    rows, at = [], 0
    while at < len(d):
        c = command(d, at)
        if not c:
            break
        rows.append((at, c))
        at = c[2]
    starts, used, lines = {r[0] for r in rows}, set(), []
    for o, (ps, end, stop) in rows:
        code = u("<H", d, o)[0]
        op, s = code & 0x7FFF, []
        for i, (p, k) in enumerate(ps):
            if d[p] == 1 and is_place(op, i):
                v = u("<i", d, p + 1)[0]
                if v < 0 and -v in starts and not is_main:
                    used.add(-v)
                    s.append(" @L%d" % -v)
                    continue
                if v - base in main_starts:
                    if is_main:
                        used.add(v - base)
                    s.append((" @L%d" if is_main else " @main.L%d") % (v - base))
                    continue
            s.append(" " + shown(d[p:p + k]))
        if op in BLOCK:
            s.append(" {%s}" % d[stop - 128:stop].rstrip(b"\0").hex())
        lines.append((o, "%04X:%s\n" % (code, "".join(s))))
    out = "".join(("\n:L%d\n" % o if o in used else "") + l for o, l in lines)
    return out + "".join("data %s\n" % d[i:i + 64].hex() for i in range(at, len(d), 64))


WORD = re.compile(r""";.*|(?:'[^']*'|"[^"]*"|[^\s;'"])+""")


def to_bytes(t, base, main_starts, is_main=False):
    out, labels, jumps = bytearray(), {}, []
    for n, line in enumerate(t.split("\n"), 1):
        w = [x for x in WORD.findall(line) if x[0] != ";"]
        if not w:
            continue
        if w[0][0] == ":" and len(w) == 1:
            assert w[0] not in labels, "line %d: label %s is there twice" % (n, w[0])
            labels[w[0]] = len(out)
            continue
        if w[0] == "data":
            out += bytes.fromhex("".join(w[1:]))
            continue
        assert re.match(r"[0-9A-Fa-f]{4}:", w[0]), "line %d: %s" % (n, line)
        code, args, tail = int(w[0][:4], 16), w[1:], b""
        op = code & 0x7FFF
        if op in BLOCK:
            tail = bytes.fromhex(args.pop()[1:-1]).ljust(128, b"\0")
        k = takes(op)
        assert k is not None and k in (-1, len(args)), "line %d: %s: %s parameters" % (n, line, k)
        out += struct.pack("<H", code)
        for i, a in enumerate(args):
            if a[0] == "@":
                assert is_place(op, i), "line %d: %s" % (n, line)
                jumps.append((len(out) + 1, a[1:]))
                out += b"\1\0\0\0\0"
            else:
                b = packed(a)
                assert b, "line %d: %s is no parameter" % (n, a)
                out += b
        out += b"\0" * (k < 0) + tail
    for p, name in jumps:
        if name.startswith("main.") or is_main:
            v = int(name.replace("main.", "")[1:]) if not is_main else labels[":" + name]
            assert is_main or v in main_starts, name
            v += base
        else:
            v = -labels[":" + name]
            assert v, "a jump to the very start of its script: " + name
        struct.pack_into("<i", out, p, v)
    return bytes(out)


class Game:
    LIMIT = 69000                                       # bytes the game reads of a mission (0x24b268)

    def __init__(self, scm, img, stock):
        self.d, self.img = bytearray(open(scm, "rb").read()), bytearray(open(img, "rb").read())
        blocks, a = [], 0
        for _ in range(6):
            assert self.d[a:a + 3] == b"\2\0\1", "not a main script"
            blocks.append(a + 8)
            a = u("<I", self.d, a + 3)[0]
        self.base, self.block = a, blocks
        self.size, self.largest, self.count = u("<IIH", self.d, blocks[2])
        self.table = blocks[2] + 16
        assert self.at(0) >= self.size or self.count, "no missions"
        self.main = bytes(self.d[a:self.size])
        self.starts, p = set(), 0
        while p < len(self.main):
            c = command(self.main, p)
            if not c:
                break
            self.starts.add(p)
            p = c[2]
        s = open(stock, "rb").read()
        assert u("<IIH", s, blocks[2])[0::2] == (self.size, self.count), "not this game's own main script"
        self.stock = s
        self.begins = {u("<I", s, self.table + 4 * i)[0] for i in range(self.count)} | {self.at(i) for i in range(self.count)} | {len(self.d), len(s)}

    def at(self, i):
        return u("<I", self.d, self.table + 4 * i)[0]

    def bytes(self, name):
        if name == "main":
            return self.main
        kind, name = name.split("/")
        if kind == "missions":
            a = self.at(int(name))
            return bytes(self.d[a:min(x for x in self.begins if x > a)])
        row, o, _ = self.small(name)
        return bytes(self.img[o * 2048:o * 2048 + u("<I", self.d, row + 24)[0]])

    def small(self, name):
        """(its row in the main script's list, first sector, its row in the archive)"""
        n = u("<I", self.d, self.block[3] + 4)[0]
        row = next(r for r in range(self.block[3] + 8, self.block[3] + 8 + 28 * n, 28) if self.d[r:r + 20].split(b"\0")[0].lower() == name.encode())
        for i in range(u("<I", self.img, 4)[0]):
            e = 8 + 32 * i
            if self.img[e + 8:e + 32].split(b"\0")[0].lower() == name.encode() + b".scm":
                return row, u("<I", self.img, e)[0], e
        raise AssertionError(name)

    def text(self, name, data=None):
        return to_text(self.bytes(name) if data is None else data, self.base, self.starts, name == "main")

    def put(self, name, text):
        new, old = to_bytes(text, self.base, self.starts, name == "main"), self.bytes(name)
        if new == old:
            return
        if name == "main":
            assert len(new) == len(old), "the main script has another length"
            self.d[self.base:self.size] = self.main = new
            return
        kind, n = name.split("/")
        if kind == "missions":
            n = int(n)
            assert len(new) <= self.LIMIT, "%s: %d bytes" % (name, len(new))
            if len(new) == len(old):
                self.d[self.at(n):self.at(n) + len(new)] = new
                return
            if self.at(n) + len(old) == len(self.d) and self.at(n) >= len(self.stock):
                del self.d[self.at(n):]                 # the last one in the file: in its own place
                self.begins.discard(self.at(n) + len(old))
            struct.pack_into("<I", self.d, self.table + 4 * n, len(self.d))
            self.begins.add(len(self.d))
            self.d += new
            self.begins.add(len(self.d))
            self.largest = max(self.largest, len(new))
            struct.pack_into("<I", self.d, self.block[2] + 4, self.largest)
            return
        row, o, e = self.small(n)
        need, have = (len(new) + 2047) // 2048, u("<H", self.img, e + 4)[0]
        if need > have:
            assert len(self.img) % 2048 == 0
            o, have = len(self.img) // 2048, need
            self.img += bytes(need * 2048)
            struct.pack_into("<IH", self.img, e, o, need)
        self.img[o * 2048:(o + have) * 2048] = new.ljust(have * 2048, b"\0")
        struct.pack_into("<I", self.d, row + 24, len(new))
        if len(new) > u("<I", self.d, self.block[3])[0]:
            struct.pack_into("<I", self.d, self.block[3], len(new))

    def save(self, scm, img):
        open(scm, "wb").write(self.d)
        open(img, "wb").write(self.img)
