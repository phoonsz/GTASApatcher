"""The checks of the PS3Cache.dat scripts (new shader programs run in the interpreter rsxfp.py against a model of the PS2
formula, hundreds of random inputs each: minutes) need to pass once, not again on every computer.

rsxchecked.json lists the runs that passed all of them: SHA-1 of the script, its modules and its input -> SHA-1 of its output.
  start(__file__, data)   the run is in the list: `on` is off and the functions marked @check do nothing. Any other script,
                          module or input: all checks run
  finish(out)             a run from the list must give exactly the output that was checked
SA_RSXCHECK=full runs the checks always. patcher_app/cachecheck.py --record makes the list (never edit it by hand)."""
import functools, hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(HERE, "rsxchecked.json")
on, _key, _want = True, None, None


def start(script, data):
    global on, _key, _want
    files = {os.path.abspath(script)}
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        # in SA_Patcher.exe Python's own modules say a bare name: not ours. A module left out here only means all checks run
        if f and os.path.isabs(f) and os.path.isfile(f) and os.path.normcase(os.path.dirname(os.path.abspath(f))) == os.path.normcase(HERE):
            files.add(os.path.abspath(f))
    h = hashlib.sha1()
    for name, f in sorted((os.path.basename(f), f) for f in files):
        with open(f, "rb") as src:
            h.update(name.encode() + b"\0" + hashlib.sha1(src.read().replace(b"\r\n", b"\n")).digest())
    h.update(hashlib.sha1(data).digest())
    _key, _want = h.hexdigest(), None
    if os.environ.get("SA_RSXCHECK") != "full":
        try:
            with open(LIST, encoding="utf-8") as f:
                _want = json.load(f).get(_key)
        except (OSError, ValueError):
            pass                                             # no list: check everything
    on = _want is None


def check(f):
    @functools.wraps(f)
    def g(*a, **k):
        if on:
            f(*a, **k)
    return g


def finish(out):
    sha = hashlib.sha1(out).hexdigest()
    assert on or sha == _want, "the output is not the one that was checked"
    if on and os.environ.get("SA_RSXCHECK_LOG"):
        with open(os.environ["SA_RSXCHECK_LOG"], "a") as f:
            f.write("%s %s\n" % (_key, sha))
