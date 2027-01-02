"""Checks the patch files (run by GitHub on every push and pull request; also: python tools/check_patches.py).
Nothing here runs a patch script: that needs the game's EBOOT, which is never in this repository. It checks:
  - every patches/NN_id.json: required fields, only fields the program knows (or "min_app"), unique id, scripts and deps that
    exist, "options", "args", "folders", "files", "recipe" and "replaces" the program can use;
  - every Python file: compiles; those of patches/ import only what is in SA_Patcher.exe (STDLIB in app/steploader.py);
  - patches/steps/gamesteps.py: every step a patch names exists there, with its needs, and the step API;
  - patches/layout.json: everything in it is understood, and has every tab and group in use;
  - patches/manifest.json: the SHA-1 of every listed file (the program refuses a file that does not match) and the oldest
    program that can use the set."""
import ast, hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "patches")
os.environ["SA_PATCHER_HOME"] = ROOT                 # the program's own code reads patches/ of this folder
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "app"))
import engine, layout, steploader
NEED = ("id", "name", "version", "status", "scripts", "summary", "details", "group")


def constant(path, name):
    """The value of `name = <literal>` in a Python file, without running it."""
    for node in ast.parse(open(path, encoding="utf-8").read()).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == name:
            return ast.literal_eval(node.value)


def step_problems(used, m):
    """used: patch file -> its steps."""
    path = os.path.join(P, "steps", "gamesteps.py")
    order, api = constant(path, "ORDER"), constant(path, "STEP_API")
    tree = ast.parse(open(path, encoding="utf-8").read())
    needs = next(n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "STEP_NEEDS")
    needs = {k.value for k in needs.keys}
    for f, steps in used.items():
        for s in steps:
            if s not in order:
                yield "patches/%s: the step %s is not in ORDER of patches/steps/gamesteps.py" % (f, s)
    for s in order:
        if s not in needs:
            yield "patches/steps/gamesteps.py: STEP_NEEDS has no %s" % s
    for n in os.listdir(os.path.join(P, "steps")):
        if n.endswith(".py") and "steps/" + n not in m["files"]:
            yield "patches/manifest.json: steps/%s is not listed: the program would not run it" % n
    if m.get("step_api") != api:
        yield "patches/manifest.json: step_api is %s, gamesteps.py says %s" % (m.get("step_api"), api)
    if api > steploader.API:
        yield "gamesteps.py needs step API %s but app/steploader.py has %s" % (api, steploader.API)


def field_problems(j, folders):
    """The fields that came with SA_Patcher 3.12.0, and unknown ones."""
    odd = set(j) - engine.FIELDS - {"overlaps_ok"}      # a note for our own overlap check, not for the program
    if odd and "min_app" not in j:
        yield "unknown field %s: programs ignore it; a new one needs \"min_app\"" % ", ".join(sorted(odd))
    options = {}
    for o in j.get("options", []):
        try:
            options[engine.Option(o).id] = o
        except (KeyError, TypeError, ValueError) as e:
            if "min_app" not in j:
                yield "option %r is not valid: %r" % (o, e)
    for a in j.get("args", []):
        good = a in engine.SUBST or a == "@WORK" or a.startswith("@OPT:") and a[5:] in options or \
            a.startswith("@PATCHES/") and os.path.isfile(os.path.join(P, *a[9:].split("/"))) or \
            a.startswith("@USER:") and a[6:].split("/")[0] in j.get("folders", []) + ["game"] and engine.safe_rel(a[6:])
        if a.startswith("@") and not good:
            yield "the argument %s is not known" % a
    for f in j.get("folders", []):
        if f not in folders:
            yield "the folder %s is not in patches/layout.json" % f
    files = j.get("files", {})
    if not isinstance(files, dict) or not all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in files.values()):
        yield "\"files\" must look like {\"ps2\": [\"DATA/X.DAT\"]}"
        files = {}
    for f in files:
        if f not in folders:
            yield "\"files\": the folder %s is not in patches/layout.json" % f
    tools = constant(os.path.join(P, "steps", "gamesteps.py"), "RECIPE_TOOL")
    if ("recipe" in j) != ("recipe" in j.get("steps", [])):
        yield "\"recipe\" goes together with \"steps\": [\"recipe\"]"
    for e in j.get("recipe", []):
        if set(e) not in ({"fetch"}, {"run"}, {"put", "from"}, {"put_folder", "from"}):
            yield "recipe: unknown entry %r" % e
        elif "run" in e and " ".join(e["run"][:2]) not in tools:
            yield "recipe: GTASAtool %s is not allowed" % " ".join(e["run"][:2])


def import_problems():
    """Modules a file of patches/ imports that are not in the program: it would only fail on the users' PCs."""
    here = [(root, n) for root, _, names in os.walk(P) for n in names if n.endswith(".py")]
    known = {n[:-3] for _, n in here} | {m.split(".")[0] for m in steploader.STDLIB}
    known |= {"marshal", "_interpreters"}       # inside python3xx.dll itself, no file to pack; tried in SA_Patcher.exe 3.12.0
    for root, n in here:
        for node in ast.walk(ast.parse(open(os.path.join(root, n), encoding="utf-8").read())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for m in names:
                if m.split(".")[0] not in known:
                    yield "%s imports %s, which is not in SA_Patcher.exe" % (os.path.relpath(os.path.join(root, n), ROOT), m)


def problems():
    ids, files, used, gone = {}, {}, {}, {}
    shown = layout.load(os.path.join(P, "layout.json"))
    yield from shown.problems
    folders = {"ps2", "pc", "gtatool"} | set(shown.folders)
    for f in sorted(os.listdir(P)):
        if not f.endswith(".json") or f in ("manifest.json", "slots.json", "layout.json"):
            continue
        try:
            j = json.load(open(os.path.join(P, f), encoding="utf-8"))
        except ValueError as e:
            yield "patches/%s: not valid JSON (%s)" % (f, e)
            continue
        for k in NEED:
            if k not in j:
                yield "patches/%s: no \"%s\"" % (f, k)
        if j.get("id") in ids:
            yield "patches/%s: id %s is also in %s" % (f, j["id"], ids[j["id"]])
        ids[j.get("id")] = f
        files[j.get("id")] = str(j.get("version"))
        used[f] = j.get("steps") or ([j["step"]] if j.get("step") else [])
        for old in j.get("replaces", []):
            gone.setdefault(old, f)
        for x in field_problems(j, folders):
            yield "patches/%s: %s" % (f, x)
        if shown.groups and (j.get("tab"), str(j.get("group")).lower()) not in shown.groups:
            yield "patches/%s: the group %s of the tab %s is not in patches/layout.json" % (f, j.get("group"), j.get("tab"))
        for s in j.get("scripts", []) + j.get("deps", []):
            if s.startswith("../../ps2/"):                  # the user's own PS2 files, never in the repository
                continue
            t = os.path.normpath(os.path.join(P, "ghidra", "scripts", s))
            if not t.startswith(P + os.sep) or not os.path.isfile(t):
                yield "patches/%s: script or dep %s is missing" % (f, s)
    for old, f in gone.items():
        if old in ids:
            yield "patches/%s replaces %s, which is still there (%s)" % (f, old, ids[old])
    for j in list(ids):
        i = json.load(open(os.path.join(P, ids[j]), encoding="utf-8")) if j else {}
        for k in ("needs", "conflicts"):
            for other in i.get(k, []):
                if other not in ids and other not in gone:
                    yield "patches/%s: %s \"%s\", which does not exist" % (ids[j], k, other)
    for root, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "dist", "_build")]
        for n in names:
            if n.endswith((".py", ".pyw")):
                path = os.path.join(root, n)
                try:
                    compile(open(path, "rb").read(), path, "exec")
                except (SyntaxError, ValueError) as e:
                    yield "%s: %s" % (os.path.relpath(path, ROOT), e)
    m = json.load(open(os.path.join(P, "manifest.json"), encoding="utf-8"))
    yield from step_problems(used, m)
    yield from import_problems()
    pats, errors = engine.scan()
    yield from errors
    if engine._vtuple(m["min_app"]) < engine._vtuple(engine.min_app(pats)):
        yield "patches/manifest.json: these patches need min_app %s, it says %s" % (engine.min_app(pats), m["min_app"])
    for f, sha in m["files"].items():
        t = os.path.join(P, *f.split("/"))
        if not os.path.isfile(t):
            yield "patches/manifest.json: %s is missing" % f
        elif hashlib.sha1(open(t, "rb").read()).hexdigest() != sha:
            yield "patches/manifest.json: the SHA-1 of %s is out of date" % f
    for i, v in files.items():
        if m["patches"].get(i) != v:
            print("note: %s %s is not in patches/manifest.json yet (the maintainer adds it when publishing)" % (i, v))


if __name__ == "__main__":
    found = list(problems())
    print("\n".join(found + ["%d problem(s)" % len(found)]))
    sys.exit(1 if found else 0)
