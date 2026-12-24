"""Game folder steps after the EBOOT: the files the patches need in USRDIR/mods, made from the user's own PS3, PS2 and
PC games (nothing from the games is shipped). Each step reads a game file from mods/ first, then from the archives,
and writes it at USRDIR/mods/<path as spelled in the archive>; an existing mods file is kept once as .bak.

This file goes to the users with the patches (patches/steps, listed with its SHA-1 in the manifest): a new step type needs
no new SA_Patcher.exe. What the program gives it is STEP_API, described in steploader.py; use only that, the modules in
steploader.STDLIB and other files of this folder.
A new step: a function step(s) here (the Step object: files, tools, scripts), its name in ORDER and STEP_NEEDS, its texts
in TEXTS, and "steps": ["name"] in the patch JSON. When fetching, GTASAtool and putting are enough: a recipe, no code.

prelit uses the PS2 models (no PC game needed).
Order (each one reads what the steps before it wrote): ps2map -> prelit -> ps2cars -> texclash -> parachute -> loadscreens
-> menutabs -> grass -> ps2data -> timecyc -> drawdist -> stream -> carfxcache -> bldcache -> uvcache -> pedcache -> lightcache
-> recipe -> skin -> minfo."""
import os, re, shutil, subprocess, zipfile

import grassmods

STEP_API = 1             # raise only when this file uses something an older program does not have (steploader.API)
MIN_APP = "3.11.0"       # oldest program for the patch set. 3.11.0 uses its own copy of the steps: 3.12.0 here when an
                         # EXISTING step changes in a way the patches need (anything new does it by itself: engine.min_app)
TEXTS = {}               # screen texts of new steps: "step_need_x": ("%s: skipped, ...", "%s: não feito, ...")
NOWIN = grassmods.NOWIN
ORDER = ["ps2map", "prelit", "ps2cars", "texclash", "parachute", "loadscreens", "menutabs", "grass", "ps2data", "timecyc", "drawdist", "stream", "carfxcache", "bldcache", "uvcache", "pedcache", "lightcache", "recipe", "skin", "minfo"]

# The folders / files each step needs (the _need calls below and run()): "ps2" = PS2 game folder, "pc" = PC game folder,
# "gtatool" = GTASAtool.exe, or a folder of patches/layout.json. A patch needs the union of the needs of its steps and of its
# own "folders" (engine.Patch.folder_needs); a recipe's are there.
STEP_NEEDS = {
    "ps2map": {"ps2", "gtatool"}, "prelit": {"ps2", "gtatool"}, "ps2cars": {"ps2", "gtatool"},
    "texclash": {"ps2", "gtatool"}, "parachute": {"ps2"}, "loadscreens": {"ps2", "gtatool"},
    "menutabs": {"ps2", "gtatool"}, "grass": {"ps2", "gtatool"}, "ps2data": {"ps2", "gtatool"},
    "timecyc": {"ps2"}, "drawdist": {"ps2"}, "stream": {"ps2"}, "carfxcache": set(), "bldcache": set(), "uvcache": set(), "pedcache": set(), "lightcache": set(), "recipe": set(), "skin": set(), "minfo": {"gtatool"},
}

# What the steps read from those folders, for the info buttons of the window: step -> folder -> files. A folder that is here but not
# in STEP_NEEDS is optional (the step also works without it). STEP_WHY: what the optional one is for (English, Portuguese).
_MAPS = ["MODELS/GTA3.IMG", "MODELS/GTA_INT.IMG"]
STEP_FILES = {
    "ps2map": {"ps2": _MAPS + ["DATA/MAPS", "DATA/PATHS"]},
    "prelit": {"ps2": _MAPS + ["MODELS/GTA3_1.IMG"]},
    "ps2cars": {"ps2": ["DATA/VEHICLES.IDE", "MODELS/GTA3.IMG"]},
    "texclash": {"ps2": _MAPS, "pc": ["models/gta3.img", "models/gta_int.img"]},
    "parachute": {"ps2": ["MODELS/GTA3.IMG"]},
    "loadscreens": {"ps2": ["MODELS/TXD/LOADSCS.TXD"]},
    "grass": {"ps2": ["DATA/PLANTS.DAT", "MODELS/PARTICLE.TXD", "MODELS/GRASS"]},
    "timecyc": {"ps2": ["DATA/TIMECYC.DAT"]},
    "drawdist": {"ps2": ["DATA/MAPS"]},
    "stream": {"ps2": ["STREAM.INI"]},
}
STEP_WHY = {"texclash": {"pc": ("sharper copies of the same pictures; without it they come from the PS2 game",
                                "cópias mais nítidas das mesmas imagens; sem ela, elas vêm do jogo de PS2")}}

# PS2 game files copied as they are (PS2 path, game path)
PS2_DATA = [("DATA/HANDLING.CFG", "data/handling.cfg"), ("DATA/OBJECT.DAT", "data/object.dat"),
            ("DATA/POPCYCLE.DAT", "data/popcycle.dat"), ("DATA/WEAPON.DAT", "data/weapon.dat"),
            ("DATA/DECISION/ALLOWED/R_NORM.PED", "data/Decision/Allowed/R_Norm.ped"),
            ("DATA/DECISION/ALLOWED/R_TOUGH.PED", "data/Decision/Allowed/R_Tough.ped"),
            ("MODELS/EFFECTS.FXP", "models/effects.fxp")]
STEP_FILES["ps2data"] = {"ps2": [a for a, _ in PS2_DATA] + ["MODELS/EFFECTS.TXD"]}
EFFECTS_TEXTURES = ["gameleaf3_64"]          # used by the PS2 effects.fxp, missing from the PS3 txd database


class Step:
    """What every step gets: the game, the other games' folders, the tools and a log."""
    def __init__(self, usrdir, ps2, pc, gtatool, scripts, work, log, run_script):
        self.usrdir, self.ps2, self.pc, self.tool, self.scripts = usrdir, ps2, pc, gtatool, scripts
        self.work, self.log, self.run_script = work, log, run_script
        self.game = grassmods.Game(usrdir)

    def close(self):
        self.game.close()

    def ps2_file(self, rel):
        """The PS2 game's file, whatever the case of its folders and name."""
        here = self.ps2
        for part in rel.split("/"):
            if not here or not os.path.isdir(here):
                return None
            hit = [n for n in os.listdir(here) if n.lower() == part.lower()]
            here = os.path.join(here, hit[0]) if hit else None
        return here if here and os.path.isfile(here) else None

    def ps2_dir(self, rel):
        """The PS2 game's folder, whatever the case of its name."""
        here = self.ps2
        for part in rel.split("/"):
            if not here or not os.path.isdir(here):
                return None
            hit = [n for n in os.listdir(here) if n.lower() == part.lower()]
            here = os.path.join(here, hit[0]) if hit else None
        return here if here and os.path.isdir(here) else None

    def fetch(self, rel, name=None):
        dest = os.path.join(self.work, "in", name or rel.replace("/", "_"))
        self.game.fetch(rel, dest)
        return dest

    def put(self, rel, src=None, data=None):
        """Write a mods file (from a file or bytes). Unchanged files are left alone. Returns True if written."""
        target = self.game.modded(rel)
        new = data if data is not None else open(src, "rb").read()
        if os.path.isfile(target) and open(target, "rb").read() == new:
            return False
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.exists(target) and not os.path.exists(target + ".bak"):
            os.replace(target, target + ".bak")
        open(target, "wb").write(new)
        self.log("  wrote mods/" + self.game.spelling(rel))
        return True

    def run(self, *args):
        r = subprocess.run([self.tool] + list(args), capture_output=True, text=True, errors="replace", creationflags=NOWIN)
        if r.returncode not in (0, 1):
            raise RuntimeError("GTASAtool %s failed (code %d):\n%s" % (" ".join(args[:2]), r.returncode,
                                                                       (r.stdout + r.stderr)[-2000:]))
        return r.stdout

    def script(self, name, *args):
        return self.run_script(name, args[0], args[1], list(args[2:]), {}, _NoTools())


class _NoTools:
    def install(self):
        pass

    def uninstall(self):
        pass


def _need(ok, key):
    if not ok:
        raise Skip(key)


class Skip(Exception):
    """A step that cannot run: the note key says what is missing."""


# ---- the steps ------------------------------------------------------------------------------------------------------

def ps2map(s):
    """The whole PS2 map (models, collision, textures, IDE/IPL placements and paths) from your PS2 game, made by
    GTASAtool game build with the list option whole-map (ids translated to the PS3's numbering, GTASAtool DECISIONS
    103-108). The build starts from the game's own archives; the files it changes go into mods."""
    paths = [s.ps2_file("MODELS/GTA3.IMG"), s.ps2_file("MODELS/GTA_INT.IMG"), s.ps2_dir("DATA/MAPS"),
             s.ps2_dir("DATA/PATHS")]
    _need(s.tool and all(paths), "need_ps2")
    lst, out = os.path.join(s.work, "list.txt"), os.path.join(s.work, "out")
    open(lst, "w", encoding="utf-8").write("ps2 map | whole-map allow-resize | " + " | ".join(paths) + "\n")
    r = subprocess.run([s.tool, "game", "build", s.usrdir, lst, out], capture_output=True, text=True,
                       errors="replace", creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError("GTASAtool game build failed (code %d):\n%s" % (r.returncode, (r.stdout + r.stderr)[-2000:]))
    for line in r.stdout.splitlines():
        if "conflict" in line or "changed game file" in line or "OVER" in line:
            s.log("  " + line.strip())
    mods = os.path.join(out, "mods")
    for root, _, files in os.walk(mods):
        for f in files:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, mods).replace(os.sep, "/")
            if f != ".gtasatool-build" and not f.lower().endswith(".csv"):
                s.put(rel, full)


def prelit(s):
    """PS2 light on buildings: the PS2 vertex colours (day and night) put into the map models of gta3.img and
    gta_int.img, vertex by vertex (prelit_ps2.py). The PS2 models are converted to PC style first (GTASAtool)."""
    sources = {"gta3.img": ["MODELS/GTA3.IMG", "MODELS/GTA3_1.IMG"], "gta_int.img": ["MODELS/GTA_INT.IMG"]}
    _need(s.tool and s.ps2_file("MODELS/GTA3.IMG") and s.ps2_file("MODELS/GTA_INT.IMG"), "need_ps2")
    for name, imgs in sources.items():
        models = os.path.join(s.work, "ps2models_" + name)
        shutil.rmtree(models, ignore_errors=True)
        for rel in imgs:
            if s.ps2_file(rel):
                s.run("dff", "batch", s.ps2_file(rel), models, "--target", "pc")
        rel = "texdb/" + name
        out = os.path.join(s.work, "prelit_" + name)
        text = s.script("prelit_ps2.py", s.fetch(rel), models, out)
        s.log("  %s: %s" % (name, " / ".join(l.strip() for l in text.splitlines() if l.startswith("PS2 colours"))))
        s.put(rel, out)
        shutil.rmtree(models, ignore_errors=True)


def ps2cars(s):
    """The PS2 vehicles (every model and texture listed in the PS2 VEHICLES.IDE) imported into the game."""
    ide, img = s.ps2_file("DATA/VEHICLES.IDE"), s.ps2_file("MODELS/GTA3.IMG")
    _need(ide and img and s.tool, "need_ps2")
    names, sec = [], None
    for line in open(ide, encoding="latin1").read().splitlines():
        t = line.split("#")[0].strip()
        if t.lower() in ("cars", "end", "peds", "objs"):
            sec = t.lower()
        elif t and sec == "cars":
            f = [x.strip() for x in t.split(",")]
            names += [f[1].lower() + ".dff", f[2].lower() + ".txd"]
    names = sorted(set(names))
    src = os.path.join(s.work, "ps2cars")
    have = {l.split()[0].lower() for l in s.run("img", "list", img).splitlines() if l.strip()}
    s.run("img", "extract", img, src, *[n for n in names if n in have])
    usr = os.path.join(s.work, "usr")
    parts = ["texdb/gta3.img", "texdb/player.img"] + ["texdb/%s/%s.%s" % (d, d, e) for d in ("gta3", "cutscene")
                                                      for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")]
    for rel in parts:
        dest = os.path.join(usr, *s.game.spelling(rel).split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        s.game.fetch(rel, dest)
    before = {rel: open(os.path.join(usr, *s.game.spelling(rel).split("/")), "rb").read() for rel in parts}
    out = s.run("game", "import", usr, src, "--uv2-in-weights")
    s.log("  " + " / ".join(l.strip() for l in out.splitlines() if "replaced" in l or "added" in l)[:300])
    for rel in parts:
        now = open(os.path.join(usr, *s.game.spelling(rel).split("/")), "rb").read()
        if now != before[rel]:
            s.put(rel, data=now)


def texclash(s):
    """One picture per name in the PS3 texture databases: where PS2 TXDs hold different pictures under one name, the
    TXDs whose picture the PS3 lost get it back under a name of their own, and their models ask for that name
    (texclash.py). From the PS2 game; a PC game, when chosen, gives the HD copy of the same picture."""
    _need(s.tool and s.ps2_file("MODELS/GTA3.IMG") and s.ps2_file("MODELS/GTA_INT.IMG"), "need_ps2")
    out = os.path.join(s.work, "texclash")
    pc = [s.pc] if s.pc and all(os.path.isfile(os.path.join(s.pc, "models", n)) for n in ("gta3.img", "gta_int.img")) else []
    text = s.script("texclash.py", s.usrdir, out, s.ps2, *pc, "--gtatool", s.tool)
    s.log("  " + " / ".join(l.strip() for l in text.splitlines() if "clash" in l))
    for root, _, files in os.walk(os.path.join(out, "texdb")):
        for f in files:
            path = os.path.join(root, f)
            s.put(os.path.relpath(path, out).replace("\\", "/"), path)


def parachute(s):
    """The parachute model's skin (bone weights), lost by the mobile conversion, put back from the PS2 model
    (parachute_ps2.py): without it the canopy does not follow its animations. Then the script's Triangle, which cuts the
    parachute loose (chute_script.py; patch_ps2chute.py lets the script read the pad)."""
    ps2 = s.ps2_file("MODELS/GTA3.IMG")
    _need(ps2, "need_ps2")
    out = os.path.join(s.work, "gta3.img")
    s.log("  " + s.script("parachute_ps2.py", s.fetch("texdb/gta3.img"), out, ps2).strip())
    s.put("texdb/gta3.img", out)
    img, scm = os.path.join(s.work, "scriptps3.img"), os.path.join(s.work, "mainPS3.scm")
    s.log("  " + s.script("chute_script.py", s.fetch("data/script/scriptps3.img"), img,
                          s.fetch("data/script/mainPS3.scm"), scm).strip())
    s.put("data/script/scriptps3.img", img)
    s.put("data/script/mainPS3.scm", scm)


def loadscreens(s):
    """The PS2's 15 loading pictures (LOADSCS.TXD) as textures of the database "menu", for patch_ps2loadsc.py."""
    txd = s.ps2_file("MODELS/TXD/LOADSCS.TXD")
    _need(txd and s.tool, "need_ps2")
    want = ["loadsc%d" % i for i in range(15)]
    files = ["menu." + e for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")]
    for f in files:
        s.fetch("texdb/menu/" + f, os.path.join("menu", f))
    txt = os.path.join(s.work, "in", "menu", "menu.txt")
    present = open(txt, "rb").read().lower()
    if all(('"%s"' % n).encode() in present for n in want):
        s.log("  the loading pictures are already there")
        return
    exported, done = os.path.join(s.work, "loadscs"), os.path.join(s.work, "menu_new")
    for d in (exported, done):
        shutil.rmtree(d, ignore_errors=True)
    s.run("txd", "export", txd, exported)
    pngs = sorted(os.path.join(root, f) for root, _, fs in os.walk(exported) for f in fs if os.path.splitext(f)[0].lower() in want)
    if len(pngs) != len(want):
        raise RuntimeError("LOADSCS.TXD of your PS2 game has %d of the %d loading pictures" % (len(pngs), len(want)))
    s.run("texdb", "add", txt, done, *pngs)
    new = os.path.join(done, "menu.txt")
    _alphamode(new, want, txt)
    # as the game's own loading pictures: one size, and no transparency (a tested alpha would cut the fades at 20%)
    rows = open(new, "rb").read().split(b"\n")
    for i, row in enumerate(rows):
        if any(row.lower().startswith(('"%s"' % n).encode()) for n in want):
            rows[i] = row.replace(b" alphamode=2", b"").rstrip(b"\r") + b" mipmode=0" + (b"\r" if row.endswith(b"\r") else b"")
    open(new, "wb").write(b"\n".join(rows))
    for f in files:
        s.put("texdb/menu/" + f, os.path.join(done, f))


# the PS2 menu's pictures in the order of ps2tabs.c: file of MODELS, names, transparent
MENU_PICTURES = [
    ("FRONTEN1.TXD", "arrow radio_playback radio_krose radio_kdst radio_bounce radio_sfur radio_rls radio_radiox radio_csr "
                     "radio_kjah radio_mastersounds radio_wctr controller_ps2", True),
    ("FRONTEN2.TXD", "back2 back3 back4 back5 back6 back7 back8 map", False),
    ("FRONTEN3.TXD", "back8_top back8_right", False),
    ("PS2BTNS.TXD", "up down left right cross circle square triangle l1 l2 l3 r1 r2 r3", True)]
STEP_FILES["menutabs"] = {"ps2": ["MODELS/" + txd for txd, _, _ in MENU_PICTURES]}


def menutabs(s):
    """The PS2 menu's 37 pictures as ps2m00..ps2m36 in the database "menu", for patch_ps2tabs.py."""
    files = ["menu." + e for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")]
    for f in files:
        s.fetch("texdb/menu/" + f, os.path.join("menu", f))
    txt = os.path.join(s.work, "in", "menu", "menu.txt")
    if b'"ps2m36"' in open(txt, "rb").read().lower():
        s.log("  the menu pictures are already there")
        return
    named, done = os.path.join(s.work, "named"), os.path.join(s.work, "menu_new")
    for d in (named, done):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(named)
    want, clear = [], set()
    for txd, names, transparent in MENU_PICTURES:
        path = s.ps2_file("MODELS/" + txd)
        _need(path and s.tool, "need_ps2")
        exported = os.path.join(s.work, txd[:-4].lower())
        shutil.rmtree(exported, ignore_errors=True)
        s.run("txd", "export", path, exported)
        found = {os.path.splitext(f)[0].lower(): os.path.join(root, f) for root, _, fs in os.walk(exported) for f in fs}
        for n in names.split():
            if n not in found:
                raise RuntimeError("%s of your PS2 game has no picture %s" % (txd, n))
            new = "ps2m%02d" % len(want)
            shutil.copyfile(found[n], os.path.join(named, new + ".png"))
            want.append(new)
            if transparent and not n.startswith("radio"):
                clear.add(new)
    s.run("texdb", "add", txt, done, *[os.path.join(named, n + ".png") for n in want])
    new = os.path.join(done, "menu.txt")
    _alphamode(new, want, txt)
    rows = open(new, "rb").read().split(b"\n")
    for i, row in enumerate(rows):
        name = row[1:7].decode("latin1")
        if name in want:            # as the game's own menu pictures: one size; the transparent ones like menu_selector
            end = b"\r" if row.endswith(b"\r") else b""
            rows[i] = row.rstrip(b"\r").replace(b" alphamode=2", b"") + b" mipmode=0" + (b" alphamode=2" if name in clear else b"") + end
    open(new, "wb").write(b"\n".join(rows))
    for f in files:
        s.put("texdb/menu/" + f, os.path.join(done, f))


def ps2data(s):
    """PS2 handling, objects, population, weapons, ped decisions and particle effects (+ the texture they use)."""
    _need(s.ps2_file("DATA/HANDLING.CFG") and s.tool, "need_ps2")
    for src, rel in PS2_DATA:
        path = s.ps2_file(src)
        if not path:
            raise RuntimeError("your PS2 game has no %s" % src)
        s.put(rel, path)
    fx = s.ps2_file("MODELS/EFFECTS.TXD")
    if not fx:
        raise RuntimeError("your PS2 game has no MODELS/EFFECTS.TXD")
    txt = s.fetch("texdb/txd/txd.txt", os.path.join("txd", "txd.txt"))
    for rel in grassmods.TXD[1:]:
        s.fetch(rel, os.path.join("txd", rel.rsplit("/", 1)[1]))
    present = open(txt, "rb").read().lower()
    want = [n for n in EFFECTS_TEXTURES if ('"%s"' % n).encode() not in present]
    if not want:
        return
    exported = os.path.join(s.work, "effects")
    s.run("txd", "export", fx, exported)
    pngs = []
    for root, _, files in os.walk(exported):
        pngs += [os.path.join(root, f) for f in files if os.path.splitext(f)[0].lower() in want]
    if len(pngs) != len(want):
        raise RuntimeError("EFFECTS.TXD of your PS2 game has no " + ", ".join(want))
    done = os.path.join(s.work, "txd_new")
    s.run("texdb", "add", txt, done, *pngs)
    _alphamode(os.path.join(done, "txd.txt"), want, txt)
    for rel in grassmods.TXD:
        name = rel.rsplit("/", 1)[1]
        new = os.path.join(done, name)
        if os.path.exists(new):
            s.put(rel, new)


def _alphamode(path, names, original):
    """texdb add writes new rows with the line ends of its own; keep the game file's line ends."""
    data = open(path, "rb").read()
    if b"\r\n" not in open(original, "rb").read()[:400]:
        data = data.replace(b"\r\n", b"\n")
    open(path, "wb").write(data)


def timecyc(s):
    """The PS2 timecyc.dat (colours, light, fog and draw distances by hour and weather)."""
    path = s.ps2_file("DATA/TIMECYC.DAT")
    _need(path, "need_ps2")
    s.put("data/timecyc.dat", path)


def drawdist(s):
    """PS2 draw distances in the map .ide files, and the PS2 seabed.ipl."""
    maps = s.ps2_file("DATA/MAPS/SEABED.IDE") or s.ps2_file("DATA/MAPS/LEVELDES/SEABED.IPL")
    _need(maps, "need_ps2")
    out = os.path.join(s.work, "drawdist")
    text = s.script("ps2_drawdist.py", s.usrdir, os.path.dirname(os.path.dirname(maps)) if maps.lower().endswith(".ipl")
                    else os.path.dirname(maps), out)
    s.log("  " + text.strip().splitlines()[-1])
    for root, _, files in os.walk(out):
        for f in files:
            full = os.path.join(root, f)
            s.put(os.path.relpath(full, out).replace(os.sep, "/"), full)
    s.put("data/maps/leveldes/seabed.ipl", s.ps2_file("DATA/MAPS/LEVELDES/SEABED.IPL"))


def stream(s):
    """stream.ini: the game's own, with the PS2 post effect values (pe_...) and pe_bRadiosity 1 (PS2 bloom on)."""
    path = s.ps2_file("STREAM.INI")
    _need(path, "need_ps2")
    ps2 = {}
    for line in open(path, encoding="latin1").read().splitlines():
        f = line.split()
        if len(f) >= 2 and f[0].lower().startswith("pe_"):
            ps2[f[0].lower()] = (f[0], f[1])
    own = open(s.fetch("stream.ini"), "rb").read().decode("latin1")
    nl = "\r\n" if "\r\n" in own else "\n"
    lines, seen = own.split(nl), set()
    for i, line in enumerate(lines):
        f = line.split()
        if f and f[0].lower() in ps2 and len(f) >= 2:
            lines[i] = line[:line.rindex(f[1])] + ps2[f[0].lower()][1] + line[line.rindex(f[1]) + len(f[1]):]
            seen.add(f[0].lower())
    extra = ["%s\t%s" % ps2[k] for k in ps2 if k not in seen]
    if "pe_bradiosity" not in ps2 and "pe_bradiosity" not in seen:
        extra.append("pe_bRadiosity\t1")
    last = max(i for i, l in enumerate(lines) if l.split() and l.split()[0].lower().startswith("pe_"))
    lines[last + 1:last + 1] = extra
    s.put("stream.ini", data=nl.join(lines).encode("latin1"))


def _stock_cache(s):
    stock = s.fetch("PS3Cache.dat") if "ps3cache.dat" in s.game.names else None
    if stock is None:
        raise RuntimeError("the game folder has no PS3Cache.dat")
    own = s.game.names["ps3cache.dat"]
    with own[0].open(own[1]) as f:                   # always from the archives: never patch a patched copy again
        open(stock, "wb").write(f.read())
    return stock


def carfxcache(s):
    """PS3Cache.dat with the PS2 car shaders (patch_carfxcache.py), the PS2 fog (patch_fogcache.py) and the PS2 car
    light twins (patch_ps2carcache.py); with the building light patch also selected, its shaders too
    (patch_ps2bldcache.py, step bldcache)."""
    stock = _stock_cache(s)
    car, fog = os.path.join(s.work, "carfx.dat"), os.path.join(s.work, "carfx_fog.dat")
    s.log("  " + s.script("patch_carfxcache.py", stock, car).strip().splitlines()[-1])
    s.log("  " + s.script("patch_fogcache.py", car, fog).strip().splitlines()[-1])
    light = os.path.join(s.work, "carfx_fog_light.dat")
    s.log("  " + s.script("patch_ps2carcache.py", fog, light).strip().splitlines()[-1])
    fog = light
    if "bldcache" in s.steps:
        bld = os.path.join(s.work, "carfx_fog_bld.dat")
        s.log("  " + s.script("patch_ps2bldcache.py", fog, bld).strip().splitlines()[-1])
        fog = bld
    s.put("PS3Cache.dat", fog)


def bldcache(s):
    """PS3Cache.dat with the PS2 building light shaders (patch_ps2bldcache.py), from the game's own copy."""
    stock = _stock_cache(s)
    bld = os.path.join(s.work, "bld.dat")
    s.log("  " + s.script("patch_ps2bldcache.py", stock, bld).strip().splitlines()[-1])
    s.put("PS3Cache.dat", bld)


def uvcache(s):
    """PS3Cache.dat with texture-matrix copies of the vertex programs (patch_uvanimcache.py) for UV animations on
    buildings: added to the copy carfxcache / bldcache just wrote, else to the game's own copy."""
    if "carfxcache" in s.steps or "bldcache" in s.steps:
        src = s.game.modded("PS3Cache.dat")
        if not os.path.isfile(src):
            raise RuntimeError("no mods/PS3Cache.dat from the cache step before uvcache")
    else:
        src = _stock_cache(s)
    out = os.path.join(s.work, "uv.dat")
    s.log("  " + s.script("patch_uvanimcache.py", src, out).strip().splitlines()[-1])
    s.put("PS3Cache.dat", out)


def pedcache(s):
    """PS3Cache.dat with the PS2 ped light twins of the skinned lit programs (patch_ps2pedcache.py): added to the copy
    an earlier cache step wrote, else to the game's own copy."""
    if any(k in s.steps for k in ("carfxcache", "bldcache", "uvcache")):
        src = s.game.modded("PS3Cache.dat")
        if not os.path.isfile(src):
            raise RuntimeError("no mods/PS3Cache.dat from the cache step before pedcache")
    else:
        src = _stock_cache(s)
    out = os.path.join(s.work, "ped.dat")
    s.log("  " + s.script("patch_ps2pedcache.py", src, out).strip().splitlines()[-1])
    s.put("PS3Cache.dat", out)


def lightcache(s):
    """PS3Cache.dat: four more directional lights in the PS2 car / ped shader copies (patch_ps2lightcache.py), in the copy
    carfxcache / pedcache just wrote."""
    src = s.game.modded("PS3Cache.dat")
    if not {"carfxcache", "pedcache"} & set(s.steps) or not os.path.isfile(src):
        raise RuntimeError("the PS2 point lights need the PS2 ped light and PS2 cars patches")
    out = os.path.join(s.work, "lights.dat")
    s.log("  " + s.script("patch_ps2lightcache.py", src, out).strip().splitlines()[-1])
    s.put("PS3Cache.dat", out)


# ---- recipes: a patch's files without new code ------------------------------------------------------------------------
# "steps": ["recipe"], "folders": ["ps2", "gtatool"] and "recipe": [...] in the patch JSON. Each entry is one of
#   {"fetch": "texdb/menu/menu.txt"}                      copy a game file (mods first, then the archives) to @in/<same path>
#   {"run": ["txd", "export", "@ps2/MODELS/HUD.TXD", "@work/hud"]}     GTASAtool with these arguments
#   {"put": "texdb/menu/menu.txt", "from": "@work/new/menu.txt"}       write a file of the mods folder
#   {"put_folder": "texdb/menu", "from": "@work/new"}     every file of a folder, into that folder of mods ("" = mods itself)
# Paths: @in/ and @work/ (temporary folders), @<folder key>/ (a folder of the user, only read: @ps2/, @pc/). No other path
# is possible, and what GTASAtool writes must be in @work/.

# GTASAtool commands a recipe may run -> which of the arguments after the command (options not counted) it writes to
RECIPE_TOOL = {
    "img rebuild": 1, "img extract": 1, "img replace": 1, "img add": 1, "img remove": 1, "img create": 0,
    "dff convert": 1, "dff batch": 1, "dff rename": 1, "txd export": 1,
    "texdb export": 1, "texdb replace": 1, "texdb add": 1, "texdb delete": 1, "texdb import-txd": 2,
    "col convert": 1, "ipl convert": 1, "dat export": 1, "dat import": 2}


def _parts(path):
    """The names of a relative path with /; raises when it could leave its folder."""
    parts = path.split("/") if path else []
    if any(not re.fullmatch(r"[\w +.()=&-]+", p, re.A) or not p.strip(". ") for p in parts):
        raise RuntimeError("recipe: %r is not a path inside the folder" % path)
    return parts


def _recipe_path(s, text, write=False):
    root, _, rel = text[1:].partition("/")
    parts = _parts(rel)
    if not parts:
        raise RuntimeError("recipe: %r names no file" % text)
    if root == "work":
        return os.path.join(s.work, "files", *parts)
    if write:
        raise RuntimeError("recipe: only @work/ can be written to, not %r" % text)
    if root == "in":
        return os.path.join(s.work, "in", *parts)
    base = s.ctx.paths.get(root)
    _need(base, "need_" + root)
    found = _any_case(base, parts)
    if not found:
        raise RuntimeError("%s is not in your %s folder" % (rel, root.upper()))
    return found


def _any_case(here, parts):
    """The file or folder below here, whatever the case of its names; None if it is not there."""
    for part in parts:
        hit = [n for n in os.listdir(here) if n.lower() == part.lower()] if os.path.isdir(here) else []
        if not hit:
            return None
        here = os.path.join(here, hit[0])
    return here


def _recipe_run(s, args):
    _need(s.tool, "need_gtatool")
    command, rest = " ".join(args[:2]), args[2:]
    if command not in RECIPE_TOOL:
        raise RuntimeError("recipe: GTASAtool %s is not allowed in a recipe" % command)
    plain, out = [i for i, a in enumerate(rest) if not a.startswith("--")], []
    if len(plain) <= RECIPE_TOOL[command]:
        raise RuntimeError("recipe: %s has too few arguments" % command)
    target = plain[RECIPE_TOOL[command]]
    for i, a in enumerate(rest):
        if a.startswith("@") or i == target:
            out.append(_recipe_path(s, a, i == target))
        elif re.fullmatch(r"[\w.,=+-]+", a, re.A):
            out.append(a)
        else:
            raise RuntimeError("recipe: argument %r is not allowed" % a)
    os.makedirs(os.path.dirname(out[target]), exist_ok=True)
    s.run(*args[:2], *out)


def recipe(s):
    """The recipes of the chosen patches, in the order the patches are applied."""
    for pid, data in s.ctx.data.items():
        if "recipe" not in data.get("steps", []):
            continue
        s.log("  " + pid)
        for d in ("in", "files"):
            shutil.rmtree(os.path.join(s.work, d), ignore_errors=True)
            os.makedirs(os.path.join(s.work, d))
        for e in data["recipe"]:
            if "fetch" in e:
                s.fetch("/".join(_parts(e["fetch"])), os.path.join(*_parts(e["fetch"])))
            elif "run" in e:
                _recipe_run(s, e["run"])
            elif "put" in e:
                s.put("/".join(_parts(e["put"])), _recipe_path(s, e["from"]))
            elif "put_folder" in e:
                src = _recipe_path(s, e["from"])
                for root, _, files in os.walk(src):
                    for f in sorted(files):
                        rel = os.path.relpath(os.path.join(root, f), src).split(os.sep)
                        s.put("/".join(_parts(e["put_folder"]) + rel), os.path.join(root, f))
            else:
                raise RuntimeError("recipe of %s: unknown entry %r" % (pid, e))


def skin(s, name):
    _need(name, "need_skin")
    s.put("skin.txt", data=name.strip().encode("latin1"))


def minfo(s):
    _need(s.tool, "need_gtatool")
    out = s.run("game", "minfo", s.usrdir, "--always")
    for line in out.splitlines():
        s.log("  minfo: " + line)


def run_steps(ctx):
    """What SA_Patcher calls (STEP_API 1, steploader.py)."""
    ps2, tool = ctx.paths.get("ps2"), ctx.paths.get("gtatool")
    grass = lambda usrdir, log: grassmods.build(usrdir, ps2, tool, ctx.scripts, os.path.join(ctx.work, "grass"), log)
    return run(ctx.steps, ctx.usrdir, ps2, ctx.paths.get("pc"), tool, ctx.scripts, os.path.join(ctx.work, "steps"),
               ctx.log, ctx.run_script, ctx.skin, grass, ctx)


def run(steps, usrdir, ps2, pc, gtatool, scripts, work, log, run_script, skin_name="", grass=None, ctx=None):
    """Run the asked steps in ORDER. grass = a function(usrdir, log) for the grass step. Returns (key, args) notes."""
    notes = []
    shutil.rmtree(work, ignore_errors=True)
    for key in [k for k in ORDER if k in steps]:
        sub = os.path.join(work, key)
        os.makedirs(os.path.join(sub, "in"), exist_ok=True)
        s = Step(usrdir, ps2, pc, gtatool, scripts, sub, log, run_script)
        s.steps, s.ctx = steps, ctx
        try:
            log("%s:" % key)
            if key == "prelit" and "ps2map" in steps:
                # the PS2 map's models are the PS2's own, with their own vertex light; matching them again by place
                # gives some vertices the colour of another PS2 vertex at the same spot (7,195 models changed)
                notes.append(("step_prelit_in_map", (key,)))
                log("  the PS2 map already has the PS2 light")
                continue
            if key == "bldcache" and "carfxcache" in steps:
                notes.append(("step_done", (key,)))
                log("  made with carfxcache")
                continue
            if key == "grass":
                s.close()
                _need(ps2 and gtatool, "need_ps2")
                grass(usrdir, log)
            elif key == "skin":
                skin(s, (getattr(ctx, "options", None) or {}).get("skin", {}).get("model") or skin_name)
            else:
                globals()[key](s)
            notes.append(("step_done", (key,)))
        except Skip as e:
            notes.append(("step_" + str(e), (key,)))
            log("  skipped: " + str(e))
        finally:
            s.close()
    shutil.rmtree(work, ignore_errors=True)
    return notes
