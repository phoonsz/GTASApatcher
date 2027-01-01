"""PS2 map draw distances for the PS3. Inputs are never changed.
Args: USRDIR PS2_MAPS_DIR OUT_MODS   (USRDIR holds PS3Data.obb / PS3DataMain.obb and optionally mods\\)

For every model whose draw distance in the PS3 .ide differs from the PS2 .ide (same model name), writes a copy of the
PS3 file with only that field changed, at OUT_MODS\\<path spelled as in the archive>. An .ide already in USRDIR\\mods
is the base for its copy.

Not changed (2027-01-01): the far models of the ten towers in the middle of Los Santos and the landing place on one of them. The PS2 draws them up
to 500 m, and behind that one model of the whole centre (superlodlan2a, superlodlan2b, to 1000 m). The PS3's files do not have that model, so with
the PS2's distance the towers came out of nothing. They get the PS3's own distance back (1500 m), also in an .ide changed before.
The other tall buildings of Los Santos, their loose floors and their lit windows (TALL) had 350 to 650 m on both consoles, where the tall ones of
San Fierro and Las Venturas mostly have 600 to 1200 m: they came into view in front of the player. They get 800 m. This is not as the PS2.
Low houses and roads stay as they are: with those the city would have a third more objects in view."""
import os, sys, zipfile

usrdir, ps2dir, out = sys.argv[1:4]
OWN = set("lodrtow1_lan lodkyscrap1_lan lodkyscrap2_lan lodkyscrap4_lan lodlenbuilds08 lodlenbuilds09 lodskyscrapn201 lodskyscrapn202 "
          "lodtowerlan lodlan2_gm1 lodtwrhelipd_lan".split())
TALL = set("""
laelodldsit01 lod1beachblok7_lae lod1longbbk1_lae lod1powerstat1_lae lod4plaz2_lan lod_ebeachapts3 lodalos01_las01 lodavenbase_lan lodbuildsm01
lodcapital lodeastcolumb1_lan lodelexterior1_lan lodexaminerbuild02 lodexpo_lan lodfighotblok2_lan lodgaz1_law lodgaz3_law lodhotbase_lan
lodityhall2_lan lodlan2officeflrs lodlanofficeblok1 lodlpalos04_las01 lodlpalos06_las01 lodlsfargo1_lan lodmall_law lodpacific2_law lodpedbigslt_las2
lodpolicest02_lan lodscr01_lawn lodscr02_lawn lodset18_lawn lodskyscr203_gls lodskyscrapn203 lodtall03 lodtemplb1_lae lodtwer_las01 lodues01_lawn
lodues02_lawn lodxhospground1 lodxhospital1 ltslabuild2_lan2 ltslabuild3_lan2 ltslabuild4_lan2 ltslabuild5_lan2 ltslabuild7_lan2 ltslasky1_lan2
ltslasky1b_lan ltslasky2_lan2 ltslasky2b_lan2 ltslasky3_lan2 ltslasky3b_lan2 ltslasky4_lan2 ltslasky5_lan2 ltslasky6_lan2 ltslasky7_lan2
ltslasky8_lan2 ltsrec01_lawn""".split())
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
    own = {f[1].lower(): f[FIELD[sec]] for _, sec, f in rows(data.decode("latin1").splitlines())}
    loose = os.path.join(usrdir, "mods", *n.split("/"))
    if os.path.exists(loose):
        data = open(loose, "rb").read()
    lines = data.decode("latin1").split("\n")
    count = 0
    for i, sec, f in rows([l.rstrip("\r") for l in lines]):
        want = "800" if f[1].lower() in TALL else (own if f[1].lower() in OWN else ps2).get(f[1].lower())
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
