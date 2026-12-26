"""Development machine only: makes the SA_Patcher folder ready to ship (needs Python, LLVM and rustc here, not there).

  python prepare.py sync      copy the patch JSONs (G\\patcher\\patches), the scripts they use (G\\ghidra\\scripts) and
                              their data into SA_Patcher\\patches
  python prepare.py slots     measure each script's code and write patches\\slots.json (fixed code address per script)
  python prepare.py record    run many patch combinations with the real compilers and store their output in
                              patches\\toolcache; then the same combinations again in replay mode, which must not miss
  python prepare.py exe       build SA_Patcher.exe with PyInstaller (no signing tool, no game files)
  python prepare.py publish   manifest.json + copy of the shippable files in gtasas\\sa_patches_repo (git push from there)
  python prepare.py doctor    say which compilers and tools this PC has (only patch authors need them)
  python prepare.py release   GitHub release of SA_Patcher.exe from sa_patches_repo (asks gh; --notes FILE)
  python prepare.py all       sync, slots, record, publish, exe

Combinations recorded: everything (both sides of each conflict), the defaults, each patch alone, and all minus one.
A selection outside these still works when its compiler calls have the same inputs (the usual case, since every
script has its own fixed address); if not, the build stops with "compiler output not prepared"."""
import glob, itertools, json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.dirname(HERE)
APP = os.path.join(G, "SA_Patcher")
PATCHES = os.path.join(APP, "patches")
os.environ["SA_PATCHER_HOME"] = APP
sys.path.insert(0, HERE)


def step_files():
    """gamesteps.py and the modules of this folder it imports: they go to the users with the patches (steploader.py)."""
    todo, done = ["gamesteps.py"], []
    while todo:
        f = todo.pop()
        done.append(f)
        for line in re.findall(r"^\s*(?:import|from)\s+([\w, ]+)", open(os.path.join(HERE, f), encoding="utf-8").read(), re.M):
            for n in re.split(r"[, ]+", line):
                if os.path.exists(os.path.join(HERE, n + ".py")) and n + ".py" not in done + todo:
                    todo.append(n + ".py")
    return sorted(done)


def sync_steps():
    dst = os.path.join(PATCHES, "steps")
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    for f in step_files():
        shutil.copy2(os.path.join(HERE, f), dst)
    return step_files()


LAYOUT = os.path.join(HERE, "layout.json")            # tabs and groups of the window (layout.py): goes with the patches


def published_versions(ids):
    """The published JSON and scripts of these patch ids (HEAD of REPO_DIR), into PATCHES. A patch that waits for the owner's
    test ("release": false) and those it replaces stay online as they are; without this publish would take them away."""
    show = lambda path: subprocess.run(["git", "show", "HEAD:patches/" + path], cwd=REPO_DIR, capture_output=True, check=True).stdout
    names = subprocess.run(["git", "ls-tree", "--name-only", "HEAD", "patches/"], cwd=REPO_DIR, capture_output=True, text=True,
                           check=True).stdout.split()
    groups = {}                                     # (tab, first words of a group) -> the group of layout.json
    for t in json.load(open(LAYOUT, encoding="utf-8"))["tabs"]:
        for g in t["groups"]:
            groups.setdefault((t["id"], g["id"].split(" ")[0].lower()), g["id"])
    kept = []
    for n in names:
        n = os.path.basename(n)
        if not re.match(r"\d+_\w+\.json$", n):
            continue
        m = json.loads(show(n).decode("utf-8"))
        if m["id"] not in ids:
            continue
        m["group"] = groups.get((m.get("tab"), m["group"].split(" ")[0].lower()), m["group"])
        with open(os.path.join(PATCHES, n), "w", encoding="utf-8", newline="\n") as f:
            json.dump(m, f, indent=2, ensure_ascii=False)
        for rel in (m.get("scripts") or []) + (m.get("deps") or []):
            path = os.path.normpath(os.path.join(PATCHES, "ghidra", "scripts", rel))
            data = show(os.path.relpath(path, PATCHES).replace(os.sep, "/"))
            if os.path.exists(path) and open(path, "rb").read().replace(b"\r\n", b"\n") != data.replace(b"\r\n", b"\n"):
                sys.exit("%s: another patch needs a different %s" % (m["id"], rel))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "wb").write(data)
        kept.append("%s %s" % (m["id"], m["version"]))
    return kept


def sync():
    src_json = os.path.join(G, "patcher", "patches")
    waiting = set()
    for f in glob.glob(os.path.join(PATCHES, "*.json")):
        if os.path.basename(f) != "slots.json":
            os.remove(f)
    if os.path.isfile(LAYOUT):
        shutil.copy2(LAYOUT, PATCHES)
    scripts, deps = set(), set()
    for f in glob.glob(os.path.join(src_json, "*.json")):
        m = json.load(open(f, encoding="utf-8"))
        if not m.get("release", True):               # not confirmed by the owner: stays on the development machine
            waiting |= {m["id"], *(m.get("replaces") or [])}
            continue
        shutil.copy2(f, PATCHES)
        scripts.update(m.get("scripts", []))
        deps.update(m.get("deps", []))
    sdir = os.path.join(G, "ghidra", "scripts")
    dst = os.path.join(PATCHES, "ghidra", "scripts")
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    todo = set(scripts) | {"cavelib.py"}
    done = set()
    while todo:                                      # scripts and the local modules they import
        s = todo.pop()
        done.add(s)
        text = open(os.path.join(sdir, s), encoding="utf-8").read()
        for line in re.findall(r"^\s*(?:import|from)\s+([\w, ]+)", text, re.M):
            for n in line.replace(" ", "").split(","):
                if n and os.path.exists(os.path.join(sdir, n + ".py")) and n + ".py" not in done:
                    todo.add(n + ".py")
    extra = {"grass_ids_ps2.json", "rsxcheck.py", "rsxchecked.json", "gamedata.py"}    # read by the scripts / the engine without being listed
    for f in sorted(done | extra):
        shutil.copy2(os.path.join(sdir, f), dst)
    for d in deps:
        s = os.path.normpath(os.path.join(sdir, d))
        t = os.path.normpath(os.path.join(dst, d))
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copy2(s, t)
    for f in ("ps2audio/make_tables.py",):           # how a dep was made: for readers, no patch runs it
        if os.path.isdir(os.path.dirname(os.path.join(dst, f))):
            shutil.copy2(os.path.join(sdir, f), os.path.join(dst, f))
    for s, t in (("ps2/DATA/PLANTS.DAT", "ps2/DATA/PLANTS.DAT"),
                 ("work/grass/stock/data/surfinfo.dat", "work/grass/stock/data/surfinfo.dat")):
        os.makedirs(os.path.dirname(os.path.join(PATCHES, t)), exist_ok=True)
        shutil.copy2(os.path.join(G, s), os.path.join(PATCHES, t))
    for f in sorted(glob.glob(os.path.join(dst, "*.py"))):   # also those a patch lists itself ("data"): nothing they import is missing
        for line in re.findall(r"^\s*(?:import|from)\s+([\w, ]+)", open(f, encoding="utf-8").read(), re.M):
            for n in line.split(" import ")[0].replace(" ", "").split(","):
                assert not os.path.exists(os.path.join(sdir, n + ".py")) or os.path.exists(os.path.join(dst, n + ".py")), \
                    "%s imports %s.py, which is not shipped" % (os.path.basename(f), n)
    if waiting and os.path.isdir(os.path.join(REPO_DIR, ".git")):
        print("waiting for a test, the published version stays: %s" % ", ".join(published_versions(waiting)))
    print("synced %d scripts, %d data files, steps: %s" % (len(done | extra), len(deps) + 2, ", ".join(sync_steps())))


def _engine():
    import importlib, engine
    return importlib.reload(engine)


def combos(pats, engine):
    ids = sorted(p.id for p in pats)
    by = {p.id: p for p in pats}
    out = []
    def add(on):
        on = engine.closure(pats, on)
        if engine.check(pats, on):            # drop one side of each conflict
            for p in pats:
                if p.id in on:
                    for c in p.conflicts:
                        if c in on and c > p.id:
                            on.discard(c)
            on = engine.closure(pats, on)
        if not engine.check(pats, on) and on not in out:
            out.append(on)
    full = set(ids)
    add(full)
    for p in pats:                                     # both sides of each conflict
        add((full - set(p.conflicts)) | {p.id})
    add({p.id for p in pats if p.default})
    for i in ids:
        add({i})
        add({p.id for p in pats if p.default} - {i})
        add(full - {i} - set(by[i].conflicts))
    return out


def variants(pats, cs):
    """[(selection, options)]: every combination with the default options, then each patch whose scripts take an option once
    per other value of it (a text option: only its default; its scripts must not hand the text to a compiler)."""
    out = [(on, {}) for on in cs]
    for p in pats:
        for o in p.options:
            if "@OPT:" + o.id in p.args:
                values = [c for c, _ in o.choices] if o.type == "choice" else [True, False] if o.type == "bool" else []
                on = next(on for on in cs if p.id in on)
                out += [(on, {p.id: {o.id: v}}) for v in values if v != o.default]
    return out


def slots():
    """Give every script that adds code and has no slot one at the end of slots.json, 25% + 1 KB larger than its code (a script that
    only changes instructions in place needs none). Slots in use never move or shrink: the addresses in the notes, both people's work and the published records depend on them."""
    path = os.path.join(PATCHES, "slots.json")
    table = json.load(open(path)) if os.path.isfile(path) else {}
    os.environ["SA_NOSLOTS"] = "1"
    os.environ["SA_RECORD"] = "1"
    engine = _engine()
    pats, errs = engine.scan()
    assert not errs, errs
    at, new = max([a + size for a, size in table.values()] or [0xC30000]), []
    for p in pats:                                     # application order
        missing = [s for s in p.scripts if s not in table]
        if missing:
            m = {}
            engine.build(pats, engine.closure(pats, {p.id}), measure=m, use_cache=False, log=lambda s: None)
            for s in [s for s in missing if m.get(s)]:
                size = (int(m[s] * 1.25) + 0x400 + 0xFF) & ~0xFF
                table[s] = [at, size]
                at += size
                new.append(s)
    if new:
        json.dump(table, open(path, "w"), indent=1)
    del os.environ["SA_NOSLOTS"], os.environ["SA_RECORD"]
    print("slots: %d scripts up to %#x, new: %s" % (len(table), at, ", ".join(new) or "none"))


def scrub():
    """Blank every byte of game data in the recorded patches; keep only where it goes (engine.fill_gamedata)."""
    import hashlib
    sys.path.insert(0, os.path.join(PATCHES, "ghidra", "scripts"))
    for m in ("gamedata", "grassvar_ps2"):
        sys.modules.pop(m, None)
    import gamedata
    blocks = sorted(gamedata.blocks(os.path.join(G, "ps2")).items(), key=lambda kv: -len(kv[1]))
    sys.path.pop(0)
    fdir = os.path.join(PATCHES, "frozen")
    for f in os.listdir(fdir):
        rec = json.load(open(os.path.join(fdir, f), encoding="utf-8"))
        areas = [("new", bytearray.fromhex(rec["new"][1]))] + [("text%d" % n, bytearray.fromhex(h)) for n, (o, h) in enumerate(rec["text"])]
        fill = []
        for area, data in areas:
            found, taken = [], []
            for name, b in blocks:
                i = data.find(b)
                while i >= 0:
                    if not any(i < e and i + len(b) > s for s, e in taken):
                        taken.append((i, i + len(b)))
                        found.append((i, name, b))
                    i = data.find(b, i + 1)
            for i, name, b in sorted(found):
                data[i:i + len(b)] = bytes(len(b))
                fill.append([area, i, name, hashlib.sha1(b).hexdigest()])
        rec["new"][1] = areas[0][1].hex()
        for n in range(len(rec["text"])):
            rec["text"][n][1] = areas[n + 1][1].hex()
        rec["fill"] = fill
        json.dump(rec, open(os.path.join(fdir, f), "w", encoding="utf-8"))
        print("%s: %d regions of game data blanked (%d bytes)" % (f, len(fill), sum(len(dict(blocks)[x[2]]) for x in fill)))


STAMP = os.path.join(PATCHES, "record.stamp")


def _inputs_hash():
    """Everything a recording depends on: the shipped patch files (not its own output, not the game folder steps) and the
    original EBOOT."""
    import hashlib
    h = hashlib.sha1()
    for root, dirs, files in os.walk(PATCHES):
        dirs[:] = sorted(d for d in dirs if d not in ("toolcache", "frozen", "steps") and not d.startswith("_hidden_"))
        for f in sorted(files):
            path = os.path.join(root, f)
            if path == STAMP or f == "layout.json":
                continue
            h.update(os.path.relpath(path, PATCHES).replace("\\", "/").encode() + b"\0")
            h.update(open(path, "rb").read())
    h.update(open(os.environ.get("SA_EBOOT", os.path.join(G, "EBOOT.ELF")), "rb").read())
    return h.hexdigest()


def combo_key(on, options):
    return ",".join(sorted(on)) + (" %s" % options if options else "")


def replay():
    """One part of record()'s second half: python prepare.py replay --part I N FILE (FILE.json: combination -> SHA-1)."""
    import hashlib, toolcache
    i, n, shared = sys.argv[sys.argv.index("--part") + 1:][:3]
    want = json.load(open(shared + ".json", encoding="utf-8"))
    engine = _engine()
    pats, errs = engine.scan()
    assert not errs, errs
    cs = variants(pats, combos(pats, engine))
    assert {combo_key(*c) for c in cs} == set(want), "other combinations than the recorded ones"
    toolcache.USED.clear()
    for k, (on, options) in list(enumerate(cs))[int(i)::int(n)]:
        print("replay %2d/%d %s" % (k + 1, len(cs), combo_key(on, options)), flush=True)
        h = hashlib.sha1(engine.build(pats, on, log=lambda s: None, use_cache=False, options=options)).hexdigest()
        if want[combo_key(on, options)] != h:
            raise SystemExit("replay differs from the recorded build: " + combo_key(on, options))
    json.dump(sorted(toolcache.USED), open("%s_%s.json" % (shared, i), "w"))


def freeze_recorder(engine):
    """engine.freeze_record for record(). The recorded block of a script ends where its code ends, or at the end of its slot (zeros)
    when a patch with a later slot ran before it. Both write the same file: the shorter one is kept. Anything else that differs
    between two selections is still an error."""
    first = engine.freeze_record

    def same(rec, short):
        a, b = rec["new"], short["new"]
        return dict(rec, new=0) == dict(short, new=0) and a and b and a[0] == b[0] and a[1].startswith(b[1]) and \
            not a[1][len(b[1]):].strip("0")

    def freeze(inp, out, script, path, env):
        if os.path.exists(path):
            old, rec = json.load(open(path, encoding="utf-8")), engine.freeze_diff(inp, out, script)
            short = old if same(rec, old) else rec if same(old, rec) else None
            if short:
                if engine.freeze_apply(inp, short, script, env) != out:
                    raise RuntimeError("%s: recorded writes do not reproduce the script's output" % script)
                json.dump(short, open(path, "w", encoding="utf-8"))
                return
        first(inp, out, script, path, env)
    return freeze


def record():
    """Record with the real tools, then replay every combination without them and without the PS2 data files:
    each replayed ELF must equal the recorded one. Compiler records nobody replayed are dropped.
    Skipped when nothing it depends on changed since the last good recording (python prepare.py record --force)."""
    import hashlib, toolcache
    stamp = _inputs_hash()
    if "--force" not in sys.argv and os.path.isfile(STAMP) and open(STAMP).read().strip() == stamp:
        print("record: nothing changed since the last recording (--force to redo it)")
        return
    shutil.rmtree(os.path.join(PATCHES, "frozen"), ignore_errors=True)
    want = {}
    for mode in ("1", "0"):
        os.environ["SA_RECORD"] = mode
        engine = _engine()
        engine.clear_cache()
        pats, errs = engine.scan()
        assert not errs, errs
        cs = variants(pats, combos(pats, engine))
        hidden = []
        if mode == "0":
            scrub()
            os.environ["SA_GAMEFILES"] = os.path.join(G, "ps2")
            engine = _engine()
        if mode == "0":                              # the shipped folder has no game data
            for d in ("ps2", "work"):
                if os.path.isdir(os.path.join(PATCHES, d)):
                    os.rename(os.path.join(PATCHES, d), os.path.join(PATCHES, "_hidden_" + d))
                    hidden.append(d)
            toolcache.USED.clear()
        try:
            if mode == "1":
                engine.freeze_record = freeze_recorder(engine)
                for k, (on, options) in enumerate(cs):
                    print("record %2d/%d %s" % (k + 1, len(cs), combo_key(on, options)), flush=True)
                    want[combo_key(on, options)] = hashlib.sha1(engine.build(pats, on, log=lambda s: None, use_cache=False,
                                                                             options=options)).hexdigest()
            else:                                    # only reads: in parallel
                os.makedirs(engine.WORK, exist_ok=True)
                shared = os.path.join(engine.WORK, "replay_%d" % os.getpid())
                json.dump(want, open(shared + ".json", "w", encoding="utf-8"))
                n = 4
                jobs = [subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "replay", "--part", str(i), str(n), shared])
                        for i in range(n)]
                if any([j.wait() for j in jobs]):
                    raise SystemExit("a replay failed, see above")
                for i in range(n):
                    toolcache.USED.update(json.load(open("%s_%d.json" % (shared, i))))
        finally:
            for d in hidden:
                os.rename(os.path.join(PATCHES, "_hidden_" + d), os.path.join(PATCHES, d))
    tc = os.path.join(PATCHES, "toolcache")
    dropped = 0
    for sub in os.listdir(tc):
        for f in os.listdir(os.path.join(tc, sub)):
            if f[:-5] not in toolcache.USED:
                os.remove(os.path.join(tc, sub, f))
                dropped += 1
        if not os.listdir(os.path.join(tc, sub)):
            os.rmdir(os.path.join(tc, sub))
    engine.clear_cache()
    open(STAMP, "w").write(_inputs_hash() + "\n")
    print("%d combinations replay identically without compilers or game data; %d unused compiler records dropped"
          % (len(want), dropped))


def doctor():
    """Which build tools are present. Users of SA_Patcher need none of them; they get the recorded output."""
    msys = r"C:\msys64\ucrt64\bin"
    checks = [
        ("rustc (Rust patches)", ["rustc", "--version"]),
        ("rustc target powerpc64", ["rustc", "--print", "target-libdir", "--target", "powerpc64-unknown-linux-gnu"]),
        ("clang (C patches)", [os.path.join(msys, "clang.exe"), "--version"]),
        ("ld.lld", [os.path.join(msys, "ld.lld.exe"), "--version"]),
        ("spu-gcc in WSL (SPU code)", ["wsl", "-d", "Ubuntu", "--", "bash", "-lc", "~/spu/bin/spu-gcc --version"]),
        ("PyInstaller (exe)", [sys.executable, "-m", "PyInstaller", "--version"]),
        ("gh (releases)", [r"C:\Program Files\GitHub CLI\gh.exe", "--version"]),
    ]
    bad = 0
    for name, cmd in checks:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            ok = r.returncode == 0
            if ok and "target-libdir" in cmd:
                ok = os.path.isdir(r.stdout.strip()) and bool(os.listdir(r.stdout.strip()))
            line = (r.stdout or r.stderr).strip().splitlines()[:1]
        except (OSError, subprocess.TimeoutExpired) as e:
            ok, line = False, [str(e)]
        bad += not ok
        print("%-30s %s  %s" % (name, "ok " if ok else "MISSING", (line or [""])[0][:60]))
    ebook = os.environ.get("SA_EBOOT", os.path.join(G, "EBOOT.ELF"))
    print("%-30s %s  %s" % ("original EBOOT.ELF", "ok " if os.path.isfile(ebook) else "MISSING", ebook))
    print("all present" if not bad else "%d missing: only needed to change or record patches" % bad)


def release():
    """GitHub release of the built exe (after the owner approved). Tag = v + engine.APP_VERSION; title says untested
    unless --tested; notes from --notes FILE. Runs gh, which must be logged in on this PC."""
    engine = _engine()
    tag = "v" + engine.APP_VERSION
    exe_path = os.path.join(APP, "SA_Patcher.exe")
    assert os.path.isfile(exe_path), "build the exe first (prepare.py exe)"
    notes = sys.argv[sys.argv.index("--notes") + 1] if "--notes" in sys.argv else None
    title = "SA_Patcher %s%s" % (engine.APP_VERSION, " (untested)" if "--untested" in sys.argv else "")
    cmd = [r"C:\Program Files\GitHub CLI\gh.exe", "release", "create", tag, exe_path, "-R", "phoonsz/GTASApatcher",
           "--title", title] + (["--notes-file", notes] if notes else ["--generate-notes"])
    print(" ".join('"%s"' % c if " " in c else c for c in cmd))
    if input("create this release? [y/N] ").strip().lower() == "y":
        subprocess.run(cmd, check=True)


REPO_DIR = os.path.join(G, "sa_patches_repo")


def addresses():
    """Which places of the original EBOOT each patch changes (for the detailed view): build with and without it."""
    import struct
    os.environ["SA_GAMEFILES"] = os.path.join(G, "ps2")
    engine = _engine()
    pats, errs = engine.scan()
    assert not errs, errs
    quiet = lambda s: None
    base = engine.source_elf(quiet)
    ph, n = struct.unpack_from(">Q", base, 32)[0], struct.unpack_from(">H", base, 56)[0]
    segs = [struct.unpack_from(">IIQQQQQQ", base, ph + 56 * i) for i in range(n)]
    segs = [(s[2], s[2] + s[5], s[3]) for s in segs if s[0] == 1 and s[5]]     # file range -> address
    by = {p.id: p for p in pats}

    def usable(on):
        for p in pats:
            if p.id in on:
                for c in p.conflicts:
                    on.discard(c) if c > p.id else None
        return on
    for p in pats:
        pub = subprocess.run(["git", "show", "HEAD:patches/" + os.path.basename(p.path)], cwd=REPO_DIR, capture_output=True).stdout
        if pub and json.loads(pub.decode("utf-8"))["version"] == p.version:      # published as it is: its author made the list
            continue
        with_p = engine.closure(pats, {p.id})
        without = {i for i in with_p if i != p.id}
        a = engine.build(pats, without, log=quiet) if without else base
        b = engine.build(pats, with_p, log=quiet)
        marks = []
        for lo, hi, va in segs:
            i = max(lo, 0x1000)                     # not the ELF headers
            while i < hi:
                if a[i:i + 4] != b[i:i + 4]:
                    at = va + (i - lo) & ~3
                    if marks and at <= marks[-1][1] + 16:
                        marks[-1][1] = at + 4
                    else:
                        marks.append([at, at + 4])
                    i = (i & ~3) + 4
                else:
                    i = i + 4096 if a[i:i + 4096] == b[i:i + 4096] and not i & 4095 else i + 4
        found = [["0x%X" % s, e - s] for s, e in marks]
        for folder in (PATCHES, os.path.join(G, "patcher", "patches")):
            f = os.path.join(folder, os.path.basename(p.path))
            m = json.load(open(f, encoding="utf-8")) if os.path.isfile(f) else {}
            if m.get("version") == p.version and m.get("addresses") != found:      # else: waiting for a test, see sync()
                m["addresses"] = found
                with open(f, "w", encoding="utf-8", newline="\n") as out:
                    json.dump(m, out, indent=2, ensure_ascii=False)
        print("%-16s %3d places  %s" % (p.id, len(found), " ".join(x[0] for x in found[:6])))


def patch_index(folder, pats):
    """patches/README.md: what each numbered file is, for people reading the repository."""
    rows = ["| File | Patch | Version | What it does |", "|---|---|---|---|"]
    for p in sorted(pats, key=lambda p: os.path.basename(p.path)):
        f = os.path.basename(p.path)
        m = json.load(open(p.path, encoding="utf-8"))
        text = " ".join((m.get("summary") or "").split()).replace("|", "/")
        rows.append("| [%s](%s) | %s | %s | %s |" % (f, f, m.get("name", p.id), p.version, text))
    head = ["# Patches", "",
            "What SA_Patcher downloads. One `NN_<id>.json` per patch (the number is the order they are listed and applied in);",
            "its Python scripts are in `ghidra/scripts/`. `frozen/`, `toolcache/`, `slots.json` and `manifest.json` are",
            "generated by `tools/prepare.py`: do not edit them by hand.", ""]
    open(os.path.join(folder, "README.md"), "w", encoding="utf-8", newline="\n").write("\n".join(head + rows) + "\n")


def merge_problems(pats, published):
    """Merged patches that would lose a saved selection: the published patches (folder) against the new ones. A patch that
    replaces another must also list what that one replaced, or users who skipped a version lose it."""
    new = {p.id: set(p.raw.get("replaces") or []) for p in pats}
    out = ["%s is listed and also replaced by %s" % (i, k) for k, ids in new.items() for i in ids if i in new]
    for f in sorted(glob.glob(os.path.join(published, "*.json"))):
        m = json.load(open(f, encoding="utf-8"))
        old = m.get("id")
        if not old or old in new:
            lost = set(m.get("replaces") or []) - new.get(old, set()) if old else set()
            if lost and not any(lost <= ids for ids in new.values()):
                out.append("%s no longer replaces %s" % (old, ", ".join(sorted(lost))))
            continue
        heirs = [k for k, ids in new.items() if old in ids]
        if not heirs:
            print("NOTE: %s is no longer published and nothing replaces it: who had it on loses it" % old)
        for k in heirs:
            lost = set(m.get("replaces") or []) - new[k]
            if lost:
                out.append("%s replaces %s and must also list what that one replaced: %s" % (k, old, ", ".join(sorted(lost))))
    return out


def publish():
    """Write manifest.json and lay out the git folder REPO_DIR (then commit + push there): patches/ is what the
    program downloads, app/ the program, tools/ the helper scripts, docs/ the documentation.
    Not shipped: PS2 / PS3 game files (ps2\\, work\\: the grass patches are frozen), caches, logs."""
    # the list of passed shader checks (rsxcheck.py) must fit the scripts, or the users' programs repeat them for minutes
    subprocess.run([sys.executable, os.path.join(HERE, "cachecheck.py"), "--listed"], check=True)
    engine = _engine()
    pats, errs = engine.scan()
    assert not errs, errs
    stale = [f for f in step_files() if open(os.path.join(HERE, f), "rb").read() !=
             open(os.path.join(PATCHES, "steps", f), "rb").read()]
    assert not stale, "run prepare.py sync first: %s changed" % ", ".join(stale)
    assert not os.path.isfile(LAYOUT) or open(LAYOUT, "rb").read() == open(os.path.join(PATCHES, "layout.json"), "rb").read(), \
        "run prepare.py sync first: layout.json changed"
    lost = merge_problems(pats, os.path.join(REPO_DIR, "patches"))
    assert not lost, "\n".join(lost)
    m = engine.make_manifest(pats)
    os.makedirs(REPO_DIR, exist_ok=True)
    for name in os.listdir(REPO_DIR):                  # mirror: drop what is no longer shipped (keep .git, README)
        if name in (".git", ".gitattributes"):
            continue
        path = os.path.join(REPO_DIR, name)
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    for f in list(m["files"]) + ["manifest.json"]:
        t = os.path.join(REPO_DIR, "patches", f)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copy2(os.path.join(PATCHES, f), t)
    patch_index(os.path.join(REPO_DIR, "patches"), pats)
    # SA_Patcher 3.1.0 looks for the manifest in the repository's top folder: tell it to get the new program
    json.dump({"format": 1, "min_app": "3.2.0", "updated": m["updated"], "patches": {}, "files": {}},
              open(os.path.join(REPO_DIR, "manifest.json"), "w", encoding="utf-8"), indent=1)
    extra = os.path.join(G, "repo_extra")              # README, docs, contribution guide, tools
    shutil.copytree(extra, REPO_DIR, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    os.makedirs(os.path.join(REPO_DIR, "app"), exist_ok=True)
    # not gamesteps.py / grassmods.py: their one public copy is patches/steps, so a change there is not a new program
    for f in ("app.pyw", "engine.py", "layout.py", "steploader.py", "toolcache.py", "art.py", "strings.py"):
        shutil.copy2(os.path.join(HERE, f), os.path.join(REPO_DIR, "app", f))
    os.makedirs(os.path.join(REPO_DIR, "tools"), exist_ok=True)          # how the patch files are made
    shutil.copy2(os.path.join(HERE, "prepare.py"), os.path.join(REPO_DIR, "tools", "prepare.py"))
    subprocess.run([sys.executable, os.path.join(REPO_DIR, "tools", "check_repo.py")], check=True)
    print("publish folder ready: %d patch files, %d patches" % (len(m["files"]) + 1, len(m["patches"])))


def exe():
    """SA_Patcher.exe, with the same public script anyone can run (repo_extra/build_exe.py)."""
    sys.path.insert(0, os.path.join(G, "repo_extra", "tools"))
    import build_exe
    sys.path.pop(0)
    print("built", build_exe.build(HERE, APP, os.path.join(HERE, "_build")))


if __name__ == "__main__":
    what = next((a for a in sys.argv[1:] if not a.startswith("--")), "all")
    for step in (["sync", "slots", "record", "addresses", "publish", "exe"] if what == "all" else [what]):
        globals()[step]()
