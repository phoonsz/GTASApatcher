"""Checks the patch files (run by GitHub on every push and pull request; also: python tools/check_patches.py).
Nothing here runs a patch script: that needs the game's EBOOT, which is never in this repository. It reads:
  - every patches/NN_id.json: required fields, unique id, scripts and deps that exist;
  - every Python file: compiles;
  - patches/manifest.json: the SHA-1 of every listed file (the program refuses a file that does not match)."""
import hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "patches")
NEED = ("id", "name", "version", "status", "scripts", "summary", "details", "group")


def problems():
    ids, files = {}, {}
    for f in sorted(os.listdir(P)):
        if not f.endswith(".json") or f in ("manifest.json", "slots.json"):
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
        for s in j.get("scripts", []) + j.get("deps", []):
            if s.startswith("../../ps2/"):                  # the user's own PS2 files, never in the repository
                continue
            t = os.path.normpath(os.path.join(P, "ghidra", "scripts", s))
            if not t.startswith(P + os.sep) or not os.path.isfile(t):
                yield "patches/%s: script or dep %s is missing" % (f, s)
    for j in list(ids):
        i = json.load(open(os.path.join(P, ids[j]), encoding="utf-8")) if j else {}
        for k in ("needs", "conflicts"):
            for other in i.get(k, []):
                if other not in ids:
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
