"""Game folder steps after the EBOOT: the files the patches need in USRDIR/mods, made from the user's own PS3, PS2 and
PC games (nothing from the games is shipped). Each step reads a game file from mods/ first, then from the archives,
and writes it at USRDIR/mods/<path as spelled in the archive>; an existing mods file is kept once as .bak.

This file goes to the users with the patches (patches/steps, listed with its SHA-1 in the manifest): a new step type needs
no new SA_Patcher.exe. What the program gives it is STEP_API, described in steploader.py; use only that, the modules in
steploader.STDLIB and other files of this folder.
A new step: a function step(s) here (the Step object: files, tools, scripts), its name in ORDER and STEP_NEEDS, its texts
in TEXTS, and "steps": ["name"] in the patch JSON. When fetching, GTASAtool and putting are enough: a recipe, no code.

prelit uses the PS2 models (no PC game needed). ps2songs runs right after ps2sounds.
Order (each one reads what the steps before it wrote): ps2map -> prelit -> ps2cars -> texclash -> parachute -> gym -> loadscreens
-> menutabs -> grass -> ps2data -> timecyc -> drawdist -> stream -> carfxcache -> bldcache -> uvcache -> pedcache -> lightcache
-> ps2sounds -> recipe -> skin -> minfo."""
import filecmp, math, os, re, shutil, struct, subprocess, zipfile, zlib

import grassmods
import loadmods
import soundmods

STEP_API = 1             # raise only when this file uses something an older program does not have (steploader.API)
MIN_APP = "3.12.0"       # oldest program for the patch set. 3.11.0 uses its own copy of the steps: 3.12.0 here when an
                         # EXISTING step changes in a way the patches need (anything new does it by itself: engine.min_app)
TEXTS = {                # screen texts of new steps: "step_need_x": ("%s: skipped, ...", "%s: não feito, ...")
    "step_need_space": ("%s: skipped, it needs 4 GB of free disk space.", "%s: não feito, precisa de 4 GB livres no disco."),
    "step_need_net": ("%s: skipped, Windows' .NET Framework 4 is missing.", "%s: não feito, falta o .NET Framework 4 do Windows."),
    "step_need_mp3": ("%s: skipped, this Windows has no MP3 encoder (install its Media Feature Pack).",
                      "%s: não feito, este Windows não tem o codificador de MP3 (instale o Media Feature Pack dele)."),
}
NOWIN = grassmods.NOWIN
ORDER = ["ps2map", "prelit", "ps2cars", "texclash", "parachute", "gym", "dance", "loadscreens", "menutabs", "grass", "ps2data", "timecyc", "drawdist", "stream", "carfxcache", "bldcache", "uvcache", "pedcache", "lightcache", "ps2sounds", "ps2songs", "recipe", "skin", "minfo"]

# The folders / files each step needs (the _need calls below and run()): "ps2" = PS2 game folder, "pc" = PC game folder,
# "gtatool" = GTASAtool.exe, or a folder of patches/layout.json. A patch needs the union of the needs of its steps and of its
# own "folders" (engine.Patch.folder_needs); a recipe's are there.
STEP_NEEDS = {
    "ps2map": {"ps2", "gtatool"}, "prelit": {"ps2", "gtatool"}, "ps2cars": {"ps2", "gtatool"},
    "texclash": {"ps2", "gtatool"}, "parachute": {"ps2"}, "gym": {"ps2"}, "dance": {"ps2", "gtatool"}, "loadscreens": {"ps2", "gtatool"},
    "menutabs": {"ps2", "gtatool"}, "grass": {"ps2", "gtatool"}, "ps2data": {"ps2", "gtatool"},
    "timecyc": {"ps2"}, "drawdist": {"ps2"}, "stream": {"ps2"}, "carfxcache": set(), "bldcache": set(), "uvcache": set(), "pedcache": set(), "lightcache": set(), "ps2sounds": {"ps2"}, "ps2songs": {"ps2"}, "recipe": set(), "skin": set(), "minfo": {"gtatool"},
}

# What the steps read from those folders, for the info buttons of the window: step -> folder -> files. A folder that is here but not
# in STEP_NEEDS is optional (the step also works without it). STEP_WHY: what the optional one is for (English, Portuguese).
_MAPS = ["MODELS/GTA3.IMG", "MODELS/GTA_INT.IMG"]
STEP_FILES = {
    "ps2map": {"ps2": _MAPS + ["DATA/MAPS", "DATA/PATHS"]},
    "prelit": {"ps2": _MAPS + ["MODELS/GTA3_1.IMG"]},
    "ps2cars": {"ps2": ["DATA/VEHICLES.IDE", "MODELS/GTA3.IMG"]},
    "texclash": {"ps2": _MAPS, "pc": ["models/gta3.img", "models/gta_int.img"]},
    "parachute": {"ps2": ["MODELS/GTA3.IMG"]}, "gym": {"ps2": ["TEXT/AMERICAN.GXT"]}, "dance": {"ps2": ["DATA/SCRIPT/MAIN.SCM", "MODELS/TXD/LD_BEAT.TXD", "MODELS/TXD/LD_TATT.TXD", "TEXT/AMERICAN.GXT"]},
    "loadscreens": {"ps2": ["MODELS/TXD/LOADSCS.TXD"], "pc": ["models/txd/LOADSCS.txd"]},
    "grass": {"ps2": ["DATA/PLANTS.DAT", "MODELS/PARTICLE.TXD", "MODELS/GRASS"]},
    "timecyc": {"ps2": ["DATA/TIMECYC.DAT"]},
    "drawdist": {"ps2": ["DATA/MAPS"]},
    "stream": {"ps2": ["STREAM.INI"]},
    "ps2sounds": {"ps2": ["AUDIO/CONFIG", "AUDIO/SFX", "AUDIO/STREAMS"]},
    "ps2songs": {"ps2": ["AUDIO/CONFIG", "AUDIO/STREAMS"]},
}
STEP_WHY = {"texclash": {"pc": ("sharper copies of the same pictures; without it they come from the PS2 game",
                                "cópias mais nítidas das mesmas imagens; sem ela, elas vêm do jogo de PS2")},
            "loadscreens": {"pc": ("a larger title picture; without it, it comes from the PS2 game",
                                   "uma tela de título maior; sem ela, vem do jogo de PS2")}}

# PS2 game files copied as they are (PS2 path, game path)
PS2_DATA = [("DATA/HANDLING.CFG", "data/handling.cfg"), ("DATA/OBJECT.DAT", "data/object.dat"),
            ("DATA/POPCYCLE.DAT", "data/popcycle.dat"), ("DATA/WEAPON.DAT", "data/weapon.dat"),
            ("DATA/DECISION/ALLOWED/R_NORM.PED", "data/Decision/Allowed/R_Norm.ped"),
            ("DATA/DECISION/ALLOWED/R_TOUGH.PED", "data/Decision/Allowed/R_Tough.ped"),
            ("MODELS/EFFECTS.FXP", "models/effects.fxp")]
STEP_FILES["ps2data"] = {"ps2": [a for a, _ in PS2_DATA] + ["MODELS/EFFECTS.TXD"]}
EFFECTS_TEXTURES = ["gameleaf3_64"]          # used by the PS2 effects.fxp, missing from the PS3 txd database


_COMMANDS = {}                               # GTASAtool.exe -> its commands, from its own usage text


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
        return self._file(self.ps2, rel)

    def pc_file(self, rel):
        """The PC game's file, the same way; None without a PC game."""
        return self._file(self.pc, rel)

    def _file(self, here, rel):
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

    def put(self, rel, src=None, data=None, move=False):
        """Write a mods file (from a file or bytes). Unchanged files are left alone. Returns True if written.
        move: src is a file of the work folder nothing reads again; it is moved, not copied (the archives are 280 MB)."""
        target = self.game.modded(rel)
        if os.path.isfile(target):
            size = len(data) if data is not None else os.path.getsize(src)
            if os.path.getsize(target) == size and (open(target, "rb").read() == data if data is not None else
                                                    filecmp.cmp(src, target, shallow=False)):
                return False
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.exists(target) and not os.path.exists(target + ".bak"):
            os.replace(target, target + ".bak")
        if data is not None:
            open(target, "wb").write(data)
        elif move:
            if os.path.exists(target):
                os.remove(target)
            shutil.move(src, target)                     # to another drive: a copy
        else:
            shutil.copyfile(src, target)
        self.log("  wrote mods/" + self.game.spelling(rel))
        return True

    def run(self, *args):
        r = subprocess.run([self.tool] + list(args), capture_output=True, text=True, errors="replace", creationflags=NOWIN)
        if r.returncode not in (0, 1):
            raise RuntimeError("GTASAtool %s failed (code %d):\n%s" % (" ".join(args[:2]), r.returncode,
                                                                       (r.stdout + r.stderr)[-2000:]))
        return r.stdout

    def can(self, command):
        """Does this GTASAtool know the command ("img prelit")? The user may have an older one."""
        if self.tool not in _COMMANDS:
            r = subprocess.run([self.tool], capture_output=True, text=True, errors="replace", creationflags=NOWIN)
            _COMMANDS[self.tool] = {" ".join(l.split()[:2]) for l in r.stdout.splitlines()}
        return command in _COMMANDS[self.tool]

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
                s.put(rel, full, move=True)


def prelit(s):
    """PS2 light on buildings: the PS2 vertex colours (day and night) put into the map models of gta3.img and
    gta_int.img, corner by corner (GTASAtool img prelit; before 1.4.1 it mixed up corners where two surfaces meet)."""
    sources = {"gta3.img": ["MODELS/GTA3.IMG", "MODELS/GTA3_1.IMG"], "gta_int.img": ["MODELS/GTA_INT.IMG"]}
    _need(s.tool and s.ps2_file("MODELS/GTA3.IMG") and s.ps2_file("MODELS/GTA_INT.IMG"), "need_ps2")
    for name, imgs in sources.items():
        rel, out = "texdb/" + name, os.path.join(s.work, "prelit_" + name)
        text = s.run("img", "prelit", s.fetch(rel), out, *[p for p in map(s.ps2_file, imgs) if p])
        s.log("  %s: %s" % (name, " / ".join(l.strip() for l in text.splitlines() if l.startswith("PS2 colours"))))
        s.put(rel, out, move=True)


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
    have = set(grassmods._entries(img))
    s.run("img", "extract", img, src, *[n for n in names if n in have])
    usr = os.path.join(s.work, "usr")
    parts = ["texdb/gta3.img", "texdb/player.img"] + ["texdb/%s/%s.%s" % (d, d, e) for d in ("gta3", "cutscene")
                                                      for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")]
    for rel in parts:
        dest = os.path.join(usr, *s.game.spelling(rel).split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        s.game.fetch(rel, dest)
    out = s.run("game", "import", usr, src, "--uv2-in-weights")
    s.log("  " + " / ".join(l.strip() for l in out.splitlines() if "replaced" in l or "added" in l)[:300])
    for rel in parts:                                    # GTASAtool keeps a .bak of every file it writes
        now = os.path.join(usr, *s.game.spelling(rel).split("/"))
        if os.path.exists(now + ".bak") and not filecmp.cmp(now, now + ".bak", shallow=False):
            s.put(rel, now, move=True)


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
            s.put(os.path.relpath(path, out).replace("\\", "/"), path, move=True)


def _stock_entry(s, img, name):
    """[path] of one file of a .img as the game's own archives have it, mods left out; [] when they have no such file."""
    if img not in s.game.names:
        return []
    z, n = s.game.names[img]
    with z.open(n) as f:
        count = struct.unpack("<4sI", f.read(8))[1]
        table = f.read(32 * count)
        for i in range(count):
            at, size, _ = struct.unpack_from("<IHH", table, 32 * i)
            if table[32 * i + 8:32 * i + 32].split(b"\0")[0].decode("latin1").lower() == name:
                f.seek(at * 2048)
                path = os.path.join(s.work, "stock_" + name)
                open(path, "wb").write(f.read(size * 2048))
                return [path]
    return []


def parachute(s):
    """The parachute model's skin (bone weights), lost by the mobile conversion, put back from the PS2 model
    (parachute_ps2.py): without it the canopy does not follow its animations. Then the script's Triangle, which cuts the
    parachute loose (chute_script.py; patch_ps2chute.py lets the script read the pad)."""
    ps2 = s.ps2_file("MODELS/GTA3.IMG")
    _need(ps2, "need_ps2")
    out = os.path.join(s.work, "gta3.img")
    own = _stock_entry(s, "texdb/gta3.img", "parachute.dff")     # the PS2 map puts a converted model in mods
    s.log("  " + s.script("parachute_ps2.py", s.fetch("texdb/gta3.img"), out, ps2, *own).strip().replace("\n", " / "))
    s.put("texdb/gta3.img", out, move=True)
    img, scm = os.path.join(s.work, "scriptps3.img"), os.path.join(s.work, "mainPS3.scm")
    s.log("  " + s.script("chute_script.py", s.fetch("data/script/scriptps3.img"), img,
                          s.fetch("data/script/mainPS3.scm"), scm).strip())
    s.put("data/script/scriptps3.img", img)
    s.put("data/script/mainPS3.scm", scm)


def gym(s):
    """The gym's four scripts with the PS2's effort, and the PS2's two help texts for the weights (gym_scripts.py). Runs after
    parachute: both change the script archive, and patch_ps2chute.py is what lets a script read the pad."""
    words = s.ps2_file("TEXT/AMERICAN.GXT")
    _need(words, "need_ps2")
    img, scm, gxt = (os.path.join(s.work, n) for n in ("gym.img", "gym.scm", "gym.gxt"))
    s.log("  " + s.script("gym_scripts.py", s.fetch("data/script/scriptps3.img", "gym_in.img"), img,
                          s.fetch("data/script/mainPS3.scm", "gym_in.scm"), scm).strip().replace("\n", " / "))
    s.put("data/script/scriptps3.img", img)
    s.put("data/script/mainPS3.scm", scm)
    s.log("  " + s.script("gym_scripts.py", s.fetch("Text/PS3/american.gxt"), gxt, "--text", words).strip().replace("\n", " / "))
    s.put("Text/PS3/american.gxt", gxt)


# the PS2's ring and arrows of the beat bar (4 times as large) under the names that dance_script.py (PICTURES) asks for
BEAT_PICTURES = {"cring": "2ring", "up": "2u", "down": "2dwn", "left": "2lft", "right": "2rght", "upr": "2ur", "upl": "2ul",
                 "downr": "2dwnr", "downl": "2dwnl"}
# and its buttons, from the PS3's own sheet of them (database "mobile", 512x512): the place of each in cells of 64
BETTING_PICTURES = {"backbet": "2backb", "butna": "2buta", "butnao": "2butao", "butnb": "2butb", "butnbo": "2butbo", "butnc": "2butc",
                    "ric1": "2ric1", "ric2": "2ric2", "ric3": "2ric3", "ric4": "2ric4", "ric5": "2ric5"}   # ps2missions.py, PICTURES
SCHOOL_PICTURES = {"bronze": "2bronz", "silver": "2silvr", "gold": "2gold", "brfly": "2brfly", "silfly": "2silfl", "golfly": "2golfl",
                   "naward": "2nawar", "nawtxt": "2nawtx", "ribb": "2ribb", "tvbase": "2tvbas"}
# the arrows inside texts, 4 times as large (patch_ps2menus.py, font_button)
TEXT_ARROWS = {"up": "2btnu", "down": "2btnd", "left": "2btnl", "right": "2btnr"}
BEAT_BUTTONS = {"2cros": 0, "2circl": 1, "2squar": 2, "2trian": 3}


def dance(s):
    """The PS2's beat bar in the dance and lowrider games (dance_script.py): its script, ring and arrows, the pad's buttons and
    the texts for leaving; the shops' help texts, which the PS3 loses after a choice (shop_scripts.py); the arcade games' screens; the
    PS2's own dance, lowriders' contest, horse betting shop, video poker and schools (ps2missions.py)."""
    ps2, small, words, txd, bets = (s.ps2_file(n) for n in ("DATA/SCRIPT/MAIN.SCM", "DATA/SCRIPT/SCRIPT.IMG", "TEXT/AMERICAN.GXT",
                                                            "MODELS/TXD/LD_BEAT.TXD", "MODELS/TXD/LD_OTB2.TXD"))
    medals, buttons = s.ps2_file("MODELS/TXD/LD_DRV.TXD"), s.ps2_file("MODELS/PS2BTNS.TXD")
    _need(ps2 and small and words and txd and bets and medals and buttons and s.tool, "need_ps2")
    img, scm, gxt = (os.path.join(s.work, n) for n in ("dance.img", "dance.scm", "dance.gxt"))
    say = lambda t: s.log("  " + t.strip().replace("\n", " / "))
    say(s.script("shop_scripts.py", s.fetch("data/script/scriptps3.img", "dance_in.img"), img + "1",
                 s.fetch("data/script/mainPS3.scm", "dance_in.scm"), scm + "1"))
    say(s.script("arcade_scripts.py", scm + "1", scm + "2"))
    say(s.script("dance_script.py", img + "1", img + "3", scm + "2", scm + "3", ps2))
    say(s.script("ps2missions.py", img + "3", img, scm + "3", scm, ps2, small))
    say(s.script("ps2missions.py", s.fetch("Text/PS3/american.gxt"), gxt, "--text", words))
    txt = s.fetch("texdb/txd/txd.txt", os.path.join("txd", "txd.txt"))
    for rel in grassmods.TXD[1:]:
        s.fetch(rel, os.path.join("txd", rel.rsplit("/", 1)[1]))
    have, todo = _picture_sizes(txt), {}
    named = os.path.join(s.work, "beat")
    shutil.rmtree(named, ignore_errors=True)
    os.makedirs(named)
    at = lambda n: os.path.join(named, n + ".png")
    for source, pictures in ((txd, BEAT_PICTURES), (buttons, TEXT_ARROWS)):
        found = _exported(s, source) if any(n not in have for n in pictures.values()) else {}
        for old, new in pictures.items():
            if new not in have:
                todo[new] = "add"
                shutil.copyfile(found[old], at(new))
                _enlarge(at(new), 4)
                _steeper(at(new), (3,))
    for source, pictures in ((bets, BETTING_PICTURES), (medals, SCHOOL_PICTURES)):
        found = _exported(s, source) if any(n not in have for n in pictures.values()) else {}
        for old, new in pictures.items():
            if new not in have:
                todo[new] = "add"
                shutil.copyfile(found[old], at(new))
                k = 256 // max(_png(at(new))[:2])
                if k > 1:
                    _enlarge(at(new), k)
    if any(n not in have for n in BEAT_BUTTONS):
        for e in ("ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc", "txt"):
            sheet = s.fetch("texdb/mobile/mobile." + e, os.path.join("mobile", "mobile." + e))
        s.run("texdb", "export", sheet, os.path.join(s.work, "buttons"), "ButtonsPS3", "--platform", "ps3")
        w, h, px = _png(os.path.join(s.work, "buttons", "ButtonsPS3.png"))
        if (w, h) != (512, 512):
            raise RuntimeError("ButtonsPS3 is not the game's own picture")
        for n, i in BEAT_BUTTONS.items():
            todo[n] = "add"
            _write_png(at(n), 64, 64, b"".join(bytes(px[(y * w + i * 64) * 4:(y * w + i * 64 + 64) * 4]) for y in range(64, 128)))
    if "tvcorn4" not in have:       # the arcade games' dark television corners, which the PS2 draws four times: one picture
        s.run("texdb", "export", txt, named, "tvcorn", "--platform", "ps3")
        w, h, px = _png(at("tvcorn"))
        rows = [bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h)]
        rows = [r + b"".join(r[x * 4:x * 4 + 4] for x in reversed(range(w))) for r in rows]
        _write_png(at("tvcorn4"), 2 * w, 2 * h, b"".join(rows + rows[::-1]))
        todo["tvcorn4"] = "add"
    tattoos = s.ps2_file("MODELS/TXD/LD_TATT.TXD")
    for n, p in (_exported(s, tattoos) if tattoos else {}).items():    # the tattoo shop's pictures: 64x64 in every version
        if have.get(n) == (64, 64):
            todo[n] = "replace"
            shutil.copyfile(p, at(n))
            _enlarge(at(n), 4)
            _steeper(at(n), (0, 1, 2))
    if todo:
        first, files = txt, [r.rsplit("/", 1)[1] for r in grassmods.TXD]
        for step in ("replace", "add"):
            pngs = [at(n) for n in sorted(todo) if todo[n] == step]
            if pngs:
                done = os.path.join(s.work, "txd_" + step)
                shutil.rmtree(done, ignore_errors=True)
                s.run("texdb", step, txt, done, *pngs)
                for f in files:             # "replace" may write only what changed
                    if not os.path.exists(os.path.join(done, f)):
                        shutil.copyfile(os.path.join(os.path.dirname(txt), f), os.path.join(done, f))
                txt = os.path.join(done, "txd.txt")
        _alphamode(txt, [n for n in todo if todo[n] == "add"], first)
        for rel in grassmods.TXD:
            s.put(rel, os.path.join(os.path.dirname(txt), rel.rsplit("/", 1)[1]))
    s.put("data/script/scriptps3.img", img)
    s.put("data/script/mainPS3.scm", scm)
    s.put("Text/PS3/american.gxt", gxt)


def _png(path):
    """(width, height, RGBA) of an 8 bit PNG as GTASAtool writes it (RGB or RGBA)."""
    d = open(path, "rb").read()
    w, h, bits, kind, _, _, lace = struct.unpack(">IIBBBBB", d[16:29])
    if bits != 8 or kind not in (2, 6) or lace:
        raise RuntimeError("unexpected PNG: %s" % path)
    n, at, z = 3 if kind == 2 else 4, 8, b""
    while at < len(d):
        size, tag = struct.unpack(">I4s", d[at:at + 8])
        z += d[at + 8:at + 8 + size] if tag == b"IDAT" else b""
        at += 12 + size
    raw, out, up = zlib.decompress(z), bytearray(), bytearray(w * n)
    for y in range(h):
        f, row = raw[y * (w * n + 1)], bytearray(raw[y * (w * n + 1) + 1:(y + 1) * (w * n + 1)])
        for i in range(w * n if f else 0):
            l, u, c = row[i - n] if i >= n else 0, up[i], up[i - n] if i >= n else 0
            if f == 4:
                pl, pu, pc = abs(u - c), abs(l - c), abs(l + u - 2 * c)
                add = l if pl <= pu and pl <= pc else u if pu <= pc else c
            else:
                add = (l, u, l + u >> 1)[f - 1]
            row[i] = row[i] + add & 255
        out += row
        up = row
    if n == 3:
        rgba = bytearray(b"\xff") * (w * h * 4)
        for i in range(3):
            rgba[i::4] = out[i::3]
        out = rgba
    return w, h, out


def _write_png(path, w, h, rgba):
    part = lambda tag, d: struct.pack(">I", len(d)) + tag + d + struct.pack(">I", zlib.crc32(tag + d))
    raw = b"".join(b"\0" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
                part(b"IDAT", zlib.compress(raw, 6)) + part(b"IEND", b""))


def _enlarge(path, k):
    """The picture k times as large (Mitchell-Netravali), for the PS2 pictures that no other version has larger."""
    def weight(x):
        x = abs(x)
        return (7 * x ** 3 - 12 * x * x + 16 / 3) / 6 if x < 1 else (-7 / 3 * x ** 3 + 12 * x * x - 20 * x + 32 / 3) / 6 if x < 2 else 0.0

    def lines(rows):            # each row a list of numbers; k times as many rows
        n, out = len(rows), []
        for i in range(n * k):
            x = (i + .5) / k - .5
            f = math.floor(x)
            four = [rows[min(max(f + j, 0), n - 1)] for j in range(-1, 3)]
            wa, wb, wc, wd = (weight(x - f - j) for j in range(-1, 3))
            out.append([wa * p + wb * q + wc * u + wd * v for p, q, u, v in zip(*four)])
        return out
    w, h, px = _png(path)
    new = bytearray(w * h * k * k * 4)
    for c in range(4):
        plane = lines([list(px[y * w * 4 + c:(y + 1) * w * 4:4]) for y in range(h)])
        plane = zip(*lines([list(col) for col in zip(*plane)]))
        new[c::4] = bytes(min(max(int(v + .5), 0), 255) for row in plane for v in row)
    _write_png(path, w * k, h * k, new)


def _steeper(path, channels):
    """An enlarged picture's edges as steep as those of a picture drawn that large (twice the contrast round the middle)"""
    w, h, px = _png(path)
    curve = bytes(min(max(2 * v - 127, 0), 255) for v in range(256))
    new = bytearray(px)
    for c in channels:
        new[c::4] = bytes(new[c::4]).translate(curve)
    _write_png(path, w, h, new)


def _exported(s, path):
    """{name in small letters: PNG} of a TXD"""
    out = os.path.join(s.work, "txd_%08x" % zlib.crc32(path.lower().encode()))
    shutil.rmtree(out, ignore_errors=True)
    s.run("txd", "export", path, out)
    return {os.path.splitext(f)[0].lower(): os.path.join(root, f) for root, _, fs in os.walk(out) for f in fs}


def _picture_sizes(txt):
    """{name in small letters: (width, height)} of a texture database"""
    return {m[1].decode().lower(): (int(m[2]), int(m[3])) for m in
            re.finditer(rb'^"([^"]+)" width=(\d+) height=(\d+)', open(txt, "rb").read(), re.M)}


def _menu_pictures(s, pictures, clear=()):
    """Put pictures {name: PNG} into the database "menu", new ones or in the place of those that are there."""
    files = ["menu." + e for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")]
    for f in files:
        s.fetch("texdb/menu/" + f, os.path.join("menu", f))
    txt = first = os.path.join(s.work, "in", "menu", "menu.txt")
    size = _picture_sizes(txt)
    area = lambda p: math.prod(struct.unpack(">II", open(p, "rb").read(24)[16:]))
    todo = {n: p for n, p in pictures.items() if math.prod(size.get(n, (0, 0))) < area(p)}   # a larger one stays
    if not todo:
        s.log("  the pictures are already there")
        return
    named = os.path.join(s.work, "named")
    shutil.rmtree(named, ignore_errors=True)
    os.makedirs(named)
    for step in ("replace", "add"):
        pngs = []
        for n, p in sorted(todo.items()):
            if (n in size) == (step == "replace"):
                pngs.append(os.path.join(named, n + ".png"))
                shutil.copyfile(p, pngs[-1])
        if pngs:
            done = os.path.join(s.work, "menu_" + step)
            shutil.rmtree(done, ignore_errors=True)
            s.run("texdb", step, txt, done, *pngs)
            txt = os.path.join(done, "menu.txt")
            for f in files:             # "replace" may write only what changed
                if not os.path.exists(os.path.join(done, f)):
                    shutil.copyfile(os.path.join(os.path.dirname(first), f), os.path.join(done, f))
    _alphamode(txt, todo, first)
    rows = open(txt, "rb").read().split(b"\n")
    for i, row in enumerate(rows):
        name = row[1:].split(b'"')[0].decode("latin1").lower()
        if name in todo:            # as the game's own menu pictures: one size; the transparent ones like menu_selector
            end = b"\r" if row.endswith(b"\r") else b""
            row = row.rstrip(b"\r").replace(b" alphamode=2", b"").replace(b" mipmode=0", b"")
            rows[i] = row + b" mipmode=0" + (b" alphamode=2" if name in clear else b"") + end
    open(txt, "wb").write(b"\n".join(rows))
    for f in files:
        s.put("texdb/menu/" + f, os.path.join(os.path.dirname(txt), f))


def _resample(plane, size, scale, middle):
    """The rows of plane (lists of floats), made larger with a Lanczos filter (3 lobes): size new rows, the middle one
    at the old row `middle`; rows outside the old ones are 0."""
    sinc = lambda x: 1.0 if not x else math.sin(math.pi * x) / (math.pi * x)
    new = []
    for i in range(size):
        x = (i + .5 - size / 2) / scale + middle - .5
        if not -.5 <= x < len(plane) - .5:
            new.append([0.0] * len(plane[0]))
            continue
        at = [j for j in range(math.floor(x) - 2, math.floor(x) + 4) if 0 <= j < len(plane)]
        k = [sinc(x - j) * sinc((x - j) / 3) if abs(x - j) < 3 else 0.0 for j in at]
        total = sum(k)
        k = [q / total for q in k]
        new.append([sum(map(float.__mul__, k, c)) for c in zip(*(plane[j] for j in at))])
    return new


def _title(path, out):
    """The title picture of the PS2 (512x512, shown 4:3) as 1280x720, not stretched: what is drawn on its black ground
    (x 43..455, y 22..480), 684 of the 720 lines high."""
    turned = lambda plane: [list(c) for c in zip(*plane)]
    w, h, px = _png(path)
    if (w, h) != (512, 512):
        raise RuntimeError("the title picture of your PS2 game is not 512x512")
    new = bytearray(b"\xff") * (1280 * 720 * 4)
    for c in range(3):
        old = [[float(v) for v in px[y * w * 4 + c:(y + 1) * w * 4:4]] for y in range(h)]
        plane = turned(_resample(turned(_resample(old, 720, 684 / 458, 251)), 1280, 684 / 458 * 4 / 3, 249))
        new[c::4] = bytes(min(max(int(v + .5), 0), 255) for row in plane for v in row)
    _write_png(out, 1280, 720, new)


def loadscreens(s):
    """The PS2's title and 13 of its 14 loading pictures, wide and in 1920x1080 (loadmods.py), as "loadsc0" (the title) ..
    "loadsc14" in the database "menu", for patch_ps2loadsc.py."""
    txd = s.ps2_file("MODELS/TXD/LOADSCS.TXD")
    _need(txd and s.tool, "need_ps2")
    _need(loadmods.compiler(), "step_need_net")
    menu = s.fetch("texdb/menu/menu.txt", os.path.join("menu", "menu.txt"))
    size, names = _picture_sizes(menu), ["loadsc%d" % n for n in loadmods.NUMBERS]
    pc = s.pc_file("models/txd/LOADSCS.txd")
    title = _exported(s, pc).get("title_pc_us") if pc else None
    there = lambda n, w, h: math.prod(size.get(n, (0, 0))) >= w * h
    if all(there(n, 1920, 1080) for n in names) and there("loadsc0", *((1792, 1008) if title else (1280, 720))):
        s.log("  the pictures are already there")
        return
    found = _exported(s, txd)
    for name in ["loadsc0"] + names:
        if name not in found:
            raise RuntimeError("LOADSCS.TXD of your PS2 game has no " + name)
    for e in ("ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc"):
        s.fetch("texdb/menu/menu." + e, os.path.join("menu", "menu." + e))
    larger = os.path.join(s.work, "mobilesc")
    shutil.rmtree(larger, ignore_errors=True)
    s.run("texdb", "export", menu, larger, *loadmods.LARGER)
    pictures = loadmods.make(s.work, found, {n: os.path.join(larger, n + ".png") for n in loadmods.LARGER}, title)
    if not title:
        pictures["loadsc0"] = os.path.join(s.work, "loadsc0_wide.png")
        _title(found["loadsc0"], pictures["loadsc0"])
    _menu_pictures(s, pictures)


# the PS2 menu's pictures in the order of ps2tabs.c: file of MODELS, names, transparent
MENU_PICTURES = [
    ("FRONTEN1.TXD", "arrow radio_playback radio_krose radio_kdst radio_bounce radio_sfur radio_rls radio_radiox radio_csr "
                     "radio_kjah radio_mastersounds radio_wctr controller_ps2", True),
    ("FRONTEN2.TXD", "back2 back3 back4 back5 back6 back7 back8 map", False),
    ("FRONTEN3.TXD", "back8_top back8_right", False),
    ("PS2BTNS.TXD", "up down left right cross circle square triangle l1 l2 l3 r1 r2 r3", True)]
# the PC game's back7 is another picture and its back8 has another shape: those, and the pad, are the PS2's, enlarged
MENU_PS2_ONLY = {"back7": 4, "back8": 4, "controller_ps2": 2}


STEP_FILES["menutabs"] = {"ps2": ["MODELS/" + txd for txd, _, _ in MENU_PICTURES], "pc": ["models/fronten1.txd", "models/fronten2.txd"]}
STEP_WHY["menutabs"] = {"pc": ("larger copies of the same pictures; without it they come from the PS2 game",
                               "cópias maiores das mesmas imagens; sem ela, elas vêm do jogo de PS2")}


def menutabs(s):
    """The PS2 menu's 37 pictures as ps2m00..ps2m36 in the database "menu", for patch_ps2tabs.py; where the PC game has the
    same picture larger (2 to 4 times) and its folder is set, that one."""
    want, clear = {}, set()
    for txd, names, transparent in MENU_PICTURES:
        path, pc = s.ps2_file("MODELS/" + txd), s.pc_file("models/" + txd)
        _need(path and s.tool, "need_ps2")
        found, large = _exported(s, path), _exported(s, pc) if pc else {}
        for n in names.split():
            if n not in found:
                raise RuntimeError("%s of your PS2 game has no picture %s" % (txd, n))
            new = "ps2m%02d" % len(want)
            if n in MENU_PS2_ONLY:
                _enlarge(found[n], MENU_PS2_ONLY[n])
            want[new] = found[n] if n in MENU_PS2_ONLY else large.get(n, found[n])
            if transparent and not n.startswith("radio"):
                clear.add(new)
    _menu_pictures(s, want, clear)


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
    s.put("PS3Cache.dat", fog, move=True)


def bldcache(s):
    """PS3Cache.dat with the PS2 building light shaders (patch_ps2bldcache.py), from the game's own copy."""
    stock = _stock_cache(s)
    bld = os.path.join(s.work, "bld.dat")
    s.log("  " + s.script("patch_ps2bldcache.py", stock, bld).strip().splitlines()[-1])
    s.put("PS3Cache.dat", bld, move=True)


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
    s.put("PS3Cache.dat", out, move=True)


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
    s.put("PS3Cache.dat", out, move=True)


def lightcache(s):
    """PS3Cache.dat: four more directional lights in the PS2 car / ped shader copies (patch_ps2lightcache.py), in the copy
    carfxcache / pedcache just wrote."""
    src = s.game.modded("PS3Cache.dat")
    if not {"carfxcache", "pedcache"} & set(s.steps) or not os.path.isfile(src):
        raise RuntimeError("the PS2 point lights need the PS2 ped light and PS2 cars patches")
    out = os.path.join(s.work, "lights.dat")
    s.log("  " + s.script("patch_ps2lightcache.py", src, out).strip().splitlines()[-1])
    s.put("PS3Cache.dat", out, move=True)


# ---- recipes: a patch's files without new code ------------------------------------------------------------------------
# "steps": ["recipe"], "folders": ["ps2", "gtatool"] and "recipe": [...] in the patch JSON. Each entry is one of
#   {"fetch": "texdb/menu/menu.txt"}                      copy a game file (mods first, then the archives) to @in/<same path>
#   {"run": ["txd", "export", "@ps2/MODELS/HUD.TXD", "@work/hud"]}     GTASAtool with these arguments
#   {"put": "texdb/menu/menu.txt", "from": "@work/new/menu.txt"}       write a file of the mods folder
#   {"put_folder": "texdb/menu", "from": "@work/new"}     every file of a folder, into that folder of mods ("" = mods itself)
# Paths: @in/ and @work/ (temporary folders), @<folder key>/ (a folder of the user, only read: @ps2/, @pc/). No other path
# is possible, and what GTASAtool writes must be in @work/.

# GTASAtool commands a recipe may run -> which of the arguments after the command (options not counted) it writes to
def ps2sounds(s):
    """The PS2's effects, speech, cutscenes, ambience and minigame beats (not the radio), for patch_ps2audio.py."""
    lack = soundmods.build(s)
    _need(not lack, lack)


def ps2songs(s):
    """The radio tracks this version lost, from the PS2 disc, for patch_ps2songs.py."""
    lack = soundmods.songs(s)
    _need(not lack, lack)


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
