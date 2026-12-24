"""Name clashes in the PS3 texture databases: one picture per name, but the PS2 has the same name with different
pictures in different TXDs. The models of a TXD whose picture lost get their own name for it. Inputs are never changed.

  python texclash.py USRDIR OUTDIR PS2_FOLDER [PC_FOLDER] [--gtatool EXE] [--write-list FILE]

The PC game is optional. Without it the names the PC only remastered come from texclash_pc.json (made once with
--write-list; names only, nothing of the game), and every new picture is the PS2's own.

For gta3 and gta_int (PS3 database + PS3 IMG from the .obb archives, model -> TXD from the PS3 IDE files):
  - GTASAtool texdb compare of the PS2 TXDs against the database (limit 20, alpha counted);
  - a name clashes when one PS2 TXD matches the database picture and another does not, and that other TXD's PC
    texture does not match it either (otherwise the PC only remastered the picture: not a clash; the PS3 follows the PC);
  - every losing TXD gets the name NAME_cN (one N per distinct PS2 picture); the picture is the PC texture of that TXD
    when it is the same picture as the PS2 one (PS2 vs PC difference under 20: the HD one), else the PS2 texture;
  - the models the PS3 IDE files give that TXD are renamed (GTASAtool dff rename) where they use the name.
Writes OUTDIR/texdb/<db>.img and OUTDIR/texdb/<db>/<db>.* (only the changed files) and OUTDIR/texclash.csv."""
import collections, concurrent.futures, csv, hashlib, json, os, re, shutil, struct, subprocess, sys, zipfile, zlib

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
    out, prev = bytearray(), bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b, c = prev[i], prev[i - 4] if i >= 4 else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += line
        prev = line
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
models_of = collections.defaultdict(set)
for text in ides.values():
    sec = None
    for line in text.splitlines():
        t = line.split("#")[0].strip()
        if not t:
            continue
        if t.lower() in ("objs", "tobj", "anim", "weap", "hier", "cars", "peds", "path", "2dfx", "txdp", "end"):
            sec = t.lower()
            continue
        if sec in ("objs", "tobj", "anim", "cars", "peds"):
            f = [x.strip() for x in t.split(",")]
            if len(f) > 2:
                models_of[f[2].lower()].add(f[1].lower())

DBS = (("gta3", "MODELS/GTA3.IMG", "models/gta3.img"), ("gta_int", "MODELS/GTA_INT.IMG", "models/gta_int.img"))
EXT = ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")
report = []
skipped = {db: collections.defaultdict(list) for db, _, _ in DBS}
for db, ps2_rel, pc_rel in DBS:
    files = from_obb({"texdb/%s/%s.%s" % (db, db, e) for e in EXT} | {"texdb/%s.img" % db})
    txt, img = files["texdb/%s/%s.txt" % (db, db)], files["texdb/%s.img" % db]
    ps2_img, pc_img = find(ps2_root, ps2_rel), pc_root and find(pc_root, pc_rel)
    assert ps2_img and (pc_img or not pc_root), (ps2_rel, pc_rel)
    print("%s: comparing" % db)
    a, b = os.path.join(work, db + "_ps2.csv"), os.path.join(work, db + "_pc.csv")
    gt("texdb", "compare", txt, ps2_img, a)
    if pc_root:
        gt("texdb", "compare", txt, pc_img, b)
    rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8", errors="replace")))
    ps2 = rd(a)
    pc = {(r["txd"].lower(), r["texture"].lower()): r for r in rd(b)} if pc_root else {}
    good = ("similar", "database is larger")
    by_name = collections.defaultdict(list)
    for r in ps2:
        by_name[r["texture"].lower()].append(r)
    in_img = {l.split()[0].lower() for l in gt("img", "list", img).stdout.splitlines() if l.strip()}
    losers = []  # (name, database spelling, txd)
    for name, rs in by_name.items():
        if not any(r["status"] in good for r in rs):
            continue
        for r in rs:
            if r["status"] != "different":
                continue
            t = r["txd"].lower()
            p = pc.get((t, name))
            if p and p["status"] in good:
                skipped[db][name].append(t)
                continue  # the PC remastered it, the PS3 follows the PC: not a clash
            if t in remastered.get(db, {}).get(name, ()):
                continue
            if any(m + ".dff" in in_img for m in models_of[t]):
                losers.append((name, r["database_name"], r["txd"].lower()))
    if not losers:
        print("%s: no clashes" % db)
        continue
    # pictures of the losing TXDs
    txds = sorted({t for _, _, t in losers})
    pics = {}
    for side, src in (("ps2", ps2_img), ("pc", pc_img)):
        if not src:
            continue
        dest = os.path.join(work, "pic", db, side)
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

    taken = {n.lower() for n in re.findall(r'^"([^"]*)"', open(txt, encoding="latin1").read(), re.M)}
    new_of = {}       # (name, ps2 picture hash) -> new name
    pngs = os.path.join(work, "png", db)
    os.makedirs(pngs)
    renames = collections.defaultdict(dict)  # model -> {old: new}
    for name, dbname, t in sorted(losers):
        src2 = pics.get(("ps2", t, name))
        if not src2:
            continue
        key = (name, hashlib.sha1(png(src2)[2]).hexdigest())
        if key not in new_of:
            k = 1
            while True:
                cand = "%s_c%d" % (name[:LONGEST - 2 - len(str(k))], k)
                if cand not in taken:
                    break
                k += 1
            taken.add(cand)
            srcpc = pics.get(("pc", t, name))
            use, why = src2, "PS2"
            if srcpc:
                d = diff(src2, srcpc)
                if d < LIMIT:
                    use, why = srcpc, "PC (same picture, %.1f)" % d
            shutil.copy(use, os.path.join(pngs, cand + ".png"))
            new_of[key] = (cand, why)
        cand, why = new_of[key]
        for m in models_of[t]:
            if m + ".dff" in in_img:
                renames[m][name] = cand
        report.append(dict(db=db, texture=dbname, txd=t, new_name=cand, picture=why))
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
        elif "not" not in text.lower():
            print("  %s: %s" % (m, text.strip()[-200:]))
    # database
    dbout = os.path.join(work, "db", db)
    add = [os.path.join(pngs, f) for f in sorted(os.listdir(pngs))]
    gt("texdb", "add", txt, dbout, *add)
    data = open(os.path.join(dbout, db + ".txt"), "rb").read()
    if b"\r\n" not in open(txt, "rb").read()[:400]:
        open(os.path.join(dbout, db + ".txt"), "wb").write(data.replace(b"\r\n", b"\n"))
    for e in EXT:
        src = os.path.join(dbout, "%s.%s" % (db, e))
        if os.path.isfile(src):
            dest = os.path.join(out, "texdb", db, "%s.%s" % (db, e))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(src, dest)
    gt("img", "replace", img, os.path.join(out, "texdb", db + ".img"), done)
    print("%s: %d clash(es) in %d TXD(s): %d new texture(s), %d model(s) renamed" % (
        db, len(losers), len(txds), len(add), changed))

with open(os.path.join(out, "texclash.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["db", "texture", "txd", "new_name", "picture"])
    w.writeheader()
    w.writerows(report)
if write_list:
    with open(write_list, "w", encoding="utf-8", newline="\n") as f:
        json.dump({db: {n: sorted(t) for n, t in sorted(names.items())} for db, names in skipped.items()}, f, indent=0)
shutil.rmtree(work, ignore_errors=True)
