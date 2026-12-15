"""PS2 map draw distances for the PS3. Inputs are never changed.
Args: USRDIR PS2_MAPS_DIR OUT_MODS   (USRDIR holds PS3Data.obb / PS3DataMain.obb and optionally mods\\)

For every model whose draw distance in the PS3 .ide differs from the PS2 .ide (same model name), writes a copy of the
PS3 file with only that field changed, at OUT_MODS\\<path spelled as in the archive>. An .ide already in USRDIR\\mods
is the base for its copy."""
import os, sys, zipfile

usrdir, ps2dir, out = sys.argv[1:4]
FIELD = {"objs": 3, "tobj": 3, "anim": 4}       # id, model, txd, [anim,] distance, ...
FIELDS = {"objs": 5, "tobj": 7, "anim": 6}


def rows(lines):
    """(line index, section, fields) of every model line"""
    sec = None
    for i, line in enumerate(lines):
        s = line.split("#")[0].strip()
        if not s:
            continue
        if s.lower() in FIELD:
            sec = s.lower()
        elif s.lower() == "end":
            sec = None
        elif sec:
            f = s.split(",")
            assert len(f) == FIELDS[sec], "unexpected %s line: %s" % (sec, s)
            yield i, sec, [x.strip() for x in f]


ps2 = {}
for root, _, files in os.walk(ps2dir):
    for name in files:
        if name.lower().endswith(".ide"):
            for _, sec, f in rows(open(os.path.join(root, name), encoding="latin1").read().splitlines()):
                ps2[f[1].lower()] = f[FIELD[sec]]

sources = {}
for archive in ("PS3Data.obb", "PS3DataMain.obb"):
    with zipfile.ZipFile(os.path.join(usrdir, archive)) as z:
        for n in z.namelist():
            if n.lower().endswith(".ide") and "maps" in n.lower():
                data = z.read(n)
                assert sources.get(n, data) == data, "two different copies of " + n
                sources[n] = data

changed = written = 0
for n, data in sorted(sources.items()):
    loose = os.path.join(usrdir, "mods", *n.split("/"))
    if os.path.exists(loose):
        data = open(loose, "rb").read()
    lines = data.decode("latin1").split("\n")
    count = 0
    for i, sec, f in rows([l.rstrip("\r") for l in lines]):
        want = ps2.get(f[1].lower())
        k = FIELD[sec]
        if want is None or float(want) == float(f[k]):
            continue
        parts = lines[i].split(",")
        old = parts[k]
        parts[k] = old.replace(old.strip(), want, 1)
        lines[i] = ",".join(parts)
        count += 1
    if count:
        path = os.path.join(out, *n.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write("\n".join(lines).encode("latin1"))
        changed += count
        written += 1
print("%d draw distances changed in %d files" % (changed, written))
