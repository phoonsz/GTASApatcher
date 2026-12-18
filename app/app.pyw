"""SA Patcher (window; SA_Patcher.exe). Three steps: find your game, choose the changes, build.
Needs the user's own original EBOOT; patches in patches\\, builds go to EBOOTs\\. Work: engine.py.
Each patch is a rounded card with a switch; "More" opens what it fixes and what to know, "Technical details" opens the
addresses, code and how to contribute. Two languages (English, Portuguese). Screen texts: strings.py; patch texts:
patches\\*.json. Rounded shapes: antialiased corner pictures (PIL) plus flat canvas rectangles."""
import json, os, queue, sys, threading, time, traceback, webbrowser
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False) and sys.stdout is None:      # windowed exe: no console
    sys.stdout = sys.stderr = open(os.devnull, "w")
sys.path.insert(0, HERE)
import art
import engine
import grassmods, gamesteps
from strings import S

try:
    from PIL import Image, ImageDraw, ImageGrab, ImageTk
except ImportError:          # the window still works without PIL: square corners, no logo
    Image = ImageGrab = ImageTk = None

APP_NAME = "SA Patcher"
BG, PANEL, CARD, CARD_HI, CARD_ON = "#16181c", "#1c1f24", "#23272d", "#2b3037", "#232b26"
LINE, LINE_ON, TEXT, MUTED, FAINT = "#2f343b", "#3a6b47", "#eeece4", "#a2a8a4", "#767c79"
GREEN, GREEN_D, GREEN_H, AMBER, RED, BLUE = "#55c06a", "#3a9a4e", "#44ad59", "#e8b04a", "#f07a6e", "#79b2f0"
OFF = "#454b53"
PILL = {"approved": ("#1d3d2a", "#7fe3a0"), "tested": ("#20382a", "#86d898"), "testing": ("#2a3346", "#9cbcf0"), "untested": ("#3b3121", "#f0c46c"), "experimental": ("#42241f", "#f59a8e"),
        "required": ("#2b2f45", "#a9b4f5")}
TABS = ["base", "image", "world", "gameplay", "performance"]
ICONS = {"base": "", "image": "", "world": "", "gameplay": "", "performance": "",
         "folder": "", "settings": "", "help": "", "info": "", "check": "",
         "lang": "", "build": "", "warn": "", "link": ""}
FONT, FONT_SB, ICON_FONT = "Segoe UI", "Segoe UI Semibold", "Segoe MDL2 Assets"
SETTINGS = engine.SETTINGS
PATHS = [("game", "folder"), ("ps2", "folder"), ("pc", "folder"), ("eboot", "EBOOT.BIN EBOOT.ELF EBOOT.BIN.bak"),
         ("resigner", "scetool.exe"), ("gtatool", "GTASAtool.exe gtatool.exe")]
REPO_URL = "https://github.com/%s" % engine.REPO
SCALE = 1.0


def hold_paint(windows, fn, *args):
    """Run fn behind a still picture of each window, let the new widgets reach their final sizes, then remove the
    pictures. Without this, rebuilt cards show for a moment as thin bars before they grow to fit their text."""
    covers = []
    if ImageGrab:
        for w in windows:
            try:
                w.update_idletasks()
                b = int(w.cget("highlightthickness") or 0)      # places start inside the window's border
                x, y = w.winfo_rootx() + b, w.winfo_rooty() + b
                ww, hh = w.winfo_width() - 2 * b, w.winfo_height() - 2 * b
                if ww < 10 or hh < 10:
                    continue
                pic = ImageTk.PhotoImage(ImageGrab.grab((x, y, x + ww, y + hh), all_screens=True))
                cover = tk.Label(w, image=pic, bd=0, highlightthickness=0)
                cover.image = pic
                cover.place(x=0, y=0, width=ww, height=hh)
                covers.append(cover)
            except Exception:
                pass
    try:
        return fn(*args)
    finally:
        for c in covers:
            if c.winfo_exists():
                c.lift()                            # widgets made in fn are stacked above it otherwise
        for _ in range(4):
            for w in windows:
                if w.winfo_exists():
                    w.update()
        for c in covers:
            if c.winfo_exists():
                c.destroy()

# ---------- own title bar: the window has no Windows frame ----------
CHROMES = {}                                        # toplevel path -> Chrome
EDGE_CURSOR = {"n": "size_ns", "s": "size_ns", "e": "size_we", "w": "size_we",
               "nw": "size_nw_se", "se": "size_nw_se", "ne": "size_ne_sw", "sw": "size_ne_sw"}


def _user32():
    import ctypes
    u = ctypes.windll.user32
    u.GetParent.restype = u.MonitorFromWindow.restype = ctypes.c_void_p
    u.GetParent.argtypes = [ctypes.c_void_p]
    u.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
    return u


def work_area(win):
    """The screen the window is on, without the taskbar: x, y, w, h."""
    try:
        import ctypes
        from ctypes import wintypes

        class Info(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT), ("work", wintypes.RECT),
                        ("flags", wintypes.DWORD)]
        u = _user32()
        info = Info()
        info.size = ctypes.sizeof(Info)
        u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromWindow(u.GetParent(win.winfo_id()), 2)), ctypes.byref(info))
        r = info.work
        return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception:
        return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight()


class Chrome:
    """Our own title bar in place of the Windows one: drag to move, double-click to maximise (main window),
    minimise / maximise / close buttons, and the window edges resize it."""

    def __init__(self, win, main=False, minsize=(400, 300)):
        self.win, self.main, self.minsize = win, main, (dp(minsize[0]), dp(minsize[1]))
        self.normal = None                          # geometry before maximising
        self.grab = self.sizing = None
        self.maxbtn = None
        win.overrideredirect(True)
        win.configure(highlightthickness=1, highlightbackground=LINE, highlightcolor=LINE)
        CHROMES[str(win)] = self
        root = win._root()
        if not getattr(root, "_edges", False):     # one set of handlers for every window
            root._edges = True
            root.bind_all("<Motion>", _edge_motion, add="+")
            root.bind_all("<ButtonPress-1>", _edge_press, add="+")
            root.bind_all("<B1-Motion>", _edge_drag, add="+")
            root.bind_all("<ButtonRelease-1>", _edge_release, add="+")
        win.bind("<Destroy>", lambda e: CHROMES.pop(str(win), None) if e.widget is win else None, add="+")

    def to_taskbar(self):
        """A window without a frame has no taskbar button and cannot be minimised: give it both."""
        try:
            u = _user32()
            h = u.GetParent(self.win.winfo_id())
            ex = u.GetWindowLongW(h, -20)
            u.SetWindowLongW(h, -20, (ex & ~0x80) | 0x40000)            # not TOOLWINDOW, APPWINDOW
            st = u.GetWindowLongW(h, -16)
            u.SetWindowLongW(h, -16, st | 0x20000 | 0x80000)            # MINIMIZEBOX, SYSMENU
            self.win.withdraw()
            self.win.deiconify()
        except Exception:
            pass

    def keep_above(self, owner):
        """A window without a frame ignores transient(): make owner its Windows owner, so it stays in front of it."""
        try:
            import ctypes
            u = _user32()
            u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            u.SetWindowLongPtrW(u.GetParent(self.win.winfo_id()), -8, u.GetParent(owner.winfo_id()))
        except Exception:
            pass
        self.win.lift()

    def center(self, w, h, over=None):
        if over is not None:
            x = over.winfo_rootx() + (over.winfo_width() - w) // 2
            y = over.winfo_rooty() + (over.winfo_height() - h) // 2
        else:
            ax, ay, aw, ah = work_area(self.win)
            w, h = min(w, aw), min(h, ah)
            x, y = ax + (aw - w) // 2, ay + (ah - h) // 2
        self.win.geometry("%dx%d+%d+%d" % (w, h, max(0, x), max(0, y)))

    # moving
    def draggable(self, *widgets):
        for w in widgets:
            w.bind("<ButtonPress-1>", self.press, add="+")
            w.bind("<B1-Motion>", self.move, add="+")
            w.bind("<ButtonRelease-1>", lambda e: setattr(self, "grab", None), add="+")
            if self.main:
                w.bind("<Double-Button-1>", lambda e: self.toggle_max(), add="+")

    def press(self, e):
        if self.sizing:
            return
        if self.normal:                             # dragging a maximised window: back to its size, under the mouse
            frac = (e.x_root - self.win.winfo_rootx()) / max(1, self.win.winfo_width())
            self.toggle_max()
            self.win.update_idletasks()
            x = int(e.x_root - frac * self.win.winfo_width())
            self.win.geometry("+%d+%d" % (x, e.y_root - dp(16)))
            self.win.update_idletasks()
        self.grab = (e.x_root - self.win.winfo_rootx(), e.y_root - self.win.winfo_rooty())

    def move(self, e):
        if self.grab and not self.sizing:
            self.win.geometry("+%d+%d" % (e.x_root - self.grab[0], e.y_root - self.grab[1]))

    # buttons
    def controls(self, parent, bg, close):
        box = tk.Frame(parent, bg=bg)
        keys = (("min", self.minimise), ("restore" if self.normal else "max", self.toggle_max), ("close", close)) \
            if self.main else (("close", close),)
        for key, fn in keys:
            cell = tk.Frame(box, bg=bg, width=dp(46), height=dp(34))
            cell.pack_propagate(False)
            cell.pack(side="left")
            glyph = WIN_GLYPHS[key] if ICON_FONT else WIN_TEXT[key]
            lb = tk.Label(cell, text=glyph, bg=bg, fg=MUTED, font=(ICON_FONT, max(7, int(8 * SCALE)), "normal")
                          if ICON_FONT else font(10))
            lb.pack(fill="both", expand=True)
            hot = ("#c42b1c", "#ffffff") if key == "close" else (CARD_HI, TEXT)
            for w in (cell, lb):
                w.bind("<Enter>", lambda e, c=cell, l=lb, h=hot: (c.configure(bg=h[0]), l.configure(bg=h[0], fg=h[1])))
                w.bind("<Leave>", lambda e, c=cell, l=lb, b=bg: (c.configure(bg=b), l.configure(bg=b, fg=MUTED)))
                w.bind("<ButtonRelease-1>", lambda e, f=fn, c=cell: f() if c.winfo_containing(e.x_root, e.y_root)
                       in (c, c.winfo_children()[0]) else None)
            if key in ("max", "restore"):
                self.maxbtn = lb
        return box

    def minimise(self):
        try:
            u = _user32()
            u.ShowWindow(u.GetParent(self.win.winfo_id()), 6)           # SW_MINIMIZE
        except Exception:
            pass

    def toggle_max(self):
        if not self.main:
            return
        if self.normal:
            self.win.geometry(self.normal)
            self.normal = None
        else:
            self.normal = self.win.geometry()
            x, y, w, h = work_area(self.win)
            self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        if self.maxbtn is not None and self.maxbtn.winfo_exists():
            key = "restore" if self.normal else "max"
            self.maxbtn.configure(text=WIN_GLYPHS[key] if ICON_FONT else WIN_TEXT[key])

    def saved_geometry(self):
        return self.normal or self.win.geometry()

    # resizing from the edges
    def edge(self, x, y):
        if self.normal:
            return ""
        w = self.win
        l, t = w.winfo_rootx(), w.winfo_rooty()
        r, b = l + w.winfo_width(), t + w.winfo_height()
        z = dp(5)
        if not (l <= x < r and t <= y < b):
            return ""
        return ("n" if y < t + z else "s" if y >= b - z else "") + ("w" if x < l + z else "e" if x >= r - z else "")


WIN_GLYPHS = {"min": "\ue921", "max": "\ue922", "restore": "\ue923", "close": "\ue8bb"}
WIN_TEXT = {"min": "\u2013", "max": "\u25a1", "restore": "\u2750", "close": "\u2715"}
_cursor = {"widget": None, "old": ""}


def _chrome_of(e):
    try:
        return CHROMES.get(str(e.widget.winfo_toplevel()))
    except Exception:
        return None


def _set_cursor(widget, cur):
    old = _cursor["widget"]
    if old is not None and old is not widget:
        try:
            old.configure(cursor=_cursor["old"])
        except Exception:
            pass
        _cursor["widget"] = None
    if cur:
        try:
            if _cursor["widget"] is not widget:
                _cursor["old"] = widget.cget("cursor")
                _cursor["widget"] = widget
            widget.configure(cursor=cur)
        except Exception:
            pass
    elif _cursor["widget"] is widget:
        try:
            widget.configure(cursor=_cursor["old"])
        except Exception:
            pass
        _cursor["widget"] = None


def _edge_motion(e):
    c = _chrome_of(e)
    if c is not None and not c.sizing:
        _set_cursor(e.widget, EDGE_CURSOR.get(c.edge(e.x_root, e.y_root), ""))


def _edge_press(e):
    c = _chrome_of(e)
    if c is None:
        return
    side = c.edge(e.x_root, e.y_root)
    if side:
        w = c.win
        c.sizing = (side, e.x_root, e.y_root, w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height())
        c.grab = None


def _edge_drag(e):
    c = _chrome_of(e)
    if c is None or not c.sizing:
        return
    side, x0, y0, l, t, w0, h0 = c.sizing
    dx, dy = e.x_root - x0, e.y_root - y0
    mw, mh = c.minsize
    x, y, w, h = l, t, w0, h0
    if "e" in side:
        w = max(mw, w0 + dx)
    if "s" in side:
        h = max(mh, h0 + dy)
    if "w" in side:
        w = max(mw, w0 - dx)
        x = l + w0 - w
    if "n" in side:
        h = max(mh, h0 - dy)
        y = t + h0 - h
    c.win.geometry("%dx%d+%d+%d" % (w, h, x, y))


def _edge_release(e):
    c = _chrome_of(e)
    if c is not None and c.sizing:
        c.sizing = None
        _set_cursor(e.widget, "")



def dp(n):
    """Pixels scaled for the screen's DPI."""
    return int(round(n * SCALE))


def font(size, weight="normal"):
    if weight == "bold":
        return (FONT_SB, size) if FONT_SB else (FONT, size, "bold")
    return (FONT, size, weight)


def icon_font(size):
    return (ICON_FONT, size) if ICON_FONT else (FONT, size)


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


# ---------- rounded shapes ----------
_CORNERS = {}


def _corners(r, fill, outline, bg):
    """Four antialiased corner pictures (tl, tr, bl, br) of a rounded rectangle."""
    key = (r, fill, outline, bg)
    if key not in _CORNERS:
        k, size = 4, 2 * r
        im = Image.new("RGB", (size * k, size * k), bg)
        ImageDraw.Draw(im).rounded_rectangle([0, 0, size * k - 1, size * k - 1], radius=r * k, fill=fill,
                                             outline=outline, width=k if outline else 0)
        im = im.resize((size, size), Image.LANCZOS)
        _CORNERS[key] = [ImageTk.PhotoImage(im.crop(b)) for b in
                         ((0, 0, r, r), (r, 0, size, r), (0, r, r, size), (r, r, size, size))]
    return _CORNERS[key]


def draw_round(cv, x0, y0, x1, y1, r, fill, outline=None, bg=None, tags=()):
    """A rounded rectangle on a canvas: corner pictures plus flat rectangles and edge lines."""
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    r = max(1, min(int(r), (x1 - x0) // 2, (y1 - y0) // 2))
    if not ImageTk or x1 - x0 < 2 or y1 - y0 < 2:
        cv.create_rectangle(x0, y0, x1 - 1, y1 - 1, fill=fill, outline=outline or fill, tags=tags)
        return
    tl, tr, bl, br = _corners(r, fill, outline, bg or cv["bg"])
    cv.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, width=0, tags=tags)
    cv.create_rectangle(x0, y0 + r, x1, y1 - r, fill=fill, width=0, tags=tags)
    for img, x, y in ((tl, x0, y0), (tr, x1 - r, y0), (bl, x0, y1 - r), (br, x1 - r, y1 - r)):
        cv.create_image(x, y, image=img, anchor="nw", tags=tags)
    if outline:
        cv.create_line(x0 + r, y0, x1 - r, y0, fill=outline, tags=tags)
        cv.create_line(x0 + r, y1 - 1, x1 - r, y1 - 1, fill=outline, tags=tags)
        cv.create_line(x0, y0 + r, x0, y1 - r, fill=outline, tags=tags)
        cv.create_line(x1 - 1, y0 + r, x1 - 1, y1 - r, fill=outline, tags=tags)


class RoundBox(tk.Canvas):
    """A rounded panel that grows to fit what is put in .inner."""
    def __init__(self, master, fill, outline=None, radius=14, pad=(16, 12)):
        super().__init__(master, bg=master["bg"], highlightthickness=0, height=10)
        self.fill, self.outline, self.r, self.pad = fill, outline, dp(radius), (dp(pad[0]), dp(pad[1]))
        self.inner = tk.Frame(self, bg=fill)
        self.win = self.create_window(self.pad[0], self.pad[1], window=self.inner, anchor="nw")
        self.size = (0, 0)
        self.bind("<Configure>", self.layout)
        self.inner.bind("<Configure>", self.fit)
        self.after_idle(self.fit)            # .inner is not mapped (no Configure) until the canvas is tall enough

    def fit(self, e=None):
        if not self.winfo_exists():
            return
        h = self.inner.winfo_reqheight() + 2 * self.pad[1]
        if int(self["height"]) != h:
            self.configure(height=h)

    def layout(self, e):
        self.itemconfigure(self.win, width=max(10, e.width - 2 * self.pad[0]))
        self.after_idle(self.fit)
        self.size = (e.width, e.height)
        self.redraw()

    def redraw(self):
        self.delete("shape")
        w, h = self.size
        if w > 2 and h > 2:
            draw_round(self, 0, 0, w, h, self.r, self.fill, self.outline, tags=("shape",))
            self.tag_lower("shape")

    def recolor(self, fill=None, outline=None):
        if fill and fill != self.fill:
            self.fill = fill
            self.inner.configure(bg=fill)
        self.outline = outline
        self.redraw()


class RoundButton(tk.Canvas):
    """A rounded button. kind: primary (green), secondary (grey), ghost (no fill until hovered)."""
    def __init__(self, master, text, command, kind="secondary", size=10, padx=14, pady=7, icon=None, width=None):
        self.f = font(size, "bold")
        self.ft = tkfont.Font(root=master, font=self.f)
        self.icon, self.text, self.kind, self.command = icon, text, kind, command
        self.padx, self.pady, self.fixed = dp(padx), dp(pady), width
        super().__init__(master, bg=master["bg"], highlightthickness=0, cursor="hand2")
        self.hover = False
        self.bind("<Enter>", lambda e: self.set_hover(True))
        self.bind("<Leave>", lambda e: self.set_hover(False))
        self.bind("<Button-1>", lambda e: self.command and self.command())
        self.draw()

    def colors(self):
        c = {"primary": (GREEN_D, GREEN_H, "white"), "danger": ("#8c3a33", "#a0443c", "white"),
             "off": ("#363b42", "#3e444c", MUTED), "secondary": ("#343a42", "#3e454e", TEXT),
             "ghost": (self["bg"], CARD, MUTED)}[self.kind]
        return (c[1] if self.hover else c[0]), c[2]

    def draw(self):
        self.delete("all")
        tw = self.ft.measure(self.text)
        iw = self.ft.metrics("linespace") if self.icon else 0
        w = self.fixed or tw + iw + 2 * self.padx
        h = self.ft.metrics("linespace") + 2 * self.pady
        self.configure(width=w, height=h)
        fill, fg = self.colors()
        draw_round(self, 0, 0, w, h, h // 2 if self.kind != "ghost" else dp(10), fill)
        x = (w - tw - iw) // 2
        if self.icon:
            self.create_text(x, h // 2, text=self.icon, font=icon_font(self.f[1]), fill=fg, anchor="w")
        self.create_text(x + iw, h // 2, text=self.text, font=self.f, fill=fg, anchor="w")

    def set_hover(self, on):
        self.hover = on
        self.draw()

    def set(self, text=None, kind=None):
        self.text = text if text is not None else self.text
        self.kind = kind or self.kind
        self.draw()


class Pill(tk.Canvas):
    def __init__(self, master, text, colors):
        f = font(8, "bold")
        ft = tkfont.Font(root=master, font=f)
        w, h = ft.measure(text) + dp(18), ft.metrics("linespace") + dp(4)
        super().__init__(master, bg=master["bg"], highlightthickness=0, width=w, height=h)
        self.args = (text, colors, f, w, h)
        self.draw()

    def draw(self):
        text, (bgc, fg), f, w, h = self.args
        self.delete("all")
        draw_round(self, 0, 0, w, h, h // 2, bgc)
        self.create_text(w // 2, h // 2, text=text, font=f, fill=fg)

    def rebg(self, bg):
        self.configure(bg=bg)
        self.draw()


class Toggle(tk.Canvas):
    """Pill switch."""
    def __init__(self, master, on, command):
        super().__init__(master, width=dp(44), height=dp(24), bg=master["bg"], highlightthickness=0, cursor="hand2")
        self.on, self.command = on, command
        self.bind("<Button-1>", lambda e: self.command())
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = dp(44), dp(24)
        draw_round(self, 0, 0, w, h, h // 2, GREEN_D if self.on else OFF)
        k = dp(18)
        x = w - k - dp(3) if self.on else dp(3)
        draw_round(self, x, dp(3), x + k, dp(3) + k, k // 2, "#f7f6f0", bg=GREEN_D if self.on else OFF)

    def set(self, on, bg=None):
        self.on = on
        if bg:
            self.configure(bg=bg)
        self.draw()


class Check(tk.Frame):
    """A rounded check box with its label; var is a BooleanVar."""
    def __init__(self, master, text, var, command, size=10):
        super().__init__(master, bg=master["bg"], cursor="hand2")
        self.var, self.command = var, command
        self.box = tk.Canvas(self, width=dp(20), height=dp(20), bg=master["bg"], highlightthickness=0)
        self.box.pack(side="left")
        self.lb = tk.Label(self, text=text, bg=master["bg"], fg=TEXT, font=font(size), anchor="w")
        self.lb.pack(side="left", padx=(dp(8), 0))
        for w in (self, self.box, self.lb):
            w.bind("<Button-1>", self.click)
        self.draw()

    def click(self, e=None):
        self.var.set(not self.var.get())
        self.draw()
        self.command()

    def draw(self):
        self.box.delete("all")
        s = dp(20)
        if self.var.get():
            draw_round(self.box, 0, 0, s, s, dp(6), GREEN_D)
            self.box.create_text(s // 2, s // 2 + 1, text=ICONS["check"], font=icon_font(9), fill="white")
        else:
            draw_round(self.box, 0, 0, s, s, dp(6), CARD, outline="#59606a")


class Scroll(tk.Frame):
    """A frame that scrolls, with a thin rounded scroll bar; put widgets in .inner."""
    def __init__(self, master, bg=BG):
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, yscrollincrement=dp(24))
        self.bar = tk.Canvas(self, width=dp(10), bg=bg, highlightthickness=0)
        self.canvas.configure(yscrollcommand=self.on_scroll)
        self.bar.pack(side="right", fill="y", padx=(dp(2), dp(2)))
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        item = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(item, width=e.width))
        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self.wheel))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))
        self.bar.bind("<Configure>", lambda e: self.draw_bar())
        self.bar.bind("<Button-1>", self.grab)
        self.bar.bind("<B1-Motion>", self.drag)
        self.view = (0.0, 1.0)
        self.grab_at = 0

    def on_scroll(self, lo, hi):
        self.view = (float(lo), float(hi))
        self.draw_bar()

    def draw_bar(self):
        self.bar.delete("all")
        lo, hi = self.view
        h = self.bar.winfo_height()
        if lo <= 0 and hi >= 1 or h < 10:
            return
        draw_round(self.bar, dp(2), lo * h, dp(8), max(lo * h + dp(24), hi * h), dp(3), "#3d434b")

    def grab(self, e):
        self.grab_at = e.y / max(1, self.bar.winfo_height()) - self.view[0]

    def drag(self, e):
        self.canvas.yview_moveto(e.y / max(1, self.bar.winfo_height()) - self.grab_at)

    def wheel(self, e):
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-e.delta // 120 * 3, "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)


class SideItem(tk.Canvas):
    """A category in the left column."""
    def __init__(self, master, icon, text, command, selected=False, small=False):
        super().__init__(master, bg=master["bg"], highlightthickness=0, height=dp(38 if not small else 34),
                         cursor="hand2")
        self.args, self.selected, self.hover, self.small = (icon, text), selected, False, small
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self.set_hover(True))
        self.bind("<Leave>", lambda e: self.set_hover(False))
        self.bind("<Button-1>", lambda e: command())

    def set_hover(self, on):
        self.hover = on
        self.draw()

    def set(self, text, selected):
        if (self.args[1], self.selected) != (text, selected):
            self.args, self.selected = (self.args[0], text), selected
            self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), int(self["height"])
        icon, text = self.args
        if self.selected:
            draw_round(self, 0, 0, w, h, dp(10), "#22352a")
        elif self.hover:
            draw_round(self, 0, 0, w, h, dp(10), CARD)
        fg = GREEN if self.selected else (TEXT if self.hover else MUTED)
        size = 9 if self.small else 10
        self.create_text(dp(14), h // 2, text=icon, font=icon_font(size + 1), fill=fg, anchor="w")
        self.create_text(dp(42), h // 2, text=text, font=font(size, "bold" if self.selected else "normal"), fill=fg,
                         anchor="w")


class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        self.last_build = None
        self.built = False
        self.src_ok = None
        self.cancel = False
        self.cards = {}
        self.pages, self.tabitems = {}, {}
        self.views = {}                             # language -> its finished window contents (see VIEW)
        self.progress = None                        # last draw_prog arguments
        self.filling = self.sizing = None           # pending after() calls
        self.ready = False                          # the window is visible: hidden pages may be built
        self.expanded = set()
        self.log_lines = []
        self.settings = load_settings()
        self.lang = self.settings.get("lang", "en")
        self.tab = self.settings.get("tab", "base")
        self.name = tk.StringVar(value=self.settings.get("name", "EBOOT_patcher"))
        self.paths = dict(self.settings.get("paths") or {})
        old = self.settings.get("install")
        if old and "game" not in self.paths:
            self.paths["game"] = old
        self.install_on = tk.BooleanVar(value=self.settings.get("install_on", True))
        self.noupdate = tk.BooleanVar(value=self.settings.get("noupdate", False))
        self.grassfiles = tk.BooleanVar(value=self.settings.get("grassfiles", True))
        self.skin = tk.StringVar(value=self.settings.get("skin", ""))
        self.paths_window = self.settings_window = None
        self.pats, self.errs = engine.scan()
        self.by = {p.id: p for p in self.pats}
        saved = engine.renamed_ids(self.settings.get("on"))
        self.on = engine.closure(self.pats, {i for i in saved if i in self.by}) if saved is not None \
            else self.defaults()
        self.on = engine.drop_unmet(self.pats, self.on, self.folder_ok)[0]   # saved patches whose folders are gone
        self.known = set(engine.renamed_ids(self.settings.get("known", [p.id for p in self.pats])))
        self.add_new_defaults(self.pats)
        self.on = engine.resolve_conflicts(self.pats, self.on)[0]   # saved pairs that cannot go together
        self.sig = self.signature()
        self.images = {}
        self.holding = False

        root.configure(bg=BG)
        root.attributes("-alpha", 0.0)              # shown only once the first layout is complete
        self.chrome = Chrome(root, main=True, minsize=(900, 620))
        geo = self.settings.get("geometry") or ""
        if "+" in geo:
            root.geometry(geo)
        else:
            self.chrome.center(dp(1120), dp(800))
        root.minsize(dp(900), dp(620))
        self.set_icon()
        self.build_ui()
        for _ in range(4):
            root.update()
        self.chrome.to_taskbar()
        for _ in range(2):
            root.update()
        root.attributes("-alpha", 1.0)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(60, self.poll)
        root.after(1500, self.watch)
        engine.app_cleanup()
        self.offered = set()
        self.ready = True
        self.filling = root.after(50, self.fill_next)
        root.after(300, self.start_update)

    def still(self, fn, *args):
        """fn without flicker: no window paints until everything rebuilt has its final size."""
        if self.holding:
            return fn(*args)
        self.holding = True
        try:
            wins = [self.root] + [w for w in (self.paths_window, self.settings_window) if w is not None and w.winfo_exists()]
            return hold_paint(wins, fn, *args)
        finally:
            self.holding = False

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

    # ---------- small pieces ----------
    def label(self, master, text, color=TEXT, size=10, bold=False, wrap=False, **kw):
        lb = tk.Label(master, text=text, bg=master["bg"], fg=color, font=font(size, "bold" if bold else "normal"),
                      anchor="w", justify="left", **kw)
        if wrap:
            lb.configure(wraplength=dp(360))
            lb.bind("<Configure>", lambda e, w=lb: w.configure(wraplength=max(dp(120), e.width - 4)))
        return lb

    def line(self, master, text, color, size=10, bold=False, pady=0, wrap=True):
        lb = self.label(master, text, color, size, bold, wrap)
        lb.pack(fill="x", pady=pady)
        return lb

    def link(self, master, text, cmd, color=BLUE, size=9):
        lb = tk.Label(master, text=text, bg=master["bg"], fg=color, font=font(size, "bold"), cursor="hand2")
        lb.bind("<Button-1>", lambda e: cmd())
        lb.bind("<Enter>", lambda e: lb.configure(font=(FONT_SB or FONT, size, "underline")))
        lb.bind("<Leave>", lambda e: lb.configure(font=font(size, "bold")))
        return lb

    def divider(self, master, side=None):
        d = tk.Frame(master, bg=LINE, height=1, width=1)
        if side:
            d.pack(side=side, fill="y")
        else:
            d.pack(fill="x")
        return d

    def entry(self, master, var, width):
        return tk.Entry(master, textvariable=var, width=width, bg=CARD, fg=TEXT, insertbackground=TEXT, relief="flat",
                        font=font(11), highlightthickness=1, highlightbackground=LINE, highlightcolor=GREEN_D)

    # ---------- layout ----------
    def build_ui(self):
        """Build the window contents in the current language, in a frame of their own (self.view)."""
        self.view = tk.Frame(self.root, bg=BG)
        self.view.place(x=0, y=0, relwidth=1, relheight=1)
        self.root.title("%s %s" % (APP_NAME, engine.APP_VERSION))

        top = tk.Frame(self.view, bg=BG)          # the header is also the title bar: drag it to move the window
        top.pack(fill="x")
        self.chrome.controls(top, BG, self.close).pack(side="right", anchor="n")
        head = tk.Frame(top, bg=BG)
        head.pack(side="left", fill="x", expand=True, padx=(dp(22), dp(8)), pady=(dp(16), dp(14)))
        grip = [top, head]
        im = art.logo(dp(44), (0x16, 0x18, 0x1c)) if ImageTk else None
        if im:
            self.images["logo"] = self.images.get("logo") or ImageTk.PhotoImage(im)
            lg = tk.Label(head, image=self.images["logo"], bg=BG)
            lg.pack(side="left", padx=(0, dp(14)))
            grip.append(lg)
        names = tk.Frame(head, bg=BG)
        names.pack(side="left")
        grip += [names, self.label(names, APP_NAME, TEXT, 17, True), self.label(names, self.t("subtitle"), MUTED, 10)]
        for w in grip[-2:]:
            w.pack(anchor="w")
        self.chrome.draggable(*grip)
        RoundButton(head, self.t("help"), self.show_help, "ghost", icon=ICONS["help"]).pack(side="right")
        RoundButton(head, self.t("lang_other"), self.toggle_lang, "ghost", icon=ICONS["lang"]).pack(
            side="right", padx=(0, dp(6)))
        self.divider(self.view)

        self.stepbar = tk.Frame(self.view, bg=BG)
        self.stepbar.pack(fill="x", padx=dp(22), pady=dp(10))
        self.divider(self.view)

        bottom = tk.Frame(self.view, bg=PANEL)
        bottom.pack(side="bottom", fill="x")
        self.divider(bottom)
        self.build_bottom(bottom)

        body = tk.Frame(self.view, bg=BG)
        body.pack(fill="both", expand=True)
        side = tk.Frame(body, bg=BG, width=dp(210))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.divider(body, "left")
        self.sidebar = tk.Frame(side, bg=BG)
        self.sidebar.pack(fill="x", padx=dp(12), pady=dp(14))
        foot = tk.Frame(side, bg=BG)
        foot.pack(side="bottom", fill="x", padx=dp(12), pady=dp(12))
        SideItem(foot, ICONS["folder"], self.t("paths"), self.show_paths, small=True).pack(fill="x")
        SideItem(foot, ICONS["settings"], self.t("settings"), self.show_settings, small=True).pack(fill="x")

        main = tk.Frame(body, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        self.tabnote = self.label(main, "", MUTED, 10)
        self.tabnote.pack(fill="x", padx=dp(24), pady=(dp(14), dp(4)))
        self.deck = tk.Frame(main, bg=BG)         # one page of cards per category, stacked: the front one shows
        self.deck.pack(fill="both", expand=True, padx=(dp(8), dp(4)))
        self.deck.bind("<Configure>", self.size_pages)
        self.pages, self.tabitems, self.cards = {}, {}, {}
        self.fill_tabs()
        self.build_page(self.tab)
        if self.ready and not self.filling:
            self.filling = self.root.after(50, self.fill_next)
        self.refresh_state()

    def build_bottom(self, bottom):
        row = tk.Frame(bottom, bg=PANEL)
        row.pack(fill="x", padx=dp(22), pady=dp(14))
        self.build_btn = RoundButton(row, self.t("cancel" if self.busy else "build"), self.start_build, "primary",
                                     size=12, padx=26, pady=11, icon=ICONS["build"])
        self.build_btn.pack(side="right", anchor="center")
        left = tk.Frame(row, bg=PANEL)
        left.pack(side="left", fill="x", expand=True, padx=(0, dp(20)))
        top = tk.Frame(left, bg=PANEL)
        top.pack(fill="x")
        self.count = self.label(top, "", TEXT, 12, True)
        self.count.pack(side="left")
        for key, fn in (("defaults", self.preset_default), ("confirmed", self.preset_tested), ("none", self.preset_none)):
            self.label(top, "·", FAINT, 10).pack(side="left", padx=dp(6))
            self.link(top, self.t(key), fn, MUTED, 9).pack(side="left")
        self.status = self.label(left, "", MUTED, 10, wrap=True)
        self.status.pack(fill="x", pady=(dp(3), 0))
        self.prog = tk.Canvas(left, height=dp(6), bg=PANEL, highlightthickness=0)
        self.prog.pack(fill="x", pady=(dp(5), dp(4)))
        self.install_check = Check(left, self.t("install"), self.install_on, self.options_changed, 9)
        self.install_check.pack(anchor="w")

    def draw_steps(self):
        for w in self.stepbar.winfo_children():
            w.destroy()
        ok = self.game_ok()
        steps = [(ok, self.t("step1_ok" if ok else "step1_no"), self.show_paths),
                 (None, self.t("step2"), None),
                 (self.built or None, self.t("step3_done" if self.built else "step3"), None)]
        current = 0 if not ok else (2 if self.built else 1)
        for i, (done, text, cmd) in enumerate(steps):
            f = tk.Frame(self.stepbar, bg=BG, cursor="hand2" if cmd else "")
            f.pack(side="left", padx=(0, dp(34)))
            s = dp(26)
            c = tk.Canvas(f, width=s, height=s, bg=BG, highlightthickness=0)
            c.pack(side="left")
            if done:
                draw_round(c, 0, 0, s, s, s // 2, GREEN_D)
                c.create_text(s // 2, s // 2, text=ICONS["check"], font=icon_font(9), fill="white")
                fg = GREEN
            elif i == current:
                draw_round(c, 0, 0, s, s, s // 2, "#e9e7df" if ok or i else AMBER)
                c.create_text(s // 2, s // 2, text=str(i + 1), font=font(9, "bold"), fill=BG)
                fg = TEXT if ok or i else AMBER
            else:
                draw_round(c, 0, 0, s, s, s // 2, BG, outline="#4a5058")
                c.create_text(s // 2, s // 2, text=str(i + 1), font=font(9, "bold"), fill=MUTED)
                fg = MUTED
            lb = self.label(f, text, fg, 10, i == current)
            lb.pack(side="left", padx=(dp(8), 0))
            if cmd:
                for w in (f, c, lb):
                    w.bind("<Button-1>", lambda e, fn=cmd: fn())

    # Both languages stay drawn. These attributes belong to the contents in use; switching swaps all of them.
    VIEW = ("view", "stepbar", "sidebar", "tabnote", "deck", "pages", "tabitems", "cards", "build_btn", "count",
            "status", "prog", "install_check")

    def use_view(self, lang):
        """Make lang the current language; its contents are built if they are not there yet."""
        self.views[self.lang] = dict({k: getattr(self, k) for k in self.VIEW}, maxbtn=self.chrome.maxbtn)
        self.lang = lang
        if lang in self.views:
            v = self.views[lang]
            for k in self.VIEW:
                setattr(self, k, v[k])
            self.chrome.maxbtn = v["maxbtn"]
        else:
            self.build_ui()

    def toggle_lang(self):
        for w in (self.paths_window, self.settings_window):
            if w is not None and w.winfo_exists():
                w.destroy()
        other = "en" if self.lang == "pt" else "pt"
        if other in self.views and self.tab in self.views[other]["pages"]:
            self._toggle_lang(other)
        else:
            self.still(self._toggle_lang, other)

    def _toggle_lang(self, lang):
        at = self.pages[self.tab].canvas.yview()[0] if self.tab in self.pages else 0
        status, glyph = (self.status.cget("text"), self.status.cget("fg")), self.chrome.maxbtn.cget("text")
        self.use_view(lang)
        self.chrome.maxbtn.configure(text=glyph)         # what changed while these contents were hidden
        self.install_check.draw()
        for pid, cd in self.cards.items():
            if cd["open"] != (pid in self.expanded):
                self.show_extra(pid)
        self.set_status(*(status if self.busy else ("", MUTED)))
        self.build_btn.set(self.t("cancel" if self.busy else "build"), "danger" if self.busy else "primary")
        self.refresh_state()
        if self.tabs():
            self._set_tab(self.tab)
            self.pages[self.tab].canvas.yview_moveto(at)
        if self.progress:
            self.draw_prog(*self.progress)
        self.root.update_idletasks()
        self.view.tkraise()

    # ---------- categories and cards ----------
    def tabs(self):
        have = {p.tab for p in self.pats}
        return [x for x in TABS if x in have] + sorted(have - set(TABS))

    def fill_tabs(self):
        tabs = self.tabs()
        if tabs and self.tab not in tabs:
            self.tab = tabs[0]
        if list(self.tabitems) != tabs:
            for w in self.sidebar.winfo_children():
                w.destroy()
            self.tabitems = {}
            for tab in tabs:
                it = SideItem(self.sidebar, ICONS.get(tab, ICONS["info"]), "", lambda x=tab: self.set_tab(x))
                it.pack(fill="x", pady=1)
                self.tabitems[tab] = it
        for tab, it in self.tabitems.items():
            ids = [p.id for p in self.pats if p.tab == tab]
            label = self.t("tab_" + tab) if "tab_" + tab in S else tab
            it.set("%s   %d/%d" % (label, sum(i in self.on for i in ids), len(ids)), tab == self.tab)
        self.tabnote.configure(text=self.t("note_" + self.tab) if "note_" + self.tab in S else "")

    def set_tab(self, tab):
        if tab == self.tab:
            return
        if tab in self.pages:                     # already built: only bring it to the front
            self._set_tab(tab)
        else:
            self.still(self._set_tab, tab)

    def _set_tab(self, tab):
        self.tab = tab
        self.fill_tabs()
        if tab not in self.pages:
            self.build_page(tab)
        page = self.pages[tab]
        page.canvas.yview_moveto(0)
        self.place_page(page)
        page.tkraise()

    def place_page(self, page):
        size = (page.master.winfo_width(), page.master.winfo_height())
        if size[0] > 1 and getattr(page, "placed", None) != size:
            page.placed = size
            page.place(x=0, y=0, width=size[0], height=size[1])

    def size_pages(self, e=None):
        """The window changed size: the visible page follows at once, the hidden ones when the size settles."""
        if self.tab in self.pages:
            self.place_page(self.pages[self.tab])
        if self.sizing:
            self.root.after_cancel(self.sizing)
        self.sizing = self.root.after(250, self.size_hidden)

    def size_hidden(self):
        self.sizing = None
        hidden = [v["pages"] for lang, v in self.views.items() if lang != self.lang]
        for pages in [self.pages] + hidden:
            for page in pages.values():
                self.place_page(page)

    def shown(self, tab):
        return [p for p in engine.display(self.pats) if p.tab == tab]

    def relations(self, p):
        out = []
        users = [q.id for q in engine.display(self.pats) if p.id in q.needs]
        if users and not p.indispensable:
            out.append(self.t("required_by", ", ".join(self.pname(i) for i in users)))
        if p.needs:
            out.append(self.t("needs", ", ".join(self.pname(i) for i in p.needs)))
        if p.recommends:
            out.append(self.t("use_with", ", ".join(self.pname(i) for i in p.recommends)))
        if p.conflicts:
            out.append(self.t("not_with", ", ".join(self.pname(i) for i in p.conflicts)))
        if p.gamefiles:
            out.append(self.t("your_files"))
        return out

    def fill_cards(self):
        """Throw the pages away and build the visible one; the others, and the other language, follow while the
        program is idle."""
        for page in self.pages.values():
            page.destroy()
        for lang in [x for x in self.views if x != self.lang]:
            self.views.pop(lang)["view"].destroy()
        self.pages, self.cards = {}, {}
        if self.filling:
            self.root.after_cancel(self.filling)
            self.filling = None
        self.build_page(self.tab)
        if self.ready:
            self.filling = self.root.after(50, self.fill_next)

    def fill_next(self):
        self.filling = None
        left = [t for t in self.tabs() if t not in self.pages]
        if left:
            self.build_page(left[0])
        else:
            lang, other = self.lang, "en" if self.lang == "pt" else "pt"
            have = self.views[other]["pages"] if other in self.views else None
            left = [t for t in self.tabs() if have is None or t not in have]
            if not left:
                return
            front = self.view
            self.use_view(other)
            if have is None:
                self.view.lower(front)
            else:
                self.build_page(left[0])
            self.use_view(lang)
        self.filling = self.root.after(30, self.fill_next)

    def build_page(self, tab):
        page = self.pages[tab] = Scroll(self.deck)
        if tab != self.tab:
            page.lower()
        self.place_page(page)
        inner = page.inner
        if engine.find_source() is None:
            box = RoundBox(inner, "#2a2418", "#5a4a26", 14, (18, 14))
            box.pack(fill="x", padx=dp(14), pady=(dp(8), dp(6)))
            b = box.inner
            RoundButton(b, self.t("choose_game"), lambda: self.pick("game", "folder"), "primary",
                        icon=ICONS["folder"]).pack(side="right", padx=(dp(12), 0))
            txt = tk.Frame(b, bg=b["bg"])
            txt.pack(side="left", fill="x", expand=True)
            self.line(txt, self.t("start_title"), AMBER, 11, True)
            self.line(txt, self.t("start_body"), TEXT, 10, pady=(dp(2), 0))
        for p in self.shown(tab):
            self.make_card(p, inner)
            self.paint(p.id)
        tk.Frame(inner, bg=BG, height=dp(12)).pack()

    def make_card(self, p, inner):
        box = RoundBox(inner, CARD, None, 14, (18, 14))
        box.pack(fill="x", padx=dp(14), pady=dp(5))
        c = box.inner
        tg = Toggle(c, p.id in self.on, lambda i=p.id: self.toggle(i))
        tg.pack(side="right", anchor="n", padx=(dp(16), 0), pady=(dp(2), 0))
        txt = tk.Frame(c, bg=CARD)
        txt.pack(side="left", fill="x", expand=True)
        top = tk.Frame(txt, bg=CARD)
        top.pack(fill="x")
        frames, pills = [c, txt, top], []
        nm = self.label(top, self.px(p, "name"), TEXT, 12, True, cursor="hand2")
        nm.pack(side="left")
        nm.bind("<Button-1>", lambda e, i=p.id: self.toggle(i))
        pills.append(Pill(top, self.t("st_" + p.status) if "st_" + p.status in S else p.status,
                          PILL.get(p.status, PILL["untested"])))
        if p.indispensable:
            pills.append(Pill(top, self.t("indispensable"), PILL["required"]))
        for pl in pills:
            pl.pack(side="left", padx=(dp(10), 0), pady=(dp(2), 0))
        labels = [nm, self.line(txt, self.px(p, "summary"), MUTED, 10, pady=(dp(2), 0))]
        bad = self.px(p, "bad")
        miss = engine.missing_files(p)
        if miss:
            labels.append(self.line(txt, "⚠  " + self.t("missing_files", len(miss), engine.GAMEFILES), AMBER, 9,
                                    pady=(dp(6), 0)))
        elif bad:
            labels.append(self.line(txt, "ℹ  " + bad[0], FAINT, 9, pady=(dp(6), 0)))

        extra = tk.Frame(txt, bg=CARD)
        frames.append(extra)
        good, rel = self.px(p, "good"), self.relations(p)
        if good:
            labels.append(self.line(extra, self.t("h_good"), GREEN, 9, True, pady=(dp(10), dp(2))))
            labels += [self.line(extra, "✓  " + g, TEXT, 10) for g in good]
        if bad:
            labels.append(self.line(extra, self.t("h_bad"), AMBER, 9, True, pady=(dp(10), dp(2))))
            labels += [self.line(extra, "•  " + b, TEXT, 10) for b in bad]
        if rel:
            labels.append(self.line(extra, "", MUTED, 4))
            labels += [self.line(extra, "↳  " + r, MUTED, 9) for r in rel]

        links = tk.Frame(txt, bg=CARD)
        links.pack(fill="x", pady=(dp(8), 0))
        frames.append(links)
        more = self.link(links, "", lambda i=p.id: self.expand(i))
        more.pack(side="left")
        tech = self.link(links, self.t("tech"), lambda i=p.id: self.show_details(i), MUTED)
        labels += [more, tech]
        self.cards[p.id] = dict(box=box, frames=frames, labels=labels, pills=pills, toggle=tg, extra=extra,
                                links=links, more=more, tech=tech)
        self.show_extra(p.id)

    def expand(self, pid):
        self.expanded ^= {pid}
        self.still(self.show_extra, pid)

    def show_extra(self, pid):
        cd = self.cards[pid]
        cd["open"] = pid in self.expanded
        if cd["open"]:
            cd["extra"].pack(fill="x", before=cd["links"])
            cd["more"].configure(text=self.t("less") + "  ▴")
            cd["tech"].pack(side="left", padx=(dp(18), 0))
        else:
            cd["extra"].pack_forget()
            cd["more"].configure(text=self.t("more") + "  ▾")
            cd["tech"].pack_forget()

    def paint(self, pid):
        if pid not in self.cards:
            return
        cd = self.cards[pid]
        on = pid in self.on
        if cd.get("on") == on:
            return
        cd["on"] = on
        bg = CARD_ON if on else CARD
        for w in cd["frames"] + cd["labels"]:
            w.configure(bg=bg)
        for pl in cd["pills"]:
            pl.rebg(bg)
        cd["box"].recolor(bg, LINE_ON if on else None)
        cd["toggle"].set(on, bg)

    # ---------- technical details ----------
    def show_details(self, pid):
        p = self.by.get(pid)
        if not p:
            return
        w = self.dialog("%s · %s" % (self.px(p, "name"), self.t("tech")), 760, 680)
        sc = Scroll(w)
        sc.pack(fill="both", expand=True)
        box = tk.Frame(sc.inner, bg=BG)
        box.pack(fill="both", expand=True, padx=dp(26), pady=dp(20))

        def head(key, color=MUTED):
            self.line(box, self.t(key), color, 10, True, pady=(dp(16), dp(4)))

        def url(text, target):
            self.link(box, text, lambda: webbrowser.open(target), BLUE, 10).pack(anchor="w", pady=1)

        self.line(box, self.px(p, "name"), TEXT, 18, True)
        self.line(box, self.px(p, "summary"), MUTED, 11, pady=(dp(2), 0))
        if self.px(p, "contribute"):
            head("h_contribute", BLUE)
            for c in self.px(p, "contribute"):
                self.line(box, "•  " + c, TEXT)
        head("h_code")
        for s in p.scripts:
            url("ghidra/scripts/" + s, "%s/blob/main/patches/ghidra/scripts/%s" % (REPO_URL, s))
        for d in p.deps:
            path = os.path.normpath("ghidra/scripts/" + d).replace("\\", "/")
            if path.endswith((".rs", ".c", ".s", ".ld")):
                url(path, "%s/blob/main/patches/%s" % (REPO_URL, path))
        url(self.t("contribute_link"), REPO_URL + "/blob/main/CONTRIBUTING.md")
        head("h_addresses")
        if p.addresses:
            self.line(box, self.t("addresses_note"), MUTED, 9)
            text = "\n".join("%s   %d %s" % (a, n, self.t("bytes")) for a, n in p.addresses)
            tk.Label(box, text=text, bg=BG, fg="#b9c0b5", font=("Consolas", 10), anchor="w", justify="left").pack(fill="x")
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
            self.line(box, s, GREEN, 10, True, pady=(dp(6), dp(2)))
            self.line(box, doc or "-", "#b9c0b5", 9)

    # ---------- selection logic ----------
    def folder_ok(self, key):
        """Whether the folder (or file) key is chosen and valid: the same check as its green tick."""
        return self.path_state(key)[0] == GREEN

    def folder_label(self, key):
        return self.t("folder_" + key)

    def missing_text(self, missing):
        """The note for turn_on's missing list [(patch id, folder key)]."""
        out, seen = [], set()
        for pid, key in missing:
            if (pid, key) not in seen:
                seen.add((pid, key))
                out.append(self.t("need_folder", self.pname(pid), self.folder_label(key)))
        return " ".join(out)

    def defaults(self):
        """Default patches whose game files are there and whose folders are chosen and valid."""
        on = set()
        for p in self.pats:
            if p.default:
                add = engine.closure(self.pats, {p.id})
                if not any(engine.missing_files(q) for q in self.pats if q.id in add) and \
                        not any(engine.unmet(q, self.folder_ok) for q in self.pats if q.id in add):
                    on |= add
        return on

    def add_new_defaults(self, pats):
        ok = self.defaults()
        for p in pats:                      # patches added since last time: use their default
            if p.id not in self.known and p.id in ok:
                self.on |= engine.closure(self.pats, {p.id})
        self.known |= set(self.by)

    def dependents(self, pid):
        return engine.dependents(self.pats, pid)

    def toggle(self, pid):
        self.still(self._toggle, pid)

    def _toggle(self, pid):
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
            new, dropped, missing = engine.turn_on(self.pats, self.on, pid, self.folder_ok)
            if missing:
                self.refresh_state(self.missing_text(missing))
                return
            if dropped:
                notes.append(self.t("conflict_off", self.names(dropped)))
            extra = add - {pid} - self.on
            if extra:
                notes.append(self.t("also_on", self.names(extra)))
            self.on = new
            missing = [r for r in self.by[pid].recommends if r in self.by and r not in self.on]
            if missing:
                notes.append(self.t("recommend", self.names(missing)))
        self.built = False
        self.refresh_state(" ".join(notes))

    def preset_default(self):
        self.set_on(self.defaults())

    def preset_tested(self):
        self.set_on({i for i in self.defaults() if self.by[i].status in ("tested", "approved")})

    def preset_none(self):
        self.set_on(set())

    def set_on(self, on):
        if not self.busy:
            self.on = set(on)
            self.built = False
            self.still(self.refresh_state)

    def game_ok(self):
        src = engine.find_source()
        return bool(src) and self.src_ok is not False and not (src.upper().endswith(".BIN") and not engine.resigner())

    def problems(self):
        """Why a build cannot start, in the current language."""
        out = []
        src = engine.find_source()
        if src is None:
            out.append(self.t("no_eboot"))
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
        self.draw_steps()
        n = len(self.on)
        self.count.configure(text=self.t("count", n) if n > 1 else self.t("count1" if n else "count0"))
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
            elif not self.built:
                self.set_status(self.t("ready" if engine.resigner() else "ready_unsigned"), GREEN)
            self.build_btn.set(self.t("build"), "primary" if self.on and not errs else "off")
        self.settings.update(on=sorted(self.on), known=sorted(self.known))

    def set_status(self, text, col=MUTED):
        self.status.configure(text=text, fg=col)

    # ---------- windows ----------
    def dialog(self, title, w, h):
        win = tk.Toplevel(self.root, bg=BG)
        win.title(title)
        win.transient(self.root)
        win.attributes("-alpha", 0.0)               # shown once its content has its final layout
        ch = Chrome(win)
        self.root.update_idletasks()
        ch.center(dp(w), dp(h), self.root)
        bar = tk.Frame(win, bg=PANEL)
        bar.pack(fill="x")
        ch.controls(bar, PANEL, win.destroy).pack(side="right")
        name = self.label(bar, title, TEXT, 10, True)
        name.pack(side="left", padx=dp(16))
        ch.draggable(bar, name)
        self.divider(win)
        win.chrome = ch
        self.root.after_idle(self.reveal, win)
        return win

    def reveal(self, win):
        if win.winfo_exists():
            for _ in range(4):
                win.update()
            if win.winfo_exists():
                win.chrome.keep_above(self.root)
                win.attributes("-alpha", 1.0)
                win.focus_force()

    def text_window(self, title, text):
        w = self.dialog(title, 820, 640)
        frame = tk.Frame(w, bg=BG)
        box = tk.Text(frame, bg=BG, fg=TEXT, wrap="word", relief="flat", padx=dp(26), pady=dp(20), font=font(11),
                      highlightthickness=0, spacing1=dp(2), spacing3=dp(2))
        box.tag_configure("h", font=font(12, "bold"), foreground=GREEN, spacing1=dp(8))
        box.pack(fill="both", expand=True)
        frame.pack(fill="both", expand=True)
        for para in text.split("\n\n"):
            first, _, rest = para.partition("\n")
            if rest:                 # heading line, then text whose line breaks are only for the source file
                box.insert("end", first + "\n", "h")
                out = ""
                for ln in rest.split("\n"):
                    out += ("\n" if out and ln[:2].rstrip(".").isdigit() else " " if out else "") + ln
                box.insert("end", out + "\n\n")
            else:
                box.insert("end", para + "\n\n")
        box.configure(state="disabled")
        return w

    def show_help(self):
        w = self.text_window(self.t("help"), self.t("help_text"))
        doc = "TUTORIAL.pt-BR.md" if self.lang == "pt" else "TUTORIAL.md"
        RoundButton(w, self.t("tutorial_link"), lambda: webbrowser.open(REPO_URL + "/blob/main/docs/" + doc),
                    "secondary", icon=ICONS["link"]).pack(pady=dp(12))

    def show_log(self):
        w = self.dialog("Log", 820, 640)
        box = tk.Text(w, bg=BG, fg=TEXT, wrap="word", relief="flat", padx=dp(20), pady=dp(16), font=("Consolas", 10),
                      highlightthickness=0)
        box.pack(fill="both", expand=True)
        box.insert("end", "\n".join(self.log_lines) or "-")
        box.configure(state="disabled")

    def open_out(self):
        """The last build's folder (EBOOT + patches.txt) if there is one, else EBOOTs."""
        os.makedirs(engine.OUTDIR, exist_ok=True)
        os.startfile(self.last_build if self.last_build and os.path.isdir(self.last_build) else engine.OUTDIR)

    def show_settings(self):
        if self.settings_window is not None and self.settings_window.winfo_exists():
            self.settings_window.destroy()
        w = self.settings_window = self.dialog(self.t("settings"), 640, 470)
        box = tk.Frame(w, bg=BG)
        box.pack(fill="both", expand=True, padx=dp(24), pady=dp(20))
        self.line(box, self.t("settings"), TEXT, 15, True, pady=(0, dp(10)))
        card = RoundBox(box, CARD, None, 14, (18, 14))
        card.pack(fill="x")
        c = card.inner
        self.line(c, self.t("output"), TEXT, 10, True)
        self.line(c, self.t("output_note"), MUTED, 9, pady=(0, dp(6)))
        self.entry(c, self.name, 30).pack(anchor="w", ipady=dp(3))
        card2 = RoundBox(box, CARD, None, 14, (18, 14))
        card2.pack(fill="x", pady=(dp(10), 0))
        Check(card2.inner, self.t("noupdate"), self.noupdate, self.options_changed).pack(anchor="w")
        Check(card2.inner, self.t("grassfiles"), self.grassfiles, self.options_changed).pack(anchor="w", pady=(dp(8), 0))
        self.line(card2.inner, self.t("skin_name"), TEXT, 10, True, pady=(dp(10), 0))
        self.line(card2.inner, self.t("skin_note"), MUTED, 9, pady=(0, dp(6)))
        self.entry(card2.inner, self.skin, 20).pack(anchor="w", ipady=dp(3))
        row = tk.Frame(box, bg=BG)
        row.pack(fill="x", pady=(dp(16), 0))
        RoundButton(row, self.t("open_out"), self.open_out, icon=ICONS["folder"]).pack(side="left")
        RoundButton(row, self.t("update"), self.start_update).pack(side="left", padx=dp(8))
        RoundButton(row, self.t("log"), self.show_log).pack(side="left")

    # ---------- the user's folders and tools ----------
    def options_changed(self):
        self.store()
        self.refresh_state()

    def store(self):
        self.settings.update(paths=self.paths, install_on=self.install_on.get(), noupdate=self.noupdate.get(),
                             grassfiles=self.grassfiles.get(), name=self.name.get(),
                             skin=self.skin.get().strip())
        save_settings(self.settings)
        engine.apply_paths()

    def path_state(self, key):
        """(colour, text) under a path field."""
        v = self.paths.get(key)
        if not v:
            return MUTED, self.t("none_" + key)
        if key == "game":
            usr = engine.game_usrdir(v)
            return (GREEN, "✓  " + usr) if usr else (RED, self.t("bad_game"))
        if key == "pc":
            miss = [r for r in ("models/gta3.img", "models/gta_int.img") if not os.path.isfile(os.path.join(v, *r.split("/")))]
            return (RED, self.t("bad_ps2", miss[0])) if miss else (GREEN, "✓")
        if key == "ps2":
            need = ["DATA/PLANTS.DAT", "DATA/SURFINFO.DAT", "MODELS/PARTICLE.TXD", "MODELS/GRASS/GRASS2_1.DFF"]
            miss = [r for r in need if not os.path.isfile(os.path.join(v, *r.split("/")))]
            return (RED, self.t("bad_ps2", miss[0])) if miss else (GREEN, "✓")
        ok = os.path.isfile(os.path.join(v, "scetool.exe")) if key == "resigner" else os.path.isfile(v)
        return (GREEN, "✓") if ok else (RED, self.t("bad_file"))

    def pick(self, key, kind):
        start = self.paths.get(key) or engine.APPDIR
        if not os.path.isdir(start):
            start = os.path.dirname(start) or engine.APPDIR
        parent = self.paths_window if self.paths_window is not None and self.paths_window.winfo_exists() else self.root
        if kind == "folder":
            got = filedialog.askdirectory(parent=parent, initialdir=start, title=self.t("p_" + key))
        else:
            got = filedialog.askopenfilename(parent=parent, initialdir=start, title=self.t("p_" + key),
                                             filetypes=[(kind, kind), ("*", "*.*")])
        if got:
            got = os.path.normpath(got)
            self.paths[key] = os.path.dirname(got) if key == "resigner" else got
            self.paths_changed()

    def clear_path(self, key):
        self.paths.pop(key, None)
        self.paths_changed()

    def paths_changed(self):
        self.still(self._paths_changed)

    def _paths_changed(self):
        self.store()
        self.fill_paths()
        self.src_ok = engine.is_original(engine.find_source()) if engine.find_source() else None
        self.on, gone = engine.drop_unmet(self.pats, self.on, self.folder_ok)
        note = ""
        if gone:
            self.built = False
            note = self.t("folder_gone", self.names(gone))
        self.fill_cards()
        self.refresh_state(note)

    def show_paths(self):
        if self.paths_window is not None and self.paths_window.winfo_exists():
            self.paths_window.destroy()
        w = self.paths_window = self.dialog(self.t("paths"), 820, 700)
        sc = Scroll(w)
        sc.pack(fill="both", expand=True)
        self.paths_box = tk.Frame(sc.inner, bg=BG)
        self.paths_box.pack(fill="both", expand=True, padx=dp(22), pady=dp(18))
        self.fill_paths()

    def fill_paths(self):
        if self.paths_window is None or not self.paths_window.winfo_exists():
            return
        for child in self.paths_box.winfo_children():
            child.destroy()
        box = self.paths_box
        self.line(box, self.t("paths"), TEXT, 15, True)
        self.line(box, self.t("paths_note"), MUTED, 10, pady=(dp(2), dp(8)))
        for key, kind in PATHS:
            card = RoundBox(box, CARD, None, 14, (18, 12))
            card.pack(fill="x", pady=dp(5))
            c = card.inner
            shown = self.paths.get(key, "")
            if shown:
                RoundButton(c, self.t("clear"), lambda k=key: self.clear_path(k), "ghost").pack(side="right", anchor="n")
            RoundButton(c, self.t("browse"), lambda k=key, f=kind: self.pick(k, f),
                        "primary" if key == "game" and not shown else "secondary",
                        icon=ICONS["folder"]).pack(side="right", anchor="n", padx=(dp(8), dp(4)))
            txt = tk.Frame(c, bg=CARD)
            txt.pack(side="left", fill="x", expand=True)
            self.line(txt, self.t("p_" + key), TEXT, 11, True)
            if shown:
                self.line(txt, shown, MUTED, 9)
            color, text = self.path_state(key)
            self.line(txt, text, color, 9, pady=(dp(2), 0))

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
        info = engine.app_latest()
        if info:
            self.q.put(("appnew", info))

    # ---------- a new version of this program (GitHub releases) ----------
    def offer_app(self, info):
        if info["version"] in self.offered:
            return
        self.offered.add(info["version"])
        w = self.dialog(self.t("app_title"), 560, 260)
        box = tk.Frame(w, bg=BG)
        box.pack(fill="both", expand=True, padx=dp(24), pady=dp(20))
        self.line(box, self.t("app_new", info["version"], engine.APP_VERSION), TEXT, 12, True)
        self.line(box, self.t("app_note"), MUTED, 10, pady=(dp(6), dp(16)))
        row = tk.Frame(box, bg=BG)
        row.pack(fill="x")

        def go():
            w.destroy()
            self.start_app_download(info)
        RoundButton(row, self.t("app_update"), go, kind="primary").pack(side="left")
        RoundButton(row, self.t("app_later"), w.destroy).pack(side="left", padx=dp(8))

    def start_app_download(self, info):
        if self.busy:
            return
        self.busy = True
        self.build_btn.set(self.t("build"), "off")
        self.set_status(self.t("app_downloading", info["version"], 0), TEXT)

        def work():
            try:
                path = engine.app_download(info, log=lambda m: self.q.put(("appprog", info["version"], m[1])))
                self.q.put(("appready", path))
            except Exception as e:
                engine.log_error(traceback.format_exc())
                self.q.put(("appfail", str(e)))
        threading.Thread(target=work, daemon=True).start()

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
        self.still(self._rescan)

    def _rescan(self):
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
            if engine.find_source() is None:
                self.show_paths()
            return
        name = "".join(ch for ch in self.name.get().strip() if ch.isalnum() or ch in "_-.") or "EBOOT_patcher"
        game = self.paths.get("game")
        install = game if self.install_on.get() and game else None
        if install and not engine.game_usrdir(install):
            self.set_status(self.t("bad_game"), RED)
            return
        self.store()
        self.busy, self.cancel, self.built = True, False, False
        self.build_btn.set(self.t("cancel"), "danger")
        self.log_lines = ["%s: %d patches, source %s" % (name, len(self.on), engine.find_source())]
        on, pats = set(self.on), list(self.pats)
        options = dict(noupdate=self.noupdate.get() if game else None, game=game,
                       steps={k for i in on for k in self.by[i].steps if k != "grass" or self.grassfiles.get()},
                       skin=self.skin.get().strip(), pc=self.paths.get("pc"),
                       ps2=self.paths.get("ps2"), gtatool=self.paths.get("gtatool"))
        threading.Thread(target=self.worker, args=(name, on, pats, install, options), daemon=True).start()

    def worker(self, name, on, pats, install, options):
        t0 = time.time()
        try:
            elf = engine.build(pats, on, log=lambda s: self.q.put(("log", s)),
                               progress=lambda i, n, s: self.q.put(("prog", i, n, s)), cancel=lambda: self.cancel)
            self.q.put(("prog", 1, 1, "resigner" if engine.resigner() else "EBOOT.ELF"))
            binary = engine.sign(elf, log=lambda s: self.q.put(("log", s)))
            real, pe, pb = engine.save(name, elf, binary, pats, on, install, log=lambda s: self.q.put(("log", s)))
            notes = self.game_folder_steps(options)
            data = sorted({d for p in pats if p.id in on for d in p.data})
            self.q.put(("done", real, pb, time.time() - t0, install, data, binary is not None, notes))
        except Exception as e:
            self.q.put(("fail", str(e) if isinstance(e, RuntimeError) else traceback.format_exc()))
            engine.log_error(traceback.format_exc())

    def game_folder_steps(self, o):
        """After the EBOOT: the update block and the grass files in the game folder. Returns (key, args) notes."""
        notes = []
        usr = engine.game_usrdir(o["game"]) if o["game"] else None
        log = lambda s: self.q.put(("log", s))
        if usr and engine.set_updates_blocked(usr, o["noupdate"], log):
            notes.append(("blocked_done" if o["noupdate"] else "unblocked_done", ()))
        if o["steps"]:
            if not usr:
                notes.append(("steps_skipped", ()))
            else:
                self.q.put(("prog", 1, 1, "mods"))
                grass = lambda u, lg: grassmods.build(u, o["ps2"], o["gtatool"], engine.SCRIPTS,
                                                      os.path.join(engine.APPDIR, "_work", "grass"), lg)
                notes += gamesteps.run(o["steps"], usr, o["ps2"], o["pc"], o["gtatool"], engine.SCRIPTS,
                                       os.path.join(engine.APPDIR, "_work", "steps"), log, engine.run_script,
                                       o["skin"], grass)
        return notes

    def draw_prog(self, frac, col=GREEN):
        self.progress = (frac, col)
        self.prog.delete("all")
        w, h = self.prog.winfo_width(), dp(6)
        draw_round(self.prog, 0, 0, w, h, h // 2, CARD_HI)
        if frac > 0:
            draw_round(self.prog, 0, 0, max(h, int(w * frac)), h, h // 2, col, bg=CARD_HI)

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
                    _, real, pb, dt, install, data, signed, notes = m
                    self.finish()
                    self.built = True
                    self.draw_prog(1)
                    msg = self.t("done_signed" if signed else "done_unsigned", real, dt)
                    if install and signed:
                        msg += "  " + self.t("installed")
                    for key, args in notes:
                        msg += "  " + self.t(key, *args)
                    if data:
                        msg += "\n" + self.t("remember", "; ".join(data))
                    self.draw_steps()
                    self.set_status(msg, GREEN)
                    self.log_lines.append("done: " + pb)
                    self.last_build = os.path.dirname(pb)
                elif m[0] == "appnew":
                    self.offer_app(m[1])
                elif m[0] == "appprog":
                    self.draw_prog(m[2])
                    self.set_status(self.t("app_downloading", m[1], int(m[2] * 100)), TEXT)
                elif m[0] == "appready":
                    try:
                        exe = engine.app_swap(m[1])
                    except Exception as e:
                        engine.log_error(traceback.format_exc())
                        self.finish()
                        self.set_status(self.t("app_failed", e), RED)
                    else:
                        self.close()                      # settings saved before the new program reads them
                        engine.app_restart(exe)
                        return
                elif m[0] == "appfail":
                    self.finish()
                    self.draw_prog(1, RED)
                    self.set_status(self.t("app_failed", m[1]), RED)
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
        self.build_btn.set(self.t("build"), "primary")

    def close(self):
        self.settings.update(on=sorted(self.on), known=sorted(self.known), name=self.name.get(),
                             paths=self.paths, install_on=self.install_on.get(), noupdate=self.noupdate.get(),
                             grassfiles=self.grassfiles.get(),
                             geometry=self.chrome.saved_geometry(), lang=self.lang, tab=self.tab)
        save_settings(self.settings)
        self.root.destroy()


def main():
    global SCALE, FONT_SB, ICON_FONT
    if len(sys.argv) > 1 and sys.argv[1] in ("list", "build", "update", "selfupdate"):    # command line: SA_Patcher.exe build NAME [ids]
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
    SCALE = max(1.0, root.winfo_fpixels("1i") / 96.0)
    fams = set(tkfont.families(root))
    FONT_SB = FONT_SB if FONT_SB in fams else None
    ICON_FONT = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fams), None)
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
