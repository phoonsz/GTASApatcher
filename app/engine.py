"""San Andreas PS3 Patcher engine. Builds a patched EBOOT from the user's own original EBOOT (BLUS31584).

Folder of the program (next to SA_Patcher.exe, or this folder when run from source). Only the program and the patches
come from this project; the rest is the user's own:
  EBOOT.BIN / EBOOT.ELF   the user's original executable
  resigner\\               the user's own signing tool, if they have one (scetool.exe and what it needs). Without it the
                          patcher works from EBOOT.ELF and writes an unsigned EBOOT.ELF
  gamefiles\\              the user's own PS2 files some patches are built from (patch field "gamefiles")
  patches\\                downloaded patches: one JSON per patch, scripts, slots.json, recorded compiler output
  EBOOTs\\                 the builds

The scripts run inside this process (runpy) with PATCH_NEWSEG=1, PATCH_SYMS (addresses one patch hands to the next),
PATCH_SLOTS (fixed code address per script), and subprocess.run replaced by toolcache (recorded compiler output)."""
import contextlib, hashlib, io, json, os, runpy, shutil, sys, tempfile, time, traceback, zlib
# modules the patch scripts import (so the frozen exe contains them)
import ast, base64, math, re, struct, subprocess  # noqa: F401

import gamesteps
import toolcache

FROZEN = getattr(sys, "frozen", False)
CODE = os.path.dirname(os.path.abspath(__file__))
RES = getattr(sys, "_MEIPASS", CODE)                    # bundled files (art)
APPDIR = os.path.dirname(sys.executable) if FROZEN else os.environ.get("SA_PATCHER_HOME", CODE)   # from source: this folder
PATCHDIR = os.path.join(APPDIR, "patches")
SCRIPTS = os.path.join(PATCHDIR, "ghidra", "scripts")
SLOTS = os.path.join(PATCHDIR, "slots.json")
TOOLCACHE = os.path.join(PATCHDIR, "toolcache")
FREEZE = os.path.join(PATCHDIR, "frozen")             # recorded effect of scripts marked "frozen" (no game data needed)
CACHE = os.path.join(PATCHDIR, "_cache")
WORK = os.path.join(PATCHDIR, "_work")
OUTDIR = os.path.join(APPDIR, "EBOOTs")
RESIGNER = os.path.join(APPDIR, "resigner")           # separate signing tool, next to the exe


SETTINGS = os.path.join(APPDIR, "settings.json")


def user_paths():
    """The folders and tools the user chose (settings.json "paths"): eboot, game, ps2, resigner, gtatool."""
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return {k: v for k, v in (json.load(f).get("paths") or {}).items() if v}
    except Exception:
        return {}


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


class Patch:
    def __init__(self, m, path):
        self.path = path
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
        self.steps = list(m.get("steps") or ([m["step"]] if m.get("step") else []))   # game folder steps (gamesteps.py)
        self.step = self.steps[0] if self.steps else ""
        self.good = m.get("good") or []
        self.bad = m.get("bad") or []
        self.contribute = m.get("contribute") or []
        self.addresses = m.get("addresses") or []
        self.pt = m.get("pt") or {}
        self.problems = [s for s in self.scripts if not os.path.exists(os.path.join(SCRIPTS, s)) and
                         not (self.frozen and os.path.exists(os.path.join(FREEZE, s[:-3] + ".json")))]
        # the folders / files this patch needs (PS2 game, PC game, GTASAtool): the union over its game steps
        self.folder_needs = set().union(*(gamesteps.STEP_NEEDS.get(s, set()) for s in self.steps))

    def docstrings(self):
        out = []
        for s in self.scripts:
            try:
                out.append((s, ast.get_docstring(ast.parse(open(os.path.join(SCRIPTS, s), encoding="utf-8").read())) or ""))
            except Exception as e:
                out.append((s, "(cannot read: %s)" % e))
        return out


def scan():
    """All patches in application order. Returns (patches, errors)."""
    pats, errs = [], []
    if not os.path.isdir(PATCHDIR):
        return [], ["the patches folder is missing: " + PATCHDIR]
    for f in sorted(os.listdir(PATCHDIR)):
        if f.endswith(".json") and f not in ("slots.json", "manifest.json"):
            try:
                pats.append(Patch(json.load(open(os.path.join(PATCHDIR, f), encoding="utf-8")), os.path.join(PATCHDIR, f)))
            except Exception as e:
                errs.append("%s: %s" % (f, e))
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
    return pats, errs


def display(pats):
    """Patches in the order the list shows them (importance)."""
    return sorted(pats, key=lambda p: (p.rank, p.order, p.id))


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


# patches merged into one (2.0.0): saved selections and "known" lists from before the merge map to the new id
RENAMED = {"carrefl": "ps2cars", "carlight": "ps2cars", "carspeconly": "ps2cars", "carfxps2": "ps2cars"}


def renamed_ids(ids):
    """The ids with the merged patches renamed, in the same order, without repeats (None stays None)."""
    if ids is None:
        return None
    out = []
    for i in ids:
        i = RENAMED.get(i, i)
        if i not in out:
            out.append(i)
    return out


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
    errs = []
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
        miss = missing_files(p)
        if miss:
            errs.append("%s: put your own PS2 files in the gamefiles folder (missing %s%s)" % (
                p.name, miss[0], " and %d more" % (len(miss) - 1) if len(miss) > 1 else ""))
    return errs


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


def build(pats, on, log=print, progress=lambda i, n, text: None, use_cache=True, cancel=lambda: False, measure=None):
    """Patched ELF bytes for the selection (ids). measure: dict filled with code bytes each script added."""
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
            args = [SUBST.get(a, os.path.join(run, "gen") if a == "@WORK" else a) for a in p.args]
            game = [_filehash(os.path.join(GAMEFILES, f)) for f in p.gamefiles]
            key = _h(key, s, " ".join(p.args), *game, *([_filehash(frozen)] if frozen else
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


def free_name(name):
    n, k = name, 1
    while os.path.exists(os.path.join(OUTDIR, n)):
        k += 1
        n = "%s_%d" % (name, k)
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


def save(name, elf, binary, pats, on, install=None, log=print):
    """EBOOTs\\NAME\\EBOOT.BIN + patches.txt; with install, also put into that game folder."""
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
    lines += ["  %-14s %s" % (p.id, p.name) for p in display(pats) if p.id in on]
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
APP_VERSION = "3.9.0"
MIN_APP = "3.9.0"              # oldest program that understands the published patches
REPO = "phoonsz/sa_patches"
RAW = "https://raw.githubusercontent.com/%s/main/patches/" % REPO
MANIFEST = os.path.join(PATCHDIR, "manifest.json")
PUBLISH_SKIP = ("_cache", "_work", "_errors.log", "ps2", "work", "_hidden_ps2", "_hidden_work", ".git", "manifest.json", "app", "docs", "tools", "__pycache__", "_download", "record.stamp")


def _vtuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def make_manifest(pats):
    """patches\\manifest.json: every shipped file with its sha1, and each patch's version."""
    files = {}
    for root, dirs, names in os.walk(PATCHDIR):
        rel = os.path.relpath(root, PATCHDIR).replace("\\", "/")
        dirs[:] = [x for x in dirs if x not in PUBLISH_SKIP]
        for n in names:
            if n in PUBLISH_SKIP or n.endswith((".tmp", ".pyc")):
                continue
            path = n if rel == "." else rel + "/" + n
            files[path] = _filehash(os.path.join(root, n))
    m = {"format": 1, "min_app": MIN_APP, "updated": time.strftime("%Y-%m-%d %H:%M"),
         "patches": {p.id: p.version for p in pats}, "files": dict(sorted(files.items()))}
    json.dump(m, open(MANIFEST, "w", encoding="utf-8"), indent=1)
    return m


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
    try:
        import ssl  # noqa: F401
    except ImportError:
        yield from _stream_wininet(url, timeout)
        return
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "SA_Patcher/" + APP_VERSION, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        while True:
            b = r.read(1 << 16)
            if not b:
                return
            yield b


def _fetch(url, timeout=10):
    return b"".join(_stream(url, timeout))


def update(log=print):
    """Download new or changed patch files listed in the GitHub manifest. Returns (changed patch ids -> (old, new)
    versions, message). Never raises for network problems: the local patches stay as they are."""
    try:
        remote = json.loads(_fetch(RAW + "manifest.json?t=%d" % time.time()))
    except Exception as e:
        return {}, "offline (%s): using the local patches" % e.__class__.__name__
    if _vtuple(remote.get("min_app", "0")) > _vtuple(APP_VERSION):
        return {}, "new patches need SA_Patcher %s or later: download the new program" % remote["min_app"]
    local = {}
    try:
        local = json.load(open(MANIFEST, encoding="utf-8"))
    except Exception:
        pass
    if local.get("updated", "") > remote.get("updated", ""):     # never replace newer local patches by older ones
        return {}, "the local patches are newer than the published ones (%s)" % local["updated"]
    want = remote.get("files", {})
    get = [f for f, h in want.items() if _filehash(os.path.join(PATCHDIR, f)) != h]
    if not get:
        return {}, "patches are up to date (%s)" % remote.get("updated", "")
    stage = os.path.join(PATCHDIR, "_download")
    shutil.rmtree(stage, ignore_errors=True)
    try:
        for k, f in enumerate(get):
            log("  downloading %s (%d/%d)" % (f, k + 1, len(get)))
            data = _fetch(RAW + f)
            if hashlib.sha1(data).hexdigest() != want[f]:
                raise RuntimeError("%s: download is damaged" % f)
            t = os.path.join(stage, f)
            os.makedirs(os.path.dirname(t), exist_ok=True)
            open(t, "wb").write(data)
    except Exception as e:
        shutil.rmtree(stage, ignore_errors=True)
        return {}, "update failed (%s): using the local patches" % e
    for f in get:                                       # everything downloaded and checked: now replace
        t = os.path.join(PATCHDIR, f)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        for tries in range(5):                          # a virus scanner may hold a new file for a moment
            try:
                os.replace(os.path.join(stage, f), t)
                break
            except OSError:
                if tries == 4:
                    raise
                time.sleep(0.5)
    for f in local.get("files", {}):                    # files the new set no longer has
        if f not in want:
            try:
                os.remove(os.path.join(PATCHDIR, f))
            except OSError:
                pass
    shutil.rmtree(stage, ignore_errors=True)
    json.dump(remote, open(MANIFEST, "w", encoding="utf-8"), indent=1)
    old = local.get("patches", {})
    changed = {i: (old.get(i), v) for i, v in remote.get("patches", {}).items() if old.get(i) != v}
    clear_cache()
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
        if not url.startswith("https://github.com/%s/releases/download/" % REPO):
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
    """Command line: update | selfupdate | list | build NAME [default|id,id,...] [--nocache]"""
    app_cleanup()
    pats, errs = scan()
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
        for p in display(pats):
            print("%3d %-3s %-14s %-18s %-12s %s" % (p.rank, "on" if p.default else "", p.id, p.group, p.status, p.summary))
        return 0
    if argv[0] == "build":
        name = argv[1]
        sel = argv[2] if len(argv) > 2 and not argv[2].startswith("--") else "default"
        on = {p.id for p in pats if p.default} if sel == "default" else set(sel.split(","))
        on = closure(pats, on)
        t = time.time()
        elf = build(pats, on, use_cache="--nocache" not in argv)
        binary = sign(elf)
        real, d, pb = save(name, elf, binary, pats, on)
        if binary is None:
            print("UNSIGNED (no resigner folder): sign %s yourself" % pb)
        print("done in %.1fs: %s" % (time.time() - t, pb))
        return 0
    print(main.__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
