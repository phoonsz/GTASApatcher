"""Recorded compiler output, so the patch scripts run without any compiler installed.

The patch scripts call external tools through subprocess.run (rustc, rust-lld, clang, llvm-mc, llvm-objcopy, llvm-readelf).
With the fixed code slots (cavelib PATCH_SLOTS) every call gets the same inputs whatever patches are selected, so its
output can be recorded once on the development machine and replayed everywhere else.

Key of a call = the command line, where
  - a file that exists under the patch data or a work/temp folder counts by its content (sha1), not its path,
  - a path in a work/temp folder that does not exist yet is an output (counted by its file name),
  - environment variables the call changes that name a folder count by the content of the *.rs files in it,
  - everything else (tool paths, options) counts as written.
A record holds return code, stdout, stderr and the bytes of every output file. Replay writes the outputs and returns
the same result. mode "record": run the real tool when the key is unknown and store it; "replay": unknown key = error."""
import base64, hashlib, json, os, subprocess

_real_run = subprocess.run
USED = set()                 # keys replayed in this process (prepare.py drops the others)


def _sha1(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()


class ToolCache:
    def __init__(self, store, roots, temps, mode="replay"):
        self.store = store
        self.roots = [os.path.normcase(os.path.abspath(r)) for r in roots]
        self.temps = [os.path.normcase(os.path.abspath(t)) for t in temps]
        self.mode = mode
        self.hits = self.recorded = 0

    def _under(self, p, bases):
        return any(p == b or p.startswith(b + os.sep) for b in bases)

    def _part(self, a):
        """(key text, output path or None) for one command-line item."""
        if isinstance(a, os.PathLike):
            a = os.fspath(a)
        if not isinstance(a, str):
            return str(a), None
        if os.path.isabs(a):
            p = os.path.normcase(os.path.abspath(a))
            temp, root = self._under(p, self.temps), self._under(p, self.roots)
            if (temp or root) and os.path.isfile(a):
                return "F:" + _sha1(a), None
            if temp and not os.path.exists(a):
                return "O:" + os.path.basename(a), a
            if temp or root:
                return "D:" + os.path.basename(a), None
        return a, None

    def run(self, cmd, *args, **kw):
        if isinstance(cmd, (str, bytes)):
            raise RuntimeError("toolcache: command lines must be lists")
        if str(cmd[0]).lower() == "wsl":               # SPU compiler: paths are inside a shell string, never recorded
            return _real_run(cmd, *args, **kw)
        parts, outs = [], []
        for a in cmd:
            k, out = self._part(a)
            parts.append(k)
            if out:
                outs.append(out)
        env = kw.get("env")
        if env:
            for name in sorted(env):
                v = env[name]
                if os.environ.get(name) != v and isinstance(v, str) and os.path.isdir(v):
                    files = sorted(f for f in os.listdir(v) if f.endswith(".rs"))
                    parts.append("ENV:%s=%s" % (name, ",".join(f + ":" + _sha1(os.path.join(v, f)) for f in files)))
        key = hashlib.sha1("\0".join(parts).encode("utf-8", "surrogateescape")).hexdigest()
        path = os.path.join(self.store, key[:2], key + ".json")
        text = kw.get("text") or kw.get("universal_newlines")
        if os.path.exists(path):
            rec = json.load(open(path, encoding="utf-8"))
            for i, out in enumerate(outs):
                data = rec["outs"][i]
                if data is not None:
                    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
                    open(out, "wb").write(base64.b64decode(data))
            so, se = (base64.b64decode(rec[n]) for n in ("stdout", "stderr"))
            if text:
                so, se = so.decode("utf-8", "replace"), se.decode("utf-8", "replace")
            self.hits += 1
            USED.add(key)
            res = subprocess.CompletedProcess(cmd, rec["rc"], so, se)
            if kw.get("check") and rec["rc"]:
                raise subprocess.CalledProcessError(rec["rc"], cmd, so, se)
            return res
        if self.mode != "record":
            raise RuntimeError("compiler output not prepared for this patch combination: %s\n(key %s)" %
                               (" ".join(os.path.basename(str(c)) for c in cmd[:2]), key))
        res = _real_run(cmd, *args, **kw)
        def raw(x):
            if x is None:
                return b""
            return x.encode("utf-8") if isinstance(x, str) else x
        # cmd: names only, so shipped records hold no local paths
        rec = {"cmd": [os.path.basename(str(c)) for c in cmd], "rc": res.returncode,
               "stdout": base64.b64encode(raw(res.stdout)).decode(), "stderr": base64.b64encode(raw(res.stderr)).decode(),
               "outs": [base64.b64encode(open(o, "rb").read()).decode() if os.path.isfile(o) else None for o in outs]}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        json.dump(rec, open(tmp, "w", encoding="utf-8"))
        os.replace(tmp, path)
        self.recorded += 1
        return res

    def install(self):
        subprocess.run = self.run

    @staticmethod
    def uninstall():
        subprocess.run = _real_run
