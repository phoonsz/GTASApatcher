"""San Andreas PS3 Patcher (window; SA_Patcher.exe). Pick patches, press Build.
Needs the user's own original EBOOT next to the program; patches in patches\\, builds go to EBOOTs\\. Work: engine.py.
Two views (simple: what each patch fixes and what it can break; detailed: addresses, code, how to contribute) and two
languages (English, Portuguese). Screen texts: strings.py; patch texts: patches\\*.json."""
import json, os, queue, sys, threading, time, traceback, webbrowser
import tkinter as tk
from tkinter import filedialog

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False) and sys.stdout is None:      # windowed exe: no console
    sys.stdout = sys.stderr = open(os.devnull, "w")
sys.path.insert(0, HERE)
import art
import engine
from strings import S

try:
    from PIL import ImageTk
except ImportError:          # the window still works without art
    ImageTk = None

BG, PANEL, CARD, CARD_HI, CARD_SEL = "#131518", "#1b1e22", "#22262b", "#2a2f35", "#26332a"
LINE, TEXT, MUTED = "#30363c", "#ece6c6", "#9ba39b"
GREEN, GREEN_D, AMBER, RED, BLUE = "#55b85a", "#2f7d34", "#e3a83b", "#ff5f57", "#5aa0e8"
STATUS_COL = {"tested": GREEN, "untested": AMBER, "experimental": RED}
TABS = ["base", "image", "world", "gameplay", "performance"]
FONT = "Segoe UI"
SETTINGS = os.path.join(engine.APPDIR, "settings.json")
REPO_URL = "https://github.com/%s" % engine.REPO


def font(size, weight="normal"):
    return (FONT, size, weight)


def load_settings():
    try:
        return json.load(open(SETTINGS, encoding="utf-8"))
    except Exception:
        return {}


def save_settings(s):
    try:
        json.dump(s, open(SETTINGS, "w", encoding="utf-8"), indent=2)
    except OSError:
        pass


class Toggle(tk.Canvas):
    """Pill switch."""
    def __init__(self, master, on, command, bg):
        super().__init__(master, width=46, height=24, bg=bg, highlightthickness=0, cursor="hand2")
        self.on, self.command = on, command
        self.bind("<Button-1>", lambda e: self.command())
        self.draw()

    def draw(self):
        self.delete("all")
        c = GREEN if self.on else "#454b52"
        self.create_oval(2, 2, 22, 22, fill=c, outline=c)
        self.create_oval(24, 2, 44, 22, fill=c, outline=c)
        self.create_rectangle(12, 2, 34, 22, fill=c, outline=c)
        x = 34 if self.on else 12
        self.create_oval(x - 8, 4, x + 8, 20, fill="#f4f1e2", outline="")

    def set(self, on, bg=None):
        self.on = on
        if bg:
            self.configure(bg=bg)
        self.draw()


class Scroll(tk.Frame):
    """A frame that scrolls; put widgets in .inner."""
    def __init__(self, master, bg=PANEL):
        super().__init__(master, bg=bg, highlightthickness=1, highlightbackground=LINE)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        sb = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview, width=12)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        item = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(item, width=e.width))
        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self.wheel))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))

    def wheel(self, e):
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-e.delta // 120 * 3, "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)


class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        self.last_build = None
        self.src_ok = None
        self.cancel = False
        self.cards = {}
        self.selected = None
        self.log_lines = []
        self.settings = load_settings()
        self.lang = self.settings.get("lang", "en")
        self.detailed = self.settings.get("detailed", False)
        self.tab = self.settings.get("tab", "base")
        self.name = tk.StringVar(value=self.settings.get("name", "EBOOT_patcher"))
        self.install = tk.StringVar(value=self.settings.get("install", ""))
        self.install_on = tk.BooleanVar(value=self.settings.get("install_on", False))
        self.pats, self.errs = engine.scan()
        self.by = {p.id: p for p in self.pats}
        saved = self.settings.get("on")
        self.on = engine.closure(self.pats, {i for i in saved if i in self.by}) if saved is not None \
            else self.defaults()
        self.known = set(self.settings.get("known", [p.id for p in self.pats]))
        self.add_new_defaults(self.pats)
        self.sig = self.signature()
        self.images = {}

        root.configure(bg=BG)
        root.geometry(self.settings.get("geometry", "1280x860"))
        root.minsize(1040, 700)
        self.set_icon()
        self.build_ui()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(60, self.poll)
        root.after(1500, self.watch)
        root.after(300, self.start_update)

    # ---------- texts ----------
    def t(self, key, *args):
        s = S[key][1 if self.lang == "pt" else 0]
        return s % args if args else s

    def px(self, p, field):
        """A patch's text in the current language (name, summary, good, bad, contribute)."""
        return (p.pt.get(field) if self.lang == "pt" else None) or getattr(p, field)

    def pname(self, pid):
        return self.px(self.by[pid], "name") if pid in self.by else pid

    def names(self, ids):
        return ", ".join(self.pname(i) for i in sorted(ids))

    # ---------- art ----------
    def set_icon(self):
        im = art.icon(64) if ImageTk else None
        if im:
            self.icon = ImageTk.PhotoImage(im)
            self.root.iconphoto(True, self.icon)

    def draw_banner(self, head):
        if not head.winfo_exists():
            return
        w = max(600, head.winfo_width())
        if self._banner_w == w:
            return
        self._banner_w = w
        im = art.banner(w, 130, self.t("tagline")) if ImageTk else None
        head.delete("all")
        if im:
            self.images["banner"] = ImageTk.PhotoImage(im)
            head.create_image(0, 0, image=self.images["banner"], anchor="nw")
        else:
            head.create_text(30, 60, text="San Andreas PS3 Patcher", fill=TEXT, font=font(28, "bold"), anchor="w")

    # ---------- layout ----------
    def button(self, master, text, cmd, active=False):
        bg = GREEN_D if active else CARD
        b = tk.Label(master, text=text, bg=bg, fg="white" if active else TEXT, font=font(9, "bold"), padx=12, pady=4,
                     cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(bg=GREEN_D if active else CARD_HI))
        b.bind("<Leave>", lambda e: b.configure(bg=bg))
        return b

    def entry(self, master, var, width):
        return tk.Entry(master, textvariable=var, width=width, bg=CARD, fg=TEXT, insertbackground=TEXT, relief="flat",
                        font=font(10), highlightthickness=1, highlightbackground=LINE, highlightcolor=GREEN)

    def build_ui(self):
        """(Re)build the whole window: at start and when the language or the view changes."""
        for w in self.root.winfo_children():
            w.destroy()
        self.root.title("San Andreas PS3 Patcher %s" % engine.APP_VERSION)
        self._banner_w = 0
        head = tk.Canvas(self.root, height=130, bg=BG, highlightthickness=0)
        head.pack(fill="x")
        head.bind("<Configure>", lambda e: self.root.after_idle(self.draw_banner, head))

        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=18, pady=(10, 0))
        self.tabbar = tk.Frame(bar, bg=BG)
        self.tabbar.pack(side="left")
        for label, value in (("Português", "pt"), ("English", "en")):
            self.button(bar, label, lambda v=value: self.set_lang(v), self.lang == value).pack(side="right", padx=(4, 0))
        tk.Label(bar, text="|", bg=BG, fg=LINE).pack(side="right", padx=8)
        for key, value in (("detailed", True), ("simple", False)):
            self.button(bar, self.t(key), lambda v=value: self.set_view(v), self.detailed == value).pack(
                side="right", padx=(4, 0))
        tk.Label(bar, text="|", bg=BG, fg=LINE).pack(side="right", padx=8)
        self.button(bar, self.t("help"), self.show_help).pack(side="right")

        sub = tk.Frame(self.root, bg=BG)
        sub.pack(fill="x", padx=18, pady=(8, 6))
        self.tabnote = tk.Label(sub, text="", bg=BG, fg=MUTED, font=font(10), anchor="w")
        self.tabnote.pack(side="left")
        for key, fn in (("none", self.preset_none), ("confirmed", self.preset_tested), ("defaults", self.preset_default)):
            self.button(sub, self.t(key), fn).pack(side="right", padx=(6, 0))
        self.count = tk.Label(sub, text="", bg=BG, fg=TEXT, font=font(10, "bold"))
        self.count.pack(side="right", padx=10)

        bottom = tk.Frame(self.root, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=18, pady=12)
        self.build_bottom(bottom)

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=18)
        body.rowconfigure(0, weight=1)
        self.listing = Scroll(body)
        if self.detailed:
            body.columnconfigure(0, weight=4, uniform="c")
            body.columnconfigure(1, weight=5, uniform="c")
            self.listing.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
            self.details = Scroll(body)
            self.details.grid(row=0, column=1, sticky="nsew")
        else:
            body.columnconfigure(0, weight=1)
            self.listing.grid(row=0, column=0, sticky="nsew")
            self.details = None
        self.fill_tabs()
        self.fill_cards()
        self.refresh_state()

    def build_bottom(self, bottom):
        row1 = tk.Frame(bottom, bg=BG)
        row1.pack(fill="x")
        tk.Label(row1, text=self.t("output"), bg=BG, fg=MUTED, font=font(10, "bold")).pack(side="left")
        self.entry(row1, self.name, 24).pack(side="left", padx=(8, 18))
        tk.Checkbutton(row1, text=self.t("install"), variable=self.install_on, bg=BG, fg=TEXT, selectcolor=CARD,
                       activebackground=BG, activeforeground=TEXT, font=font(10, "bold"),
                       command=self.refresh_state).pack(side="left")
        self.entry(row1, self.install, 40).pack(side="left", padx=(6, 6), fill="x", expand=True)
        self.button(row1, self.t("browse"), self.browse).pack(side="left")

        row2 = tk.Frame(bottom, bg=BG)
        row2.pack(fill="x", pady=(10, 0))
        self.build_btn = tk.Label(row2, text=self.t("cancel" if self.busy else "build"), bg=GREEN_D, fg="white",
                                  font=("Impact", 18), padx=34, pady=6, cursor="hand2")
        self.build_btn.pack(side="left")
        self.build_btn.bind("<Button-1>", lambda e: self.start_build())
        side = tk.Frame(row2, bg=BG)
        side.pack(side="right")
        self.button(side, self.t("open_out"), self.open_out).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.button(side, self.t("open_game"), self.open_gamefiles).grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(4, 0))
        self.button(side, self.t("update"), self.start_update).grid(row=0, column=1, sticky="ew")
        self.button(side, self.t("log"), self.show_log).grid(row=1, column=1, sticky="ew", pady=(4, 0))
        mid = tk.Frame(row2, bg=BG)
        mid.pack(side="left", fill="x", expand=True, padx=16)
        self.status = tk.Label(mid, text="", bg=BG, fg=MUTED, font=font(10), anchor="w", justify="left", wraplength=600)
        self.status.pack(fill="x")
        mid.bind("<Configure>", lambda e: self.status.winfo_exists() and self.status.configure(wraplength=max(200, e.width - 10)))
        self.prog = tk.Canvas(mid, height=8, bg=CARD, highlightthickness=0)
        self.prog.pack(fill="x", pady=(5, 0))

    def set_lang(self, lang):
        if lang != self.lang:
            self.lang = lang
            self.build_ui()

    def set_view(self, detailed):
        if detailed != self.detailed:
            self.detailed = detailed
            self.build_ui()

    # ---------- tabs and cards ----------
    def tabs(self):
        have = {p.tab for p in self.pats}
        return [x for x in TABS if x in have] + sorted(have - set(TABS))

    def fill_tabs(self):
        for w in self.tabbar.winfo_children():
            w.destroy()
        tabs = self.tabs()
        if tabs and self.tab not in tabs:
            self.tab = tabs[0]
        for tab in tabs:
            n = sum(1 for p in self.pats if p.tab == tab and p.id in self.on)
            label = self.t("tab_" + tab) if "tab_" + tab in S else tab
            self.button(self.tabbar, "%s  (%d)" % (label, n) if n else label, lambda x=tab: self.set_tab(x),
                        tab == self.tab).pack(side="left", padx=(0, 4))
        self.tabnote.configure(text=self.t("note_" + self.tab) if "note_" + self.tab in S else "")

    def set_tab(self, tab):
        self.tab = tab
        self.selected = None
        self.fill_tabs()
        self.fill_cards()

    def shown(self):
        return [p for p in engine.display(self.pats) if p.tab == self.tab]

    def badges(self, p):
        out = []
        if p.indispensable:
            out.append((self.t("indispensable"), "#8a2f2b"))
        users = [q.id for q in engine.display(self.pats) if p.id in q.needs]
        if users and not p.indispensable:
            out.append((self.t("required_by", ", ".join(self.pname(i) for i in users)), "#7a5a12"))
        if p.needs:
            out.append((self.t("needs", ", ".join(self.pname(i) for i in p.needs)), "#2d4f73"))
        if p.recommends:
            out.append((self.t("use_with", ", ".join(self.pname(i) for i in p.recommends)), "#2d4f73"))
        if p.conflicts:
            out.append((self.t("not_with", ", ".join(self.pname(i) for i in p.conflicts)), "#454b52"))
        if p.gamefiles:
            out.append((self.t("your_files"), "#5a3d73"))
        return out

    def line(self, master, text, color, size=10, bold=False, pady=0, wrap=True):
        lb = tk.Label(master, text=text, bg=master["bg"], fg=color, font=font(size, "bold" if bold else "normal"),
                      anchor="w", justify="left")
        lb.pack(fill="x", pady=pady)
        if wrap:
            lb.configure(wraplength=360)
            lb.bind("<Configure>", lambda e, w=lb: w.configure(wraplength=max(200, e.width - 8)))
        return lb

    def fill_cards(self):
        self.listing.clear()
        self.cards = {}
        for p in self.shown():
            self.make_card(p)
        tk.Frame(self.listing.inner, bg=PANEL, height=10).pack()
        if self.detailed:
            ids = [p.id for p in self.shown()]
            self.select(self.selected if self.selected in ids else (ids[0] if ids else None))
        for pid in self.cards:
            self.paint(pid)

    def make_card(self, p):
        c = tk.Frame(self.listing.inner, bg=CARD, highlightthickness=1, highlightbackground=CARD)
        c.pack(fill="x", padx=12, pady=4)
        tg = Toggle(c, p.id in self.on, lambda i=p.id: self.toggle(i), CARD)
        tg.pack(side="left", anchor="n", padx=(12, 12), pady=14)
        txt = tk.Frame(c, bg=CARD)
        txt.pack(side="left", fill="x", expand=True, pady=10, padx=(0, 10))
        top = tk.Frame(txt, bg=CARD)
        top.pack(fill="x")
        parts = [c, txt, top]
        nm = tk.Label(top, text=self.px(p, "name"), bg=CARD, fg=TEXT, font=font(12, "bold"), anchor="w")
        nm.pack(side="left")
        chip = tk.Label(top, text=self.t("st_" + p.status) + ("   v" + p.version if p.version else ""), bg=CARD,
                        fg=STATUS_COL.get(p.status, MUTED), font=font(8, "bold"), padx=8)
        chip.pack(side="left")
        parts += [nm, chip]
        bl = self.badges(p)
        if bl:
            row = tk.Frame(txt, bg=CARD)
            row.pack(fill="x", pady=(3, 2))
            parts.append(row)
            for k, (text, color) in enumerate(bl):
                tk.Label(row, text=text, bg=color, fg="#f4f1e2", font=font(8, "bold"), padx=7, pady=1).grid(
                    row=k if self.detailed else k // 2, column=0 if self.detailed else k % 2, sticky="w", padx=(0, 6), pady=1)
        parts.append(self.line(txt, self.px(p, "summary"), MUTED))
        if not self.detailed:
            for g in self.px(p, "good"):
                parts.append(self.line(txt, "✔  " + g, TEXT))
            for b in self.px(p, "bad"):
                parts.append(self.line(txt, "✖  " + b, RED))
        miss = engine.missing_files(p)
        if miss:
            parts.append(self.line(txt, self.t("missing_files", len(miss), engine.GAMEFILES), AMBER, 9))
        if self.detailed:
            for w in parts:
                w.bind("<Button-1>", lambda e, i=p.id: self.select(i), add="+")
                w.configure(cursor="hand2")
        self.cards[p.id] = (c, parts, tg)

    def paint(self, pid):
        if pid not in self.cards:
            return
        c, parts, tg = self.cards[pid]
        sel = self.detailed and pid == self.selected
        bg = CARD_SEL if sel else CARD
        for w in parts:
            w.configure(bg=bg)
        c.configure(highlightbackground=GREEN if sel else bg)
        tg.set(pid in self.on, bg)

    def select(self, pid):
        old, self.selected = self.selected, pid
        if old:
            self.paint(old)
        if pid:
            self.paint(pid)
        self.show_details(pid)

    # ---------- details ----------
    def link(self, master, text, url):
        lb = tk.Label(master, text=text, bg=master["bg"], fg=BLUE, font=(FONT, 10, "underline"), cursor="hand2", anchor="w")
        lb.pack(fill="x", pady=1)
        lb.bind("<Button-1>", lambda e: webbrowser.open(url))

    def show_details(self, pid):
        if not self.details:
            return
        self.details.clear()
        box = tk.Frame(self.details.inner, bg=PANEL)
        box.pack(fill="both", expand=True, padx=22, pady=18)
        p = self.by.get(pid)
        if not p:
            return

        def head(key, color=MUTED):
            self.line(box, self.t(key), color, 9, True, pady=(14, 3))

        self.line(box, self.px(p, "name"), TEXT, 19, True)
        self.line(box, self.px(p, "summary"), "#d8d3b6", 12, pady=(2, 0))
        if self.px(p, "good"):
            head("h_good", GREEN)
            for g in self.px(p, "good"):
                self.line(box, "✔  " + g, TEXT)
        if self.px(p, "bad"):
            head("h_bad", RED)
            for b in self.px(p, "bad"):
                self.line(box, "✖  " + b, RED)
        if self.px(p, "contribute"):
            head("h_contribute", BLUE)
            for c in self.px(p, "contribute"):
                self.line(box, "➤  " + c, TEXT)
        head("h_code")
        for s in p.scripts:
            self.link(box, "ghidra/scripts/" + s, "%s/blob/main/ghidra/scripts/%s" % (REPO_URL, s))
        for d in p.deps:
            path = os.path.normpath("ghidra/scripts/" + d).replace("\\", "/")
            if path.endswith((".rs", ".c", ".s", ".ld")):
                self.link(box, path, "%s/blob/main/%s" % (REPO_URL, path))
        self.link(box, self.t("contribute_link"), REPO_URL + "/blob/main/CONTRIBUTING.md")
        head("h_addresses")
        if p.addresses:
            self.line(box, self.t("addresses_note"), MUTED, 9)
            text = "\n".join("%s   %d %s" % (a, n, self.t("bytes")) for a, n in p.addresses)
            tk.Label(box, text=text, bg=PANEL, fg="#b9c0b5", font=("Consolas", 10), anchor="w", justify="left").pack(fill="x")
        try:
            slots = json.load(open(engine.SLOTS))
            for s in p.scripts:
                if s in slots:
                    self.line(box, self.t("new_code", slots[s][0], s), MUTED, 9)
        except (OSError, ValueError):
            pass
        if p.data:
            head("h_data")
            for d in p.data:
                self.line(box, "•  " + d, TEXT)
        if p.gamefiles:
            head("h_gamefiles")
            self.line(box, self.t("gamefiles_note", engine.GAMEFILES), TEXT)
            self.line(box, "\n".join(p.gamefiles), "#b9c0b5", 9, wrap=False)
        head("h_scripts")
        for s, doc in p.docstrings():
            self.line(box, s, GREEN, 10, True, pady=(6, 2))
            self.line(box, doc or "-", "#b9c0b5", 9)

    # ---------- selection logic ----------
    def defaults(self):
        """Default patches whose game files are there."""
        on = set()
        for p in self.pats:
            if p.default:
                add = engine.closure(self.pats, {p.id})
                if not any(engine.missing_files(q) for q in self.pats if q.id in add):
                    on |= add
        return on

    def add_new_defaults(self, pats):
        ok = self.defaults()
        for p in pats:                      # patches added since last time: use their default
            if p.id not in self.known and p.id in ok:
                self.on |= engine.closure(self.pats, {p.id})
        self.known |= set(self.by)

    def dependents(self, pid):
        out, todo = set(), [pid]
        while todo:
            x = todo.pop()
            for p in self.pats:
                if x in p.needs and p.id not in out:
                    out.add(p.id)
                    todo.append(p.id)
        return out

    def toggle(self, pid):
        if self.busy:
            return
        notes = []
        used = self.dependents(pid) & self.on
        if pid in self.on and used and self.by[pid].required:
            self.refresh_state(self.t("is_required", self.pname(pid), self.names(used)))
            return
        if pid in self.on:
            self.on -= {pid} | used
            if used:
                notes.append(self.t("also_off", self.names(used)))
        else:
            add = engine.closure(self.pats, {pid})
            for a in add:
                for c in self.by[a].conflicts:
                    if c in self.on:
                        drop = {c} | (self.dependents(c) & self.on)
                        self.on -= drop
                        notes.append(self.t("conflict_off", self.names(drop)))
            extra = add - {pid} - self.on
            if extra:
                notes.append(self.t("also_on", self.names(extra)))
            self.on |= add
            missing = [r for r in self.by[pid].recommends if r in self.by and r not in self.on]
            if missing:
                notes.append(self.t("recommend", self.names(missing)))
        self.refresh_state(" ".join(notes))
        if self.detailed:
            self.select(pid)

    def preset_default(self):
        self.set_on(self.defaults())

    def preset_tested(self):
        self.set_on({i for i in self.defaults() if self.by[i].status == "tested"})

    def preset_none(self):
        self.set_on(set())

    def set_on(self, on):
        if not self.busy:
            self.on = set(on)
            self.refresh_state()

    def problems(self):
        """Why a build cannot start, in the current language."""
        out = []
        src = engine.find_source()
        if src is None:
            out.append(self.t("no_eboot", engine.APPDIR))
        elif src.upper().endswith(".BIN") and not engine.resigner():
            out.append(self.t("no_resigner"))
        elif self.src_ok is False:
            out.append(self.t("not_original"))
        for p in self.pats:
            if p.id in self.on and engine.missing_files(p):
                out.append(self.t("need_game", self.px(p, "name"), engine.GAMEFILES))
        out += [e for e in engine.check(self.pats, self.on) if "gamefiles folder" not in e] + self.errs
        return out

    def refresh_state(self, note=""):
        for pid in self.cards:
            self.paint(pid)
        self.fill_tabs()
        n = len(self.on)
        self.count.configure(text=self.t("count", n, len(self.pats)))
        if not self.busy:
            errs = self.problems()
            if not self.pats:
                self.set_status(self.t("no_patches"), AMBER)
            elif note:
                self.set_status(note, TEXT)
            elif errs:
                self.set_status("⚠  " + errs[0] + ("  (+%d)" % (len(errs) - 1) if len(errs) > 1 else ""), AMBER)
            elif not self.on:
                self.set_status(self.t("pick_one"), MUTED)
            else:
                self.set_status(self.t("ready" if engine.resigner() else "ready_unsigned", n), GREEN)
            self.build_btn.configure(bg=GREEN_D if self.on and not errs else "#3a3f45")
        self.settings.update(on=sorted(self.on), known=sorted(self.known))

    def set_status(self, text, col=MUTED):
        self.status.configure(text=text, fg=col)

    # ---------- windows ----------
    def text_window(self, title, text):
        w = tk.Toplevel(self.root, bg=BG)
        w.title(title)
        w.geometry("820x640")
        frame = tk.Frame(w, bg=BG)
        box = tk.Text(frame, bg=PANEL, fg=TEXT, wrap="word", relief="flat", padx=20, pady=16, font=font(11),
                      highlightthickness=0)
        sb = tk.Scrollbar(frame, command=box.yview)
        box.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        box.pack(fill="both", expand=True)
        frame.pack(fill="both", expand=True)
        box.insert("end", text)
        box.configure(state="disabled")
        return w

    def show_help(self):
        w = self.text_window(self.t("help"), self.t("help_text"))
        doc = "TUTORIAL.pt-BR.md" if self.lang == "pt" else "TUTORIAL.md"
        self.button(w, self.t("tutorial_link"), lambda: webbrowser.open(REPO_URL + "/blob/main/docs/" + doc)).pack(pady=6)

    def show_log(self):
        self.text_window("Log", "\n".join(self.log_lines) or "-")

    def open_out(self):
        """The last build's folder (EBOOT + patches.txt) if there is one, else EBOOTs."""
        os.makedirs(engine.OUTDIR, exist_ok=True)
        os.startfile(self.last_build if self.last_build and os.path.isdir(self.last_build) else engine.OUTDIR)

    def open_gamefiles(self):
        for d in ("DATA", os.path.join("MODELS", "GRASS")):
            os.makedirs(os.path.join(engine.GAMEFILES, d), exist_ok=True)
        os.startfile(engine.GAMEFILES)

    def browse(self):
        d = filedialog.askdirectory(initialdir=self.install.get() or engine.APPDIR, title=self.t("game_folder"))
        if d:
            self.install.set(os.path.normpath(d))
            self.install_on.set(True)
            self.refresh_state()

    # ---------- startup: patches from GitHub, then check the user's EBOOT ----------
    def start_update(self):
        if self.busy:
            return
        self.busy = True
        self.set_status(self.t("checking"), TEXT)
        threading.Thread(target=self.update_worker, daemon=True).start()

    def update_worker(self):
        try:
            changed, msg = engine.update(log=lambda s: self.q.put(("log", s)))
        except Exception as e:
            changed, msg = {}, "update failed: %s" % e
            engine.log_error(traceback.format_exc())
        ok = None
        if engine.find_source():
            try:
                engine.source_elf(log=lambda s: None)
                ok = True
            except Exception as e:
                ok = False
                self.q.put(("log", str(e)))
        self.q.put(("updated", changed, msg, ok))

    # ---------- watching the folder ----------
    def signature(self):
        sig = []
        for d, ext in ((engine.PATCHDIR, ".json"), (engine.SCRIPTS, ".py")):
            try:
                sig += [(f, os.path.getmtime(os.path.join(d, f))) for f in sorted(os.listdir(d)) if f.endswith(ext)]
            except OSError:
                pass
        sig.append(("source", engine.find_source(), engine.resigner()))
        sig.append(("game", [engine.missing_files(p) for p in getattr(self, "pats", []) if p.gamefiles]))
        return repr(sig)

    def watch(self):
        if not self.busy:
            s = self.signature()
            if s != self.sig:
                self.sig = s
                self.rescan()
        self.root.after(1500, self.watch)

    def rescan(self):
        self.pats, self.errs = engine.scan()
        self.by = {p.id: p for p in self.pats}
        self.on = {i for i in self.on if i in self.by}
        self.add_new_defaults(self.pats)
        self.fill_tabs()
        self.fill_cards()
        self.refresh_state()

    # ---------- build ----------
    def start_build(self):
        if self.busy:
            self.cancel = True
            self.set_status(self.t("cancelling"), AMBER)
            return
        if not self.on or self.problems():
            self.refresh_state()
            return
        name = "".join(ch for ch in self.name.get().strip() if ch.isalnum() or ch in "_-.") or "EBOOT_patcher"
        install = self.install.get().strip() if self.install_on.get() else None
        if install and not os.path.isdir(install):
            self.set_status(self.t("no_install", install), RED)
            return
        self.busy, self.cancel = True, False
        self.build_btn.configure(text=self.t("cancel"), bg="#7a2e2b")
        self.log_lines = ["%s: %d patches, source %s" % (name, len(self.on), engine.find_source())]
        on, pats = set(self.on), list(self.pats)
        threading.Thread(target=self.worker, args=(name, on, pats, install), daemon=True).start()

    def worker(self, name, on, pats, install):
        t0 = time.time()
        try:
            elf = engine.build(pats, on, log=lambda s: self.q.put(("log", s)),
                               progress=lambda i, n, s: self.q.put(("prog", i, n, s)), cancel=lambda: self.cancel)
            self.q.put(("prog", 1, 1, "resigner" if engine.resigner() else "EBOOT.ELF"))
            binary = engine.sign(elf, log=lambda s: self.q.put(("log", s)))
            real, pe, pb = engine.save(name, elf, binary, pats, on, install, log=lambda s: self.q.put(("log", s)))
            data = sorted({d for p in pats if p.id in on for d in p.data})
            self.q.put(("done", real, pb, time.time() - t0, install, data, binary is not None))
        except Exception as e:
            self.q.put(("fail", str(e) if isinstance(e, RuntimeError) else traceback.format_exc()))
            engine.log_error(traceback.format_exc())

    def draw_prog(self, frac, col=GREEN):
        self.prog.delete("all")
        w = self.prog.winfo_width()
        self.prog.create_rectangle(0, 0, int(w * frac), 8, fill=col, outline="")

    def poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "log":
                    self.log_lines.append(m[1])
                elif m[0] == "prog":
                    _, i, n, s = m
                    self.draw_prog(i / max(1, n))
                    self.set_status(self.t("step", min(i + 1, n), n, s), TEXT)
                elif m[0] == "done":
                    _, real, pb, dt, install, data, signed = m
                    self.finish()
                    self.draw_prog(1)
                    msg = self.t("done_signed" if signed else "done_unsigned", real, dt)
                    if install and signed:
                        msg += "  " + self.t("installed")
                    if data:
                        msg += "\n" + self.t("remember", "; ".join(data))
                    self.set_status(msg, GREEN)
                    self.log_lines.append("done: " + pb)
                    self.last_build = os.path.dirname(pb)
                elif m[0] == "updated":
                    _, changed, msg, ok = m
                    self.busy = False
                    self.src_ok = ok
                    self.log_lines.append("patches: " + msg)
                    if changed:
                        self.rescan()
                        self.refresh_state(self.t("updated", ", ".join(self.pname(i) for i in list(changed)[:4])))
                    else:
                        self.refresh_state()
                elif m[0] == "fail":
                    self.finish()
                    self.draw_prog(1, RED)
                    self.log_lines.append(m[1])
                    self.set_status(self.t("failed", m[1].strip().splitlines()[0][:150]), RED)
                    self.show_log()
        except queue.Empty:
            pass
        self.root.after(60, self.poll)

    def finish(self):
        self.busy = False
        self.build_btn.configure(text=self.t("build"), bg=GREEN_D)

    def close(self):
        self.settings.update(on=sorted(self.on), known=sorted(self.known), name=self.name.get(),
                             install=self.install.get(), install_on=self.install_on.get(),
                             geometry=self.root.geometry(), lang=self.lang, detailed=self.detailed, tab=self.tab)
        save_settings(self.settings)
        self.root.destroy()


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("list", "build", "update"):    # command line: SA_Patcher.exe build NAME [ids]
        log = open(os.path.join(engine.APPDIR, "SA_Patcher_cli.log"), "w", encoding="utf-8")
        sys.stdout = sys.stderr = log
        try:
            code = engine.main(sys.argv[1:])
        except Exception:
            traceback.print_exc()
            code = 2
        log.close()
        sys.exit(code)
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
