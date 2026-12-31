"""Name clashes in the PS3 texture databases: one picture per name, but the PS2 has the same name with different
pictures in different TXDs. The models of a TXD whose picture lost get their own name for it. Inputs are never changed.

  python texclash.py USRDIR OUTDIR PS2_FOLDER [PC_FOLDER] [--gtatool EXE] [--write-list FILE]

The PC game is optional. Without it the names the PC only remastered come from texclash_pc.json (made once with
--write-list; names only, nothing of the game), and every new picture is the PS2's own.

For gta3 and gta_int (PS3 database + PS3 IMG from the .obb archives, model -> TXD from the PS3 IDE files):
  - every texture a model asks for is looked up as the game does it (EBOOT 0x81ef0): NAME, and NAME_<txd> when a row on the way
    has hassibling=1; case counts, and <txd> is spelled as the first IDE line that names it;
  - the picture of that row is compared with the PS2 one of the model's TXD, at any size (GTASAtool texdb compare --rows,
    limit 20, alpha counted; GTASAtool 1.4.2);
  - a row NAME_<txd> of the game itself that is never read, because it spells the TXD another way, is given to its models when it
    is nearer to the PS2 picture than what they show;
  - a name clashes when one PS2 TXD matches the picture its models get and another does not, and that other TXD's PC
    texture does not match it either (otherwise the PC only remastered the picture: not a clash; the PS3 follows the PC);
  - every losing TXD gets the name NAME_cN (one N per distinct PS2 picture); the picture is the PC texture of that TXD
    when it is the same picture as the PS2 one (PS2 vs PC difference under 20: the HD one), else the PS2 texture;
  - each model of that TXD is renamed (GTASAtool dff rename) where it uses the name.
Writes OUTDIR/texdb/<db>.img and OUTDIR/texdb/<db>/<db>.* (only the changed files) and OUTDIR/texclash.csv."""
import collections, concurrent.futures, csv, hashlib, itertools, json, mmap, os, re, shutil, struct, subprocess, sys, zipfile, zlib

args = [a for a in sys.argv[1:] if not a.startswith("--")]
tool = None
if "--gtatool" in sys.argv:
    tool = sys.argv[sys.argv.index("--gtatool") + 1]
    args.remove(tool)
write_list = None
if "--write-list" in sys.argv:
    write_list = sys.argv[sys.argv.index("--write-list") + 1]
    args.remove(write_list)
if len(args) not in (3, 4) or write_list and len(args) != 4:
    sys.exit(__doc__)
usrdir, out, ps2_root = args[:3]
pc_root = args[3] if len(args) == 4 else None
PC_LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "texclash_pc.json")
remastered = {} if pc_root else json.load(open(PC_LIST, encoding="utf-8"))        # database -> name -> [TXDs]
tool = tool or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "gtatool", "dist", "GTASAtool.exe")
LIMIT = 20.0
LONGEST = 31
work = os.path.join(out, "_work")
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find(root, rel):
    here = root
    for part in rel.split("/"):
        hit = [n for n in os.listdir(here) if n.lower() == part.lower()] if os.path.isdir(here) else []
        if not hit:
            return None
        here = os.path.join(here, hit[0])
    return here


def gt(*a, ok=(0, 1)):
    r = subprocess.run([tool] + list(a), capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    if r.returncode not in ok:
        raise SystemExit("GTASAtool %s failed:\n%s" % (" ".join(a[:2]), (r.stdout + r.stderr)[-1500:]))
    return r


def rename(jobs, lst):
    """GTASAtool dff rename for each job (its arguments): [(exit code, text)]. One start of the program for all of them;
    a GTASAtool before 1.4.0 has no rename-list and is started for each one."""
    if any(l.split()[:2] == ["dff", "rename-list"] for l in gt(ok=(0, 1, 2)).stdout.splitlines()):
        with open(lst, "w", encoding="utf-8", newline="\n") as f:
            f.writelines("\t".join(j) + "\n" for j in jobs)
        lines = gt("dff", "rename-list", lst).stdout.splitlines()
        if len(lines) != len(jobs):
            raise SystemExit("GTASAtool dff rename-list: %d answers for %d models" % (len(lines), len(jobs)))
        return [(int(l.split("\t")[0]), l.split("\t", 1)[1]) for l in lines]
    def one(job):
        r = gt("dff", "rename", *job, ok=(0, 1, 2))
        return r.returncode, r.stdout + r.stderr
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        return list(pool.map(one, jobs))


def from_obb(want):
    """{lower archive path: local file} for the archive members whose lower path is in want; mods/ wins."""
    got = {}
    for rel in want:
        m = find(os.path.join(usrdir, "mods"), rel)
        if m and os.path.isfile(m):
            got[rel] = m
    for obb in sorted(f for f in os.listdir(usrdir) if f.lower().endswith(".obb")):
        with zipfile.ZipFile(os.path.join(usrdir, obb)) as z:
            for n in z.namelist():
                low = n.lower()
                if low in want and low not in got:
                    dest = os.path.join(work, "game", *n.split("/"))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with z.open(n) as s, open(dest, "wb") as f:
                        shutil.copyfileobj(s, f)
                    got[low] = dest
    return got


def png(path):
    """(w, h, RGBA bytes) of an 8-bit RGBA PNG as GTASAtool writes them (no Pillow: the patcher runs this script)"""
    d = open(path, "rb").read()
    pos, idat = 8, b""
    while pos < len(d):
        n = struct.unpack(">I", d[pos:pos + 4])[0]
        kind, body = d[pos + 4:pos + 8], d[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, colour = struct.unpack(">IIBB", body[:10])
            if depth != 8 or colour != 6:
                raise RuntimeError("unexpected PNG format: " + path)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    raw, stride = zlib.decompress(idat), w * 4
    out, prev = bytearray(), bytes(stride)
    low, high = int.from_bytes(b"\x7f" * stride, "big"), int.from_bytes(b"\x80" * stride, "big")
    for y in range(h):
        f, line = raw[y * (stride + 1)], raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)]
        if f == 1:                                       # each byte after the one 4 before it: a running sum of each channel
            line = bytearray(line)
            for c in range(4):
                line[c::4] = bytes(v & 255 for v in itertools.accumulate(line[c::4]))
        elif f == 2:                                     # plus the row above: the whole row at once, no carry from byte to byte
            p, q = int.from_bytes(line, "big"), int.from_bytes(prev, "big")
            line = (((p & low) + (q & low)) ^ ((p ^ q) & high)).to_bytes(stride, "big")
        elif f:
            line = bytearray(line)
            for c in range(4):
                a = d = 0                                # left, above left
                got = []
                for v, b in zip(line[c::4], prev[c::4]):
                    if f == 3:
                        a = (v + (a + b) // 2) & 255
                    else:
                        pa, pb, pc = abs(b - d), abs(a - d), abs(a + b - 2 * d)
                        a = (v + (a if pa <= pb and pa <= pc else b if pb <= pc else d)) & 255
                    d = b
                    got.append(a)
                line[c::4] = bytes(got)
        out += line
        prev = bytes(line)
    return w, h, bytes(out)


def scaled(img, w, h):
    """img scaled to w x h: mean of each source box (sizes in whole multiples), else the nearest pixel"""
    sw, sh, px = img
    if (sw, sh) == (w, h):
        return px
    out = bytearray()
    fx, fy = sw // w, sh // h
    whole = fx * w == sw and fy * h == sh
    for y in range(h):
        for x in range(w):
            if whole:
                acc = [0, 0, 0, 0]
                for yy in range(y * fy, y * fy + fy):
                    for xx in range(x * fx, x * fx + fx):
                        i = (yy * sw + xx) * 4
                        for c in range(4):
                            acc[c] += px[i + c]
                out += bytes(v // (fx * fy) for v in acc)
            else:
                i = ((y * sh // h) * sw + x * sw // w) * 4
                out += px[i:i + 4]
    return bytes(out)


# ---- model -> TXD from the PS3 IDE files
ides = {}
for obb in sorted(f for f in os.listdir(usrdir) if f.lower().endswith(".obb")):
    with zipfile.ZipFile(os.path.join(usrdir, obb)) as z:
        for n in z.namelist():
            if n.lower().endswith(".ide"):
                ides[n.lower()] = z.read(n).decode("latin1")
for d, _, fs in os.walk(os.path.join(usrdir, "mods")):
    for f in fs:
        if f.lower().endswith(".ide"):
            rel = os.path.relpath(os.path.join(d, f), os.path.join(usrdir, "mods")).replace("\\", "/").lower()
            ides[rel] = open(os.path.join(d, f), encoding="latin1").read()
lists = from_obb({"data/default.dat", "data/gta.dat"})        # the order the game reads the IDE files in
order = [t[1].replace("\\", "/").lower() for dat in ("data/default.dat", "data/gta.dat") if dat in lists
         for t in (l.split("#")[0].split() for l in open(lists[dat], encoding="latin1")) if len(t) > 1 and t[0].upper() == "IDE"]
models_of = collections.defaultdict(set)
spelled = {}                                                  # TXD in lower case -> as its first IDE line writes it
for rel in [r for r in order if r in ides] + sorted(set(ides) - set(order)):
    text, sec = ides[rel], None
    for line in text.splitlines():
        t = line.split("#")[0].strip()
        if not t:
            continue
        if t.lower() in ("objs", "tobj", "anim", "weap", "hier", "cars", "peds", "path", "2dfx", "txdp", "end"):
            sec = t.lower()
            continue
        if sec == "txdp":
            for x in t.split(",")[:2]:
                spelled.setdefault(x.strip().lower(), x.strip())
        if sec in ("objs", "tobj", "anim", "weap", "hier", "cars", "peds"):
            f = [x.strip() for x in t.split(",")]
            if len(f) > 2:
                spelled.setdefault(f[2].lower(), f[2])
                models_of[f[2].lower()].add(f[1].lower())

TEXTURE = re.compile(rb"\x06\0\0\0.{8}\x01\0\0\0\x04\0\0\0.{8}\x02\0\0\0(.{4}).{4}", re.S)       # a texture chunk up to its name


def asked(img):
    """{model in lower case: the texture names it asks for, as it spells them} for every DFF of an IMG"""
    names = {}
    with open(img, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
        for i in range(struct.unpack_from("<I", d, 4)[0]):
            at, size, _, name = struct.unpack_from("<IHH24s", d, 8 + 32 * i)
            name = name.split(b"\0")[0].decode("latin1").lower()
            if name.endswith(".dff"):
                body = d[at * 2048:(at + size) * 2048]
                names[name[:-4]] = {body[m.end():m.end() + struct.unpack("<I", m[1])[0]].split(b"\0")[0].decode("latin1")
                                    for m in TEXTURE.finditer(body)} - {""}
    return names


class Rows:
    """The rows of a database, looked up as the game does (EBOOT 0x7ecc8, 0x81ef0): case counts, the first row of a name wins."""
    def __init__(self, txt):
        self.rows, self.lower = {}, collections.defaultdict(list)
        for m in re.finditer(r'^\s*"([^"]+)"(.*)', open(txt, encoding="latin1").read(), re.M):
            a = re.search(r'"?affiliate=([^"\s]+)', m[2])
            if m[1] not in self.rows:
                self.rows[m[1]] = (a and a[1], "hassibling=1" in m[2])
                self.lower[m[1].lower()].append(m[1])

    def entry(self, name):
        """(the row that holds the picture or None, was a row marked hassibling passed)"""
        marked = False
        for _ in range(12):
            if name not in self.rows:
                break
            link, mark = self.rows[name]
            marked |= mark
            if not link:
                return name, marked
            name = link
        return None, marked

    def read(self, name, txd):
        got, marked = self.entry(name)
        return marked and self.entry(name + "_" + txd)[0] or got


DBS = (("gta3", "MODELS/GTA3.IMG", "models/gta3.img"), ("gta_int", "MODELS/GTA_INT.IMG", "models/gta_int.img"))
if "--rows" not in gt(ok=(0, 1, 2)).stdout:
    raise SystemExit("this needs GTASAtool 1.4.2 or later")
EXT = ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")
report = []
skipped = {db: collections.defaultdict(list) for db, _, _ in DBS}
for db, ps2_rel, pc_rel in DBS:
    files = from_obb({"texdb/%s/%s.%s" % (db, db, e) for e in EXT} | {"texdb/%s.img" % db})
    txt, img = files["texdb/%s/%s.txt" % (db, db)], files["texdb/%s.img" % db]
    ps2_img, pc_img = find(ps2_root, ps2_rel), pc_root and find(pc_root, pc_rel)
    assert ps2_img and (pc_img or not pc_root), (ps2_rel, pc_rel)
    print("%s: comparing" % db)
    asks, rows = asked(img), Rows(txt)
    blended = {m[1] for m in re.finditer(r'^\s*"([^"]+)"[^\r\n]* alphamode=2\b', open(txt, encoding="latin1").read(), re.M)}
    users = collections.defaultdict(set)                      # (TXD, texture as the model spells it) -> its models
    for t, models in models_of.items():
        for m in models:
            for x in asks.get(m, ()):
                users[(t, x)].add(m)
    shown, own = {}, {}                                       # -> the row the game reads / the game's own row it does not find
    for t, x in users:
        shown[(t, x)] = rows.read(x, spelled[t])
        if rows.entry(x + "_" + spelled[t])[0] in (None, shown[(t, x)]) and x + "_" + spelled[t] in rows.rows:
            continue                                          # the game does find the TXD's own row
        for r in rows.lower.get(("%s_%s" % (x, t)).lower(), ()):
            root = rows.entry(r)[0]
            if root and root != shown[(t, x)]:
                own[(t, x)] = (r, root)
    def compare(name, src, pairs):
        """{(TXD, texture, row): difference} for the pairs both sides have a picture for"""
        lst, res = os.path.join(work, "%s_%s.txt" % (db, name)), os.path.join(work, "%s_%s.csv" % (db, name))
        with open(lst, "w", encoding="utf-8", newline="\n") as f:
            f.writelines("%s\t%s\t%s\n" % k for k in sorted(pairs))
        gt("texdb", "compare", txt, src, res, "--rows", lst)
        return {(r["txd"].lower(), r["texture"], r["database_name"]): float(r["difference"])
                for r in csv.DictReader(open(res, encoding="utf-8", errors="replace")) if r["difference"]}
    want = {k + (r,) for k, r in shown.items() if r} | {k + (r,) for k, (_, r) in own.items()}
    ps2 = compare("ps2", ps2_img, want)
    pc = compare("pc", pc_img, want) if pc_root else {}
    good = {x.lower() for t, x in users if ps2.get((t, x, shown[(t, x)]), LIMIT) < LIMIT}
    in_img = {m + ".dff" for m in asks}
    losers, unread = [], []   # (name, TXD) / (name, TXD, the game's own row, the row with its picture)
    for (t, x), row in sorted(shown.items()):
        d = ps2.get((t, x, row))
        if (t, x) in own and ps2.get((t, x, own[(t, x)][1]), 999) < (999 if d is None else d):
            unread.append((x, t) + own[(t, x)])
            continue
        if d is None or d < LIMIT or x.lower() not in good:
            continue
        if pc.get((t, x, row), 999) < LIMIT:
            skipped[db][x.lower()].append(t)
            continue          # the PC remastered it, the PS3 follows the PC: not a clash
        if t not in remastered.get(db, {}).get(x.lower(), ()):
            losers.append((x, t))
    if not losers and not unread:
        print("%s: no clashes" % db)
        continue
    # pictures of the losing TXDs
    txds = sorted({t for _, t in losers})
    pics = {}
    for side, src in (("ps2", ps2_img), ("pc", pc_img)):
        if not src:
            continue
        dest = os.path.join(work, "pic", db, side)
        if "OUTDIR [TXD...] [--rows" in gt(ok=(0, 1, 2)).stdout:                 # GTASAtool 1.4.4: only these textures
            lst = os.path.join(work, db + "_export.txt")
            with open(lst, "w", encoding="utf-8", newline="\n") as f:
                f.writelines("%s\t%s\n" % q for q in sorted({(t, x) for x, t in losers}))
            if losers:
                gt("txd", "export", src, dest, "--rows", lst)
        else:
            for i in range(0, len(txds), 200):
                gt("txd", "export", src, dest, *txds[i:i + 200])
        for t in txds:
            folder = find(dest, t) or ""
            for f in (os.listdir(folder) if os.path.isdir(folder) else []):
                pics[(side, t, os.path.splitext(f)[0].lower())] = os.path.join(folder, f)
    def diff(pa, pb):
        """as GTASAtool texdb compare: the larger of the alpha-weighted colour mean and the alpha mean"""
        w, h, A = png(pa)
        B = scaled(png(pb), w, h)
        col = alp = 0
        for i in range(0, len(A), 4):
            col += sum(abs(A[i + c] * A[i + 3] // 255 - B[i + c] * B[i + 3] // 255) for c in range(3))
            alp += abs(A[i + 3] - B[i + 3])
        n = w * h
        return max(col / (3 * n), alp / n)

    taken = set(rows.lower)
    new_of = {}       # (name, ps2 picture hash) -> new name
    pngs = os.path.join(work, "png", db)
    os.makedirs(pngs)
    renames = collections.defaultdict(dict)  # model -> {old: new}
    def free_name(name):
        k = 1
        while True:
            cand = "%s_c%d" % (name[:LONGEST - 2 - len(str(k))], k)
            if cand not in taken:
                taken.add(cand)
                return cand
            k += 1
    faded = set()                             # new rows that take the place of a see-through one
    def give(name, t, cand, why):
        if shown[(t, name)] in blended and cand not in rows.rows:
            faded.add(cand)
        for m in users[(t, name)]:
            renames[m][name] = cand
        report.append(dict(db=db, texture=name, txd=t, new_name=cand, picture=why))
    # the game's own rows: asked for by their name, or a copy of the picture when that is too long for a model
    copies = sorted({root for _, _, r, root in unread if len(r) > LONGEST})
    if copies:
        dest = os.path.join(work, "own", db)
        gt("texdb", "export", txt, dest, *copies)
        files = {os.path.splitext(f)[0].lower(): os.path.join(d, f) for d, _, fs in os.walk(dest) for f in fs}
    copy_of = {}
    for name, t, r, root in unread:
        if len(r) > LONGEST:
            if root not in copy_of:
                copy_of[root] = free_name(name.lower())
                shutil.copy(files[root.lower()], os.path.join(pngs, copy_of[root] + ".png"))
            give(name, t, copy_of[root], "the PS3's own (copied from %s)" % r)
        else:
            give(name, t, r, "the PS3's own")
    for name, t in losers:
        src2 = pics.get(("ps2", t, name.lower()))
        if not src2:
            continue
        key = (name.lower(), hashlib.sha1(png(src2)[2]).hexdigest())
        if key not in new_of:
            cand = free_name(name.lower())
            srcpc = pics.get(("pc", t, name.lower()))
            use, why = src2, "PS2"
            if srcpc:
                d = diff(src2, srcpc)
                if d < LIMIT:
                    use, why = srcpc, "PC (same picture, %.1f)" % d
            shutil.copy(use, os.path.join(pngs, cand + ".png"))
            new_of[key] = (cand, why)
        cand, why = new_of[key]
        give(name, t, cand, why)
    # models
    dffs = os.path.join(work, "dff", db)
    names = sorted(m + ".dff" for m in renames)
    for i in range(0, len(names), 200):
        gt("img", "extract", img, dffs, *names[i:i + 200])
    done = os.path.join(work, "dff_new", db)
    os.makedirs(done)
    changed, todo, extracted = 0, [], {n.lower(): n for n in os.listdir(dffs)} if os.path.isdir(dffs) else {}
    for m, pairs in sorted(renames.items()):
        src = extracted.get(m + ".dff")
        if src:
            todo.append((m, [os.path.join(dffs, src), os.path.join(done, src)] + ["%s=%s" % p for p in sorted(pairs.items())]))
    for (m, _), (code, text) in zip(todo, rename([a for _, a in todo], os.path.join(work, db + "_renames.txt"))):
        if code == 0:
            changed += 1
        else:
            print("  %s.dff keeps its names: %s" % (m, text.strip()[-200:]))
    # database
    dbout = os.path.join(work, "db", db)
    add = [os.path.join(pngs, f) for f in sorted(os.listdir(pngs))]
    if add:
        gt("texdb", "add", txt, dbout, *add)
        data = open(os.path.join(dbout, db + ".txt"), "rb").read()
        # the row of a picture decides alone if the game blends (the points of a ready-made model are not looked at: EBOOT 0xce4c4 clears that mark),
        # so the new row of a picture without holes is see-through where the old one was: glass and beams of light that fade by their points
        data, n = re.subn(rb'(?m)^(\s*"(?:%s)"(?:(?! alphamode=)[^\r\n])*)(?=\r?$)' % b"|".join(sorted(re.escape(c.encode("latin1")) for c in faded)),
                          rb"\1 alphamode=2", data) if faded else (data, 0)
        print("%s: %d new texture(s) see-through as the row before" % (db, n))
        if b"\r\n" not in open(txt, "rb").read()[:400]:
            open(os.path.join(dbout, db + ".txt"), "wb").write(data.replace(b"\r\n", b"\n"))
        for e in EXT:
            src = os.path.join(dbout, "%s.%s" % (db, e))
            if os.path.isfile(src):
                dest = os.path.join(out, "texdb", db, "%s.%s" % (db, e))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copy(src, dest)
    os.makedirs(os.path.join(out, "texdb"), exist_ok=True)
    gt("img", "replace", img, os.path.join(out, "texdb", db + ".img"), done)
    print("%s: %d clash(es) in %d TXD(s), %d of the game's own rows it did not find: %d new texture(s), %d model(s) renamed" % (
        db, len(losers), len(txds), len(unread), len(add), changed))

with open(os.path.join(out, "texclash.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["db", "texture", "txd", "new_name", "picture"])
    w.writeheader()
    w.writerows(report)
if write_list:
    with open(write_list, "w", encoding="utf-8", newline="\n") as f:
        json.dump({db: {n: sorted(t) for n, t in sorted(names.items())} for db, names in skipped.items()}, f, indent=0)
shutil.rmtree(work, ignore_errors=True)
