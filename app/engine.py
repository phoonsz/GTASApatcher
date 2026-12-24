"""San Andreas PS3 Patcher engine. Builds a patched EBOOT from the user's own original EBOOT (BLUS31584).

Folder of the program (next to SA_Patcher.exe, or this folder when run from source). Only the program and the patches
come from this project; the rest is the user's own:
  EBOOT.BIN / EBOOT.ELF   the user's original executable
  resigner\\               the user's own signing tool, if they have one (scetool.exe and what it needs). Without it the
                          patcher works from EBOOT.ELF and writes an unsigned EBOOT.ELF
  gamefiles\\              the user's own PS2 files some patches are built from (patch field "gamefiles")
  patches\\                downloaded patches: one JSON per patch, scripts, slots.json, recorded compiler output
  EBOOTs\\                 the builds

  patches\\steps\\         how the game folder files are made (gamesteps.py), checked against the manifest: steploader.py
  patches\\layout.json    order and names of the tabs, groups, statuses and folders in the window: layout.py

A new patch needs no new program: see "What a patch can say" at the class Patch.

The scripts run inside this process (runpy) with PATCH_NEWSEG=1, PATCH_SYMS (addresses one patch hands to the next),
PATCH_SLOTS (fixed code address per script), and subprocess.run replaced by toolcache (recorded compiler output)."""
import contextlib, hashlib, io, json, os, runpy, shutil, sys, tempfile, time, traceback, zlib
import ast, re, struct, subprocess, types         # what scripts and steps may import: steploader.STDLIB (build_exe.py)

import layout
import steploader
import toolcache

FROZEN = getattr(sys, "frozen", False)
CODE = os.path.dirname(os.path.abspath(__file__))
RES = getattr(sys, "_MEIPASS", CODE)                    # bundled files (art)
APPDIR = os.path.dirname(sys.executable) if FROZEN else os.environ.get("SA_PATCHER_HOME", CODE)   # from source: this folder
PATCHDIR = os.path.join(APPDIR, "patches")
SCRIPTS = os.path.join(PATCHDIR, "ghidra", "scripts")
SLOTS = os.path.join(PATCHDIR, "slots.json")
MANIFEST = os.path.join(PATCHDIR, "manifest.json")
LAYOUT_FILE = os.path.join(PATCHDIR, "layout.json")
STAGE = os.path.join(PATCHDIR, "_download")           # an update before it goes in place (update, recover)
READY = os.path.join(STAGE, "_ready.json")            # there when every file of it was downloaded and checked: its manifest
TOOLCACHE = os.path.join(PATCHDIR, "toolcache")
FREEZE = os.path.join(PATCHDIR, "frozen")             # recorded effect of scripts marked "frozen" (no game data needed)
CACHE = os.path.join(PATCHDIR, "_cache")
WORK = os.path.join(PATCHDIR, "_work")
OUTDIR = os.path.join(APPDIR, "EBOOTs")
RESIGNER = os.path.join(APPDIR, "resigner")           # separate signing tool, next to the exe


SETTINGS = os.path.join(APPDIR, "settings.json")
UPDATE_BLOCK = "noupdate"      # the patch that stands for set_updates_blocked: nothing in the EBOOT, no step
DEFAULT_NAME = "EBOOT_patched"


def user_paths():
    """The folders and tools the user chose (settings.json "paths"): eboot, game, ps2, resigner, gtatool."""
    return {k: v for k, v in (load_settings().get("paths") or {}).items() if v}


def load_settings():
    """settings.json, {} when there is none."""
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            s = json.load(f)
        return _moved_settings(s) if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def _moved_settings(s):
    """What older programs kept as settings of their own belongs to patches since 3.12.0."""
    skin, block = s.pop("skin", ""), s.pop("noupdate", False)
    s.pop("grassfiles", None)
    if s.get("name") == "EBOOT_patcher":                                # the name nobody had chosen
        s.pop("name")
    if skin and isinstance(skin, str):
        s.setdefault("options", {}).setdefault("skin", {}).setdefault("model", skin)
    if block and isinstance(s.get("on"), list):
        for k in ("on", "known"):
            s[k] = sorted(set(s.get(k) or []) | {UPDATE_BLOCK})
    return s


def apply_paths():
    """Where the user's game files are: the chosen PS2 game folder, else the gamefiles folder."""
    global GAMEFILES
    GAMEFILES = os.environ.get("SA_GAMEFILES") or user_paths().get("ps2") or os.path.join(APPDIR, "gamefiles")


def game_usrdir(folder=None):
    """USRDIR of the chosen PS3 game folder (PS3_GAME, the folder holding it, or USRDIR itself), or None."""
    d = folder or user_paths().get("game")
    if not d:
        return None
    for c in (os.path.join(d, "USRDIR"), os.path.join(d, "PS3_GAME", "USRDIR"), d):
        if os.path.isfile(os.path.join(c, "EBOOT.BIN")) or os.path.isfile(os.path.join(c, "PS3Data.obb")):
            return c
    return None


def param_sfo(usrdir):
    p = os.path.join(os.path.dirname(os.path.abspath(usrdir)), "PARAM.SFO")
    return p if os.path.isfile(p) else None


def set_updates_blocked(usrdir, blocked, log=print):
    """PARAM.SFO of the game folder: APP_VER 99.99 makes the console offer no game update. The original is kept as
    PARAM.SFO.bak; not blocking puts it back."""
    path = param_sfo(usrdir)
    if not path:
        if blocked:
            log("  no PARAM.SFO next to USRDIR: updates not blocked")
        return False
    with open(path, "rb") as f:
        d = bytearray(f.read())
    if d[:4] != b"\0PSF":
        raise RuntimeError("not a PARAM.SFO: " + path)
    keys, data, count = struct.unpack_from("<III", d, 8)
    for i in range(count):
        key_off, _, length, _, data_off = struct.unpack_from("<HHIII", d, 20 + 16 * i)
        end = d.index(0, keys + key_off)
        if d[keys + key_off:end] == b"APP_VER":
            at = data + data_off
            now = bytes(d[at:at + 5])
            if blocked and now != b"99.99":
                if not os.path.exists(path + ".bak"):
                    shutil.copy2(path, path + ".bak")
                d[at:at + 5] = b"99.99"
            elif not blocked and now == b"99.99" and os.path.exists(path + ".bak"):
                shutil.copy2(path + ".bak", path)
                log("  PARAM.SFO restored (the console may offer updates again)")
                return True
            else:
                return False
            with open(path + ".new", "wb") as f:
                f.write(d)
            os.replace(path + ".new", path)
            log("  PARAM.SFO: APP_VER 99.99 (no update prompt)")
            return True
    raise RuntimeError("PARAM.SFO has no APP_VER: " + path)


def resigner():
    """Folder of the user's signing tool (scetool.exe), or None."""
    for d in (os.environ.get("SA_RESIGNER"), user_paths().get("resigner"), RESIGNER):
        if d and os.path.isfile(os.path.join(d, "scetool.exe")):
            return d
    return None
ART = os.path.join(RES, "art")
GAMEFILES = os.environ.get("SA_GAMEFILES") or os.path.join(APPDIR, "gamefiles")   # the user's own PS2 files
SUBST = {"@PLANTS": os.path.join(PATCHDIR, "ps2", "DATA", "PLANTS.DAT"),
         "@SURFINFO": os.path.join(PATCHDIR, "work", "grass", "stock", "data", "surfinfo.dat")}
ORIGINAL_FILES = {        # BLUS31584 as it is on the disc, and the same file decrypted
    "EBOOT.BIN": {"size": 8113656, "crc32": "aa3fbf0e", "md5": "8f05496ba1b674a487520c600fd23d50",
                      "sha1": "2cac172aad06704f7a7d87942d9fe495f4586817",
                      "sha256": "11d6979ad164d0415d494deb9967d0741b7928938cd4522da6343bca211b3ab8"},
    "EBOOT.ELF": {"size": 8111224, "crc32": "f38c7085", "md5": "bd03038835d96c8dfaa9629045bea925",
                      "sha1": "bc1f89226bcab22d4bef2277de918e53b55e2b7f",
                      "sha256": "2a67d40077158c67bb0342e6a4b3f5c4bb766c6fd0038c1b92908e25dd8a55a2"}}
ORIGINAL_ELF_SHA1 = "bc1f89226bcab22d4bef2277de918e53b55e2b7f"     # BLUS31584 EBOOT.BIN, decrypted
RECORD = os.environ.get("SA_RECORD") == "1"                         # development machine only
USE_SLOTS = os.environ.get("SA_NOSLOTS") != "1"
CACHE_MAX = 60
CAP = "0" * 32 + "000000000000003B0000000100040000"
SIGN = ["--sce-type=SELF", "--compress-data=TRUE", "--skip-sections=FALSE", "--key-revision=0A",
        "--self-auth-id=1010000001000003", "--self-app-version=0001000000000000", "--self-vendor-id=01000002",
        "--self-type=APP", "--self-fw-version=0003005500000000", "--self-cap-flags=" + CAP]
NOWIN = 0x08000000 if os.name == "nt" else 0


apply_paths()


# ---------- What a patch can say ----------
# Every field this program reads or knows to ignore. A field that is not here is ignored too, so a patch that depends on
# one gives "min_app": the program that brought it; older ones then leave out this patch alone (HELD) and offer the update.
#   replaces   ids of older patches this one takes the place of (merged or renamed): their saved selection and options move
#              to it, they are not listed any more, and "needs" / "conflicts" that name them mean this one (restore)
#   options    what the user chooses, shown on the patch's card, kept in settings.json "options":
#                {"id": "size", "type": "choice", "default": "big", "en": "Size", "pt": "Tamanho",
#                 "choices": [{"id": "small", "en": "Small", "pt": "Pequeno"}, {"id": "big", ...}]}
#                {"id": "hover", "type": "bool", "default": true, "en": ..., "pt": ..., "replaces": ["old_id"]}
#                {"id": "name", "type": "text", "default": "", "en": ..., "pt": ..., "pattern": "[a-z0-9_]{0,20}"}
#              also "note" / "note_pt": a line below it. Options are shown while their patch is on
#              "replaces" of a bool: after a merge it starts on when the user had one of these old patches on, else off.
#              The value reaches a script as the argument "@OPT:size" (bool: 1 or 0) and a step as ctx.options[id]["size"]
#   args       also "@PATCHES/<file>" (a file that came with the patches) and "@USER:<folder>/<file>" (@USER:ps2/DATA/X.DAT)
#   folders    folders the patch needs besides those of its steps: ps2, pc, gtatool, or one of layout.json
#   files      what it reads in those folders, for the info buttons: {"ps2": ["DATA/X.DAT"]}. A folder that is only here, not in
#              "folders", is optional. What a step reads is said once, in STEP_FILES of gamesteps.py
#   gtatool    oldest GTASAtool it works with, "1.3.0"
#   recipe     files made with GTASAtool alone, no code: patches\\steps\\gamesteps.py
FIELDS = set("""id name group rank order default status scripts args needs conflicts deps summary details data required frozen
version gamefiles recommends indispensable tab min_app replaces steps step good bad contribute addresses pt options folders
files gtatool recipe release author isolated""".split())
NEW_FIELDS = {"replaces", "options", "folders", "files", "gtatool", "recipe"}      # since 3.12.0


class Option:
    """One entry of a patch's "options"."""
    def __init__(self, m):
        self.id, self.type = m["id"], m["type"]
        if not re.fullmatch(r"\w+", self.id) or self.type not in ("choice", "bool", "text"):
            raise ValueError("wrong id or type")
        self.name = (m["en"], m.get("pt") or m["en"])
        self.note = (str(m.get("note") or ""), str(m.get("note_pt") or m.get("note") or ""))
        self.replaces = m.get("replaces") or []
        self.pattern = re.compile(m.get("pattern") or r"[\w .-]{0,60}")
        self.choices = [(c["id"], (c["en"], c.get("pt") or c["en"])) for c in m.get("choices") or []]
        self.default = m["default"]
        if not self.valid(self.default):
            raise ValueError("wrong default")

    def valid(self, v):
        if self.type == "bool":
            return isinstance(v, bool)
        return isinstance(v, str) and (any(v == c for c, _ in self.choices) if self.type == "choice"
                                       else bool(self.pattern.fullmatch(v)))


class Patch:
    def __init__(self, m, path):
        self.path = path
        self.raw = m
        self.id = m["id"]
        self.name = m.get("name", self.id)
        self.group = m.get("group", "Other")
        self.rank = m.get("rank", 100)
        self.order = m.get("order", 1000)
        self.default = m.get("default", False)
        self.status = m.get("status", "untested")
        self.scripts = m.get("scripts", [])
        self.args = m.get("args", [])
        self.needs = m.get("needs") or []
        self.conflicts = m.get("conflicts") or []
        self.deps = m.get("deps", [])
        self.summary = m.get("summary", "")
        self.details = m.get("details", "")
        self.data = m.get("data") or []
        self.required = m.get("required", False)       # cannot be switched off while a patch needs it
        self.frozen = m.get("frozen", False)           # applied from patches\\frozen\\<script>.json (recorded writes)
        self.version = m.get("version", "")
        self.gamefiles = m.get("gamefiles") or []      # the user's own game files it is built from
        self.recommends = m.get("recommends") or []
        self.indispensable = m.get("indispensable", False)
        self.tab = m.get("tab", "gameplay")
        self.min_app = m.get("min_app", "0")           # oldest program that can use it (only when it needs more)
        self.replaces = m.get("replaces") or []        # ids of older patches merged into this one
        self.steps = list(m.get("steps") or ([m["step"]] if m.get("step") else []))   # game folder steps (gamesteps.py)
        self.step = self.steps[0] if self.steps else ""
        self.good = m.get("good") or []
        self.bad = m.get("bad") or []
        self.contribute = m.get("contribute") or []
        self.addresses = m.get("addresses") or []
        self.pt = m.get("pt") or {}
        self.gtatool = m.get("gtatool") or ""
        self.options, defaults = [], {}
        for o in m.get("options") or []:
            try:
                self.options.append(Option(o))
            except (KeyError, TypeError, ValueError, re.error):
                if isinstance(o, dict) and "id" in o:                   # a newer kind: not shown, its default is used
                    defaults[o["id"]] = o.get("default")
        self.fixed_options = defaults
        self.problems = [s for s in self.scripts if not os.path.exists(os.path.join(SCRIPTS, s)) and
                         not (self.frozen and os.path.exists(os.path.join(FREEZE, s[:-3] + ".json")))]
        # the folders / files this patch needs (PS2 game, PC game, GTASAtool): the union over its game steps
        self.folder_needs = set(m.get("folders") or []).union(*(step_code().needs.get(s, set()) for s in self.steps))

    @property
    def uses(self):
        """What the patch reads from the user's folders: folder key -> {"files", "optional", "why": [(en, pt)]}."""
        out, code = {}, step_code()

        def add(folder, files, optional, why=None):
            e = out.setdefault(folder, {"files": [], "optional": True, "why": []})
            e["files"] += [f for f in files or [] if isinstance(f, str) and f not in e["files"]]
            e["optional"] = e["optional"] and optional
            if why:
                e["why"].append(why)
        for s in self.steps:
            need, files = code.needs.get(s, set()), code.files.get(s, {})
            for folder in sorted(set(need) | set(files)):
                add(folder, files.get(folder), folder not in need, code.why.get(s, {}).get(folder))
        own = self.raw.get("files") if isinstance(self.raw.get("files"), dict) else {}
        for folder in list(dict.fromkeys((self.raw.get("folders") or []) + list(own))):
            add(folder, own.get(folder), folder not in (self.raw.get("folders") or []))
        if self.gamefiles:
            add("ps2", self.gamefiles, False)
        for e in out.values():                              # a file of a folder that is listed itself says nothing new
            e["files"] = [f for f in e["files"] if not any(f.startswith(d + "/") for d in e["files"])]
        return out

    def option_values(self, saved):
        """{option id: value}: the saved ones ({patch id: {option id: value}}) that are valid, else the defaults."""
        mine = (saved or {}).get(self.id) or {}
        out = {o.id: mine[o.id] if o.valid(mine.get(o.id)) else o.default for o in self.options}
        return dict(self.fixed_options, **out)

    def docstrings(self):
        out = []
        for s in self.scripts:
            try:
                out.append((s, ast.get_docstring(ast.parse(open(os.path.join(SCRIPTS, s), encoding="utf-8").read())) or ""))
            except Exception as e:
                out.append((s, "(cannot read: %s)" % e))
        return out


# From source on the development machine (SA_PATCHER_HOME is set there) the steps are the master gamesteps.py next to this
# file; everywhere else the ones that came with the patches. SA_STEPS=delivered tests the latter from source.
OWN_STEPS = not FROZEN and os.environ.get("SA_STEPS", "source" if "SA_PATCHER_HOME" in os.environ else "") == "source"


_step_code = None


def step_code(again=False):
    """The game folder steps in use (steploader.Steps): from the patches when they match the manifest, else built in.
    The files are read once; scan() looks at them again."""
    global _step_code
    if again or _step_code is None:
        _step_code = steploader.load(PATCHDIR, MANIFEST, OWN_STEPS)
    return _step_code


def steps_info():
    s = step_code()
    return "step API %d, %d steps from the %s%s" % (steploader.API, len(s.module.ORDER), s.origin,
                                                    " (the patches' own were refused: %s)" % s.error if s.error else "")


def run_steps(steps, usrdir, paths, skin="", log=print, patches=(), progress=lambda i, n, text: None,
              cancelled=lambda: False, options=None):
    """Make the game folder files (USRDIR/mods) of the given steps. paths: the user's folders (ps2, pc, gtatool, ...).
    Returns (text key, args) notes. The ctx fields are STEP_API 1, described in steploader.py."""
    code = step_code()
    if code.error:
        raise RuntimeError(STEPS_REFUSED % code.error)
    if code.unknown(steps):
        raise RuntimeError("unknown step: " + ", ".join(sorted(code.unknown(steps))))
    mine = [p for p in PATCHES if p.id in patches]
    log("  " + steps_info())
    return code.module.run_steps(types.SimpleNamespace(
        api=steploader.API, app_version=APP_VERSION, steps=set(steps), patches=set(patches), usrdir=usrdir,
        data={p.id: p.raw for p in mine}, options={p.id: p.option_values(options) for p in mine},
        paths={k: v for k, v in paths.items() if v}, settings=load_settings(), skin=skin, patchdir=PATCHDIR, scripts=SCRIPTS,
        work=os.path.join(APPDIR, "_work"), log=log, progress=progress, cancelled=cancelled, run_script=run_script,
        source_elf=lambda: source_elf(lambda s: None)))


STEPS_REFUSED = "the files that make the game files were not used: %s. Connect to the internet and update the patches."


LAYOUT = layout.Layout()       # patches\\layout.json
PATCHES = []                   # what the last scan() found
HELD = {}                      # patches that need a newer program: id -> its version. They are left out, the others work
DAMAGED = []                   # files of the patch set that are not the published ones


def scan():
    """All patches in application order. Returns (patches, errors)."""
    global LAYOUT, PATCHES, DAMAGED
    pats, errs = [], []
    step_code(again=True)
    LAYOUT = layout.load(LAYOUT_FILE)
    DAMAGED = damaged()
    HELD.clear()
    RENAMED.clear()
    RENAMED.update(MERGED_2_0)
    if not os.path.isdir(PATCHDIR):
        return [], ["the patches folder is missing: " + PATCHDIR]
    for f in sorted(os.listdir(PATCHDIR)):
        if f.endswith(".json") and f not in ("slots.json", "manifest.json", "layout.json"):
            try:
                with open(os.path.join(PATCHDIR, f), encoding="utf-8") as h:
                    m = json.load(h)
                if isinstance(m, dict) and "id" in m:          # another kind of file: not for this program
                    pats.append(Patch(m, os.path.join(PATCHDIR, f)))
            except Exception as e:
                errs.append("%s: %s" % (f, e))
    gone = {}
    for p in pats:
        for old in p.replaces:
            if old != p.id:
                gone.setdefault(old, []).append(p.id)
    RENAMED.update(gone)
    pats = [p for p in pats if p.id not in gone]
    for p in pats:                                         # an old id in another patch means the one that replaces it
        for field in ("needs", "conflicts", "recommends"):
            setattr(p, field, [i for i in renamed_ids(getattr(p, field)) if i != p.id])
    HELD.update({p.id: p.min_app for p in pats if _vtuple(p.min_app) > _vtuple(APP_VERSION)})
    while True:                                            # and the patches that need them
        more = {p.id: HELD[n] for p in pats if p.id not in HELD for n in p.needs if n in HELD}
        if not more:
            break
        HELD.update(more)
    pats = [p for p in pats if p.id not in HELD]
    for p in pats:
        p.conflicts, p.recommends = ([i for i in ids if i not in HELD] for ids in (p.conflicts, p.recommends))
    ids = [p.id for p in pats]
    for i in set(ids):
        if ids.count(i) > 1:
            errs.append("id '%s' is used by %d files" % (i, ids.count(i)))
    known = set(ids)
    for p in pats:
        for n in p.needs + p.conflicts:
            if n not in known:
                errs.append("%s refers to unknown patch '%s'" % (p.id, n))
    pats.sort(key=lambda p: (p.order, p.id))
    PATCHES = pats
    return pats, errs


def display(pats):
    """Patches in the order the list shows them: tab, group (layout.json; a group it does not have goes last, by its best
    patch), importance."""
    best = {}
    for p in pats:
        k = (p.tab, p.group.lower())
        best[k] = min(best.get(k, (p.rank, p.order)), (p.rank, p.order))
    return sorted(pats, key=lambda p: (LAYOUT.place(p.tab, p.group), best[p.tab, p.group.lower()], p.group.lower(),
                                       p.rank, p.order, p.id))


def sections(pats, tab):
    """[(group, patches)] of a tab, in the order the list shows them."""
    out = []
    for p in display(pats):
        if p.tab == tab:
            if not out or out[-1][0].lower() != p.group.lower():
                out.append((p.group, []))
            out[-1][1].append(p)
    return out


def folder_users(pats, key):
    """[(patch, what it reads there)] of the patches that use the folder key; those that cannot do without it first."""
    out = [(p, p.uses[key]) for p in display(pats) if key in p.uses]
    return sorted(out, key=lambda x: x[1]["optional"])


def missing_files(p):
    """The game files patch p needs that are not in the gamefiles folder."""
    have = []
    for rel in p.gamefiles:
        d = GAMEFILES
        for part in rel.split("/"):
            try:
                names = {n.lower(): n for n in os.listdir(d)}
            except OSError:
                names = {}
            if part.lower() not in names:
                have.append(rel)
                break
            d = os.path.join(d, names[part.lower()])
    return have


# Old id -> the patches that took its place: merged in ps2cars 2.0.0 (its JSON has no "replaces"), then every "replaces"
MERGED_2_0 = {i: ["ps2cars"] for i in ("carrefl", "carlight", "carspeconly", "carfxps2")}
RENAMED = dict(MERGED_2_0)


def renamed_ids(ids):
    """The ids with the replaced patches renamed (also twice: a -> b -> c), in the same order, without repeats (None stays
    None)."""
    if ids is None:
        return None
    out = []

    def add(i, seen):
        if i in RENAMED and i not in seen:
            for new in RENAMED[i]:
                add(new, seen | {i})
        elif i not in out:
            out.append(i)
    for i in ids:
        add(i, frozenset())
    return out


def restore(saved, pats):
    """What settings.json (or the window, before an update) says about patches, in today's ids: (on, known, options).
    on: the patches that are on (None: never chosen); a new patch is on when one of those it replaces was on.
    known: the patches the user has seen; one that replaces a seen one is not new, so it stays off if the old ones were off.
    options: a replaced patch's values go to the options of the same id in the new one, unless that has its own."""
    on, known = saved.get("on"), saved.get("known")
    options = {i: dict(v) for i, v in (saved.get("options") or {}).items() if isinstance(v, dict)}
    was_on, seen = set(on or []), set(on or []) | set(known or [])
    by = {p.id: p for p in pats}
    for old in [i for i in options if i in RENAMED]:
        values = options.pop(old)
        for new in renamed_ids([old]):
            if new in by:
                mine = options.setdefault(new, {})
                for o in by[new].options:
                    if o.id in values and o.valid(values[o.id]):
                        mine.setdefault(o.id, values[o.id])
    for p in pats:
        for o in p.options:
            if o.type == "bool" and seen & set(o.replaces):
                options.setdefault(p.id, {}).setdefault(o.id, bool(was_on & set(o.replaces)))
    return renamed_ids(on), renamed_ids(known), options


def closure(pats, on):
    by = {p.id: p for p in pats}
    out, todo = set(on), list(on)
    while todo:
        p = by.get(todo.pop())
        for n in (p.needs if p else []):
            if n not in out:
                out.add(n)
                todo.append(n)
    return out


def conflicts_of(pats, pid):
    """Every patch that cannot be used with pid, declared on either side (pid lists it, or it lists pid)."""
    by = {p.id: p for p in pats}
    out = set(by[pid].conflicts) if pid in by else set()
    out |= {q.id for q in pats if pid in q.conflicts}
    out.discard(pid)
    return out


def dependents(pats, pid):
    """The patches that need pid, directly or through other patches."""
    out, todo = set(), [pid]
    while todo:
        x = todo.pop()
        for p in pats:
            if x in p.needs and p.id not in out:
                out.add(p.id)
                todo.append(p.id)
    return out


def unmet(p, valid):
    """The folder keys (sorted) patch p needs that valid(key) says are not there."""
    return sorted(k for k in p.folder_needs if not valid(k))


def drop_unmet(pats, on, valid):
    """(kept, dropped): on without the patches whose folders are not valid, and without what needs them."""
    by = {p.id: p for p in pats}
    kept, dropped = set(on), set()
    while True:
        bad = {i for i in kept if i in by and unmet(by[i], valid)} | {i for i in kept if i not in by}
        bad |= {i for i in kept if i in by and any(n not in kept for n in by[i].needs)}
        if not bad:
            return kept, dropped
        kept -= bad
        dropped |= bad


def resolve_conflicts(pats, on):
    """(kept, dropped): on with every conflicting pair settled (saved settings from before both-way conflicts).
    The patch that declares the conflict stays (it is the larger one, e.g. ps2map over prelit); when both declare it,
    the one first in the patch order stays. What needs a dropped patch goes too."""
    by = {p.id: p for p in pats}
    rank = {p.id: n for n, p in enumerate(pats)}
    kept, dropped = set(on), set()
    for i in sorted(kept, key=lambda x: rank.get(x, 0)):
        if i not in kept or i not in by:
            continue
        for c in sorted(conflicts_of(pats, i), key=lambda x: rank.get(x, 0)):
            if c not in kept:
                continue
            i_declares, c_declares = c in by[i].conflicts, c in by.get(c, by[i]).conflicts and i in by[c].conflicts
            loser = i if (c_declares and not i_declares) else c
            drop = {loser} | (dependents(pats, loser) & kept)
            kept -= drop
            dropped |= drop
            if loser == i:
                break
    return kept, dropped


def turn_on(pats, on, pid, valid):
    """Turning pid on. Returns (new_on, dropped_by_conflict, missing): missing is [(patch id, folder key)] for the
    patches that would come on (pid and what it needs) and lack a folder; then nothing changes."""
    by = {p.id: p for p in pats}
    add = closure(pats, {pid})
    missing = [(a, k) for a in sorted(add) if a in by for k in unmet(by[a], valid)]
    if missing:
        return set(on), set(), missing
    new, dropped = set(on), set()
    for a in add:
        for c in conflicts_of(pats, a):
            if c in new:
                drop = {c} | (dependents(pats, c) & new)
                new -= drop
                dropped |= drop
    new |= add
    return new, dropped, []


def check(pats, on):
    by = {p.id: p for p in pats}
    errs = [DAMAGED_TEXT % ", ".join(DAMAGED[:3])] if DAMAGED else []
    seen = set()
    for i in on:
        p = by.get(i)
        if not p:
            errs.append("unknown patch " + i)
            continue
        for n in p.needs:
            if n not in on:
                errs.append("%s needs %s" % (p.name, by[n].name if n in by else n))
        for c in conflicts_of(pats, i):
            if c in on and frozenset((i, c)) not in seen:
                seen.add(frozenset((i, c)))
                errs.append("%s cannot be used with %s" % (p.name, by[c].name if c in by else c))
        for s in p.problems:
            errs.append("%s: script %s is missing" % (p.name, s))
        for s in step_code().unknown(p.steps) if not step_code().error else []:
            errs.append("%s: the step %s is unknown: update the patches and SA_Patcher" % (p.name, s))
        tool = user_paths().get("gtatool") if p.gtatool else None
        if tool and os.path.isfile(tool) and _vtuple(gtatool_version(tool)) < _vtuple(p.gtatool):
            errs.append("%s needs GTASAtool %s or later (yours is %s)" % (p.name, p.gtatool, gtatool_version(tool)))
        miss = missing_files(p)
        if miss:
            errs.append("%s: put your own PS2 files in the gamefiles folder (missing %s%s)" % (
                p.name, miss[0], " and %d more" % (len(miss) - 1) if len(miss) > 1 else ""))
    makes = sorted(by[i].name for i in on if i in by and by[i].steps)
    if makes and step_code().error:
        errs.append("%s: %s" % (", ".join(makes), STEPS_REFUSED % step_code().error))
    return errs


_tool_version = {}


def gtatool_version(tool):
    """The version of the user's GTASAtool. 1.3.0 and older do not say it: told by a command 1.3.0 brought."""
    key = (tool, os.path.getmtime(tool))
    if key not in _tool_version:
        try:
            r = subprocess.run([tool, "--version"], capture_output=True, text=True, errors="replace", timeout=20,
                               creationflags=NOWIN, stdin=subprocess.DEVNULL)
            text = r.stdout + r.stderr
        except (OSError, subprocess.TimeoutExpired):
            text = ""
        said = re.match(r"\D{0,20}(\d+\.\d+\.\d+)", text)
        _tool_version[key] = said[1] if said else "1.3.0" if "game cinfo" in text else "1.2.0"
    return _tool_version[key]


# What must be in a folder the user picks (paths below it); patches\\layout.json can change these and add folders
FOLDER_FILES = {"ps2": ["DATA/PLANTS.DAT", "DATA/SURFINFO.DAT", "MODELS/PARTICLE.TXD", "MODELS/GRASS/GRASS2_1.DFF"],
                "pc": ["models/gta3.img", "models/gta_int.img"]}


def folder_fault(key, path):
    """What is wrong with the folder or file picked for key: "" if nothing, "file" if it is not there, else the first
    file missing in it."""
    entry = LAYOUT.folders.get(key, {})
    if entry.get("kind") == "file" or key == "gtatool":
        return "" if os.path.isfile(path) else "file"
    if not os.path.isdir(path):
        return "file"
    for rel in entry.get("files") or FOLDER_FILES.get(key, []):
        if not os.path.exists(os.path.join(path, *rel.split("/"))):
            return rel
    return ""


def plan(pats, on):
    return [(p, s) for p in pats if p.id in on for s in p.scripts]


# ---------- the user's EBOOT ----------
def find_source():
    """The user's original EBOOT: the one chosen; else the game folder's EBOOT.BIN.bak (the original this program put
    aside); else one next to the program; else the game folder's EBOOT.BIN. None if there is none."""
    usr = game_usrdir()
    spots = [os.environ.get("SA_EBOOT"), user_paths().get("eboot")]
    spots += [os.path.join(usr, "EBOOT.BIN.bak")] if usr else []
    spots += [os.path.join(APPDIR, "EBOOT.BIN"), os.path.join(APPDIR, "EBOOT.ELF")]
    spots += [os.path.join(usr, "EBOOT.BIN")] if usr else []
    for p in spots:
        if p and os.path.isfile(p):
            return p
    return None


_facts = {}


def file_facts(path):
    """Size and hashes of a file (kept until it changes)."""
    st = os.stat(path)
    key = (path, st.st_mtime_ns, st.st_size)
    if key not in _facts:
        with open(path, "rb") as f:
            d = f.read()
        _facts.clear()
        _facts[key] = {"size": len(d), "crc32": "%08x" % zlib.crc32(d), "md5": hashlib.md5(d).hexdigest(),
                       "sha1": hashlib.sha1(d).hexdigest(), "sha256": hashlib.sha256(d).hexdigest()}
    return _facts[key]


def _scetool(args):
    return subprocess.run([os.path.join(resigner(), "scetool.exe")] + args, cwd=resigner(), capture_output=True,
                          text=True, creationflags=NOWIN)


def is_original(path):
    """Whether path is the unmodified original EBOOT (needs the resigner for an encrypted one)."""
    try:
        source_elf(lambda s: None, path)
        return True
    except (RuntimeError, OSError):
        return False


def source_elf(log=print, src=None):
    """The decrypted original EBOOT (bytes). Raises RuntimeError with a message for the user."""
    src = src or find_source()
    if not src:
        raise RuntimeError("Put your own original EBOOT.BIN (GTA San Andreas PS3, BLUS31584) next to SA_Patcher.exe.")
    data = open(src, "rb").read()
    if data[:4] == b"\x7fELF":
        elf = data
    else:
        if data[:4] != b"SCE\0":
            raise RuntimeError("%s is not a PS3 EBOOT." % src)
        key = hashlib.sha1(data).hexdigest()
        cached = os.path.join(CACHE, "src_" + key + ".elf.z")
        if os.path.exists(cached):
            elf = zlib.decompress(open(cached, "rb").read())
        else:
            if not resigner():
                raise RuntimeError("EBOOT.BIN needs the resigner to be decrypted: put the resigner folder (scetool.exe) "
                                   "next to SA_Patcher.exe, or put a decrypted EBOOT.ELF there instead.")
            SCETOOL = resigner()
            tag = "src%d" % os.getpid()
            try:
                open(os.path.join(SCETOOL, tag + ".BIN"), "wb").write(data)
                r = _scetool(["--decrypt", tag + ".BIN", tag + ".elf"])
                out = os.path.join(SCETOOL, tag + ".elf")
                if r.returncode or not os.path.exists(out):
                    raise RuntimeError("Could not decrypt %s:\n%s" % (src, (r.stdout + r.stderr)[-1500:]))
                elf = open(out, "rb").read()
            finally:
                for f in (tag + ".BIN", tag + ".elf"):
                    try:
                        os.remove(os.path.join(SCETOOL, f))
                    except OSError:
                        pass
            os.makedirs(CACHE, exist_ok=True)
            open(cached, "wb").write(zlib.compress(elf, 1))
    if hashlib.sha1(elf).hexdigest() != ORIGINAL_ELF_SHA1:
        raise RuntimeError("%s is not the original EBOOT of GTA San Andreas PS3 (BLUS31584).\n"
                           "Use the unmodified EBOOT.BIN from the game (not an already patched one)." % src)
    log("  source: %s (original BLUS31584, verified)" % src)
    return elf


# ---------- running one script ----------
def _h(*parts):
    h = hashlib.sha1()
    for x in parts:
        h.update(x if isinstance(x, bytes) else str(x).encode())
        h.update(b"\0")
    return h.hexdigest()


def _filehash(path):
    try:
        return hashlib.sha1(open(path, "rb").read()).hexdigest()
    except OSError:
        return "missing"


def _local_imports(script):
    out = []
    try:
        for m in re.findall(r"^\s*(?:import|from)\s+([\w, ]+)", open(os.path.join(SCRIPTS, script), encoding="utf-8").read(), re.M):
            for n in m.replace(" ", "").split(","):
                if n and os.path.exists(os.path.join(SCRIPTS, n + ".py")):
                    out.append(n + ".py")
    except OSError:
        pass
    return out


def run_script(script, inp, out, args, env, tools):
    """Run one patch script in this process. Returns its output text; raises RuntimeError on failure."""
    path = os.path.join(SCRIPTS, script)
    saved = (list(sys.argv), list(sys.path), os.getcwd(), dict(os.environ))
    for name, mod in list(sys.modules.items()):           # scripts' own modules start fresh (cavelib reads env)
        f = getattr(mod, "__file__", None) or ""
        if f and os.path.normcase(os.path.dirname(os.path.abspath(f))) == os.path.normcase(SCRIPTS):
            del sys.modules[name]
    buf = io.StringIO()
    os.environ.update(env)
    sys.argv = [path, inp, out] + list(args)
    sys.path.insert(0, SCRIPTS)
    os.chdir(SCRIPTS)
    tools.install()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                runpy.run_path(path, run_name="__main__")
            except SystemExit as e:
                if e.code not in (None, 0):
                    raise RuntimeError("exit code %s" % e.code)
    except Exception as e:
        raise RuntimeError("%s failed: %s\n%s\n%s" % (script, e, buf.getvalue()[-3000:], traceback.format_exc()[-3000:]))
    finally:
        tools.uninstall()
        sys.argv[:] = saved[0]
        sys.path[:] = saved[1]
        os.chdir(saved[2])
        os.environ.clear()
        os.environ.update(saved[3])
    return buf.getvalue()


def _cache_get(key):
    p = os.path.join(CACHE, key + ".z")
    if os.path.exists(p):
        os.utime(p)
        blob = zlib.decompress(open(p, "rb").read())
        n = int.from_bytes(blob[:4], "big")
        return blob[4:4 + n], (blob[4 + n:] or None)
    return None


def _cache_put(key, elf, syms):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, key + ".z")
    tmp = p + ".tmp"
    open(tmp, "wb").write(zlib.compress(len(elf).to_bytes(4, "big") + elf + (syms or b""), 1))
    os.replace(tmp, p)
    entries = sorted((os.path.getmtime(os.path.join(CACHE, e)), e) for e in os.listdir(CACHE)
                     if e.endswith(".z") and not e.startswith("src_"))
    for _, e in entries[:-CACHE_MAX]:
        try:
            os.remove(os.path.join(CACHE, e))
        except OSError:
            pass


def cache_size():
    n = total = 0
    if os.path.isdir(CACHE):
        for e in os.listdir(CACHE):
            n += 1
            total += os.path.getsize(os.path.join(CACHE, e))
    return n, total


def clear_cache():
    shutil.rmtree(CACHE, ignore_errors=True)


def _args(p, run, options):
    """(arguments for the patch's scripts, the same as text for the cache key). The @ names: "What a patch can say"."""
    values, out, key = p.option_values(options), [], []
    for a in p.args:
        text = a
        if a in SUBST:
            a = SUBST[a]
        elif a == "@WORK":
            a = os.path.join(run, "gen")
        elif a.startswith("@OPT:"):
            v = values[a[5:]]
            a = text = str(int(v)) if isinstance(v, bool) else str(v)
        elif a.startswith("@PATCHES/") and safe_rel(a[9:]):
            a = os.path.join(PATCHDIR, *a[9:].split("/"))
        elif a.startswith("@USER:") and safe_rel(a[6:]):
            folder, _, rel = a[6:].partition("/")
            if folder not in user_paths():
                raise RuntimeError("%s needs your %s folder" % (p.name, folder))
            a = os.path.join(user_paths()[folder], *rel.split("/"))
        elif a.startswith("@"):
            raise RuntimeError("%s: this program does not know the argument %s" % (p.name, a))
        out.append(a)
        key.append(text)
    return out, " ".join(key)


def build(pats, on, log=print, progress=lambda i, n, text: None, use_cache=True, cancel=lambda: False, measure=None,
          options=None):
    """Patched ELF bytes for the selection (ids). measure: dict filled with code bytes each script added.
    options: {patch id: {option id: value}}, the defaults where it says nothing."""
    errs = check(pats, on)
    if errs:
        raise RuntimeError("\n".join(errs))
    steps = plan(pats, on)
    cur = source_elf(log)
    run = os.path.join(WORK, "%s_%d" % (time.strftime("%Y%m%d_%H%M%S"), os.getpid()))
    os.makedirs(run, exist_ok=True)
    syms_path = os.path.join(run, "syms.json")
    env = {"PATCH_NEWSEG": "1", "PATCH_SYMS": syms_path}
    if USE_SLOTS:
        env["PATCH_SLOTS"] = SLOTS
    tools = toolcache.ToolCache(TOOLCACHE, [PATCHDIR], [run, tempfile.gettempdir()], "record" if RECORD else "replay")
    key = _h("src", ORIGINAL_ELF_SHA1, _filehash(os.path.join(SCRIPTS, "cavelib.py")), _filehash(SLOTS), USE_SLOTS)
    try:
        for i, (p, s) in enumerate(steps):
            if cancel():
                raise RuntimeError("cancelled")
            frozen = os.path.join(FREEZE, s[:-3] + ".json") if p.frozen else None
            files = [s] + _local_imports(s) + ([] if frozen else p.deps)
            args, argkey = _args(p, run, options)
            game = [_filehash(os.path.join(GAMEFILES, f)) for f in p.gamefiles]
            key = _h(key, s, argkey, *game, *([_filehash(frozen)] if frozen else
                     [f + _filehash(os.path.join(SCRIPTS, f)) for f in files] + [_filehash(a) for a in args if os.path.isfile(a)]))
            progress(i, len(steps), "%s: %s" % (p.name, s))
            hit = _cache_get(key) if use_cache and measure is None else None
            if hit:
                cur, syms = hit
                if syms is not None:
                    open(syms_path, "wb").write(syms)
                elif os.path.exists(syms_path):
                    os.remove(syms_path)
                log("  %-28s %-26s cached" % (p.name[:28], s[:-3]))
                continue
            if frozen and not RECORD:
                if not os.path.exists(frozen):
                    raise RuntimeError("%s: recorded patch %s is missing (update the patches)" % (p.name, frozen))
                cur = freeze_apply(cur, json.load(open(frozen, encoding="utf-8")), s, env)
                log("  %-28s %-26s applied (recorded)" % (p.name[:28], s[:-3]))
                if use_cache:
                    _cache_put(key, cur, open(syms_path, "rb").read() if os.path.exists(syms_path) else None)
                continue
            inp, out = os.path.join(run, "in%02d.elf" % i), os.path.join(run, "step%02d.elf" % i)
            open(inp, "wb").write(cur)
            if "@WORK" in p.args:
                os.makedirs(os.path.join(run, "gen"), exist_ok=True)
            t = time.time()
            text = run_script(s, inp, out, args, env, tools)
            if not os.path.exists(out):
                raise RuntimeError("%s (%s) wrote no output:\n%s" % (p.name, s, text[-3000:]))
            new = open(out, "rb").read()
            if measure is not None:
                measure[s] = max(measure.get(s, 0), _newseg_size(new) - _newseg_size(cur))
            if frozen and USE_SLOTS:
                freeze_record(cur, new, s, frozen, env)
            cur = new
            last = (text.strip().splitlines() or [""])[-1]
            log("  %-28s %-26s %5.1fs  %s" % (p.name[:28], s[:-3], time.time() - t, last[:70]))
            if use_cache:
                _cache_put(key, cur, open(syms_path, "rb").read() if os.path.exists(syms_path) else None)
        progress(len(steps), len(steps), "finishing")
        d = bytearray(cur)
        saved_env = dict(os.environ)
        os.environ.update(env)
        sys.modules.pop("cavelib", None)
        sys.path.insert(0, SCRIPTS)
        try:
            import cavelib
            cavelib.finish(d)
        finally:
            sys.path.remove(SCRIPTS)
            sys.modules.pop("cavelib", None)
            os.environ.clear()
            os.environ.update(saved_env)
        return bytes(d)
    finally:
        shutil.rmtree(run, ignore_errors=True)


NEWBASE = 0xC30000


def _hdr(elf, i):
    return struct.unpack_from(">IIQQQQQQ", elf, struct.unpack_from(">Q", elf, 32)[0] + 56 * i)


def _with_cavelib(script, env, fn):
    """Run fn(cavelib) as if inside the script (its slot, the build's environment)."""
    saved = (list(sys.argv), dict(os.environ))
    sys.modules.pop("cavelib", None)
    sys.path.insert(0, SCRIPTS)
    os.environ.update(env)
    sys.argv[:] = [os.path.join(SCRIPTS, script)]
    try:
        import cavelib
        return fn(cavelib)
    finally:
        sys.path.remove(SCRIPTS)
        sys.modules.pop("cavelib", None)
        sys.argv[:] = saved[0]
        os.environ.clear()
        os.environ.update(saved[1])


def freeze_diff(inp, out, script):
    """What a script did to the ELF: byte runs in the original file area (file offsets) + its block in the new segment."""
    ph, = struct.unpack_from(">Q", inp, 32)
    phnum, = struct.unpack_from(">H", inp, 56)
    hi, ho = _hdr(inp, 2), _hdr(out, 2)
    assert ho[3] == NEWBASE, "the script did not use the new segment"
    limit = hi[2] if hi[3] == NEWBASE else struct.unpack_from(">Q", inp, 40)[0]
    skip = [(40, 48), (ph, ph + 56 * phnum)]
    runs, i = [], 0
    while i < limit:
        if inp[i:i + 4096] == out[i:i + 4096]:
            i += 4096
            continue
        end = min(i + 4096, limit)
        while i < end:
            if inp[i] != out[i] and not any(a <= i < b for a, b in skip):
                st = i
                while i < limit and inp[i] != out[i] and not any(a <= i < b for a, b in skip):
                    i += 1
                runs.append([st, out[st:i].hex()])
            else:
                i += 1
    slot = json.load(open(SLOTS))[script]
    start, stop = slot[0], min(slot[0] + slot[1], NEWBASE + ho[5])
    new = [start, out[ho[2] + start - NEWBASE:ho[2] + stop - NEWBASE].hex()] if stop > start else None
    old_new = inp[hi[2]:hi[2] + hi[5]] if hi[3] == NEWBASE else b""
    out_new = bytearray(out[ho[2]:ho[2] + ho[5]])
    if new:
        out_new[start - NEWBASE:stop - NEWBASE] = bytes(stop - start)
    assert bytes(out_new[:len(old_new)]) == old_new and not any(out_new[len(old_new):]), \
        "%s wrote outside its slot" % script
    return {"script": script, "text": runs, "new": new}


def freeze_apply(cur, rec, script, env):
    d = bytearray(cur)
    areas = {"new": bytearray.fromhex(rec["new"][1]) if rec["new"] else bytearray()}
    for n, (off, hx) in enumerate(rec["text"]):
        areas["text%d" % n] = bytearray.fromhex(hx)
    if rec.get("fill"):
        fill_gamedata(areas, rec["fill"])
    for n, (off, hx) in enumerate(rec["text"]):
        b = areas["text%d" % n]
        d[off:off + len(b)] = b

    def go(cavelib):
        cavelib._ensure(d)
        if rec["new"]:
            va = rec["new"][0]
            cavelib.cave(d)
            cavelib.commit(d, va, bytes(areas["new"]))
    _with_cavelib(script, env, go)
    return bytes(d)


def _gamedata():
    sys.modules.pop("gamedata", None)
    sys.modules.pop("grassvar_ps2", None)
    sys.path.insert(0, SCRIPTS)
    try:
        import gamedata
        return gamedata.blocks(GAMEFILES)
    finally:
        sys.path.remove(SCRIPTS)


def fill_gamedata(areas, fill, log=None):
    """Put the user's game data back into the blanked regions of a recorded patch."""
    blocks = _gamedata()
    other = set()
    for area, off, name, sha in fill:
        b = blocks.get(name)
        if b is None:
            raise RuntimeError("your PS2 files do not describe the same grass (%s is missing)" % name)
        if off + len(b) > len(areas[area]) or any(areas[area][off:off + len(b)]):
            raise RuntimeError("your PS2 files do not fit the recorded patch (%s has another size)" % name)
        areas[area][off:off + len(b)] = b
        if hashlib.sha1(b).hexdigest() != sha:
            other.add(name)
    if other:
        print("note: your PS2 files differ from the ones the patch was tested with (%s)" % ", ".join(sorted(other)))


def freeze_record(inp, out, script, path, env):
    """Development machine: store what the script did; it must be the same for every selection and replay exactly."""
    rec = freeze_diff(inp, out, script)
    if freeze_apply(inp, rec, script, env) != out:
        raise RuntimeError("%s: recorded writes do not reproduce the script's output" % script)
    if os.path.exists(path):
        old = json.load(open(path, encoding="utf-8"))
        if old != rec:
            raise RuntimeError("%s: its effect depends on the other patches; it cannot be frozen" % script)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(rec, open(path, "w", encoding="utf-8"))


def _newseg_size(elf):
    """filesz of program header 2 when it is the new code segment."""
    ph = struct.unpack_from(">Q", elf, 32)[0]
    h = struct.unpack_from(">IIQQQQQQ", elf, ph + 56 * 2)
    return h[5] if h[3] == 0xC30000 else 0


def sign(elf, log=print):
    """Signed EBOOT.BIN bytes (resigner = scetool, key rev 0A, fw 3.55); decrypted back and compared before returning.
    None when there is no resigner folder: the build is then saved unsigned (EBOOT.ELF)."""
    SCETOOL = resigner()
    if not SCETOOL:
        log("  no resigner folder next to SA_Patcher.exe: saving the patched EBOOT.ELF unsigned")
        return None
    tag = "pk%d" % os.getpid()
    e, b, back = tag + ".elf", tag + ".BIN", tag + "_back.elf"
    try:
        open(os.path.join(SCETOOL, e), "wb").write(elf)
        r = _scetool(SIGN + ["--encrypt", e, b])
        if r.returncode or not os.path.exists(os.path.join(SCETOOL, b)):
            raise RuntimeError("scetool encrypt failed:\n" + r.stdout[-2000:] + r.stderr[-2000:])
        r = _scetool(["--decrypt", b, back])
        if r.returncode or open(os.path.join(SCETOOL, back), "rb").read() != elf:
            raise RuntimeError("signature check failed: the decrypted EBOOT differs from the patched ELF")
        log("  signed and verified (decrypt round trip identical)")
        return open(os.path.join(SCETOOL, b), "rb").read()
    finally:
        for f in (e, b, back):
            try:
                os.remove(os.path.join(SCETOOL, f))
            except OSError:
                pass


def clean_name(name):
    """What can be the name of a build's folder; "" when nothing is left."""
    return "".join(ch for ch in name.strip() if ch.isalnum() or ch in "_-. ").strip(" .")[:60]


def free_name(name):
    """name, or name2, name3... when there is a build of that name already (test1: test1_2)."""
    n, k = name, 1
    while os.path.exists(os.path.join(OUTDIR, n)):
        k += 1
        n = "%s%s%d" % (name, "_" if name[-1:].isdigit() else "", k)
    return n


def replace_eboot(usrdir, binary, log=print):
    """Put the build in the game folder. The unpatched EBOOT.BIN is kept as EBOOT.BIN.bak (never overwritten by a
    patched one); a patched one with no original set aside is kept once as EBOOT.BIN.prev."""
    target = os.path.join(usrdir, "EBOOT.BIN")
    if os.path.exists(target) and not os.path.exists(target + ".bak"):
        if is_original(target):
            shutil.copy2(target, target + ".bak")
            log("  original EBOOT.BIN kept as EBOOT.BIN.bak")
        elif not os.path.exists(target + ".prev"):
            shutil.copy2(target, target + ".prev")
            log("  the old EBOOT.BIN was not the original: kept as EBOOT.BIN.prev")
    tmp = target + ".new"
    with open(tmp, "wb") as f:
        f.write(binary)
    os.replace(tmp, target)
    with open(target, "rb") as f:
        if f.read() != binary:
            raise RuntimeError("installed copy differs: " + target)
    log("  installed %s" % target)


def make_minfo(usrdir, gtatool, log=print):
    """mods/models/MINFO.BIN for the game's archives plus its mods folder (GTASAtool game minfo). Returns a note."""
    import subprocess
    r = subprocess.run([gtatool, "game", "minfo", usrdir], capture_output=True, text=True, errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for line in (r.stdout + r.stderr).strip().splitlines():
        log("  minfo: " + line)
    if r.returncode not in (0, 1):
        raise RuntimeError("GTASAtool game minfo failed (code %d):\n%s" % (r.returncode, (r.stdout + r.stderr)[-1500:]))
    if r.returncode == 1:
        return ("minfo_case", ())
    return ("minfo_same", ()) if "no mods/models/MINFO.BIN needed" in r.stdout else ("minfo_done", ())


class _NoTools:
    def install(self):
        pass

    def uninstall(self):
        pass


def make_carfx_cache(usrdir, log=print):
    """mods/PS3Cache.dat with the PS2 car shaders (patch_carfxcache.py), made from the game's own PS3Cache.dat in its
    .obb archives. An existing mods copy that is not ours is kept as .bak once. Returns a note."""
    import zipfile
    stock = None
    for n in sorted(os.listdir(usrdir)):
        if n.lower().endswith((".obb", ".zip")):
            with zipfile.ZipFile(os.path.join(usrdir, n)) as z:
                hit = [i for i in z.namelist() if i.lower() == "ps3cache.dat"]
                if hit:
                    stock = z.read(hit[0])
                    break
    if stock is None:
        loose = os.path.join(usrdir, "PS3Cache.dat")
        if not os.path.isfile(loose):
            raise RuntimeError("the game folder has no PS3Cache.dat (in its .obb archives)")
        stock = open(loose, "rb").read()
    run = os.path.join(WORK, "carfx_%d" % os.getpid())
    os.makedirs(run, exist_ok=True)
    inp, out = os.path.join(run, "stock.dat"), os.path.join(run, "carfx.dat")
    open(inp, "wb").write(stock)
    text = run_script("patch_carfxcache.py", inp, out, [], {}, _NoTools())
    log("  carfx: " + (text.strip().splitlines() or [""])[-1])
    target = os.path.join(usrdir, "mods", "PS3Cache.dat")
    new = open(out, "rb").read()
    if os.path.exists(target):
        old = open(target, "rb").read()
        if old == new:
            return ("carfx_done", ())
        if not os.path.exists(target + ".bak"):
            shutil.copy2(target, target + ".bak")
            log("  carfx: the previous mods/PS3Cache.dat is kept as PS3Cache.dat.bak")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    open(target, "wb").write(new)
    shutil.rmtree(run, ignore_errors=True)
    return ("carfx_done", ())


def save(name, elf, binary, pats, on, install=None, log=print, options=None):
    """EBOOTs\\NAME\\EBOOT.BIN + patches.txt (which patches it has); with install, also put into that game folder."""
    name = free_name(name)
    d = os.path.join(OUTDIR, name)
    os.makedirs(d, exist_ok=True)
    if binary is None:                                 # no resigner: unsigned ELF, the user signs it
        pb = os.path.join(d, "EBOOT.ELF")
        open(pb, "wb").write(elf)
        lines = ["%s  built %s" % (name, time.strftime("%Y-%m-%d %H:%M")),
                 "UNSIGNED: sign EBOOT.ELF with a resigner (scetool: key rev 0A, fw 3.55, cap flags ...3B) to get EBOOT.BIN",
                 "sha1 EBOOT.ELF %s" % hashlib.sha1(elf).hexdigest(), "patches:"]
    else:
        pb = os.path.join(d, "EBOOT.BIN")
        open(pb, "wb").write(binary)
        lines = ["%s  built %s" % (name, time.strftime("%Y-%m-%d %H:%M")),
                 "sha1 EBOOT.BIN %s" % hashlib.sha1(binary).hexdigest(), "patches:"]
    lines.insert(1, "made with SA Patcher %s, %d patches" % (APP_VERSION, sum(p.id in on for p in pats)))
    for p in display(pats):
        if p.id in on:
            lines.append("  %-14s %-8s %s" % (p.id, p.version, p.name))
            values = p.option_values(options)
            for o in p.options:
                v = values[o.id]
                v = ("on" if v else "off") if o.type == "bool" else dict((c, t[0]) for c, t in o.choices).get(v, v)
                lines.append("  %-14s %-8s   %s: %s" % ("", "", o.name[0], v or "-"))
    data = [x for p in display(pats) if p.id in on for x in p.data]
    if data:
        lines += ["", "game files these patches expect (USRDIR/mods):"] + ["  " + x for x in data]
    open(os.path.join(d, "patches.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    log("  wrote %s" % pb)
    if install and binary is None:
        log("  not installed: the build is unsigned (no resigner folder)")
        install = None
    if install:
        base = game_usrdir(install)
        if not base:
            raise RuntimeError("not a game folder (no PS3_GAME\\USRDIR with EBOOT.BIN): " + install +
                               "\nThe build itself was saved: " + pb)
        replace_eboot(base, binary, log)
    return name, d, pb


# ---------- patches from GitHub ----------
APP_VERSION = "3.12.0"
REPO = "phoonsz/GTASApatcher"         # was phoonsz/sa_patches; GitHub redirects the former name
RAW = "https://raw.githubusercontent.com/%s/main/patches/" % REPO
PUBLISH_SKIP = ("_cache", "_work", "_errors.log", "ps2", "work", "_hidden_ps2", "_hidden_work", ".git", "manifest.json", "app", "docs", "tools", "__pycache__", "_download", "record.stamp")


def _vtuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


DATA_APP = "3.12.0"            # the first program that takes steps, layout and NEW_FIELDS from the patches


def min_app(pats):
    """Oldest program that can use the whole set. Before 3.12.0 a program knows only its own steps and fields, and reads
    every JSON of patches\\ as a patch. From 3.12.0 on this never grows by itself: a patch that needs more says so in its
    own "min_app", and older programs leave out that patch only (HELD). To cut them all off: MIN_APP in gamesteps.py."""
    need = [steploader.constant(os.path.join(PATCHDIR, "steps", "gamesteps.py"), "MIN_APP") or "0"]
    old = {v: set(names.split()) for v, names in steploader.OLD_STEPS.items()}
    if os.path.exists(LAYOUT_FILE):
        need.append(DATA_APP)
    for p in pats:
        need.append(min(p.min_app, DATA_APP, key=_vtuple))
        if NEW_FIELDS & set(p.raw) or set(p.steps) - set().union(*old.values()):
            need.append(DATA_APP)
        need += [v for v, names in old.items() if set(p.steps) & names]
    return max(need, key=_vtuple)


def make_manifest(pats):
    """patches\\manifest.json: every shipped file with its sha1, and each patch's version. step_api: what the shipped
    steps need from the program (3.12.0 and later read it; older ones only read min_app)."""
    files = {}
    for root, dirs, names in os.walk(PATCHDIR):
        rel = os.path.relpath(root, PATCHDIR).replace("\\", "/")
        dirs[:] = [x for x in dirs if x not in PUBLISH_SKIP]
        for n in names:
            if n in PUBLISH_SKIP or n.endswith((".tmp", ".pyc")):
                continue
            path = n if rel == "." else rel + "/" + n
            if not safe_rel(path):
                raise RuntimeError("the program would refuse this file name: " + path)
            files[path] = _filehash(os.path.join(root, n))
    if HELD:
        raise RuntimeError("these patches need a newer program than this one: %s" % HELD)
    m = {"format": 1, "min_app": min_app(pats),
         "step_api": steploader.constant(os.path.join(PATCHDIR, "steps", "gamesteps.py"), "STEP_API"),
         "updated": time.strftime("%Y-%m-%d %H:%M"),
         "patches": {p.id: p.version for p in pats}, "files": dict(sorted(files.items()))}
    _save_manifest(m)
    return m


def _trusted(url):
    """Whether an address (also the one a redirect ends at) is GitHub's, over HTTPS."""
    m = re.match(r"https://([a-z0-9.-]+)/", url, re.I)
    host = m[1].lower() if m else ""
    return host in ("github.com", "api.github.com") or host.endswith(".githubusercontent.com")


def _stream_wininet(url, timeout):
    """HTTPS through Windows itself (WinINet: the system's certificates, proxy and TLS), so the exe needs no OpenSSL
    (6 MB less to unpack at every start). Yields the body in pieces; redirects are followed."""
    import ctypes
    from ctypes import wintypes
    w = ctypes.WinDLL("wininet", use_last_error=True)
    w.InternetOpenW.restype = ctypes.c_void_p
    w.InternetOpenW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    w.InternetOpenUrlW.restype = ctypes.c_void_p
    w.InternetOpenUrlW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                   wintypes.DWORD, ctypes.c_void_p]
    w.InternetSetOptionW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    w.HttpQueryInfoW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD),
                                 ctypes.POINTER(wintypes.DWORD)]
    w.InternetQueryOptionW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    w.InternetReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    w.InternetCloseHandle.argtypes = [ctypes.c_void_p]
    h = w.InternetOpenW("SA_Patcher/" + APP_VERSION, 0, None, None, 0)         # 0 = the system's proxy settings
    if not h:
        raise OSError("WinINet error %d" % ctypes.get_last_error())
    u = None
    try:
        ms = wintypes.DWORD(int(timeout * 1000))
        for opt in (2, 6, 7):                                   # connect, receive, send timeouts
            w.InternetSetOptionW(h, opt, ctypes.byref(ms), 4)
        flags = 0x80000000 | 0x04000000 | 0x00000200            # reload, no cache write, no UI
        hdr = "Cache-Control: no-cache\r\n"
        u = w.InternetOpenUrlW(h, url, hdr, len(hdr), flags, None)
        if not u:
            raise OSError("cannot reach %s (WinINet error %d)" % (url.split("/")[2], ctypes.get_last_error()))
        end, n = ctypes.create_unicode_buffer(4096), wintypes.DWORD(4096)
        if not w.InternetQueryOptionW(u, 34, end, ctypes.byref(n)) or not _trusted(end.value):  # after the redirects
            raise OSError("redirected away from GitHub")
        code, n = wintypes.DWORD(0), wintypes.DWORD(4)
        if not w.HttpQueryInfoW(u, 19 | 0x20000000, ctypes.byref(code), ctypes.byref(n), None):  # status, as number
            raise OSError("no HTTP status")
        if code.value != 200:
            raise OSError("HTTP %d" % code.value)
        buf, got = ctypes.create_string_buffer(1 << 16), wintypes.DWORD(0)
        while True:
            if not w.InternetReadFile(u, buf, len(buf), ctypes.byref(got)):
                raise OSError("download interrupted (WinINet error %d)" % ctypes.get_last_error())
            if not got.value:
                break
            yield buf.raw[:got.value]
    finally:
        if u:
            w.InternetCloseHandle(u)
        w.InternetCloseHandle(h)


def _stream(url, timeout=10):
    """The body of url in pieces: OpenSSL (urllib) when Python has it, else Windows' own HTTPS."""
    if not _trusted(url):
        raise OSError("not an address of this project: " + url)
    try:
        import ssl  # noqa: F401
    except ImportError:
        yield from _stream_wininet(url, timeout)
        return
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "SA_Patcher/" + APP_VERSION, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if not _trusted(r.geturl()):
            raise OSError("redirected away from GitHub")
        while True:
            b = r.read(1 << 16)
            if not b:
                return
            yield b


def _fetch(url, timeout=10):
    return b"".join(_stream(url, timeout))


# ---------- the patch set on disk ----------
PROGRAMS = tuple(".exe .dll .pyd .pyc .pyw .com .bat .cmd .ps1 .vbs .js .jse .wsf .hta .msi .scr .lnk .cpl .sys".split())
DEVICES = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.I)


def safe_rel(rel):
    """Whether a name from a list can be a file of the patches folder: a plain relative path that cannot leave it, no
    Windows program, not one of this program's own files there (_cache, _work, manifest.json...)."""
    parts = rel.split("/") if isinstance(rel, str) else [""]
    return all(re.fullmatch(r"\w[\w .+()-]*", x, re.A) and not x.endswith((".", " ")) and not DEVICES.match(x)
               for x in parts) and not rel.startswith("_") and rel.lower() != "manifest.json" and \
        not rel.lower().endswith(PROGRAMS)


def _read_manifest(data):
    """A manifest from bytes or text; RuntimeError when it is not one, or lists something that is not allowed."""
    try:
        m = json.loads(data)
        files = m["files"]
        good = all(safe_rel(f) and re.fullmatch("[0-9a-f]{40}", h) for f, h in files.items())
        if not good or len({f.lower() for f in files}) != len(files) or not isinstance(m.get("patches", {}), dict):
            raise ValueError
        return m
    except (ValueError, KeyError, TypeError, AttributeError):
        raise RuntimeError("the list of patches is not valid") from None


def _local_manifest():
    try:
        with open(MANIFEST, encoding="utf-8") as f:
            return _read_manifest(f.read())
    except (OSError, RuntimeError):
        return {}


def _save_manifest(m, path=MANIFEST):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)


# The files are compared with the manifest before they are used. Not from source: there they are being worked on.
STRICT = FROZEN or os.environ.get("SA_STEPS") == "delivered"
DAMAGED_TEXT = ("some patch files are not the published ones (%s): connect to the internet, press Check for new changes, "
                "and they are downloaded again")


def damaged():
    """The files of the manifest that are missing or changed."""
    if not STRICT:
        return []
    return [f for f, h in _local_manifest().get("files", {}).items() if _filehash(os.path.join(PATCHDIR, f)) != h]


def _replace(src, dst):
    for tries in range(5):                              # a virus scanner may hold a new file for a moment
        try:
            os.replace(src, dst)
            return
        except OSError:
            if tries == 4:
                raise
            time.sleep(0.5)


def recover():
    """Put a completely downloaded update in place: the end of update(), and at the start of the program when it was
    stopped in the middle of that. Without READY the download was not complete and the patches in place are untouched.
    True if there was one."""
    try:
        with open(READY, encoding="utf-8") as f:
            new = _read_manifest(f.read())
    except (OSError, RuntimeError):
        return False
    for f, sha in new["files"].items():
        t, staged = os.path.join(PATCHDIR, f), os.path.join(STAGE, f)
        if os.path.isfile(staged) and _filehash(staged) == sha:
            os.makedirs(os.path.dirname(t), exist_ok=True)
            _replace(staged, t)
    for f in _local_manifest().get("files", {}):        # files the new set no longer has
        if f not in new["files"]:
            try:
                os.remove(os.path.join(PATCHDIR, f))
            except OSError:
                pass
    _save_manifest(new)                                 # a file that still does not match shows up in damaged()
    shutil.rmtree(STAGE, ignore_errors=True)
    clear_cache()
    return True


def finish_update():
    """recover() for the start of the program: a file in use is no reason not to start (damaged() then tells)."""
    try:
        return recover()
    except OSError:
        log_error(traceback.format_exc())
        return False


NEED_APP = ""                  # set by update(): the program version the published patches ask for


def update(log=print):
    """Download new or changed patch files listed in the GitHub manifest. Returns (changed patch ids -> (old, new)
    versions, message). Never raises for network problems: the local patches stay as they are."""
    global NEED_APP
    finish_update()
    try:
        remote = _fetch(RAW + "manifest.json?t=%d" % time.time())
    except Exception as e:
        return {}, "offline (%s): using the local patches" % e.__class__.__name__
    try:
        remote = _read_manifest(remote)
    except RuntimeError as e:
        return {}, "update failed (%s): using the local patches" % e
    NEED_APP = ""
    if _vtuple(remote.get("min_app", "0")) > _vtuple(APP_VERSION):
        NEED_APP = str(remote["min_app"])
        return {}, "new patches need SA_Patcher %s or later: download the new program" % remote["min_app"]
    if remote.get("format", 1) != 1 or remote.get("step_api", 1) > steploader.API:
        NEED_APP = "> " + APP_VERSION
        return {}, "new patches need a newer SA_Patcher (step API %s): download the new program" % remote.get("step_api")
    local = _local_manifest()
    # never replace newer local patches by older ones, except damaged ones (nothing else could repair them)
    if local.get("updated", "") > remote.get("updated", "") and not damaged():
        return {}, "the local patches are newer than the published ones (%s)" % local["updated"]
    want = remote["files"]
    get = [f for f, h in want.items() if _filehash(os.path.join(PATCHDIR, f)) != h]
    if not get and local.get("files") == want:
        return {}, "patches are up to date (%s)" % remote.get("updated", "")
    try:
        for k, f in enumerate(get):
            t = os.path.join(STAGE, f)
            if _filehash(t) == want[f]:                 # from a download that stopped
                continue
            log("  downloading %s (%d/%d)" % (f, k + 1, len(get)))
            data = _fetch(RAW + f.replace(" ", "%20") + "?v=" + want[f][:12])
            if hashlib.sha1(data).hexdigest() != want[f]:
                raise RuntimeError("%s: download is damaged" % f)
            os.makedirs(os.path.dirname(t), exist_ok=True)
            with open(t + ".tmp", "wb") as h:
                h.write(data)
                h.flush()
                os.fsync(h.fileno())
            os.replace(t + ".tmp", t)
        os.makedirs(STAGE, exist_ok=True)
        _save_manifest(remote, READY)                   # everything downloaded and checked
    except Exception as e:
        return {}, "update failed (%s): using the local patches" % e
    try:
        recover()
    except OSError as e:
        return {}, "update downloaded, but a file is in use (%s): it goes in place at the next start" % e
    old = local.get("patches", {})
    changed = {i: (old.get(i), v) for i, v in remote.get("patches", {}).items() if old.get(i) != v}
    return changed, "%d patch files updated (%s)" % (len(get), remote.get("updated", ""))


# ---------- the program itself from GitHub releases ----------
RELEASES = "https://api.github.com/repos/%s/releases/latest" % REPO
EXE_NAME = "SA_Patcher.exe"


def app_latest():
    """The newest released program if it is newer than this one: {version, url, sha256, size}, else None. GitHub
    gives the SHA-256 of every release file ("digest"); a release without it is not offered. Never raises."""
    try:
        rel = json.loads(_fetch(RELEASES))
        ver = str(rel.get("tag_name", "")).lstrip("v")
        if rel.get("draft") or rel.get("prerelease") or _vtuple(ver) <= _vtuple(APP_VERSION):
            return None
        a = next(x for x in rel.get("assets", []) if x.get("name") == EXE_NAME)
        dig = str(a.get("digest") or "")
        if not dig.startswith("sha256:") or len(dig) != 71:
            return None
        url = a["browser_download_url"]
        # any repository name of the same owner: 3.8.0 - 3.11.0 compared the whole name, and after the repository was
        # renamed they never offered an update again
        if not re.match(r"https://github\.com/%s/[\w.-]+/releases/download/" % REPO.split("/")[0], url, re.I):
            return None
        return {"version": ver, "url": url, "sha256": dig[7:].lower(), "size": int(a.get("size") or 0)}
    except Exception:
        return None


def app_download(info, log=print):
    """Download the new program next to this one as SA_Patcher.exe.new and check its SHA-256. Returns its path."""
    new = os.path.join(APPDIR, EXE_NAME + ".new")
    h, got = hashlib.sha256(), 0
    try:
        with open(new, "wb") as f:
            for b in _stream(info["url"], timeout=30):
                f.write(b)
                h.update(b)
                got += len(b)
                if info["size"]:
                    log(("progress", got / info["size"]))
        if h.hexdigest() != info["sha256"] or (info["size"] and got != info["size"]):
            raise RuntimeError("the download is damaged (SHA-256 does not match the release)")
    except Exception:
        try:
            os.remove(new)
        except OSError:
            pass
        raise
    return new


def app_swap(new):
    """Put the downloaded program in place of this one. Windows lets a running exe be renamed, not replaced: this one
    becomes SA_Patcher.exe.old (removed at the next start). Returns the path of the new program."""
    if not FROZEN:
        raise RuntimeError("only the built SA_Patcher.exe can replace itself")
    exe = sys.executable
    old = exe + ".old"
    if os.path.exists(old):
        os.remove(old)
    os.replace(exe, old)
    try:
        os.replace(new, exe)
    except Exception:
        os.replace(old, exe)                      # put this one back
        raise
    return exe


def app_restart(exe):
    """Start the new program (a clean PyInstaller environment, not this process's unpacked folder)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen([exe], cwd=os.path.dirname(exe), env=env, close_fds=True,
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))


def app_cleanup():
    """Remove what an earlier self-update left (the old program, a half download)."""
    if FROZEN:
        for f in (sys.executable + ".old", os.path.join(APPDIR, EXE_NAME + ".new")):
            try:
                os.remove(f)
            except OSError:
                pass


def log_error(text):
    """Append a failure to patches\\_errors.log (the windowed exe has no console)."""
    try:
        with open(os.path.join(PATCHDIR, "_errors.log"), "a", encoding="utf-8") as f:
            f.write("---- %s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def main(argv):
    """Command line: update | selfupdate | list | build NAME [default|saved|id,id,...] [--nocache] | mods saved|id,id,...
    | steps
    saved: the patches that are on in the window (settings.json); their options always come from there
    mods: only the game folder files of these patches, with the folders chosen in the window (settings.json)
    steps: where the step code comes from, and whether every promised Python module is there"""
    app_cleanup()
    if finish_update():
        print("an update that was stopped is now in place")
    pats, errs = scan()
    settings = load_settings()
    on_saved, _, options = restore(settings, pats)
    ids = {p.id for p in pats}

    def chosen(sel):
        if sel == "default":
            return closure(pats, {p.id for p in pats if p.default})
        return closure(pats, ids & set(on_saved or []) if sel == "saved" else set(renamed_ids(sel.split(","))))
    for e in errs:
        print("warning:", e)
    if argv and argv[0] == "update":
        changed, msg = update()
        print(msg)
        for i, (a, b) in changed.items():
            print("  %s: %s -> %s" % (i, a, b))
        info = app_latest()
        if info:
            print("SA_Patcher %s is available (this is %s): run \"SA_Patcher.exe selfupdate\"" % (info["version"], APP_VERSION))
        return 0
    if argv and argv[0] == "selfupdate":
        info = app_latest()
        if not info:
            print("SA_Patcher %s is the newest" % APP_VERSION)
            return 0
        print("downloading SA_Patcher %s" % info["version"])
        app_swap(app_download(info, log=lambda m: None))
        print("SA_Patcher updated to %s: run it again" % info["version"])
        return 0
    if not argv or argv[0] == "list":
        head = None
        on = {p.id for p in pats if p.default} if on_saved is None else set(on_saved)
        for p in display(pats):
            if head != (p.tab, p.group.lower()):
                head = (p.tab, p.group.lower())
                print("[%s] %s" % (p.tab, LAYOUT.group_name(p.tab, p.group)[0]))
            values = p.option_values(options)
            print("%3d %-3s %-14s %-12s %s%s" % (p.rank, "on" if p.id in on else "", p.id, p.status, p.summary,
                                                 "  %s" % values if values else ""))
        for i, v in sorted(HELD.items()):
            print("%s needs SA_Patcher %s" % (i, v))
        for e in LAYOUT.problems:
            print("note:", e)
        return 0
    if argv[0] == "build":
        name = argv[1]
        sel = argv[2] if len(argv) > 2 and not argv[2].startswith("--") else "default"
        on = chosen(sel)
        t = time.time()
        elf = build(pats, on, use_cache="--nocache" not in argv, options=options)
        binary = sign(elf)
        real, d, pb = save(name, elf, binary, pats, on, options=options)
        if binary is None:
            print("UNSIGNED (no resigner folder): sign %s yourself" % pb)
        print("done in %.1fs: %s" % (time.time() - t, pb))
        return 0
    if argv[0] == "steps":
        gone = steploader.missing_modules()
        print(steps_info())
        print("missing modules: %s" % ", ".join(gone) if gone else "all %d promised modules are there" % len(steploader.STDLIB))
        return 1 if gone or step_code().error else 0
    if argv[0] == "mods":
        on = chosen(argv[1])
        bad = check(pats, on)
        usr = game_usrdir()
        if bad or not usr:
            print("\n".join(bad or ["choose your PS3 game folder in the window first"]))
            return 1
        if UPDATE_BLOCK in on:
            set_updates_blocked(usr, True)
        print("notes:", run_steps({k for p in pats if p.id in on for k in p.steps}, usr, user_paths(),
                                  patches=on, options=options))
        return 0
    print(main.__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
