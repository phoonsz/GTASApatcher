"""Game folder steps after the EBOOT: the files the patches need in USRDIR/mods, made from the user's own PS3, PS2 and
PC games (nothing from the games is shipped). Each step reads a game file from mods/ first, then from the archives,
and writes it at USRDIR/mods/<path as spelled in the archive>; an existing mods file is kept once as .bak.

This file goes to the users with the patches (patches/steps, listed with its SHA-1 in the manifest): a new step type needs
no new SA_Patcher.exe. What the program gives it is STEP_API, described in steploader.py; use only that, the modules in
steploader.STDLIB and other files of this folder.
A new step: a function step(s) here (the Step object: files, tools, scripts), its name in ORDER and STEP_NEEDS, its texts
in TEXTS, and "steps": ["name"] in the patch JSON. When fetching, GTASAtool and putting are enough: a recipe, no code.

prelit uses the PS2 models (no PC game needed). ps2songs runs right after ps2sounds, ps2radio after it.
Order (each one reads what the steps before it wrote): ps2map -> prelit -> ps2cars -> texclash -> parachute -> gym -> dance -> ps2script -> helptime -> ps2lines -> loadscreens
-> menutabs -> grass -> ps2data -> timecyc -> drawdist -> daynight -> enhmap -> stream -> carfxcache -> bldcache -> uvcache -> pedcache -> lightcache
-> ps2sounds -> recipe -> skin -> mapseams -> lcssprint -> vceffects -> trainer (an empty script of its own) -> ps2scenes, cutlines, ps2coop (one script, always the last to write the mission script) -> minfo."""
import filecmp, hashlib, json, math, os, re, shutil, struct, subprocess, zipfile, zlib

import grassmods
import loadmods
import soundmods
import treemods

STEP_API = 1             # raise only when this file uses something an older program does not have (steploader.API)
MIN_APP = "3.12.0"       # oldest program for the patch set. 3.11.0 uses its own copy of the steps: 3.12.0 here when an
                         # EXISTING step changes in a way the patches need (anything new does it by itself: engine.min_app)
TEXTS = {                # screen texts of new steps: "step_need_x": ("%s: skipped, ...", "%s: não feito, ...")
    "step_need_newtool": ("%s: skipped, it needs GTASAtool 1.5.0 or later.", "%s: não feito, precisa do GTASAtool 1.5.0 ou mais novo."),
    "step_need_space": ("%s: skipped, it needs 4 GB of free disk space.", "%s: não feito, precisa de 4 GB livres no disco."),
    "step_need_net": ("%s: skipped, Windows' .NET Framework 4 is missing.", "%s: não feito, falta o .NET Framework 4 do Windows."),
    "step_need_lcs": ("%s: skipped, choose your Liberty City Stories (PS2) folder in Game folders. Do not use this EBOOT.BIN without it.",
                      "%s: não feito, escolha a pasta do Liberty City Stories (PS2) em Pastas do jogo. Não use este EBOOT.BIN sem ela."),
    "step_need_vc": ("%s: skipped, choose your Vice City (PS2) folder in Game folders. The clouds miss their reddish light without it.",
                     "%s: não feito, escolha a pasta do Vice City (PS2) em Pastas do jogo. Sem ela, as nuvens ficam sem a luz avermelhada."),
    "step_need_mp3": ("%s: skipped, this Windows has no MP3 encoder (install its Media Feature Pack).",
                      "%s: não feito, este Windows não tem o codificador de MP3 (instale o Media Feature Pack dele)."),
}
NOWIN = grassmods.NOWIN
ORDER = ["ps2map", "prelit", "ps2cars", "ps2cutscene", "ps2player", "texclash", "parachute", "gym", "dance", "ps2script", "helptime", "ps2lines", "loadscreens", "menutabs", "ps2sprites", "ps2radar", "grass", "ps2data", "timecyc", "drawdist", "daynight", "enhmap", "nodark", "stream", "carfxcache", "bldcache", "uvcache", "pedcache", "lightcache", "depthcache", "ps2sounds", "ps2songs", "ps2radio", "recipe", "skin", "mapseams", "lcssprint", "vceffects", "fartrees", "trainer", "ps2scenes", "cutlines", "ps2coop", "minfo"]

# The folders / files each step needs (the _need calls below and run()): "ps2" = PS2 game folder, "pc" = PC game folder,
# "gtatool" = GTASAtool.exe, or a folder of patches/layout.json. A patch needs the union of the needs of its steps and of its
# own "folders" (engine.Patch.folder_needs); a recipe's are there.
STEP_NEEDS = {
    "ps2map": {"ps2", "gtatool"}, "prelit": {"ps2", "gtatool"}, "ps2cars": {"ps2", "gtatool"}, "ps2cutscene": {"ps2", "gtatool"}, "ps2player": {"ps2", "gtatool"}, "ps2sprites": {"ps2", "gtatool"}, "ps2radar": {"ps2", "gtatool"},
    "texclash": {"ps2", "gtatool"}, "parachute": {"ps2"}, "gym": {"ps2"}, "dance": {"ps2", "gtatool"}, "ps2script": {"ps2"}, "helptime": set(), "ps2lines": set(), "ps2radio": {"ps2", "gtatool"}, "loadscreens": {"ps2", "gtatool"},
    "menutabs": {"ps2", "gtatool"}, "grass": {"ps2", "gtatool"}, "ps2data": {"ps2", "gtatool"},
    "timecyc": {"ps2"}, "drawdist": {"ps2"}, "daynight": set(), "mapseams": set(), "enhmap": {"ps2", "gtatool"}, "nodark": set(), "stream": {"ps2"}, "carfxcache": set(), "bldcache": set(), "uvcache": set(), "pedcache": set(), "lightcache": set(), "depthcache": set(), "ps2sounds": {"ps2"}, "ps2songs": {"ps2"}, "recipe": set(), "skin": set(), "lcssprint": {"lcs"}, "vceffects": {"vc", "gtatool"}, "fartrees": {"gtatool"}, "trainer": {"gtatool"}, "ps2scenes": set(), "cutlines": set(), "ps2coop": set(), "minfo": {"gtatool"},
}

# What the steps read from those folders, for the info buttons of the window: step -> folder -> files. A folder that is here but not
# in STEP_NEEDS is optional (the step also works without it). STEP_WHY: what the optional one is for (English, Portuguese).
_MAPS = ["MODELS/GTA3.IMG", "MODELS/GTA_INT.IMG"]
STEP_FILES = {
    "ps2map": {"ps2": _MAPS + ["DATA/MAPS", "DATA/PATHS"]},
    "prelit": {"ps2": _MAPS + ["MODELS/GTA3_1.IMG"]},
    "ps2cars": {"ps2": ["DATA/VEHICLES.IDE", "DATA/MAPS/VEH_MODS", "MODELS/GTA3.IMG", "MODELS/CUTSCENE.IMG"]},
    "ps2cutscene": {"ps2": ["MODELS/CUTSCENE.IMG"]}, "ps2player": {"ps2": ["MODELS/PLAYER.IMG"]},
    "ps2sprites": {"ps2": ["MODELS/HUD.TXD", "MODELS/PARTICLE.TXD", "MODELS/TXD"]}, "ps2radar": {"ps2": ["MODELS/HUD.TXD"]},
    "texclash": {"ps2": _MAPS, "pc": ["models/gta3.img", "models/gta_int.img"]},
    "parachute": {"ps2": ["MODELS/GTA3.IMG"]}, "ps2script": {"ps2": ["DATA/SCRIPT/MAIN.SCM", "DATA/SCRIPT/SCRIPT.IMG"]}, "gym": {"ps2": ["TEXT/AMERICAN.GXT"]}, "dance": {"ps2": ["DATA/SCRIPT/MAIN.SCM", "MODELS/TXD/LD_BEAT.TXD", "MODELS/TXD/LD_TATT.TXD", "TEXT/AMERICAN.GXT"]},
    "loadscreens": {"ps2": ["MODELS/TXD/LOADSCS.TXD"], "pc": ["models/txd/LOADSCS.txd"]},
    "grass": {"ps2": ["DATA/PLANTS.DAT", "MODELS/PARTICLE.TXD", "MODELS/GRASS"]},
    "timecyc": {"ps2": ["DATA/TIMECYC.DAT"]},
    "drawdist": {"ps2": ["DATA/MAPS"]},
    "enhmap": {"ps2": _MAPS + ["DATA/MAPS"], "pc": ["models/gta3.img", "models/gta_int.img"]},
    "stream": {"ps2": ["STREAM.INI"]},
    "ps2sounds": {"ps2": ["AUDIO/CONFIG", "AUDIO/SFX", "AUDIO/STREAMS"]},
    "ps2songs": {"ps2": ["AUDIO/CONFIG", "AUDIO/STREAMS"]}, "ps2radio": {"ps2": ["AUDIO/CONFIG", "AUDIO/STREAMS"]},
}
LCS_DTZ = "CHK/PS2/GAME.DTZ"            # Liberty City Stories (PS2): its animations
STEP_FILES["lcssprint"] = {"lcs": [LCS_DTZ]}
VC_PARTICLE = "MODELS/PARTICLE.TXD"      # Vice City (PS2): the reddish light on its clouds
STEP_FILES["vceffects"] = {"vc": [VC_PARTICLE]}
STEP_WHY = {"texclash": {"pc": ("sharper copies of the same pictures; without it they come from the PS2 game",
                                "cópias mais nítidas das mesmas imagens; sem ela, elas vêm do jogo de PS2")}}
STEP_WHY["enhmap"] = STEP_WHY["texclash"]
STEP_WHY["loadscreens"] = {"pc": ("more detail in the title picture", "mais detalhe na imagem do título")}
STEP_FILES["ps2coop"] = {"ps2": ["TEXT/AMERICAN.GXT"]}
STEP_WHY["ps2coop"] = {"ps2": ("the PS2's own help text", "o texto de ajuda do próprio PS2")}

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

def _no_detail(s, which):
    """The phone version multiplies some pictures by a second, tiled one (hasdetail=N in the texture list); the PS2 has nothing like it.
    Number 14 only darkens (x 0.71), to tame the light the phone version had made brighter. which: a pattern for N."""
    gone = 0
    for db in ("gta3", "gta_int"):
        rel = "texdb/%s/%s.txt" % (db, db)
        text = open(s.fetch(rel), "rb").read()
        new, n = re.subn(rb" hasdetail=(?:%s)\b(?: detailtile=\d+)?" % which, b"", text)
        if n:
            out = os.path.join(s.work, "nodetail_" + db + ".txt")
            open(out, "wb").write(new)
            s.put(rel, out, move=True)
            gone += n
    return gone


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
    s.log("  the phone version's detail layers taken off %d textures" % _no_detail(s, rb"\d+"))


def prelit(s):
    """PS2 light on buildings: the PS2 vertex colours (day and night) put into the map models of gta3.img and
    gta_int.img (GTASAtool img prelit, 1.4.2): the 18 the phone version added to every colour is taken off the PS3's own value, the
    PS2 says where. prelit_brightened.txt: the models the PS2 cannot tell about (names only).
    Then the models the PS2 draws as buildings are marked as buildings (img pipes): without the mark the game lights them like people,
    on top of their own light. Those with moving textures only with the patch that moves them (uvanimbld, step uvcache)."""
    sources = {"gta3.img": ["MODELS/GTA3.IMG", "MODELS/GTA3_1.IMG"], "gta_int.img": ["MODELS/GTA_INT.IMG"]}
    _need(s.tool and s.ps2_file("MODELS/GTA3.IMG") and s.ps2_file("MODELS/GTA_INT.IMG"), "need_ps2")
    for name, imgs in sources.items():
        rel, out = "texdb/" + name, os.path.join(s.work, "prelit_" + name)
        text = s.run("img", "prelit", s.fetch(rel), out, *[p for p in map(s.ps2_file, imgs) if p], "--brightened",
                     os.path.join(s.scripts, "prelit_brightened.txt"))
        s.log("  %s: %s" % (name, " / ".join(l.strip() for l in text.splitlines() if l.startswith("PS2 colours"))))
        marked = os.path.join(s.work, "pipes_" + name)
        text = s.run("img", "pipes", out, marked, *[p for p in map(s.ps2_file, imgs) if p], *(["--animated"] if "uvcache" in s.steps else []))
        s.log("  %s: %s" % (name, " / ".join(" ".join(l.split()) for l in text.splitlines())))
        os.remove(out)
        s.put(rel, marked, move=True)


def nodark(s):
    """The dark detail layer (number 14) taken off the wall textures: it was there for the light that the step prelit takes away. After
    every step that needs the files of a texture database together, because it writes only the list."""
    s.log("  dark layer taken off %d textures" % _no_detail(s, rb"14"))


CUTSCENE_CARS = ("csbobcat92 csbravura csburrito92 cscopcarla cscopcarla92 cscopcarsf csdinghy csengine csfirela csgiantwheel csglendale92 csgreenwood "
                 "cslegend566 csmonster csmothership csmtbike92 cspolic cspolicesa csremington92 cssabre92 cssadler cssavanna cssecurica92 cstaxi92 "
                 "csvoodoo cswashington cswheel cszr350 cszr350b").split()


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
            f = re.split(r"[\s,]+", t)                   # as the game reads it: emperor, wayfarer and dodo have no comma after the name
            names += [f[1].lower() + ".dff", f[2].lower() + ".txd"]
    mods = s.ps2_file("DATA/MAPS/VEH_MODS/VEH_MODS.IDE")  # the tuning parts: on the PS2 the car pipeline draws them too
    for line in open(mods, encoding="latin1").read().splitlines() if mods else ():
        f = re.split(r"[\s,]+", line.split("#")[0].strip())
        if len(f) > 3 and f[0].isdigit():
            names.append(f[1].lower() + ".dff")
    names = sorted(set(names))
    src = os.path.join(s.work, "ps2cars")
    have = set(grassmods._entries(img))
    s.run("img", "extract", img, src, *[n for n in names if n in have])
    usr = os.path.join(s.work, "usr")
    # not player.img: it has clothes with a car's name (the jacket coach became the bus)
    _import(s, usr, ["texdb/gta3.img"] + _database("gta3") + _database("cutscene"), src, "--uv2-in-weights")
    # the cars of the cutscenes too: the reflections of the EBOOT patch need the PS2's materials and its second set of texture positions; with the
    # phone version's models the black paint of the first cutscene's police car was grey. A picture of another size stays the game's own.
    film = s.ps2_file("MODELS/CUTSCENE.IMG")
    _need(film, "need_ps2")
    have = set(grassmods._entries(film))
    names = [n + e for n in CUTSCENE_CARS for e in (".dff", ".txd")]
    src = os.path.join(s.work, "ps2cars_film")
    s.run("img", "extract", film, src, *[n for n in names if n in have])
    _import(s, os.path.join(s.work, "usr_film"), ["texdb/cutscene.img"] + _database("cutscene"), src, "--uv2-in-weights")


def _database(name):
    return ["texdb/%s/%s.%s" % (name, name, e) for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")]


def _import(s, usr, parts, src, *options):
    """GTASAtool game import of src into copies of these game files; the changed ones go into mods."""
    for rel in parts:
        dest = os.path.join(usr, *s.game.spelling(rel).split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        s.game.fetch(rel, dest)
    out = s.run("game", "import", usr, src, *options)
    s.log("  " + " / ".join(l.strip() for l in out.splitlines() if "replaced" in l or "added" in l)[:300])
    for rel in parts:                                    # GTASAtool keeps a .bak of every file it writes
        now = os.path.join(usr, *s.game.spelling(rel).split("/"))
        if os.path.exists(now + ".bak") and not filecmp.cmp(now, now + ".bak", shallow=False):
            s.put(rel, now, move=True)


def ps2cutscene(s):
    """The PS2's cutscene models and textures: the phone version drew 92 of the 316 again (people with more triangles, cars, props)."""
    src = s.ps2_file("MODELS/CUTSCENE.IMG")
    _need(src and s.tool, "need_ps2")
    _import(s, os.path.join(s.work, "usr_cutscene"), ["texdb/cutscene.img"] + _database("cutscene"), src, "--allow-resize", "--uv2-in-weights")


# the PS2's sprite dictionaries. Not here: FONTS (some signs stand in other cells, the PS3's texts would show wrong ones), LD_OTB2 (the
# PS3's betting screen is another one), INTRO1-4 and LOADSCS (step loadscreens)
SPRITES = ["HUD"] + ["TXD/LD_" + n for n in ("BEAT BUM CARD CHAT DRV GRAV NONE OTB PLAN POKE POOL RCE1 RCE2 RCE3 RCE4 RCE5 ROUL "
                                             "SHTR SLOT SPAC TATT").split()]


def ps2script(s):
    """The PS2's numbers in the missions (ps2script.py): the mobile version made many of them easier. After the steps that bring whole scripts."""
    ps2 = s.ps2_file("DATA/SCRIPT/MAIN.SCM")
    _need(ps2 and s.ps2_file("DATA/SCRIPT/SCRIPT.IMG"), "need_ps2")
    scm, img = (os.path.join(s.work, "numbers." + e) for e in ("scm", "img"))
    out = s.script("ps2script.py", s.fetch("data/script/mainPS3.scm", "numbers_in.scm"), s.fetch("data/script/scriptps3.img", "numbers_in.img"),
                   os.path.dirname(ps2), scm, img, "--groups", "missions,side,races,gifts,first")
    s.log("  " + out.strip())
    s.put("data/script/mainPS3.scm", scm, move=True)
    s.put("data/script/scriptps3.img", img, move=True)


def ps2sprites(s):
    """The PS2's medals, playing cards and arcade games: the phone version drew them again. The radar's icons and ring are ps2radar's."""
    # the step dance makes the tattoo pictures its own way
    files = [s.ps2_file("MODELS/%s.TXD" % n) for n in SPRITES if not (n == "TXD/LD_TATT" and "dance" in s.steps)]
    _need(s.tool and all(files), "need_ps2")
    _sprites(s, files, lambda name: not name.startswith(RADAR), s.ps2_file("MODELS/PARTICLE.TXD"))


RADAR = "radar"                                          # in HUD.TXD: the icons radar_*, the ring radardisc and, in aircraft, radarRingPlane


def ps2radar(s):
    """The PS2's icons on the radar and the map, and the radar's ring."""
    hud = s.ps2_file("MODELS/HUD.TXD")
    _need(s.tool and hud, "need_ps2")
    _sprites(s, [hud], lambda name: name.startswith(RADAR))


def radar_before(s):
    """The game's own radar icons and ring back where mods has the PS2's: ps2radar was on in an earlier build, or ps2sprites before 1.3.0.
    Other icons (somebody's own) stay."""
    hud = s.ps2_file("MODELS/HUD.TXD")
    if not (s.tool and hud and os.path.isfile(s.game.modded("texdb/txd/txd.txt"))):
        return
    mods, stock, pics, asps2 = (os.path.join(s.work, n) for n in ("mods", "stock", "hud", "asps2"))
    os.makedirs(mods)
    os.makedirs(stock)
    for rel in _database("txd"):
        s.fetch(rel, os.path.join("..", "mods", os.path.basename(rel)))
        z, n = s.game.names[rel.lower()]
        with z.open(n) as src, open(os.path.join(stock, os.path.basename(rel)), "wb") as out:
            shutil.copyfileobj(src, out, 1 << 20)
    def rows(folder):
        text = open(os.path.join(folder, "txd.txt"), encoding="latin1").read()
        return {m[1]: m[2] for m in re.finditer(r'(?m)^\s*"(%s[^"]+)"[^\r\n]*? img=(\w+)' % RADAR, text)}
    s.run("txd", "export", hud, pics)
    names = {n.lower(): n for n in rows(stock)}
    icons = os.path.join(s.work, "icons")
    os.makedirs(icons)
    for d, _, fs in os.walk(pics):
        for f in fs:
            if os.path.splitext(f)[0].lower() in names:
                shutil.copyfile(os.path.join(d, f), os.path.join(icons, names[os.path.splitext(f)[0].lower()] + ".png"))
    s.run("texdb", "replace", os.path.join(stock, "txd.txt"), asps2, icons, "--one-level")
    ps2, now = rows(asps2), rows(mods)
    ours = [n for n in now if n in ps2 and now[n] == ps2[n]]
    if ours:
        for rel, data in zip(_database("txd"), _records_from(mods, stock, "txd", set(ours))):
            s.put(rel, data=data)
        s.log("the game's own radar pictures are back (%d)" % len(ours))


def _records_from(mods, stock, name, wanted):
    """The files (as in _database) of the database name in the folder mods, with the rows wanted as they are in stock, bit for bit: "texdb
    replace" would pack them again. Both .dat and .tmb hold records: hash, encoding, width, height (u16), size of the rest, unpacked size, rest;
    the .tmb has them one after the other, the .toc says where they are in the .dat (0xFFFFFFFF: a row without a picture)."""
    def read(folder):
        text, dat, toc, tmb = (open(os.path.join(folder, name + e), "rb").read() for e in (".txt", ".ps3.dat", ".ps3.toc", ".ps3.tmb"))
        lines, small = [l for l in text.splitlines() if l.startswith(b'"')], 0
        record = lambda data, at: data[at:at + 12 + struct.unpack_from(">I", data, at + 8)[0]]
        out = []
        for line, at in zip(lines, struct.unpack(">%dI" % (len(lines) + 1), toc)[1:]):
            if at == 0xFFFFFFFF:
                out.append((line, None, None))
                continue
            out.append((line, record(dat, at), record(tmb, small)))
            small += len(out[-1][2])
        if small != len(tmb):
            raise RuntimeError("%s.ps3.tmb does not fit its list" % name)
        return text, out
    text, now = read(mods)
    game = {line.split(b'"')[1].decode("latin1"): (line, big, small) for line, big, small in read(stock)[1]}
    dat, tmb, toc, sz = bytearray(), bytearray(), [0], [0]
    for line, big, small in now:
        key = line.split(b'"')[1].decode("latin1")
        if key in wanted:
            new, big, small = game[key]
            text = text.replace(line, new, 1)
        toc.append(0xFFFFFFFF if big is None else len(dat))
        sz.append(0xFFFFFFFF if big is None else len(big) - 12)
        dat += big or b""
        tmb += small or b""
    toc[0] = sz[0] = len(dat)
    return [text, bytes(dat), struct.pack(">%dI" % len(sz), *sz), bytes(tmb), struct.pack(">%dI" % len(toc), *toc)]


def _sprites(s, files, wanted, particle=None):
    """The pictures of the PS2's dictionaries files in the database "txd". The game looks for NAME_TXD first when the row NAME has
    hassibling=1, exact about capital letters; the script writes the dictionaries' names in capitals."""
    pics, base, named, extra = (os.path.join(s.work, n) for n in ("sprite_txd", "sprite_db", "sprite_png", "sprite_new"))
    for rel in _database("txd"):
        s.fetch(rel, os.path.join("sprites", os.path.basename(rel)))
    lst = os.path.join(s.work, "in", "sprites", "txd.txt")
    rows = {m.lower(): m for m in re.findall(r'^\s*"([^"]+)"', open(lst, encoding="latin1").read(), re.M)}
    found = {}                                           # name -> picture -> the dictionaries that have it
    for path in files:
        s.run("txd", "export", path, pics)
    glows = os.path.join(s.work, "sprite_glow")
    if particle:                                         # of the particles only the glows of the sun and the lamps
        s.run("txd", "export", particle, glows)
        for d, _, fs in os.walk(glows):
            for f in fs:
                if f.lower().startswith("corona"):
                    os.makedirs(os.path.join(pics, "PARTICLE"), exist_ok=True)
                    shutil.copyfile(os.path.join(d, f), os.path.join(pics, "PARTICLE", f))
    for d, _, fs in os.walk(pics):
        for f in fs:
            found.setdefault(os.path.splitext(f)[0].lower(), {}).setdefault(open(os.path.join(d, f), "rb").read(), []).append(os.path.basename(d).upper())
    os.makedirs(named)
    os.makedirs(extra)
    marked = set()
    for name, pictures in found.items():
        if name not in rows or not wanted(name):
            continue                                     # the PS3's game never asks for it, or it is another step's
        # the row without a dictionary shows the picture most of them have; the others get rows of their own
        order = sorted(pictures.items(), key=lambda q: (-len(q[1]), min(q[1])))
        for n, (data, txds) in enumerate(order):
            if not n:
                open(os.path.join(named, rows[name] + ".png"), "wb").write(data)
            for t in txds:
                own = rows.get(name + "_" + t.lower())
                if own:
                    open(os.path.join(named, own + ".png"), "wb").write(data)
                if own != rows[name] + "_" + t and (n or own):
                    open(os.path.join(extra, rows[name] + "_" + t + ".png"), "wb").write(data)
                    marked.add(rows[name])
    db = lst
    for verb, folder in (("replace", named), ("add", extra)):
        if os.listdir(folder):
            made = os.path.join(base, verb)
            s.run("texdb", verb, db, made, folder, "--one-level")
            db = os.path.join(made, "txd.txt")
    text = open(db, "rb").read()
    for name in marked:
        line = re.search(rb'(?m)^\s*"%s"[^\r\n]*' % re.escape(name.encode("latin1")), text)
        if b"hassibling=1" not in line[0]:
            text = text[:line.end()] + b" hassibling=1" + text[line.end():]
    open(db, "wb").write(text)
    for rel in _database("txd"):
        s.put(rel, os.path.join(os.path.dirname(db), os.path.basename(rel)), move=True)
    s.log("  %d pictures replaced, %d added" % (len(os.listdir(named)), len(os.listdir(extra))))


def ps2player(s):
    """CJ's body and clothes of the PS2: 10 models, and all 394 textures in the PS2's size (the PS3 has them twice as large). The game puts
    his body together from pictures of one size, so all or none. It asks for TXD_NAME here, not NAME_TXD (CClothesBuilder)."""
    src = s.ps2_file("MODELS/PLAYER.IMG")
    _need(src and s.tool, "need_ps2")
    usr, pics, named, made = (os.path.join(s.work, n) for n in ("usr_player", "player_txd", "player_png", "player_db"))
    s.run("txd", "export", src, pics)
    for rel in _database("playerhi"):
        s.game.fetch(rel, os.path.join(usr, *rel.split("/")))
    lst = os.path.join(usr, "texdb", "playerhi", "playerhi.txt")
    rows = {m.lower(): m for m in re.findall(r'^\s*"([^"]+)"', open(lst, encoding="latin1").read(), re.M)}
    os.makedirs(named)
    for d, _, fs in os.walk(pics):
        for f in fs:
            row = rows.get((os.path.basename(d) + "_" + os.path.splitext(f)[0]).lower())
            if row:
                shutil.copy(os.path.join(d, f), os.path.join(named, row + ".png"))
    if len(os.listdir(named)) != len(rows):
        raise RuntimeError("the PS2's PLAYER.IMG has %d of the %d textures of CJ" % (len(os.listdir(named)), len(rows)))
    s.run("texdb", "replace", lst, made, named, "--one-level")
    for rel in _database("playerhi"):
        s.put(rel, os.path.join(made, os.path.basename(rel)), move=True)
    models = os.path.join(s.work, "player_dff")
    s.run("img", "extract", src, models, *[n for n in grassmods._entries(src) if n.lower().endswith(".dff")])
    _import(s, usr, ["texdb/player.img"], models)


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


def enhmap(s):
    """Enhanced map: what the PS3 map lost from the PS2 one put back on top of it (enhmap.py: objects, their far away models, pictures,
    larger copies), then the map cache (models/CINFO.BIN) of the map as it is now, so it runs after every step that changes the map."""
    _need(s.tool and s.ps2_file("MODELS/GTA3.IMG") and s.ps2_file("MODELS/GTA_INT.IMG") and s.ps2_dir("DATA/MAPS"), "need_ps2")
    out = os.path.join(s.work, "enhmap")
    pc = [s.pc] if s.pc and all(s.pc_file("models/" + n) for n in ("gta3.img", "gta_int.img")) else []
    text = s.script("enhmap.py", s.usrdir, out, s.ps2, *pc, "--gtatool", s.tool)
    for line in text.splitlines():
        if line.startswith(("objects:", "trees ", "gta3:", "gta_int:")):
            s.log("  " + line)
    for top in ("texdb", "data"):
        for root, _, files in os.walk(os.path.join(out, top)):
            for f in files:
                path = os.path.join(root, f)
                s.put(os.path.relpath(path, out).replace("\\", "/"), path, move=True)
    cache = os.path.join(s.work, "CINFO.BIN")
    s.run("game", "cinfo", s.usrdir, cache)
    s.put("models/CINFO.BIN", cache, move=True)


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
    raw, out, up, long = zlib.decompress(z), bytearray(), bytes(w * n), w * n
    low, high = int.from_bytes(b"\x7f" * long, "big"), int.from_bytes(b"\x80" * long, "big")
    for y in range(h):
        f, row = raw[y * (long + 1)], raw[y * (long + 1) + 1:(y + 1) * (long + 1)]
        if f == 2:                                       # plus the row above: the whole row at once, no carry from byte to byte
            p, q = int.from_bytes(row, "big"), int.from_bytes(up, "big")
            row = (((p & low) + (q & low)) ^ ((p ^ q) & high)).to_bytes(long, "big")
        elif f:
            row = bytearray(row)
            for i in range(n):
                l = c = 0                                # left, above left
                got = []
                for v, u in zip(row[i::n], up[i::n]):
                    if f == 1:
                        l = v + l & 255
                    elif f == 3:
                        l = v + (l + u >> 1) & 255
                    else:
                        pl, pu, pc = abs(u - c), abs(l - c), abs(l + u - 2 * c)
                        l = v + (l if pl <= pu and pl <= pc else u if pu <= pc else c) & 255
                    c = u
                    got.append(l)
                row[i::n] = bytes(got)
        out += row
        up = bytes(row)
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


def _menu_pictures(s, pictures, clear=(), exact=False):
    """Put pictures {name: PNG} into the database "menu", new ones or in the place of those that are there. exact: also in
    the place of a larger one."""
    files = ["menu." + e for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")]
    for f in files:
        s.fetch("texdb/menu/" + f, os.path.join("menu", f))
    txt = first = os.path.join(s.work, "in", "menu", "menu.txt")
    size = _picture_sizes(txt)
    shape = lambda p: struct.unpack(">II", open(p, "rb").read(24)[16:])
    todo = {n: p for n, p in pictures.items() if (size.get(n) != shape(p) if exact
                                                  else math.prod(size.get(n, (0, 0))) < math.prod(shape(p)))}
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


def _bits16(s, pictures, w, h):
    """The pictures {name: file with 16 bits a pixel} in the database "menu" in the place of the ones "texdb" packed as DXT1, which
    leaves 4x4 fields in them. The game has such records of its own (0x8363 in gta3).
    A record: hash, encoding, width, 2 x height, size of the rest, 0 (not packed), the pixels."""
    files = ["menu." + e for e in ("txt", "ps3.dat", "ps3.toc", "ps3.sz")]
    path = {f: s.fetch("texdb/menu/" + f, os.path.join("raw", f)) for f in files}
    rows = [r for r in open(path["menu.txt"], "rb").read().splitlines() if r.startswith(b'"')]
    old = open(path["menu.ps3.dat"], "rb").read()
    toc, sz = (list(struct.unpack(">%dI" % (len(rows) + 1), open(path["menu.ps3." + e], "rb").read())) for e in ("toc", "sz"))
    new = bytearray()
    for i, row in enumerate(rows, 1):
        if toc[i] == 0xFFFFFFFF:
            continue
        name, at = row[1:].split(b'"')[0].decode("latin1").lower(), toc[i]
        toc[i], more = len(new), old[at:at + 12 + struct.unpack_from(">I", old, at + 8)[0]]
        if name in pictures:
            px = open(pictures[name], "rb").read()
            more = old[at:at + 2] + struct.pack(">3H2I", 0x8363, w, 2 * h, len(px) + 4, 0) + px
        new += more
        sz[i] = len(more) - 12
    toc[0] = sz[0] = len(new)
    for f, data in (("menu.ps3.dat", new), ("menu.ps3.toc", struct.pack(">%dI" % len(toc), *toc)),
                    ("menu.ps3.sz", struct.pack(">%dI" % len(sz), *sz))):
        s.put("texdb/menu/" + f, data=bytes(data))


def helptime(s):
    """The PS2's time limits for the help boxes that the PS3's scripts leave on the screen for ever (help_scripts.py). After gym,
    dance and ps2script: the scripts that these take from the PS2 are right already and are left alone."""
    img, scm = (os.path.join(s.work, n) for n in ("helptime.img", "helptime.scm"))
    s.log("  " + s.script("help_scripts.py", s.fetch("data/script/scriptps3.img", "helptime_in.img"), img,
                          s.fetch("data/script/mainPS3.scm", "helptime_in.scm"), scm).strip().replace("\n", " / "))
    s.put("data/script/scriptps3.img", img)
    s.put("data/script/mainPS3.scm", scm)


def loadscreens(s):
    """The PS2's title and its 14 loading pictures in 1280x960 (loadmods.py), as "loadsc0" (the title) .. "loadsc14" in the
    database "menu", for patch_ps2loadsc.py. 16 bits a pixel, not packed."""
    txd = s.ps2_file("MODELS/TXD/LOADSCS.TXD")
    _need(txd and s.tool, "need_ps2")
    _need(loadmods.compiler(), "step_need_net")
    found = _exported(s, txd)
    for n in loadmods.NUMBERS:
        if "loadsc%d" % n not in found:
            raise RuntimeError("LOADSCS.TXD of your PS2 game has no loadsc%d" % n)
    menu = [s.fetch("texdb/menu/menu." + e, os.path.join("menu", "menu." + e)) for e in ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")][0]
    size = _picture_sizes(menu)
    if all(size.get("loadsc%d" % n) == (1280, 960) for n in loadmods.NUMBERS):
        s.log("  the pictures are already there")
        return
    larger = os.path.join(s.work, "mobilesc")
    shutil.rmtree(larger, ignore_errors=True)
    s.run("texdb", "export", menu, larger, *loadmods.LARGER)
    pc = s.pc_file("models/txd/LOADSCS.txd")
    pictures = loadmods.make(s.work, found, {n: os.path.join(larger, n + ".png") for n in loadmods.LARGER},
                             _exported(s, pc).get("title_pc_us") if pc else None)
    _menu_pictures(s, pictures, exact=True)
    _bits16(s, {n: os.path.splitext(p)[0] + ".565" for n, p in pictures.items()}, 1280, 960)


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
    # not STATDISP.DAT (until 2026-12-30): its first words for stamina and respect come at 20 and 1, not at 125 and 2, and a new game here
    # starts above that, so they came up in the first cutscene. A copy this step made before goes away
    old, was = s.game.modded("data/statdisp.dat"), s.ps2_file("DATA/STATDISP.DAT")
    if was and os.path.isfile(old) and open(old, "rb").read() == open(was, "rb").read():
        os.remove(old)
        s.log("  the PS2's list of messages about CJ's skills is out again")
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
    if "ps2map" in s.steps:                              # the PS2's own .ide and .ipl files are there
        s.log("  the PS2 map has them")
        return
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


def daynight(s):
    """The light on the tip of the pyramid in Las Venturas: its far models for the day and the night stand in the same place, but the list of
    objects gives them no hours, so both are drawn at once and flicker. They get the hours of the pyramid itself (lodpyrmd_dy, lodpyrmd_nt)."""
    rel = "data/maps/vegas/vegasE.ide"
    lines = open(s.fetch(rel), "rb").read().decode("latin1").split("\n")
    bare = lambda l: [x.strip() for x in l.split("#")[0].split(",")]
    head = lambda name: next(i for i, l in enumerate(lines) if l.strip().lower() == name)
    hours = {c[1].lower()[-3:]: c[-2:] for c in map(bare, lines) if len(c) == 7 and c[1].lower() in ("lodpyrmd_dy", "lodpyrmd_nt")}
    moved = [(i, c) for i, c in enumerate(map(bare, lines)) if len(c) == 5 and c[1].lower() in ("lodorlight_dy", "lodorlight_nt")]
    if not moved:
        s.log("  the pyramid's light has its hours already")
        return
    if len(moved) != 2 or len(hours) != 2:
        raise RuntimeError("%s: the pyramid's models are not as expected" % rel)
    end = "\r" if lines[0].endswith("\r") else ""
    for i, _ in reversed(moved):
        del lines[i]
    at = head("tobj") + 1
    lines[at:at] = [", ".join(c + hours[c[1].lower()[-3:]]) + end for _, c in moved]
    s.put(rel, data="\n".join(lines).encode("latin1"))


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


def _objects(s, src):
    """The unskinned copies (weapons, held items, pickups) with only the instruction forms the game's own programs have: a real PS3
    drew them black (patch_objcache.py). After the last step that changes them."""
    out = os.path.join(s.work, "objects.dat")
    s.log("  " + s.script("patch_objcache.py", src, out).strip().splitlines()[-1])
    return out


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
    s.put("PS3Cache.dat", out if "lightcache" in s.steps else _objects(s, out), move=True)


def lightcache(s):
    """PS3Cache.dat: four more directional lights in the PS2 car / ped shader copies (patch_ps2lightcache.py), in the copy
    carfxcache / pedcache just wrote."""
    src = s.game.modded("PS3Cache.dat")
    if not {"carfxcache", "pedcache"} & set(s.steps) or not os.path.isfile(src):
        raise RuntimeError("the PS2 point lights need the PS2 ped light and PS2 cars patches")
    out = os.path.join(s.work, "lights.dat")
    s.log("  " + s.script("patch_ps2lightcache.py", src, out).strip().splitlines()[-1])
    s.put("PS3Cache.dat", _objects(s, out) if "pedcache" in s.steps else out, move=True)


def depthcache(s):
    """PS3Cache.dat: the distance fog by depth, as on the PS2 (patch_fogdepthcache.py), in the copy the steps before wrote, else in the
    game's own copy. After every other step that changes the shaders. Needs patch_depthfog.py in the EBOOT."""
    if {"carfxcache", "bldcache", "uvcache", "pedcache", "lightcache"} & set(s.steps):
        src = s.game.modded("PS3Cache.dat")
        if not os.path.isfile(src):
            raise RuntimeError("no mods/PS3Cache.dat from the cache step before depthcache")
    else:
        src = os.path.join(s.work, "stock_fog.dat")
        s.log("  " + s.script("patch_fogcache.py", _stock_cache(s), src).strip().splitlines()[-1])
    out = os.path.join(s.work, "depth.dat")
    s.log("  " + s.script("patch_fogdepthcache.py", src, out).strip().splitlines()[-1])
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


RADIO = ("AA", "ADVERTS", "CH", "CO", "CR", "DS", "HC", "MH", "MR", "NJ", "RE", "RG", "TK")     # the packs ps2sounds leaves alone
RADIO_NOTE = "audio/ps2radio.txt"


def ps2radio(s):
    """All of the radio from the PS2 disc in stereo (GTASAtool audio convert): songs, hosts, adverts, police radio. A note in mods says
    what was made, so the next build does not make 1.9 GB again."""
    lookup = s.ps2_file("AUDIO/CONFIG/TRAKLKUP.DAT")
    packs = [s.ps2_file("AUDIO/STREAMS/%s.PAK" % n) for n in RADIO]
    _need(s.tool and lookup and s.ps2_file("AUDIO/CONFIG/STRMPAKS.DAT") and all(packs), "need_ps2")
    _need(s.can("audio convert"), "need_newtool")
    target = {n: s.game.modded("audio/STREAMS/%s.osw" % n) for n in RADIO}
    note = s.game.modded(RADIO_NOTE)
    line = lambda n: "%s %d %d" % (n, os.path.getsize(s.ps2_file("AUDIO/STREAMS/%s.PAK" % n)), os.path.getsize(target[n]))
    made = open(note, encoding="utf-8").read().splitlines() if os.path.isfile(note) else []
    todo = [n for n in RADIO if not (os.path.isfile(target[n]) and os.path.isfile(target[n] + ".idx") and line(n) in made)]
    if not todo:
        s.log("  the PS2 radio is already there")
        return
    folder = os.path.dirname(target["AA"])
    os.makedirs(folder, exist_ok=True)
    _need(min(shutil.disk_usage(d).free for d in (folder, s.work)) > 3 << 30, "need_space")
    out = os.path.join(s.work, "radio")
    r = subprocess.run([s.tool, "audio", "convert", s.ps2, out] + todo, capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    _need("no MP3 encoder" not in r.stderr, "need_mp3")
    if r.returncode:
        raise RuntimeError("GTASAtool audio convert failed (code %d):\n%s" % (r.returncode, (r.stdout + r.stderr)[-2000:]))
    for n in todo:
        for end in (".osw", ".osw.idx"):
            s.put("audio/STREAMS/" + n + end, os.path.join(out, "audio", "STREAMS", n + end), move=True)
    with open(note, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(line(n) for n in RADIO if os.path.isfile(target[n]) and (n in todo or line(n) in made)) + "\n")
    s.log("  %d radio stations in stereo from the PS2" % len(todo))


def ps2lines(s):
    """Speech the PS3's mission scripts leave out although its sound is there (ps2lines.py)."""
    scm = os.path.join(s.work, "lines.scm")
    out = s.script("ps2lines.py", s.fetch("data/script/mainPS3.scm", "lines_in.scm"), scm)
    s.log("  " + out.strip())
    s.put("data/script/mainPS3.scm", scm, move=True)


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


def mapseams(s):
    """The joints between the pieces of the map closed (mapseams.py): narrow flaps under the neighbour, in the models of gta3.img. After every step that changes those
    models: each corner it adds takes the light of the edge it begins at. A model that has its flaps already stays as it is."""
    out = os.path.join(s.work, "seams_gta3.img")
    s.log("  " + s.script("mapseams.py", s.fetch("texdb/gta3.img"), out).strip().splitlines()[-1])
    s.put("texdb/gta3.img", out, move=True)


def lcssprint(s):
    """The sprint with a two-handed weapon from the player's own Liberty City Stories (lcs_sprint.py), for patch_lcssprint.py. After every
    step that writes gta3.img: a rewritten archive would lose it, and the game stops without it."""
    dtz = s._file(s.ctx.paths.get("lcs"), LCS_DTZ)
    _need(dtz, "need_lcs")
    for rel in ("anim/ped.ifp", "texdb/gta3.img"):
        out = os.path.join(s.work, "lcs_" + os.path.basename(rel))
        s.log("  " + s.script("lcs_sprint.py", s.fetch(rel), out, dtz).strip().replace("\n", " / "))
        s.put(rel, out, move=True)


def vceffects(s):
    """The reddish light on the clouds, "cloudhilit" of the player's own Vice City, in the database "txd" for patch_vceffects.py. Its row gets
    no alphamode: the light is added to the picture, a cut at alpha 0.2 would only harm it."""
    path = s._file(s.ctx.paths.get("vc"), VC_PARTICLE)
    _need(path and s.tool, "need_vc")
    txt = s.fetch("texdb/txd/txd.txt", os.path.join("vc_txd", "txd.txt"))
    if b'"cloudhilit"' in open(txt, "rb").read().lower():
        s.log("  the picture is already there")
        return
    for rel in grassmods.TXD[1:]:
        s.fetch(rel, os.path.join("vc_txd", rel.rsplit("/", 1)[1]))
    picture = _exported(s, path).get("cloudhilit")
    if not picture:
        raise RuntimeError("MODELS/PARTICLE.TXD of your Vice City folder has no cloudhilit: it must be the PS2 game's folder")
    done = os.path.join(s.work, "vc_txd_new")
    s.run("texdb", "add", txt, done, picture)
    new = os.path.join(done, "txd.txt")
    _alphamode(new, ["cloudhilit"], txt)
    data = open(new, "rb").read()
    open(new, "wb").write(re.sub(rb'(?m)^(\s*"cloudhilit"[^\r\n]*?) alphamode=\d+', rb"\1", data))
    for rel in grassmods.TXD:
        name = rel.rsplit("/", 1)[1]
        if os.path.exists(os.path.join(done, name)):
            s.put(rel, os.path.join(done, name))


def fartrees(s):
    """The pictures of the trees seen from far away, "fartree7" in the database "txd" for patch_fartrees.py: painted here from the models and the
    textures of the player's own game (treemods.py). No alphamode: their edges are blended, not cut."""
    _need(s.tool, "need_gtatool")
    txt = s.fetch("texdb/txd/txd.txt", os.path.join("trees_txd", "txd.txt"))
    if b'"fartree7" width=512 height=1024' in open(txt, "rb").read():
        s.log("  the picture is already there")
        return
    for rel in grassmods.TXD[1:]:
        s.fetch(rel, os.path.join("trees_txd", rel.rsplit("/", 1)[1]))
    loose = s.game.modded("texdb/gta3.img")                 # the models the game will show: step prelit and others change their colours
    z, n = s.game.names["texdb/gta3.img"]
    with open(loose, "rb") if os.path.isfile(loose) else z.open(n) as f:
        meshes = treemods.models(f, s.scripts)
    for rel in _database("gta3"):
        s.fetch(rel, os.path.join("gta3", rel.rsplit("/", 1)[1]))
    db = os.path.join(s.work, "in", "gta3", "gta3.txt")
    rows = {m.lower(): m for m in re.findall(r'(?m)^\s*"([^"]+)"', open(db, encoding="latin1").read())}
    wanted = sorted({m[0] for mesh in meshes.values() for m, _ in mesh if m[0] in rows})
    out = os.path.join(s.work, "tree_png")
    s.run("texdb", "export", db, out, *(rows[w] for w in wanted))
    textures = {os.path.splitext(f)[0].lower(): _png(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs}
    png = os.path.join(s.work, "fartree7.png")
    _write_png(png, 512, 1024, treemods.picture(meshes, textures, s.scripts))
    for old in ("fartrees", "fartree2", "fartree3", "fartree4", "fartree5", "fartree6"):        # the pictures of 1.0.0 to 1.8.1
        if b'"%s"' % old.encode() in open(txt, "rb").read():
            s.run("texdb", "delete", txt, os.path.join(s.work, "trees_txd_" + old), old)
            txt = os.path.join(s.work, "trees_txd_" + old, "txd.txt")
    done = os.path.join(s.work, "trees_txd_new")
    s.run("texdb", "replace" if b'"fartree7"' in open(txt, "rb").read() else "add", txt, done, png)
    new = os.path.join(done, "txd.txt")
    data = open(new, "rb").read()
    open(new, "wb").write(re.sub(rb'(?m)^(\s*"fartree7"[^\r\n]*?) alphamode=\d+', rb"\1", data))
    for rel in grassmods.TXD:
        name = rel.rsplit("/", 1)[1]
        if os.path.exists(os.path.join(done, name)):
            s.put(rel, os.path.join(done, name))
    s.log("  113 trees painted")


# ---- the steps of beta_script.py: always the last to write the mission script. What was there before them is kept, so that every build, with
# these patches or without them, starts from it: a mission they made longer could not be read by the other steps.
SCRIPT_FILES = ["data/script/mainPS3.scm", "data/script/scriptps3.img", "Text/PS3/american.gxt"]
SCRIPT_BEFORE = "data/script/before_cut_content.bak"
SCRIPT_PARTS = {"ps2scenes": "scenes", "cutlines": "lines", "ps2coop": "coop"}


def _sha(data):
    return hashlib.sha1(data).hexdigest()


def script_before(game, log):
    """The mission script as it was before the last run of these steps. A file somebody has changed since then stays; the
    script and its archive belong together."""
    kept = game.modded(SCRIPT_BEFORE)
    if not os.path.isfile(kept):
        return
    with zipfile.ZipFile(kept) as z:
        ours = json.loads(z.read("made.json"))
        same = {}
        for rel in SCRIPT_FILES:
            p = game.modded(rel)
            now = open(p, "rb").read() if os.path.isfile(p) else None
            same[rel] = rel in ours and (_sha(now) == ours[rel] if now is not None else False) or now == (z.read(rel) if rel in z.namelist() else None)
        same[SCRIPT_FILES[0]] = same[SCRIPT_FILES[1]] = same[SCRIPT_FILES[0]] and same[SCRIPT_FILES[1]]
        for rel in SCRIPT_FILES:
            if same[rel] and rel in z.namelist():
                open(game.modded(rel), "wb").write(z.read(rel))
            elif same[rel] and os.path.isfile(game.modded(rel)):
                os.remove(game.modded(rel))             # there was none: the archive's
    os.remove(kept)
    if any(same.values()):
        log("the mission script as it was before the cut content")


def _cut_content(s, me):
    parts = [k for k in SCRIPT_PARTS if k in s.steps]
    if me != parts[0]:
        s.log("  made with " + parts[0])
        return
    before = {rel: open(p, "rb").read() for rel in SCRIPT_FILES for p in [s.game.modded(rel)] if os.path.isfile(p)}
    out = {rel: os.path.join(s.work, "cut." + rel[-3:]) for rel in SCRIPT_FILES}
    scm, img, gxt = SCRIPT_FILES
    stock = os.path.join(s.work, "stock.scm")
    z, n = s.game.names[scm.lower()]
    open(stock, "wb").write(z.read(n))
    names = ",".join(SCRIPT_PARTS[k] for k in parts)
    said = s.script("beta_script.py", s.fetch(scm), out[scm], s.fetch(img), out[img], stock, names)
    if "ps2scenes" in parts or "ps2coop" in parts:
        words = s.ps2_file("TEXT/AMERICAN.GXT")
        said += s.script("beta_script.py", s.fetch(gxt), out[gxt], "--text", names, *([words] if words else []))
    s.log("  " + said.strip().replace("\n", "\n  "))
    done = {}
    for rel, p in out.items():
        if os.path.isfile(p):
            done[rel] = _sha(open(p, "rb").read())
    kept = s.game.modded(SCRIPT_BEFORE)
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    with zipfile.ZipFile(kept + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("made.json", json.dumps(done))
        for rel, data in before.items():
            if rel in done:
                z.writestr(rel, data)
    os.replace(kept + ".tmp", kept)                     # first this: a build that stops here can still go back
    for rel in done:
        s.put(rel, out[rel], move=True)


def ps2scenes(s):
    """Parts of the PS2's mission script the PS3 lost, and scenes the makers switched off (ps2scenes.py)."""
    _cut_content(s, "ps2scenes")


def cutlines(s):
    """Recorded lines no script plays: missions, dates, three telephone calls (cutlines/)."""
    _cut_content(s, "cutlines")


def ps2coop(s):
    """The two players' missions, for patch_ps2coop.py (ps2coop.py)."""
    _cut_content(s, "ps2coop")


# ---- the trainer: trainer.py makes the script and the texts, here are its pictures
TRAINER_NOTE = "data/script/trainer.txt"
TRAINER_LANGUAGES = ("american", "french", "german", "italian", "spanish", "russian", "japanese")
_DIGITS = "75557 26227 71747 71717 55711 74717 74757 71111 75757 75717".split()


def _dial():
    """Speedometer face, 256 x 256: N km/h stand at 51 + N * 3.6 / 2.67 degrees from the bottom, clockwise (the two factors of the script)"""
    px, turn = bytearray(256 * 256 * 4), 3.6 / 2.67
    for y in range(256):
        for x in range(256):
            dx, dy = x - 127.5, y - 127.5
            r = math.hypot(dx, dy)
            if r > 127:
                continue
            n = (math.degrees(math.atan2(-dx, dy)) % 360 - 51) / turn
            c, a = (14, 14, 18), 205 * min(1, 127 - r)
            if r > 122:
                c = (190, 190, 200)
            for step, inner, half in ((20, 98, 2.2), (10, 108, 1.2), (5, 114, .8)):
                k = round(n / step) * step
                if 0 <= k <= 200 and inner < r < 121 and abs(n - k) * turn * math.pi / 180 * r < half:
                    c, a = (235, 40, 35) if k >= 160 else (240, 240, 240), 255
                    break
            px[(y * 256 + x) * 4:(y * 256 + x) * 4 + 4] = bytes((*c, int(a)))
    for n in range(0, 201, 20):
        t, word = math.radians(51 + n * turn), str(n)
        cx, cy = 127.5 - math.sin(t) * 80 - 4 * len(word), 127.5 + math.cos(t) * 80 - 6
        for i, ch in enumerate(word):                       # digits of 3 x 5 dots, two pixels each
            for row, bits in enumerate(_DIGITS[int(ch)]):
                for col in range(3):
                    if int(bits) >> 2 - col & 1:
                        for w in range(4):
                            q = ((int(cy) + row * 2 + w // 2) * 256 + int(cx) + i * 8 + col * 2 + w % 2) * 4
                            px[q:q + 4] = bytes((235, 40, 35, 255) if n >= 160 else (240, 240, 240, 255))
    return px


def _hand():
    """its hand; points up here, down in the game at 0 degrees"""
    px = bytearray(256 * 256 * 4)
    for y in range(256):
        for x in range(256):
            dx, up = x - 127.5, 127.5 - y
            wide = 4.5 - 3 * max(up, 0) / 112
            if math.hypot(dx, up) < 13:
                c = (45, 45, 50, 255)
            elif -24 < up < 112 and abs(dx) < wide + 1:
                c = (230, 30, 25, int(255 * min(1, wide + 1 - abs(dx))))
            else:
                continue
            px[(y * 256 + x) * 4:(y * 256 + x) * 4 + 4] = bytes(c)
    return px


def _mark():
    px = bytearray(64 * 64 * 4)
    for y in range(64):
        for x in range(64):
            dx, dy = abs(x - 31.5), abs(y - 31.5)
            r = math.hypot(dx, dy)
            on = 20 < r < 27 or min(dx, dy) < 2.5 and 8 < max(dx, dy) < 31
            edge = 17 < r < 30 or min(dx, dy) < 5 and 5 < max(dx, dy) < 32
            if on or edge:
                px[(y * 64 + x) * 4:(y * 64 + x) * 4 + 4] = bytes((255, 40, 40, 255) if on else (0, 0, 0, 255))
    return px


def _whole_map(tiles):
    """512 x 512 picture of the 12 x 12 tiles of the radar (of any one size), each point the mean of four places in its square"""
    out, pics = bytearray(b"\xff") * (512 * 512 * 4), {}
    n = _png(tiles[0])[0]
    first, second = ([int((x + k) * 12 * n / 512) for x in range(512)] for k in (.25, .75))
    for y in range(512):
        rows = []
        for yy in (first[y], second[y]):
            band, q = divmod(yy, n)
            if band not in pics:
                pics.clear()
                pics[band] = [_png(t) for t in tiles[band * 12:band * 12 + 12]]
                if any(p[0] != n or p[1] != n for p in pics[band]):
                    raise RuntimeError("the map's pictures have different sizes")
            rows.append([b"".join(bytes(p[2][q * n * 4 + c:(q + 1) * n * 4:4]) for p in pics[band]) for c in range(3)])
        for c in range(3):
            a, b = rows[0][c], rows[1][c]
            out[y * 2048 + c:y * 2048 + 2048:4] = bytes((a[i] + a[j] + b[i] + b[j] + 2) >> 2 for i, j in zip(first, second))
    return out


def _dots(px, spots, colour):
    new = bytearray(px)
    for x, y in spots:
        cx, cy = (x + 3000) * 512 / 6000, (3000 - y) * 512 / 6000
        for j in range(int(cy) - 5, int(cy) + 7):
            for i in range(int(cx) - 5, int(cx) + 7):
                r = math.hypot(i + .5 - cx, j + .5 - cy)
                if r < 5 and 0 <= i < 512 and 0 <= j < 512:
                    new[(j * 512 + i) * 4:(j * 512 + i) * 4 + 3] = bytes(colour if r < 3.6 else (0, 0, 0))
    return new


def _half(path, out):
    w, h, px = _png(path)
    new = bytearray(w * h)
    for c in range(4):
        rows = [px[y * w * 4 + c:(y + 1) * w * 4:4] for y in range(h)]
        new[c::4] = b"".join(bytes((a + b + d + e + 2) >> 2 for a, b, d, e in zip(rows[y][::2], rows[y][1::2], rows[y + 1][::2], rows[y + 1][1::2]))
                             for y in range(0, h, 2))
    _write_png(out, w // 2, h // 2, new)


def _trainer_pictures(s, scm, stock):
    sys_path = os.path.join(s.scripts, "trainer", "places.txt")
    weapons = [l.split() for l in open(sys_path, encoding="utf-8").read().split("weapons\n")[1].split("\n") if l.strip()]
    for rel in _database("txd"):
        s.fetch(rel, os.path.join("txd", os.path.basename(rel)))
    txt = os.path.join(s.work, "in", "txd", "txd.txt")
    if b'"trn_mark"' in open(txt, "rb").read():
        s.log("  the pictures are already there")
        return
    for rel in _database("gta3"):
        s.fetch(rel, os.path.join("gta3", os.path.basename(rel)))
    big, seen = os.path.join(s.work, "in", "gta3", "gta3.txt"), os.path.join(s.work, "seen")
    tiles = ["radar%02d" % i for i in range(144)]
    rows = {m.lower(): m for m in re.findall(r'^\s*"([^"]+)"', open(big, encoding="latin1").read(), re.M)}
    want = tiles + sorted({n for _, n in weapons if n != "fist"})
    s.run("texdb", "export", big, os.path.join(seen, "gta3"), *[rows[n.lower()] for n in want])
    s.run("texdb", "export", txt, os.path.join(seen, "txd"), "fist")
    png = {os.path.splitext(f)[0].lower(): os.path.join(d, f) for d, _, fs in os.walk(seen) for f in fs}
    new = os.path.join(s.work, "new")
    os.makedirs(new)
    at = lambda n: os.path.join(new, "trn_%s.png" % n)
    for n, name in weapons:
        path = png[name.lower()]
        _half(path, at("w" + n)) if _png(path)[0] > 128 else shutil.copyfile(path, at("w" + n))
    _write_png(at("dial"), 256, 256, _dial())
    _write_png(at("hand"), 256, 256, _hand())
    _write_png(at("mark"), 64, 64, _mark())
    land = _whole_map([png[n] for n in tiles])
    oysters, jumps, games = [], [], []
    d = open(stock, "rb").read()
    f = lambda i: struct.unpack_from("<f", d, i + 1)[0]
    for op, k, to in ((0x95A, 3, oysters), (0x814, 15, jumps)):
        for m in re.finditer(re.escape(struct.pack("<H", op)) + b"\x06", d):
            spot = f(m.start() + 2), f(m.start() + 7)
            if all(d[m.start() + 2 + 5 * i] == 6 for i in range(k)) and all(abs(v) <= 3000 for v in spot):
                to.append(spot)
    for m in re.finditer(rb"\x13\x02\x04[\xd5\xd4]\x04\x15\x06", d):   # CREATE_PICKUP -43 / -44 (two-player signs), kind 21
        games.append((f(m.end() - 1), f(m.end() + 4)))
    for n, px in enumerate((land, _dots(land, oysters, (255, 190, 220)), _dots(land, jumps, (90, 235, 90)), _dots(land, games, (255, 220, 40)))):
        _write_png(at("map%d" % n), 512, 512, px)
    s.log("  map: %d oysters, %d stunt jumps, %d two-player games" % (len(oysters), len(jumps), len(games)))
    made = os.path.join(s.work, "made")
    s.run("texdb", "add", txt, made, new, "--one-level")
    for rel in _database("txd"):
        s.put(rel, os.path.join(made, os.path.basename(rel)), move=True)


def _stock(s, rel, name):
    z, n = s.game.names[rel.lower()]
    path = os.path.join(s.work, name)
    open(path, "wb").write(z.read(n))
    return path


def _stunt_map(s):
    """The objects the PS2 trainer's disc adds to two map files, from the player's own copy (folder "ptmg"); without it the menu has no stunt map."""
    ptmg = (getattr(s.ctx, "paths", None) or {}).get("ptmg")
    if not ptmg or not s.ps2:
        return False
    rows = lambda path: [l.strip() for l in re.split(r"(?mi)^end", re.split(r"(?mi)^inst\s*$", open(path, encoding="latin1").read(), maxsplit=1)[1], maxsplit=1)[0].split("\n") if l.count(",") >= 10]
    spot = lambda l: tuple(round(float(x), 1) for x in l.split(",")[3:6]) + (l.split(",")[0].strip(),)
    ids = {}
    for rel in s.game.names:
        if rel.endswith(".ide"):
            for m in re.finditer(r"(?m)^\s*(\d+)\s*,\s*([^,\s]+)\s*,", open(s.fetch(rel, os.path.join("ide", os.path.basename(rel))), encoding="latin1").read()):
                ids[m[1]] = m[2].lower()
    done = 0
    for name in ("countrys", "countryw"):
        own, theirs = s.ps2_file("DATA/MAPS/COUNTRY/%s.IPL" % name), s._file(ptmg, "DATA/MAPS/COUNTRY/%s.IPL" % name)
        if not own or not theirs:
            return False
        had = {spot(l) for l in rows(own)}
        new = [l for l in rows(theirs) if spot(l) not in had and ids.get(l.split(",")[0].strip()) == l.split(",")[1].strip().lower()]
        rel = "data/maps/country/%s.ipl" % name
        text = open(s.fetch(rel), encoding="latin1").read().replace("\r\n", "\n")
        there = {spot(l) for l in rows(s.fetch(rel))}
        new = [l for l in new if spot(l) not in there]
        done += len(new)
        head, rest = re.split(r"(?mi)^inst\s*$", text, maxsplit=1)
        end = re.search(r"(?mi)^end", rest).start()
        s.put(rel, data=(head + "inst" + rest[:end] + "".join(l + "\n" for l in new) + rest[end:]).replace("\n", "\r\n").encode("latin1"))
    s.log("  stunt map: %d objects" % done)
    return True


def trainer(s):
    """A menu in the game (trainer.py) in the script AAA, which the game ships empty"""
    _need(s.tool, "need_gtatool")
    scm, img = SCRIPT_FILES[:2]
    out = [os.path.join(s.work, "trainer." + e) for e in ("scm", "img")]
    stock = _stock(s, scm, "stock.scm"), _stock(s, img, "stock.img")
    stunts = _stunt_map(s)
    said = s.script("trainer.py", s.fetch(scm), out[0], s.fetch(img), out[1], *stock, *(["--stuntmap"] if stunts else []))
    s.log("  " + said.strip())
    for name in TRAINER_LANGUAGES:
        rel, path = "Text/PS3/%s.gxt" % name, os.path.join(s.work, name + ".gxt")
        if rel.lower() in s.game.names or os.path.isfile(s.game.modded(rel)):
            s.script("trainer.py", s.fetch(rel), path, "--text")
            s.put(rel, path, move=True)
    zones = os.path.join(s.work, "zones.ipl")
    s.script("trainer.py", s.fetch("data/maps/audiozon.ipl"), zones, "--zone")
    s.put("data/maps/audiozon.ipl", zones, move=True)
    _trainer_pictures(s, out[0], stock[0])
    s.put(scm, out[0], move=True)
    s.put(img, out[1], move=True)
    s.put(TRAINER_NOTE, data=b"The patch trainer is in mainPS3.scm and scriptps3.img here. SA_Patcher takes it out by this note.\n")


def _trainer_out(s):
    """Takes the trainer out of the mission script an earlier build put it in; its texts and pictures stay, nothing asks for them."""
    note = s.game.modded(TRAINER_NOTE)
    if os.path.isfile(note):
        scm, img = SCRIPT_FILES[:2]
        out = [os.path.join(s.work, "off." + e) for e in ("scm", "img")]
        s.script("trainer.py", s.fetch(scm), out[0], s.fetch(img), out[1], _stock(s, scm, "stock.scm"), _stock(s, img, "stock.img"), "--off")
        s.put(scm, out[0], move=True)
        s.put(img, out[1], move=True)
        os.remove(note)
        s.log("the trainer is out of the mission script")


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
    if steps and "ps2radar" not in steps:
        sub = os.path.join(work, "radar_before")
        os.makedirs(os.path.join(sub, "in"), exist_ok=True)
        s = Step(usrdir, ps2, pc, gtatool, scripts, sub, log, run_script)
        try:
            radar_before(s)
        finally:
            s.close()
    if steps:
        game = grassmods.Game(usrdir)
        try:
            script_before(game, log)
            there = os.path.isfile(game.modded(TRAINER_NOTE))
        finally:
            game.close()
        if there:
            os.makedirs(os.path.join(work, "out", "in"), exist_ok=True)
            s = Step(usrdir, ps2, pc, gtatool, scripts, os.path.join(work, "out"), log, run_script)
            try:
                _trainer_out(s)
            finally:
                s.close()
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
