"""Used by .github/workflows/release.yml.
  python tools/release_info.py               the tag must be v + APP_VERSION and docs/releases/<version>.md must exist
  python tools/release_info.py --smoke EXE   starts the built program in an empty folder (update, list), then writes
                                             notes.md next to it: the notes + the SHA-256 of the exe"""
import hashlib, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = re.search(r'^APP_VERSION = "([\d.]+)"', open(os.path.join(ROOT, "app", "engine.py"), encoding="utf-8").read(), re.M)[1]
NOTES = os.path.join(ROOT, "docs", "releases", VERSION + ".md")
tagged = os.environ.get("GITHUB_REF", "").startswith("refs/tags/")

if len(sys.argv) < 3:
    if tagged and os.environ["GITHUB_REF_NAME"] != "v" + VERSION:
        sys.exit("the tag is %s but app/engine.py says %s" % (os.environ["GITHUB_REF_NAME"], VERSION))
    if tagged and not os.path.isfile(NOTES):
        sys.exit("write docs/releases/%s.md first" % VERSION)
    print("SA_Patcher", VERSION)
    sys.exit()

exe = os.path.abspath(sys.argv[2])
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    run = shutil.copy2(exe, d)
    for args in (["update"], ["list"]):
        r = subprocess.run([run, *args], cwd=d, timeout=240)
        log = open(os.path.join(d, "SA_Patcher_cli.log"), encoding="utf-8", errors="replace").read()
        print("--", args[0], "exit", r.returncode, "\n" + log[-1500:])
        if r.returncode or "Traceback" in log:
            sys.exit("the program failed: " + args[0])
    if not os.path.isfile(os.path.join(d, "patches", "manifest.json")) or "ps2bld" not in log:
        sys.exit("the program did not download or list the patches")
sha = hashlib.sha256(open(exe, "rb").read()).hexdigest()
text = open(NOTES, encoding="utf-8").read().rstrip() if os.path.isfile(NOTES) else "Test build of %s." % VERSION
with open(os.path.join(os.path.dirname(exe), "notes.md"), "w", encoding="utf-8") as f:
    f.write(text + "\n\nSA_Patcher.exe SHA-256: `%s`\nBuilt by GitHub from this tag: `gh attestation verify SA_Patcher.exe -R %s`\n" % (
        sha, os.environ.get("GITHUB_REPOSITORY", "phoonsz/GTASApatcher")))
print("SHA-256", sha)
