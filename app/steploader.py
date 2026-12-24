"""Loads the game folder steps (gamesteps.py and the modules it imports) that came with the patches, so a new kind of step
needs no new SA_Patcher.exe.

Where the code comes from, and what may run
  patches\\steps\\*.py are downloaded with the patches (engine.update) and listed with their SHA-1 in patches\\manifest.json,
  like every patch script. load() reads each listed file once, compares its SHA-1 with the manifest and runs exactly the
  bytes it checked (never a .pyc, never a file the manifest does not list, never another address). If one file is altered,
  nothing of the folder runs and the patches that need game files cannot be built until the next update repairs it.
  The program also carries its own copy of the steps: used when the manifest lists none (a first start without internet, a
  patch set from before 3.12.0).

STEP_API 1: what a step file can count on (add to it, never change or remove: then raise API, and STEP_API in gamesteps.py
only when it uses the addition)
  gamesteps.py must define
    STEP_API            the API number it needs; the manifest repeats it as "step_api", and a program that knows less asks
                        for its own update instead of downloading the set
    ORDER               step names in the order they run (the names used in a patch's "steps")
    STEP_NEEDS          step name -> set of folder keys it needs: ps2, pc, gtatool, or one of patches\\layout.json "folders"
    STEP_FILES          (optional) step name -> {folder key: [files or folders it reads there]}, shown by the info buttons of Game
                        folders. A folder that is only here, not in STEP_NEEDS, is optional
    STEP_WHY            (optional) step name -> {folder key: (English, Portuguese)}: what an optional folder is for
    TEXTS               screen texts it brings: key -> (English, Portuguese). Notes use "step_..." keys. They win over the
                        program's own (strings.py); names of tabs, groups, statuses and folders are in patches\\layout.json
    run_steps(ctx)      runs ctx.steps; returns notes [(text key, args)] for the window
  ctx has
    api, app_version    this API number, the program's version
    steps, patches      sets: the steps to run, the ids of the chosen patches
    data                id -> the whole patch JSON of the chosen patches, in the order they are applied: a step can read
                        any field of its own there (e.g. "recipe")
    options             id -> {option id: value} of the chosen patches (patch field "options", engine.py)
    usrdir              USRDIR of the user's PS3 game; write only below its mods folder (Step.put keeps a .bak)
    paths               the user's folders and files: game, ps2, pc, eboot, resigner, gtatool and those of layout.json (a
                        missing one is absent)
    settings            settings.json as a dict (read only)
    skin                the player skin model name, "" if none
    patchdir, scripts   the patches folder; patches\\ghidra\\scripts
    work                a folder for temporary files, inside the program's folder
    log(text)           a line in the log
    progress(i, n, text), cancelled()    the progress bar; True when the user pressed Cancel
    run_script(script, inp, out, args, env, tools)   runs a script of patches\\ghidra\\scripts, returns what it printed
    source_elf()        bytes of the user's original decrypted EBOOT
  and the modules in STDLIB (Python's own and Pillow's basic ones) can be imported (build_exe.py packs them all)."""
import hashlib, importlib, importlib.abc, importlib.util, json, os, re, sys

API = 1
FOLDER = "steps/"                      # in the manifest and in the patches folder
MAIN = "gamesteps"
STDLIB = """abc argparse array ast base64 binascii bisect bz2 calendar cmath codecs collections colorsys concurrent.futures
configparser contextlib copy csv ctypes dataclasses datetime decimal difflib enum errno filecmp fnmatch fractions functools
glob gzip hashlib heapq hmac html html.parser importlib.util inspect io itertools json linecache locale logging lzma math mmap
numbers operator os pathlib pickle platform pprint queue random re runpy secrets shlex shutil signal stat statistics string
struct subprocess sys tarfile tempfile textwrap threading time traceback types typing unicodedata urllib.parse uuid warnings
wave weakref winreg xml.etree.ElementTree zipfile zlib PIL.Image PIL.ImageDraw PIL.PngImagePlugin""".split()
RESERVED = {"app", "art", "engine", "layout", "steploader", "strings", "toolcache"}      # the program's own modules

# Before 3.12.0 the steps were inside the program: patches\steps is ignored and a step it does not know is silently skipped.
# Version -> the steps it brought; a set that uses a step of neither asks for 3.12.0 (engine.min_app). Never add to this.
OLD_STEPS = {
    "3.10.0": "ps2map prelit ps2cars texclash grass ps2data timecyc drawdist stream carfxcache bldcache uvcache pedcache "
              "lightcache skin minfo",
    "3.11.0": "parachute loadscreens menutabs"}


class Steps:
    """The loaded step code: module, where it is from ("patches" or "program") and why the patches' copy was refused."""
    def __init__(self, module, origin, error=""):
        self.module, self.origin, self.error = module, origin, error
        self.needs, self.texts = module.STEP_NEEDS, getattr(module, "TEXTS", {})
        self.files, self.why = getattr(module, "STEP_FILES", {}), getattr(module, "STEP_WHY", {})

    def unknown(self, names):
        return [n for n in names if n not in self.module.ORDER]


class _Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Imports the checked files by name from memory."""
    def __init__(self, code):
        self.code = code                                   # name -> (path, source bytes)

    def find_spec(self, name, path=None, target=None):
        if name not in self.code:
            return None
        return importlib.util.spec_from_loader(name, self, origin=self.code[name][0])

    def exec_module(self, module):
        path, source = self.code[module.__name__]
        module.__file__ = path
        exec(compile(source, path, "exec", dont_inherit=True), module.__dict__)


_state = {"key": None, "steps": None, "finder": None}


def _forget():
    """Drop the step modules loaded before (the patches' or the program's copy)."""
    if _state["finder"]:
        sys.meta_path.remove(_state["finder"])
        names = set(_state["finder"].code)
        _state["finder"] = None
    else:
        names = set()
    for n in names | {MAIN, "grassmods"}:
        sys.modules.pop(n, None)


def _own():
    """The program's own copy."""
    try:
        import gamesteps
    except ModuleNotFoundError as e:                       # from the public sources: app\ next to patches\
        if e.name != MAIN:
            raise
        sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "patches", "steps"))
        import gamesteps
    return gamesteps


def _checked(patchdir, manifest):
    """name -> (path, bytes) of the step files the manifest lists; raises RuntimeError if one does not match it."""
    code = {}
    for rel, sha in manifest.get("files", {}).items():
        name = rel[len(FOLDER):-3]
        if not (rel.startswith(FOLDER) and rel.endswith(".py")):
            continue
        if not re.fullmatch(r"[A-Za-z_]\w*", name) or name in RESERVED or name in sys.stdlib_module_names:
            raise RuntimeError("%s: a step file cannot have this name" % rel)
        path = os.path.join(patchdir, "steps", name + ".py")
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            raise RuntimeError("%s is missing" % rel) from None
        if hashlib.sha1(data).hexdigest() != sha:
            raise RuntimeError("%s was changed (its SHA-1 is not the one in the manifest)" % rel)
        code[name] = (path, data)
    if code and MAIN not in code:
        raise RuntimeError("%s%s.py is not in the manifest" % (FOLDER, MAIN))
    return code


def _validate(m):
    if m.STEP_API > API:
        raise RuntimeError("they need a newer SA_Patcher (step API %d, this one has %d)" % (m.STEP_API, API))
    if not callable(m.run_steps):
        raise RuntimeError("run_steps is missing")


def load(patchdir, manifest_path, own=False):
    """The step code to use now. own=True: the program's copy (development machine: the master files). Loaded again only
    when the files changed."""
    manifest, code, error = {}, {}, ""
    if not own:
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest = json.load(f)
        except (OSError, ValueError):
            pass                                           # no patches yet, or no readable list: nothing of it runs
        try:
            if manifest.get("step_api", 1) > API:
                raise RuntimeError("they need a newer SA_Patcher (step API %s, this one has %d)" % (manifest["step_api"], API))
            code = _checked(patchdir, manifest)
        except RuntimeError as e:
            error = str(e)
    key = (error, tuple(sorted((n, hashlib.sha1(d).hexdigest()) for n, (p, d) in code.items())))
    if _state["steps"] and _state["key"] == key:
        return _state["steps"]
    _forget()
    steps = None
    if code:
        _state["finder"] = _Finder(code)
        sys.meta_path.insert(0, _state["finder"])
        try:
            m = importlib.import_module(MAIN)
            _validate(m)
            steps = Steps(m, "patches")
        except Exception as e:
            error = "%s: %s" % (e.__class__.__name__, e) if not isinstance(e, RuntimeError) else str(e)
            _forget()
    if steps is None:
        steps = Steps(_own(), "program", error)
    _state.update(key=key, steps=steps)
    return steps


def constant(path, name):
    """The value of `name = <literal>` in a Python file, without running it; None if it is not there."""
    import ast
    with open(path, encoding="utf-8") as f:
        for node in ast.parse(f.read()).body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == name:
                return ast.literal_eval(node.value)
    return None


def missing_modules():
    """The modules of STDLIB this program cannot import (none in a good build)."""
    out = []
    for n in STDLIB:
        try:
            importlib.import_module(n)
        except ImportError:
            out.append(n)
    return out
