"""A trainer in the game, with the PS2's own menus: people, clothes, vehicles, weapons, places, missions, cutscenes, powers (SA_Patcher step trainer).

usage: trainer.py MAINPS3.SCM OUT.SCM SCRIPTPS3.IMG OUT.IMG STOCK.SCM STOCK.IMG [--off | --stuntmap]
       trainer.py LANGUAGE.GXT OUT.GXT --text
       trainer.py AUDIOZON.IPL OUT.IPL --zone
       trainer.py --show                                the whole script as text

L3 + R3 opens it. Everything is off until it is chosen, and nothing of it is kept in a saved game but the player's own places.
Where it lives: streamed script 78 AAA, which the game ships empty and never starts; its launcher in the main script, in a block of 1739 bytes no
command leads to (an old mission select page); the last jump of the main loop goes through it. No other command moves, so saved games stay good.
Shared variables: places no script uses (FREE), checked at every build. trainer/: menu.txt the pages, code.txt the routines, films.txt, places.txt."""
import os, re, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scmtext

SLOT = "streamed/aaa"
NUMBER = 78
DEAD, DEAD_SIZE = 172586, 1739                          # the block nothing leads to (place in the main script)
HOOK, LOOP = 7490, 5757                                 # the main loop's last command, a jump to its start
BASE = 0x8C9E98                                         # EBOOT: script space; $N is at BASE + N
MARKERS, PLAYER = 0xA9EFA8, 0xA786D8                    # radar markers (250 of 40 bytes: place +8, picture +0x24); the player's ped
ZONES = 0xA5D7F8                                        # sound zones, boxes (158 of 24 bytes: name, sound +8, on +10)
RADIO = dict(PBACK=52, KROSE=53, KDST=54, BOUNCE=55, SFUR=56, SANTOS=57, RADIOX=58, CSR=59, KJAH=60, MASTER=61, WCTR=62)
ZONE_LINE = "TRNRAD, 55, 0, -3500, -3500, -500, 3500, 3500, 2500"
STUNTMAP = "tp 560.0 -2800.0 38.78 270.0"               # only with the stunt map in the game
# free variables of the PS3's script: start, words
FREE = [(15624, 24), (29152, 15), (30264, 10), (48224, 7), (48184, 7), (48144, 7), (48104, 7), (5172, 6), (47140, 5), (34604, 5), (12448, 5)]
FLAGS = ("count god wfix weather cfix hour minute boost power flip doors held tough front last lastgap speedo shown fuel level rest tracked hud super "
         "rides ride never stars bits fspeed percent godmax godcar godin").split()
START = {"front": "1", "power": "1.32", "ride": "-1", "weather": "0"}
WORDS = {"pl": "$8", "cj": "$12", "grp": "$44", "busy": "$1632", "cigar": "3044"}
# rows that show a state: variable, words for 0, 1, 2 ...
ONOFF = ("OFF", "ON")
STATES = {"run GOD": "g.god", "run DRUNK": "10@", "run FUEL": "g.fuel", "run HUD_": "g.hud", "run SUPER_": "g.super", "run RIDES": "g.rides",
          "run BOOST": "g.boost", "run FLIP": "g.flip", "run DOORS": "g.doors", "run TOUGH": "g.tough", "run FIXEDCAM": "13@", "run EMPTY": "14@",
          "run BIKE": "11@", "run CINEMA": "15@", "run CLOCK": "g.cfix", "run NEVERWANTED": "g.never", "> freezetheweather": "g.wfix",
          "run GANGWARS": ("12@", ("ON", "OFF")), "run WHERETO": ("g.front", ("Behind", "Ahead")), "run SPEEDO": ("g.speedo", ("OFF", "km/h", "mph", "Dial")),
          "run STRENGTH": ("g.power", {"1.32": "Normal", "1.5": "Strong", "2.0": "Extreme"})}


def read(name):
    return open(os.path.join(HERE, "trainer", name), encoding="utf-8").read()


def places():
    out, part = {}, None
    for l in read("places.txt").split("\n"):
        l = l.strip()
        if l in ("stations", "moves", "weapons"):
            part = out.setdefault(l, [])
        elif l and l[0] != "#":
            part.append(l.split())
    return out


class Maker:
    def __init__(self, stunts=False):
        self.texts, self.out, self.n = {}, [], 0
        self.g, spots = {}, [a + 4 * i for a, n in FREE for i in range(n)]
        for name in FLAGS + ["%s%d" % (k, i) for i in range(1, 10) for k in ("x", "y", "z", "a", "in")]:
            self.g[name] = spots.pop(0)
        self.places = places()
        table = (0xF03C + DEAD + 160) // 4 * 4 + 0      # three lists of 32 words behind the launcher; not in saved games
        self.const = {"TABLE": (table - 8) // 4, "TABLEEND": (table - 8) // 4 + 95, "MARKS": (MARKERS + 0x24 - BASE - 8) // 4}
        self.const["MARKSEND"] = self.const["MARKS"] + 2499
        self.const.update(ZONES=(ZONES - BASE - 8) // 4, ZONESEND=(ZONES - BASE - 8) // 4 + 6 * 157, TRNR=int.from_bytes(b"TRNR", "big"))
        self.stunts = stunts
        if not stunts:                                  # the texts have the same numbers with and without the stunt map
            full = Maker(True)
            full.script()
            self.texts = dict(full.texts)
        self.table = table

    def text(self, s):
        if s not in self.texts:
            self.texts[s] = "TR%03d" % len(self.texts)
        return "'%s'" % self.texts[s]

    def word(self, w):
        i = w.startswith("$8[") and w.index("]") + 1
        if i:
            return w
        if w.startswith("g."):
            return "$%d" % self.g[w[2:]]
        return WORDS.get(w) or (str(self.const[w]) if w in self.const else w)

    def new(self):
        self.n += 1
        return "_%d" % self.n

    def command(self, s):
        s = re.sub(r'(?<!\S)T"([^"]*)"', lambda m: self.text(m[1]), s)
        w = re.findall(r"'[^']*'|\"[^\"]*\"|\S+", s)
        code = w[0]
        if code[0] == "!":
            code = "%04X" % (int(code[1:], 16) | 0x8000)
        assert re.fullmatch("[0-9A-F]{4}", code), s
        self.out.append(" ".join([code + ":"] + [self.word(x) for x in w[1:]]))

    def label(self, name):
        self.out.append(":" + name)

    def test(self, conds, other, any_=False):
        assert 1 <= len(conds) <= 8, conds
        self.out.append("00D6: %d" % (0 if len(conds) == 1 else (20 if any_ else 0) + len(conds) - 1))
        for c in conds:
            self.command(c)
        self.out.append("004D: @" + other)

    def switch(self, var, default, pairs):
        pairs = sorted((int(a), b) for a, b in pairs)
        rows = [" %d @%s" % p for p in pairs]
        first, rest = rows[:7], rows[7:]
        self.out.append("0871: %s %d 1 @%s%s" % (self.word(var), len(pairs), default, "".join(first + [" -1 @" + default] * (7 - len(first)))))
        while rest:
            now, rest = rest[:9], rest[9:]
            self.out.append("0872:" + "".join(now + [" -1 @" + default] * (9 - len(now))))

    def line(self, l):
        """one line of code.txt"""
        if l[0] == ":":
            return self.label(l[1:])
        m = re.fullmatch(r"if (.+) else (\w+)", l)
        if m:
            any_ = " | " in m[1]
            assert not (any_ and " & " in m[1]), l
            return self.test(re.split(r" [|&] ", m[1]), m[2], any_)
        m = re.fullmatch(r"switch (\S+) else (\w+) : (.+)", l)
        if m:
            w = m[3].split()
            return self.switch(m[1], m[2], zip(w[::2], w[1::2]))
        for s in re.split(r" ; (?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)", l):
            w = s.split()
            if w[0] == "wait": self.out.append("0001: " + w[1])
            elif w[0] == "go": self.out.append("0002: @" + w[1])
            elif w[0] == "call": self.out.append("0050: @" + w[1])
            elif s == "ret": self.out.append("0051:")
            elif s == "end": self.out.append("004E:")
            elif w[0] == "toggle":
                a, b = self.new(), self.new()
                self.test(["0038 %s 1" % w[1]], a)
                self.command("0004 %s 0" % w[1])
                self.out.append("0002: @" + b)
                self.label(a)
                self.command("0004 %s 1" % w[1])
                self.label(b)
            elif s == "reset":
                for k in FLAGS:
                    v = START.get(k, "0")
                    self.command("%s g.%s %s" % ("0005" if "." in v else "0004", k, v))
            elif w[0] == "animspeeds":
                for (name,) in self.places["moves"]:
                    a = self.new()
                    self.test(['0611 cj "%s"' % name], a)
                    self.command('0393 cj "%s" %s' % (name, w[1]))
                    self.label(a)
            elif s == "stationblips":
                for i, p in enumerate(self.places["stations"]):
                    self.command("0570 %s 55 %d@" % (" ".join(p[:3]), 10 + i))
            elif s == "stationblipsoff":
                for i in range(len(self.places["stations"])):
                    self.command("0164 %d@" % (10 + i))
            elif w[0] == "stationtest":
                q = ["0103 cj %s %s %s %s 0" % (" ".join(p[:3]), p[3], p[3], p[3]) for p in self.places["stations"]]
                for i in range(0, len(q), 8):
                    a = self.new()
                    self.test(q[i:i + 8], a, True) if len(q[i:i + 8]) > 1 else self.test(q[i:i + 8], a)
                    self.out.append("0002: @" + w[1])
                    self.label(a)
                self.out.append("0002: @" + w[2])
            elif s == "weaponpictures":
                for n, _ in self.places["weapons"]:
                    self.command('038F %d "trn_w%s"' % (int(n) + 70, n))
            elif w[0] == "breath":                      # the player's ped, its player data, the breath in it
                r, back = w[1], BASE + 8
                self.command("0006 %s %d" % (r, (PLAYER - back) // 4))
                self.command("0084 %s $8[%s*1i]" % (r, r))
                for step in (0x440, 0x44):
                    self.command("000A %s %d" % (r, step - back))
                    self.command("0016 %s 4" % r)
                    self.command("0084 %s $8[%s*1i]" % (r, r))
            else:
                self.command(s)

    def code(self, *lines):
        for l in lines:
            self.line(l)

    def label_word(self, s):
        return self.text(s[1:-1]) if s[0] == '"' else "'%s'" % s[1:]

    def pages(self):
        pages, now = [], None
        for l in read("menu.txt").split("\n"):
            m = re.fullmatch(r'page (\S+) ("[^"]*"|#\S+)', l)
            r = re.fullmatch(r'\s*(\d+)  ("[^"]*"|#\S+) : (.+)', l)
            if m:
                now = []
                pages.append((m[1], m[2], now))
            elif r and (r[3] != STUNTMAP or self.stunts):
                now.append((int(r[1]), r[2], r[3]))
            else:
                assert r or not l.strip() or l[0] == "#", l
        return pages

    def page(self, name, title, rows):
        me = "P_" + name
        assert len({r[0] for r in rows}) == len(rows) and max(r[0] for r in rows) < 12, name
        shown = [(n, STATES[a]) for n, _, a in rows if a in STATES]
        assert len(shown) <= 6, name
        self.label(me)
        self.code("wait 250")
        for i, (_, st) in enumerate(shown):
            var, words = st if isinstance(st, tuple) else (st, ONOFF)
            pairs = list(words.items()) if isinstance(words, dict) else [(str(k), x) for k, x in enumerate(words)]
            done = self.new()
            for v, x in pairs:
                a = self.new()
                self.test(["%s %s %s" % ("0042" if "." in v else "0038", var, v)], a)
                self.command("05A9 %d@s %s" % (20 + 2 * i, self.text(x)))
                self.out.append("0002: @" + done)
                self.label(a)
            self.label(done)
        self.command("08D4 %s 30.0 150.0 300.0 %d 1 1 1 1@" % (self.label_word(title), 2 if shown else 1))
        col = ["'DUMMY'"] * 12
        for n, l, _ in rows:
            col[n] = self.label_word(l)
        self.command("08DB 1@ 0 'DUMMY' " + " ".join(col))
        self.command("09DB 1@ 0 %d" % (260 if shown else 300))
        if shown:
            col = ["'DUMMY'"] * 12
            for i, (n, _) in enumerate(shown):
                col[n] = "%d@s" % (20 + 2 * i)
            self.command("08DB 1@ 1 'DUMMY' " + " ".join(col))
            self.command("09DB 1@ 1 60")
        self.code("call PICK", "if 0039 2@ 0 else CLOSE")
        jumps, todo = [], []
        for n, _, a in rows:
            w = a.split()
            to = {">": "P_%s", "run": "%s", "film": "F_%s"}.get(w[0])
            if not to:
                to = "O_%s_%d" % (name, n)
                todo.append((to, a))
            else:
                to %= w[1]
            jumps.append((n, to))
        self.switch("0@", me, jumps)
        for to, a in todo:
            self.label(to)
            self.action(a.split(), me)

    def action(self, w, me):
        k, a = w[0], w[1:]
        back = "go " + me
        spot = lambda q: "0007 3@ %s ; 0007 4@ %s ; 0007 5@ %s ; 0007 6@ %s" % tuple(q)
        go = lambda q: self.code(spot(q) + " ; 0006 30@ 0 ; go TRAVEL")
        if k == "wear": self.code('087B pl "%s" "%s" %s ; 070D pl' % tuple(a), back)
        elif k == "bare": self.code(" ; ".join("0784 pl 0 0 " + x for x in a) + " ; 070D pl", back)
        elif k == "person":
            i = self.new()
            self.code('023C %s "%s" ; 038B' % (a[1], a[0]), ":" + i, "wait 0", "if 023D %s else %s" % (a[1], i), "09C7 pl %d" % (289 + int(a[1])), back)
        elif k == "ped":
            i = self.new()
            self.code("0247 %s ; 038B" % a[0], ":" + i, "wait 0", "if 0248 %s else %s" % (a[0], i), "09C7 pl " + a[0], back)
        elif k == "paint": self.code("0006 5@ " + a[1] if a[0] == "1" else "0006 4@ " + a[1], "go PAINT" + a[0])
        elif k == "station": self.code("0006 5@ %d ; go STATION" % RADIO[a[0]])
        elif k == "track": self.code("0952 %s ; 0954" % a[0], back)
        elif k == "car": self.code("0006 5@ %s ; 0007 4@ %s ; go MAKECAR" % tuple(a))
        elif k == "gun": self.code("0247 %s ; 038B ; 01B2 cj %s %s ; 01B9 cj %s ; 0249 %s ; go P_weapons" % (a[0], a[1], a[2], a[1], a[0]))
        elif k == "stat": self.code(" ; ".join("0629 %s %s" % q for q in zip(a[::2], a[1::2])), back)
        elif k == "statbody": self.code("0629 %s %s ; 070D pl" % tuple(a), back)
        elif k == "weather": self.code("01B6 %s ; go P_game" % a[0])
        elif k == "fixweather": self.code("0004 g.weather %s ; 0004 g.wfix 1 ; 01B6 %s ; go P_game" % (a[0], a[0]))
        elif k == "clock": self.code("00C0 %s %s ; go P_game" % tuple(a))
        elif k == "money": self.code("0109 pl %s ; go P_game" % a[0])
        elif k == "wanted": self.code("010D pl %s ; go P_game" % a[0])
        elif k == "love": self.code("0653 %s 9@ ; 0006 5@ %s ; go LOVE1" % (a[0], a[0]))
        elif k == "tp": go(a)
        elif k in ("tpfoot", "tpfly"):
            i = self.new()
            self.code("if !%s cj else %s" % ("00DF" if k == "tpfoot" else "04C8", i))
            go(a[:4])
            self.label(i)
            go(a[5:])
        elif k == "visit": self.code("0653 %s 9@" % a[0], spot(a[1:5]), "0006 7@ %s ; 0006 8@ %s ; go VISIT1" % tuple(a[5:]))
        elif k == "meet": self.code("0653 %s 9@" % a[0], spot(a[2:6]), "0006 7@ %s ; 0006 18@ %s ; 0006 19@ %s ; go MEET1" % (a[1], a[6], a[7]))
        elif k == "goplace":
            n = a[0]
            self.code("if !0042 g.x%s 0.0 else NOPLACE" % n, "0086 3@ g.x%s ; 0086 4@ g.y%s ; 0086 5@ g.z%s ; 0086 6@ g.a%s ; 0084 30@ g.in%s ; go TRAVEL" % ((n,) * 5))
        elif k == "saveplace":
            n = a[0]
            self.code("00A0 cj g.x%s g.y%s g.z%s ; 0172 cj g.a%s ; 077E g.in%s ; go PLACESAVED" % ((n,) * 5))
        elif k == "recruit": self.code("0006 5@ %s ; go RECRUIT" % a[0])
        elif k == "map": self.code("0006 9@ %s ; go MAP" % a[0])
        elif k in ("mission", "mission2p", "missionrespect"):
            n, a = a[0], a[1:]
            if k == "mission2p": self.code("0004 g.hud 0 ; wait 250")
            if k == "missionrespect": self.code("0581 1 ; 0998 1")
            car = a[1] if a[:1] == ["in"] else None
            if car:
                a = a[2:]
                self.code("0006 5@ %s ; call RIDEUP" % car)
            if a:
                assert a[0] == "at"
                self.code("%s04E4 %s %s ; 03CB %s %s %s ; 00A1 cj %s %s %s ; 0173 cj %s" % (("wait 500 ; " if car else "",) + tuple(a[1:3]) + tuple(a[1:4]) * 2 + (a[4],)))
                if len(a) > 5: self.code("0175 9@ " + a[5])
                if car == "567": self.code("wait 250 ; 07F5 9@ 1.0 1.0 1.0 1.0")
            if car or a: self.code("wait %d" % (800 if car and car != "567" else 500))
            self.code("0006 3@ %s ; go RUNMISSION" % n)
        else:
            raise AssertionError("no such action: " + " ".join(w))

    def films(self):
        for l in read("films.txt").split("\n"):
            if l and l[0] != "#":
                name, table, room = l.split()
                self.code(":F_" + name, "05A9 20@s '%s' ; 05A9 22@s '%s' ; 0006 24@ %s ; call FILM" % (table, name, room), "if 0039 2@ 0 else FILMEND")
        self.code("go FILMEND")

    def script(self):
        for l in read("code.txt").split("\n"):
            l = l.strip()
            if l and l[0] != "#":
                self.line(l)
        for p in self.pages():
            self.page(*p)
        self.films()
        return "\n".join(self.out) + "\n"


def launcher(mk, base):
    """the bytes for the unused block, and the jump that leads there"""
    there = "#01" + struct.pack("<i", base + LOOP).hex()
    n = mk.word("g.count")
    t = """00D6: 0
0256: $8
004D: @Z
0926: %d %s
00D6: 0
0038: %s 0
004D: @Z
08A9: %d
00D6: 0
08AB: %d
004D: @Z
0913: %d 0
:Z
0002: %s
""" % (NUMBER, n, n, NUMBER, NUMBER, NUMBER, there)
    code = scmtext.to_bytes(t, base + DEAD, set(), True)
    left = DEAD_SIZE - len(code)
    if left % 2:                                        # a jump to itself is the one command of odd length without a parameter that matters
        code += b"\2\0\1" + struct.pack("<i", base + DEAD + len(code))
    assert base + DEAD + len(code) <= mk.table and mk.table + 384 <= base + DEAD + DEAD_SIZE, "the unused block is too small"
    code += b"\x51\0" * ((DEAD_SIZE - len(code)) // 2)
    return code, b"\2\0\1" + struct.pack("<i", base + DEAD)


def used_words(data):
    """places of the global variables a script names"""
    out, p = set(), 0
    size = {2: 4, 10: 8, 16: 16, 7: 4, 12: 8, 18: 16}
    while p < len(data):
        c = scmtext.command(data, p)
        if not c:
            p += 1
            continue
        for q, _ in c[0]:
            t = data[q]
            if t in (2, 10, 16):
                a = struct.unpack_from("<H", data, q + 1)[0]
                out.update(range(a & ~3, a + size[t], 4))
            elif t in (7, 8, 12, 13, 18, 19):
                a, i, n, f = struct.unpack_from("<HHBB", data, q + 1)
                if t in size:
                    out.update(range(a & ~3, a + size[t] * n, 4))
                if f & 128:
                    out.add(i & ~3)
        p = c[2]
    return out


def main(scm, scm_out, img, img_out, stock_scm, stock_img, off=False, stunts=False):
    g = scmtext.Game(scm, img, stock_scm)
    s = scmtext.Game(stock_scm, stock_img, stock_scm)
    mk = Maker(stunts)
    text = mk.script()
    code, jump = launcher(mk, g.base)
    here = g.main[DEAD:DEAD + DEAD_SIZE], g.main[HOOK:HOOK + 7]
    game = s.main[DEAD:DEAD + DEAD_SIZE], s.main[HOOK:HOOK + 7]
    assert game[1] == b"\2\0\1" + struct.pack("<i", g.base + LOOP), "not the main loop"
    ours = here[1] == jump
    if not ours and here != game:
        raise SystemExit("trainer: another patch or mod uses its place in the main script")
    if off:
        code, jump = game
        new = s.bytes(SLOT)
    else:
        if not ours and g.bytes(SLOT) != s.bytes(SLOT):
            raise SystemExit("trainer: another patch or mod uses the empty script AAA")
        mine = set(mk.g.values())
        names = ["missions/%03d" % i for i in range(g.count)] + ["streamed/" + n for n in small(g) if "streamed/" + n != SLOT]
        for n in ["main"] + names:
            data = g.bytes(n)
            if n == "main":
                data = data[:DEAD] + b"\x51\0" * (DEAD_SIZE // 2) + b"\x51" + data[DEAD + DEAD_SIZE:]
            both = mine & used_words(data)
            if both:
                raise SystemExit("trainer: %s uses its variables too: %s" % (n, sorted(both)[:6]))
        new = scmtext.to_bytes(text, g.base, g.starts)
    main_ = bytearray(g.main)
    main_[DEAD:DEAD + DEAD_SIZE] = code
    main_[HOOK:HOOK + 7] = jump
    g.d[g.base:g.size] = g.main = bytes(main_)
    put(g, new)
    g.save(scm_out, img_out)
    print("taken out" if off else "%d pages, %d choices, %d bytes" % (len(mk.pages()), sum(len(p[2]) for p in mk.pages()), len(new)))


def small(g):
    n = struct.unpack_from("<I", g.d, g.block[3] + 4)[0]
    return [bytes(g.d[r:r + 20]).split(b"\0")[0].decode("latin1").lower() for r in range(g.block[3] + 8, g.block[3] + 8 + 28 * n, 28)]


def put(g, new):
    """a small script by its bytes; as scmtext.Game.put does it with text"""
    row, o, e = g.small("aaa")
    need, have = (len(new) + 2047) // 2048, struct.unpack_from("<H", g.img, e + 4)[0]
    if need > have:
        assert len(g.img) % 2048 == 0
        o, have = len(g.img) // 2048, need
        g.img += bytes(need * 2048)
        struct.pack_into("<IH", g.img, e, o, need)
    g.img[o * 2048:(o + have) * 2048] = new.ljust(have * 2048, b"\0")
    struct.pack_into("<I", g.d, row + 24, len(new))
    if len(new) > struct.unpack_from("<I", g.d, g.block[3])[0]:
        struct.pack_into("<I", g.d, g.block[3], len(new))


def key(k):
    return zlib.crc32(k.encode()) ^ 0xFFFFFFFF


def words(src, dst):
    d = open(src, "rb").read()
    bits, at = struct.unpack_from("<H", d, 2)[0], 4
    assert bits == 16 and d[4:8] == b"TABL", "not a text file of the PS3"
    mk = Maker()
    mk.script()
    n = struct.unpack_from("<I", d, 8)[0] // 12
    tables = [struct.unpack_from("<8sI", d, 12 + 12 * i) for i in range(n)]
    ends = sorted(o for _, o in tables) + [len(d)]
    body, rows, start = b"", b"", 12 + 12 * n
    for name, o in tables:
        block = d[o:ends[ends.index(o) + 1]]
        if name.rstrip(b"\0") == b"MAIN":
            assert block[:4] == b"TKEY"
            m = struct.unpack_from("<I", block, 4)[0]
            keys = {h: a for a, h in struct.iter_unpack("<II", block[8:8 + m])}
            size = struct.unpack_from("<I", block, 12 + m)[0]
            data = bytearray(block[16 + m:16 + m + size])
            for t, k in mk.texts.items():
                keys[key(k)] = len(data)
                data += t.encode("utf-16le") + b"\0\0"
            data += bytes(-len(data) % 4)
            block = b"TKEY" + struct.pack("<I", 8 * len(keys)) + b"".join(struct.pack("<II", keys[h], h) for h in sorted(keys)) + b"TDAT" + struct.pack("<I", len(data)) + data
        rows += struct.pack("<8sI", name, start + len(body))
        body += block
    open(dst, "wb").write(d[:8] + struct.pack("<I", len(rows)) + rows + body)
    print("%d texts" % len(mk.texts))


def zone(src, dst):
    """the sound zone of the stations into audiozon.ipl"""
    L = [l for l in open(src, encoding="latin1").read().replace("\r\n", "\n").split("\n") if not l.startswith("TRNRAD,")]
    at = next(i for i, l in enumerate(L) if l.strip().lower() == "auzo")
    end = next(i for i in range(at, len(L)) if L[i].strip().lower() == "end")
    assert sum(l.count(",") == 8 for l in L[at:end]) < 158, "no room for another sound zone"
    open(dst, "w", encoding="latin1", newline="").write("\r\n".join(L[:end] + [ZONE_LINE] + L[end:]))
    print("sound zone for the radio stations")


if __name__ == "__main__":
    if sys.argv[1:] == ["--show"]:
        sys.stdout.reconfigure(encoding="utf-8")
        print(Maker().script())
    elif sys.argv[3] == "--text":
        words(*sys.argv[1:3])
    elif sys.argv[3] == "--zone":
        zone(*sys.argv[1:3])
    else:
        main(*sys.argv[1:7], off="--off" in sys.argv[7:], stunts="--stuntmap" in sys.argv[7:])
