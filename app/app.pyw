"""SA Patcher (window; SA_Patcher.exe). Three steps: find your game, choose the changes, build.
Needs the user's own original EBOOT; patches in patches\\, builds go to EBOOTs\\. Work: engine.py.
Each patch is a rounded card with a switch; "More" opens what it fixes and what to know, "Technical details" opens the
addresses, code and how to contribute. Two languages (English, Portuguese). Screen texts: strings.py; patch texts:
patches\\*.json. Rounded shapes: antialiased corner pictures (PIL) plus flat canvas rectangles."""
import ctypes, json, os, queue, re, sys, threading, time, traceback, webbrowser
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False) and sys.stdout is None:      # windowed exe: no console
    sys.stdout = sys.stderr = open(os.devnull, "w")
sys.path.insert(0, HERE)
import art
import engine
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
ICONS = {"base": "", "image": "", "world": "", "gameplay": "", "performance": "",
         "folder": "", "settings": "", "help": "", "info": "", "check": "",
         "lang": "", "build": "", "warn": "", "link": ""}
ICONS.update(update="\ue896", edit="\ue70f", back="\ue72b", log="\ue8fd")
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


def on_screen():
    """Wait until what was shown or hidden so far is really on the screen (two refreshes)."""
    try:
        for _ in range(2):
            ctypes.windll.dwmapi.DwmFlush()
    except Exception:
        pass


def calm(win):
    """Tk asks Windows to repaint a widget fully, with all it contains, at every change of size: with frames in frames the same
    picture is painted many times over. The widgets repaint themselves when their size changes, so that is not needed."""
    try:
        u = _user32()
        for h in (win.winfo_id(), u.GetParent(win.winfo_id())):
            u.SetClassLongW(h, -26, u.GetClassLongW(h, -26) & ~3)       # GCL_STYLE without CS_HREDRAW, CS_VREDRAW
    except Exception:
        pass


class Stage:
    """Stands in for a window while its size changes. The window itself lies outside the screen, where nobody sees it being laid
    out and painted piece by piece; show() puts its finished picture on the screen, with its place and size, in one go."""
    AWAY = 20000

    def __init__(self, win):
        self.win, self.u, self.g = win, ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        P, I, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        for f, res, args in (
                (self.u.GetParent, P, [P]), (self.u.GetWindow, P, [P, U]), (self.u.GetDC, P, [P]), (self.u.ReleaseDC, I, [P, P]),
                (self.u.GetDCEx, P, [P, P, U]), (self.u.DestroyWindow, I, [P]), (self.u.ShowWindow, I, [P, I]),
                (self.u.CreateWindowExW, P, [U, ctypes.c_wchar_p, ctypes.c_wchar_p, U, I, I, I, I, P, P, P, P]),
                (self.u.SetWindowPos, I, [P, P, I, I, I, I, U]),
                (self.u.UpdateLayeredWindow, I, [P, P, P, P, P, P, U, P, U]),
                (self.g.CreateCompatibleDC, P, [P]), (self.g.CreateCompatibleBitmap, P, [P, I, I]), (self.g.SelectObject, P, [P, P]),
                (self.g.DeleteObject, I, [P]), (self.g.DeleteDC, I, [P]), (self.g.BitBlt, I, [P, I, I, I, I, P, I, I, U])):
            f.restype, f.argtypes = res, args
        self.frame = self.u.GetParent(win.winfo_id())
        self.mem = self.g.CreateCompatibleDC(None)
        self.bmp, self.room, self.away = None, (0, 0), False
        # LAYERED, TOOLWINDOW, NOACTIVATE; a plain window without a frame
        self.h = self.u.CreateWindowExW(0x80000 | 0x80 | 0x8000000, "Static", "", 0x80000000, 0, 0, 1, 1, None, None, None, None)
        if not self.h:
            raise OSError("no window")
        try:
            self.x, self.y = win.winfo_rootx(), win.winfo_rooty()
            self.show()
            # directly above the window, under the program's other windows
            self.u.SetWindowPos(self.h, self.u.GetWindow(self.frame, 3), 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40)
            on_screen()
            self.place(win.winfo_width(), win.winfo_height(), self.x, self.y)
        except Exception:
            self.free()
            raise

    def show(self):
        """The window as it is painted now, at x, y."""
        w, h = self.win.winfo_width(), self.win.winfo_height()
        if w > self.room[0] or h > self.room[1]:
            self.room = (max(w + 200, self.room[0]), max(h + 200, self.room[1]))
            screen = self.u.GetDC(None)
            new = self.g.CreateCompatibleBitmap(screen, *self.room)
            self.u.ReleaseDC(None, screen)
            self.g.SelectObject(self.mem, new)
            if self.bmp:
                self.g.DeleteObject(self.bmp)
            self.bmp = new
        dc = self.u.GetDCEx(self.frame, None, 1 | 2)                    # WINDOW, CACHE: with everything in it
        ok = self.g.BitBlt(self.mem, 0, 0, w, h, dc, 0, 0, 0x00CC0020)
        self.u.ReleaseDC(self.frame, dc)
        pos, size, src = (ctypes.c_long * 2)(self.x, self.y), (ctypes.c_long * 2)(w, h), (ctypes.c_long * 2)(0, 0)
        if not ok or not self.u.UpdateLayeredWindow(self.h, None, pos, size, self.mem, src, 0, None, 4):       # OPAQUE
            raise OSError("no picture")

    def place(self, w, h, x, y):
        """The window's new size, and the place it will have. Lays it out; show() shows it."""
        self.x, self.y, self.away = x, y, True
        self.win.geometry("%dx%d+%d+%d" % (w, h, x - self.AWAY, y))

    def end(self):
        """The window takes its place again."""
        try:
            if self.away:
                self.win.geometry("+%d+%d" % (self.x, self.y))
                self.win.update_idletasks()
                self.away = False
                on_screen()
        finally:
            self.free()

    def free(self):
        self.u.DestroyWindow(self.h)
        self.g.DeleteDC(self.mem)
        if self.bmp:
            self.g.DeleteObject(self.bmp)


def in_one_go(win, geometry=None, change=None):
    """A new size and place for the window (w, h, x, y), or another change of all it shows, seen only when it is finished."""
    try:
        stage = Stage(win)
    except Exception:
        stage = None
    try:
        if stage and geometry:
            stage.place(*geometry)
        elif geometry:
            win.geometry("%dx%d+%d+%d" % geometry)
        if change:
            change()
        for _ in range(3):
            win.update()
        if stage:
            stage.show()
    finally:
        if stage:
            stage.end()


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
    u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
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
        self.grab = self.sizing = self.wanted = self.stage = None
        self.changing = False                       # maximising at the moment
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
        if not self.sizing and not self.changing:
            self.grab = (e.x_root, e.y_root)

    def move(self, e):
        """Once the mouse really moves, Windows moves the window itself, as it does with any title bar: in step with the mouse,
        without a round through this program for every pixel."""
        if not self.grab or self.sizing or max(abs(e.x_root - self.grab[0]), abs(e.y_root - self.grab[1])) < dp(3):
            return
        self.grab = None
        if self.normal:                             # dragging a maximised window: back to its size, under the mouse
            frac = (e.x_root - self.win.winfo_rootx()) / max(1, self.win.winfo_width())
            w = int(self.normal.split("x")[0])
            self.toggle_max((int(e.x_root - frac * w), e.y_root - dp(16)))
        try:
            u = _user32()
            x, y = self.win.winfo_pointerxy()
            u.ReleaseCapture()                      # posted, not sent: Windows' move loop then runs inside Tk's own loop
            u.PostMessageW(u.GetParent(self.win.winfo_id()), 0xA1, 2, (y & 0xffff) << 16 | (x & 0xffff))   # NCLBUTTONDOWN, CAPTION
        except Exception:
            pass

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

    def toggle_max(self, at=None):
        """Maximise, or back to the size before (at: to this place)."""
        if not self.main or self.changing:
            return
        if self.normal:
            to = [int(v) for v in re.findall(r"-?\d+", self.normal.replace("x", " "))]
            to = to[:2] + list(at or to[2:])
            self.normal = None
        else:
            self.normal = self.win.geometry()
            x, y, w, h = work_area(self.win)
            to = (w, h, x, y)
        if self.maxbtn is not None and self.maxbtn.winfo_exists():
            key = "restore" if self.normal else "max"
            self.maxbtn.configure(text=WIN_GLYPHS[key] if ICON_FONT else WIN_TEXT[key])
        self.changing = True
        try:
            in_one_go(self.win, tuple(to))
        finally:
            self.changing = False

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
    side = "" if c.changing else c.edge(e.x_root, e.y_root)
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
    first, c.wanted = c.wanted is None, (w, h, x, y)
    if first and not c.changing:                    # the mouse reports faster than a window can be laid out: only the last size
        c.win.after_idle(_edge_apply, c)


def _edge_apply(c):
    """The newest size the mouse asked for; again while it moved on in the meantime."""
    if c.changing or not c.win.winfo_exists():
        return
    c.changing = True
    try:
        if c.wanted and c.stage is None:
            try:
                c.stage = Stage(c.win)
            except Exception:
                c.stage = False                     # without it: the window changes on the screen itself
        while c.wanted:
            to, c.wanted = c.wanted, None
            if c.stage:
                c.stage.place(*to)
            else:
                c.win.geometry("%dx%d+%d+%d" % to)
            c.win.update()                          # takes in the mouse too: it may set wanted, or end the resizing
            if not c.win.winfo_exists():
                return
            if c.stage:
                c.stage.show()
        if not c.sizing:
            _edge_end(c)
    except Exception:
        _edge_end(c)
        raise
    finally:
        c.changing = False


def _edge_end(c):
    stage, c.stage = c.stage, None
    if stage:
        stage.end()


def _edge_release(e):
    c = _chrome_of(e)
    if c is not None and c.sizing:
        c.sizing = None
        _set_cursor(e.widget, "")
        if not c.changing and not c.wanted:
            _edge_end(c)


def dp(n):
    """Pixels scaled for the screen's DPI."""
    return int(round(n * SCALE))


def font(size, weight="normal"):
    if weight == "bold":
        return (FONT_SB, size) if FONT_SB else (FONT, size, "bold")
    return (FONT, size, weight)


def icon_font(size):
    return (ICON_FONT, size) if ICON_FONT else (FONT, size)


def save_settings(s):
    try:
        with open(SETTINGS + ".tmp", "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
        os.replace(SETTINGS + ".tmp", SETTINGS)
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

    def rebg(self, bg):
        self.configure(bg=bg)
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


class Info(tk.Label):
    """A small info icon: its facts appear while the mouse is on it, a click opens them in a window. facts() returns rows
    (text, style): "h" heading, "b" name, "m" small, "ok" / "bad", "c" fixed width."""
    STYLE = {"h": (GREEN, 10, True), "b": (TEXT, 10, True), "m": (MUTED, 9, False), "ok": (GREEN, 9, False),
             "bad": (AMBER, 9, False), "c": ("#b9c0b5", 9, False),
             "t": (FAINT, 9, False)}

    def __init__(self, master, facts, click, hint="", icon="info", plain="(i)", color=None):
        self.color = color or MUTED
        super().__init__(master, text=ICONS[icon] if ICON_FONT else plain, bg=master["bg"], fg=self.color, cursor="hand2",
                         font=icon_font(12) if ICON_FONT else font(10))
        self.facts, self.hint, self.tip, self.due = facts, hint, None, None
        self.bind("<Enter>", self.enter)
        self.bind("<Leave>", self.leave)
        self.bind("<Destroy>", self.leave)
        self.bind("<Button-1>", lambda e: (self.leave(), click()))

    def enter(self, e=None):
        self.configure(fg=TEXT)
        self.due = self.after(150, self.show)

    def leave(self, e=None):
        if self.due:
            self.after_cancel(self.due)
            self.due = None
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None
        if e is None or e.type != tk.EventType.Destroy:
            self.configure(fg=self.color)

    def show(self):
        self.due = None
        tip = self.tip = tk.Toplevel(self, bg=LINE)
        tip.overrideredirect(True)
        tip.attributes("-alpha", 0.0)
        tip.attributes("-topmost", True)
        box = tk.Frame(tip, bg=CARD_HI, padx=dp(14), pady=dp(10))
        box.pack(padx=1, pady=1)
        ax, ay, aw, ah = work_area(self)
        rows = self.facts() + ([(self.hint, "t")] if self.hint else [])
        for text, style in rows:
            color, size, bold = self.STYLE[style]
            tk.Label(box, text=text, bg=CARD_HI, fg=color, anchor="w", justify="left", wraplength=dp(560), bd=0, pady=0,
                     font=("Consolas", size) if style == "c" else font(size, "bold" if bold else "normal")).pack(
                fill="x", pady=(dp(6) if style in "hbt" else 0, 0))
        tip.update_idletasks()
        w, h = tip.winfo_reqwidth(), tip.winfo_reqheight()
        x = min(max(ax, self.winfo_rootx() - dp(20)), ax + aw - w)
        y = self.winfo_rooty() + self.winfo_height() + dp(6)
        if y + h > ay + ah:                         # no room below: above, or as high as it goes
            y = max(ay, self.winfo_rooty() - h - dp(6))
            if y + h > self.winfo_rooty():          # over the icon itself it would flicker: beside it
                x = self.winfo_rootx() + self.winfo_width() + dp(10)
                x = x if x + w <= ax + aw else max(ax, self.winfo_rootx() - w - dp(10))
        tip.geometry("+%d+%d" % (x, y))
        tip.update_idletasks()
        tip.attributes("-alpha", 1.0)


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


class Scroller(tk.Frame):
    """A canvas that scrolls, with a thin rounded scroll bar."""
    BAR = 14                                        # what the bar takes of the width

    def __init__(self, master, bg=BG):
        super().__init__(master, bg=bg)
        self.canvas = self.area(bg)
        self.bar = tk.Canvas(self, width=dp(10), bg=bg, highlightthickness=0)
        self.canvas.configure(yscrollcommand=self.on_scroll)
        self.bar.pack(side="right", fill="y", padx=(dp(2), dp(2)))
        self.canvas.pack(side="left", fill="both", expand=True)
        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self.wheel))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))
        self.bar.bind("<Configure>", lambda e: self.draw_bar())
        self.bar.bind("<Button-1>", self.grab)
        self.bar.bind("<B1-Motion>", self.drag)
        self.view = (0.0, 1.0)
        self.grab_at = 0

    def area(self, bg):
        return tk.Canvas(self, bg=bg, highlightthickness=0, yscrollincrement=1)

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
        if self.content() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-e.delta // 120 * 3 * dp(24), "units")


class TextArea(Scroller):
    """A text to read and copy, with the same scroll bar; .canvas is the tk.Text."""
    def __init__(self, master, bg=BG, **kw):
        self.kw = kw
        super().__init__(master, bg)

    def area(self, bg):
        t = tk.Text(self, bg=bg, **dict(dict(fg=TEXT, wrap="word", relief="flat", highlightthickness=0, height=1, state="disabled",
                                             selectbackground="#3a5a45", inactiveselectbackground="#3a5a45"), **self.kw))
        t.bind("<Button-1>", lambda e: t.focus_set())            # else Ctrl+C has nothing to copy from
        return t

    def wheel(self, e):
        pass                                        # the text does it by itself

    def write(self, text, tag=(), clear=False):
        t = self.canvas
        end = t.yview()[1] >= 0.999
        t.configure(state="normal")
        if clear:
            t.delete("1.0", "end")
        t.insert("end", text, tag)
        t.configure(state="disabled")
        if end:
            t.see("end")


class Scroll(Scroller):
    """A frame that scrolls; put widgets in .inner."""
    def __init__(self, master, bg=BG):
        super().__init__(master, bg)
        self.inner = tk.Frame(self.canvas, bg=bg)
        item = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(item, width=e.width))

    def content(self):
        return self.inner.winfo_reqheight()

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)


# ---------- the page of cards: everything is drawn on one canvas ----------
# A window made of a widget per text needs about 1/4 second for a new size (each is a window of Windows', moved and painted by
# itself), which flickers while an edge is dragged. On a canvas a new width only wraps the texts again and moves the shapes.
_FONTS = {}


def measure(master, f):
    if f not in _FONTS:
        _FONTS[f] = tkfont.Font(root=master, font=f)
    return _FONTS[f]


class Text:
    """A text of a card: wraps to the width it is given."""
    PAD = 3                                         # room around it, on every side

    def __init__(self, cv, text, color, size=10, bold=False, top=0, bottom=0, tags=()):
        self.cv, self.top, self.bottom, self.f = cv, top, bottom, font(size, "bold" if bold else "normal")
        self.id = cv.create_text(0, 0, text=text, fill=color, font=self.f, anchor="nw", tags=tags)
        self.at, self.wrap, self.shown = None, None, True
        self.set(text)

    def set(self, text):
        m = measure(self.cv, self.f)
        self.line, self.width = m.metrics("linespace"), max(m.measure(x) for x in text.split("\n"))
        self.lines = text.count("\n") + 1
        self.cv.itemconfigure(self.id, text=text)
        self.wrap, self.height = None, 0

    def place(self, x, y, width):
        """Put it at x, y. Returns its height."""
        wrap = 0 if self.width <= width else width  # it fits in one line: no need to ask the canvas
        if wrap != self.wrap:
            self.wrap = wrap
            self.cv.itemconfigure(self.id, width=wrap)
            box = self.cv.bbox(self.id) if wrap else None
            self.height = box[3] - box[1] if box else self.line * self.lines
        if (x, y) != self.at:
            self.at = (x, y)
            self.cv.coords(self.id, x + self.PAD, y + self.PAD)
        return self.height + 2 * self.PAD

    def show(self, on):
        if on != self.shown:
            self.shown = on
            self.cv.itemconfigure(self.id, state="normal" if on else "hidden")


class Shape:
    """A small drawing (switch, label, button) that moves as one. draw(tag) draws it at 0, 0."""
    def __init__(self, cv, tag, width, height, draw, click=None, hover=None):
        self.cv, self.tag, self.width, self.height, self.draw, self.at = cv, tag, width, height, draw, (0, 0)
        self.shown = True
        self.redraw()
        if click:
            clickable(cv, tag, click, hover)

    def redraw(self):
        self.cv.delete(self.tag)
        if self.shown:
            self.draw(self.tag)
            self.cv.move(self.tag, *self.at)

    def show(self, on):
        if on != self.shown:
            self.shown = on
            self.redraw()

    def place(self, x, y):
        if (x, y) != self.at:
            self.cv.move(self.tag, x - self.at[0], y - self.at[1])
            self.at = (x, y)


def clickable(cv, tag, click, hover=None):
    def over(on):
        cv.configure(cursor="hand2" if on else "")
        if hover:
            hover(on)
    cv.tag_bind(tag, "<Enter>", lambda e: over(True))
    cv.tag_bind(tag, "<Leave>", lambda e: over(False))
    cv.tag_bind(tag, "<Button-1>", lambda e: click())


class Panel:
    """The rounded background of a card."""
    def __init__(self, cv, fill, outline, radius):
        self.cv, self.r, self.at = cv, radius, None
        self.rects = [cv.create_rectangle(0, 0, 1, 1, width=0) for _ in range(2)]
        self.pics = [cv.create_image(0, 0, anchor="nw") for _ in range(4)] if ImageTk else []
        self.lines = [cv.create_line(0, 0, 1, 1) for _ in range(4)]
        self.color(fill, outline)

    def color(self, fill, outline):
        for i in self.rects:
            self.cv.itemconfigure(i, fill=fill)
        if self.pics:
            for i, pic in zip(self.pics, _corners(self.r, fill, outline, self.cv["bg"])):
                self.cv.itemconfigure(i, image=pic)
        for i in self.lines:
            self.cv.itemconfigure(i, fill=outline or fill, state="normal" if outline else "hidden")

    def place(self, x0, y0, w, h):
        if (x0, y0, w, h) == self.at:
            return
        self.at = (x0, y0, w, h)
        c, r, x1, y1 = self.cv.coords, self.r, x0 + w, y0 + h
        c(self.rects[0], x0 + r, y0, x1 - r, y1)
        c(self.rects[1], x0, y0 + r, x1, y1 - r)
        for i, x, y in zip(self.pics, (x0, x1 - r, x0, x1 - r), (y0, y0, y1 - r, y1 - r)):
            c(i, x, y)
        for i, xy in zip(self.lines, ((x0 + r, y0, x1 - r, y0), (x0 + r, y1 - 1, x1 - r, y1 - 1), (x0, y0 + r, x0, y1 - r),
                                      (x1 - 1, y0 + r, x1 - 1, y1 - r))):
            c(i, *xy)


class CardPage(Scroller):
    """One category: headings and cards below each other. A block has place(x, y, width), which returns its height."""
    def __init__(self, master, bg=BG):
        super().__init__(master, bg)
        self.blocks, self.width, self.total = [], 0, 1          # blocks: [block, side margin, above, below, y, height]
        self.canvas.bind("<Configure>", lambda e: self.arrange(e.width))

    def content(self):
        return self.total

    def add(self, block, side, above, below):
        self.blocks.append([block, side, above, below, 0, 0])

    def arrange(self, width=None):
        """Lay everything out for this width (None: something inside changed). What is at the top of the view stays there."""
        if width == self.width or not (width or self.width) or not self.blocks:
            return
        top = self.canvas.canvasy(0)
        first = next((b for b in self.blocks if b[4] + b[5] > top), None) if top > 0 else None
        off = top - first[4] if first else 0
        self.width = width = width or self.width
        y = 0
        for b in self.blocks:
            b[4] = y + b[2]
            b[5] = b[0].place(b[1], b[4], max(dp(160), width - 2 * b[1]))
            y = b[4] + b[5] + b[3]
        self.total = max(1, y + dp(12))
        self.canvas.configure(scrollregion=(0, 0, width, self.total))
        if first:
            self.canvas.yview_moveto((first[4] + min(off, first[5])) / self.total)

    def add_widget(self, widget, side, above, below):
        """A block that is a widget (a child of .canvas)."""
        page = self

        class Block:
            item = self.canvas.create_window(0, 0, window=widget, anchor="nw")

            def place(self, x, y, w):
                page.canvas.coords(self.item, x, y)
                page.canvas.itemconfigure(self.item, width=w)
                return widget.winfo_reqheight()
        self.add(Block(), side, above, below)
        widget.bind("<Configure>", lambda e: page.after_idle(lambda: page.winfo_exists() and page.arrange()), add="+")


class Note:
    """A card with a heading and a text."""
    def __init__(self, page, title, text):
        self.panel = Panel(page.canvas, CARD, None, dp(14))
        self.texts = [Text(page.canvas, title, TEXT, 12, True)] if title else []
        self.texts.append(Text(page.canvas, text, MUTED, 10, top=dp(2) if title else 0))

    def place(self, x0, y0, width):
        y = y0 + dp(14)
        for t in self.texts:
            y += t.top + t.place(x0 + dp(18), y + t.top, width - 2 * dp(18) - 4)
        self.panel.place(x0, y0, width, y + dp(14) - y0)
        return y + dp(14) - y0


class Card:
    """One patch: name, status, switch, texts, options, and more when opened."""
    def __init__(self, page, app, p):
        self.page, self.app, self.p, self.cv = page, app, p, page.canvas
        self.on, self.open, self.bg = None, False, CARD
        cv, tag, t = self.cv, "c_%s_" % p.id, app.t
        self.panel = Panel(cv, CARD, None, dp(14))
        self.name = Text(cv, app.px(p, "name"), TEXT, 12, True, tags=(tag + "name",))
        clickable(cv, tag + "name", lambda: app.toggle(p.id))
        pills = [(t("st_" + p.status) if app.has("st_" + p.status) else p.status,
                  engine.LAYOUT.colors.get(p.status) or PILL.get(p.status, PILL["untested"]))]
        if p.indispensable:
            pills.append((t("indispensable"), PILL["required"]))
        self.pills = [self.pill(tag + "pill%d" % i, *x) for i, x in enumerate(pills)]
        self.switch = Shape(cv, tag + "switch", dp(44), dp(24), self.draw_switch, lambda: app.toggle(p.id))
        self.texts = [Text(cv, app.px(p, "summary"), MUTED, 10, top=dp(2))]
        good, bad, rel, miss = app.px(p, "good"), app.px(p, "bad"), app.relations(p), engine.missing_files(p)
        if miss:
            self.texts.append(Text(cv, "⚠  " + t("missing_files", len(miss), engine.GAMEFILES), AMBER, 9, top=dp(6)))
        elif bad:
            self.texts.append(Text(cv, "ℹ  " + bad[0], FAINT, 9, top=dp(6)))
        self.options = [self.option(tag + "opt%d" % i, o) for i, o in enumerate(p.options)]
        self.extra = []
        for title, color, mark, lines in (("h_good", GREEN, "✓  ", good), ("h_bad", AMBER, "•  ", bad)):
            if lines:
                self.extra.append((t(title), color, 9, True, dp(10), dp(2)))
                self.extra += [(mark + x, TEXT, 10, False, 0, 0) for x in lines]
        self.extra += [("↳  " + x, MUTED, 9, False, dp(12) if i == 0 else 0, 0) for i, x in enumerate(rel)]
        self.extra_texts = None                     # made when the card is opened for the first time
        self.more = self.link(tag + "more", t("more") + "  ▾", BLUE, lambda: app.expand(p.id))
        self.tech = self.link(tag + "tech", t("tech"), MUTED, lambda: app.show_details(p.id))
        self.tech.show(False)

    # drawings
    def pill(self, tag, text, colors):
        f = font(8, "bold")
        m = measure(self.cv, f)
        w, h = m.measure(text) + dp(18), m.metrics("linespace") + dp(4)

        def draw(tag):
            draw_round(self.cv, 0, 0, w, h, h // 2, colors[0], bg=self.bg, tags=(tag,))
            self.cv.create_text(w // 2, h // 2, text=text, font=f, fill=colors[1], tags=(tag,))
        return Shape(self.cv, tag, w, h, draw)

    def draw_switch(self, tag):
        w, h, k = dp(44), dp(24), dp(18)
        color = GREEN_D if self.on else OFF
        draw_round(self.cv, 0, 0, w, h, h // 2, color, bg=self.bg, tags=(tag,))
        x = w - k - dp(3) if self.on else dp(3)
        draw_round(self.cv, x, dp(3), x + k, dp(3) + k, k // 2, "#f7f6f0", bg=color, tags=(tag,))

    def link(self, tag, text, color, click):
        lk = Text(self.cv, text, color, 9, True, tags=(tag,))
        clickable(self.cv, tag, click, lambda on: self.cv.itemconfigure(
            lk.id, font=(FONT_SB or FONT, 9, "underline") if on else lk.f))
        return lk

    def option(self, tag, o):
        """An option: (name, its buttons or the canvas item of the text field, that field or None, note or None)."""
        app, p, cv, pt = self.app, self.p, self.cv, 1 if self.app.lang == "pt" else 0
        name = Text(cv, o.name[pt], TEXT, 9, True)
        note = Text(cv, o.note[pt], MUTED, 9) if o.note[pt] else None
        if o.type == "text":
            var = app.optvars.get((p.id, o.id))
            if var is None:
                var = app.optvars[p.id, o.id] = tk.StringVar(value=p.option_values(app.options)[o.id])
            field = app.entry(cv, var, 24)

            def typed(*a):
                if field.winfo_exists():
                    field.configure(fg=TEXT if o.valid(var.get()) else RED)
                    app.set_option(p.id, o, var.get())
            var.trace_add("write", typed)
            return name, cv.create_window(0, 0, window=field, anchor="nw"), field, note
        f, shapes = font(9, "bold"), []
        m = measure(cv, f)
        for i, (value, text) in enumerate(o.choices if o.type == "choice" else ((True, S["opt_on"]), (False, S["opt_off"]))):
            w, h, state = m.measure(text[pt]) + 2 * dp(12), m.metrics("linespace") + 2 * dp(3), {"hover": False}

            def draw(tag, value=value, text=text[pt], w=w, h=h, state=state):
                now = p.option_values(app.options)[o.id] == value
                fill = (GREEN_H if state["hover"] else GREEN_D) if now else ("#3e454e" if state["hover"] else "#343a42")
                draw_round(cv, 0, 0, w, h, h // 2, fill, bg=self.bg, tags=(tag,))
                cv.create_text(w // 2, h // 2, text=text, font=f, fill="white" if now else TEXT, tags=(tag,))
            sh = Shape(cv, "%s_%d" % (tag, i), w, h, draw)

            def hover(on, sh=sh, state=state):
                if state["hover"] != on:
                    state["hover"] = on
                    cv.after_idle(lambda: cv.winfo_exists() and sh.redraw())
            clickable(cv, sh.tag, lambda v=value: app.set_option(p.id, o, v), hover)
            shapes.append(sh)
        return name, shapes, None, note

    # what changes
    def show_choices(self):
        for name, shapes, field, note in self.options:
            for x in [name] + ([note] if note else []) + (shapes if field is None else []):
                x.show(self.on)
            if field is not None:
                self.cv.itemconfigure(shapes, state="normal" if self.on else "hidden")
            else:
                for sh in shapes:
                    sh.redraw()

    def paint(self, on):
        if on == self.on:
            return
        self.on, self.bg = on, CARD_ON if on else CARD
        self.panel.color(self.bg, LINE_ON if on else None)
        for sh in self.pills + [self.switch]:
            sh.redraw()
        self.show_choices()
        if self.options:                            # they show while the patch is on
            self.page.arrange()

    def set_open(self, on):
        if on == self.open:
            return
        self.open = on
        if on and self.extra_texts is None:
            self.extra_texts = [Text(self.cv, *x) for x in self.extra]
        for x in self.extra_texts or []:
            x.show(on)
        self.tech.show(on)
        self.more.set(self.app.t("less") + "  ▴" if on else self.app.t("more") + "  ▾")
        self.page.arrange()

    def place(self, x0, y0, width):
        x, y, w = x0 + dp(18), y0 + dp(14), width - 2 * dp(18)
        self.switch.place(x + w - dp(44), y + dp(2))
        w -= dp(44) + dp(16)                        # the texts, left of the switch
        row = max([self.name.line + 2 * Text.PAD] + [sh.height + dp(2) for sh in self.pills])
        self.name.place(x, y, 10000)
        at = x + self.name.width + 2 * Text.PAD
        for sh in self.pills:
            sh.place(at + dp(10), y + dp(2) + (row - dp(2) - sh.height) // 2)
            at += dp(10) + sh.width
        y += row
        wrap = max(dp(120), w - 4)
        for t in self.texts:
            y += t.top
            y += t.place(x, y, wrap) + t.bottom
        for name, shapes, field, note in self.options if self.on else []:
            h = field.winfo_reqheight() + 2 * dp(2) if field else shapes[0].height
            row = max(h, name.line + 2 * Text.PAD)
            y += dp(8)
            name.place(x, y + (row - name.line - 2 * Text.PAD) // 2, 10000)
            at = x + name.width + 2 * Text.PAD + dp(10)
            if field:
                self.cv.coords(shapes, at, y + (row - h) // 2)
                self.cv.itemconfigure(shapes, height=h)
            else:
                for sh in shapes:
                    sh.place(at, y + (row - h) // 2)
                    at += sh.width + dp(6)
            y += row
            if note:
                y += note.place(x, y, wrap)
        for t in self.extra_texts if self.open else []:
            y += t.top
            y += t.place(x, y, wrap) + t.bottom
        y += dp(8)
        h = self.more.place(x, y, 10000)
        self.tech.place(x + self.more.width + 2 * Text.PAD + dp(18), y, 10000)
        y += h + dp(14)
        self.panel.place(x0, y0, width, y - y0)
        return y - y0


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
        self.filling = None                         # pending after() call
        self.ready = False                          # the window is visible: hidden pages may be built
        self.expanded = set()
        self.log_lines = []
        self.settings = engine.load_settings()
        self.lang = self.settings.get("lang", "en")
        self.tab = self.settings.get("tab", "base")
        self.name = engine.clean_name(str(self.settings.get("name") or ""))         # "": engine.DEFAULT_NAME
        self.paths = dict(self.settings.get("paths") or {})
        old = self.settings.get("install")
        if old and "game" not in self.paths:
            self.paths["game"] = old
        self.install_on = tk.BooleanVar(value=self.settings.get("install_on", True))
        self.panel = None                           # Help, Game folders...: (key, frame, function that opens it, one that leaves it)
        self.log_open = bool(self.settings.get("log_open", False))
        self.asked = False                          # the user pressed Update
        self.optvars = {}                           # (patch id, option id) -> StringVar of a text option
        engine.finish_update()
        self.load_patches(self.settings)
        self.sig = self.signature()
        self.images = {}
        self.holding = False

        root.configure(bg=BG)
        root.attributes("-alpha", 0.0)              # shown only once the first layout is complete
        self.chrome = Chrome(root, main=True, minsize=(900, 620))
        calm(root)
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
        root.bind("<Escape>", lambda e: self.panel and self.panel[3]())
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
            return hold_paint([self.root], fn, *args)
        finally:
            self.holding = False

    # ---------- texts ----------
    def t(self, key, *args):
        s = (engine.LAYOUT.texts.get(key) or engine.step_code().texts.get(key) or S.get(key) or
             (key, key))[1 if self.lang == "pt" else 0]
        try:
            return s % args if args else s
        except (TypeError, ValueError):             # a text that came with the patches and does not fit its values
            return " ".join([s] + [str(a) for a in args])

    def has(self, key):
        return key in engine.LAYOUT.texts or key in engine.step_code().texts or key in S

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
        RoundButton(head, self.t("update"), self.ask_update, "ghost", icon=ICONS["update"]).pack(side="right", padx=(0, dp(6)))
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

        self.logpane = tk.Frame(self.view, bg=BG, height=dp(190))
        self.logpane.pack_propagate(False)
        self.view.bind("<Configure>", lambda e, w=self.logpane: w.configure(height=min(dp(190), e.height * 21 // 100)))
        self.divider(self.logpane)
        self.logbox = TextArea(self.logpane, font=("Consolas", 9), fg="#b9c0b5", padx=dp(24), pady=dp(8))
        self.logbox.pack(fill="both", expand=True)
        self.logbox.write("".join(x + "\n" for x in self.log_lines) or self.t("log_empty"))

        body = self.body = tk.Frame(self.view, bg=BG)
        body.pack(fill="both", expand=True)
        self.place_log()
        side = tk.Frame(body, bg=BG, width=dp(210))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.divider(body, "left")
        self.sidebar = tk.Frame(side, bg=BG)
        self.sidebar.pack(fill="x", padx=dp(12), pady=dp(14))
        foot = tk.Frame(side, bg=BG)
        foot.pack(side="bottom", fill="x", padx=dp(12), pady=dp(12))
        self.paths_item = SideItem(foot, ICONS["folder"], self.t("paths"), self.show_paths, small=True)
        self.paths_item.pack(fill="x")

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
        right = tk.Frame(row, bg=PANEL)
        right.pack(side="right", anchor="n")
        buttons = tk.Frame(right, bg=PANEL)
        buttons.pack(anchor="e")
        self.build_btn = RoundButton(buttons, self.t("cancel" if self.busy else "build"), self.start_build, "primary",
                                     size=12, padx=26, pady=11, icon=ICONS["build"])
        self.build_btn.pack(side="right")
        self.log_btn = RoundButton(buttons, self.t("log"), self.toggle_log, "ghost", icon=ICONS["log"])
        self.log_btn.pack(side="right", padx=(0, dp(8)))
        self.name_row = tk.Frame(right, bg=PANEL)
        self.name_row.pack(anchor="e", pady=(dp(6), 0))
        self.fill_name()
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
            "status", "prog", "install_check", "body", "logpane", "logbox", "log_btn", "name_row", "paths_item")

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
        other = "en" if self.lang == "pt" else "pt"
        view = self.views[other]["view"] if other in self.views else None
        if view is not None and getattr(view, "aside", False):          # the window changed size since: lay it out first
            in_one_go(self.root, change=lambda: self._toggle_lang(other))
        elif view is not None and self.tab in self.views[other]["pages"]:
            self._toggle_lang(other)
        else:
            self.still(self._toggle_lang, other)

    def _toggle_lang(self, lang):
        at = self.pages[self.tab].canvas.yview()[0] if self.tab in self.pages else 0
        panel = self.panel
        self.drop_panel()
        status, glyph = (self.status.cget("text"), self.status.cget("fg")), self.chrome.maxbtn.cget("text")
        self.use_view(lang)
        if getattr(self.view, "aside", False):
            self.view.aside = False
            self.view.place(x=0, relwidth=1, relheight=1, width="", height="")
            self.view.tkraise()
            self.root.update()
        self.chrome.maxbtn.configure(text=glyph)         # what changed while these contents were hidden
        self.install_check.draw()
        for pid, cd in self.cards.items():
            cd.set_open(pid in self.expanded)
            cd.show_choices()
        self.set_status(*(status if self.busy else ("", MUTED)))
        self.build_btn.set(self.t("cancel" if self.busy else "build"), "danger" if self.busy else "primary")
        self.refresh_state()
        if self.tabs():
            self._set_tab(self.tab)
            self.pages[self.tab].canvas.yview_moveto(at)
        if self.progress:
            self.draw_prog(*self.progress)
        self.fill_name()
        self.place_log()
        if panel:
            panel[2]()
        self.root.update_idletasks()
        self.logbox.canvas.see("end")
        self.view.tkraise()

    # ---------- categories and cards ----------
    def tabs(self):
        return engine.LAYOUT.tab_order(p.tab for p in self.pats)

    def fill_tabs(self):
        tabs = self.tabs()
        if tabs and self.tab not in tabs:
            self.tab = tabs[0]
        if list(self.tabitems) != tabs:
            for w in self.sidebar.winfo_children():
                w.destroy()
            self.tabitems = {}
            for tab in tabs:
                icon = engine.LAYOUT.icons.get(tab) or ICONS.get(tab, ICONS["info"])
                it = SideItem(self.sidebar, icon, "", lambda x=tab: self.set_tab(x))
                it.pack(fill="x", pady=1)
                self.tabitems[tab] = it
        for tab, it in self.tabitems.items():
            ids = [p.id for p in self.pats if p.tab == tab]
            label = self.t("tab_" + tab) if self.has("tab_" + tab) else tab
            it.set("%s   %d/%d" % (label, sum(i in self.on for i in ids), len(ids)), tab == self.tab and not self.panel)
        self.paths_item.set(self.t("paths"), bool(self.panel) and self.panel[0] == "paths")
        self.tabnote.configure(text=self.t("paths_note") if self.panel[0] == "paths" else "") if self.panel else self.tabnote.configure(text=self.t("note_" + self.tab) if self.has("note_" + self.tab) else "")

    def set_tab(self, tab):
        self.drop_panel()
        if tab == self.tab:
            self.fill_tabs()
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
            page.arrange(size[0] - dp(10) - 2 * dp(2))

    def size_pages(self, e=None):
        """The window changed size: the page in front follows. The others, and the other language, are put aside (Windows works
        on whatever lies under the page) and follow when they come to the front."""
        for tab, page in self.pages.items():
            if tab != self.tab and getattr(page, "placed", None):
                page.placed = None
                page.place(x=-9000)
        for lang, v in self.views.items():
            if lang != self.lang and not getattr(v["view"], "aside", False):
                v["view"].aside = True
                v["view"].place(x=-9000, relwidth=0, relheight=0, width=self.view.winfo_width(), height=self.view.winfo_height())
        if self.tab in self.pages:
            self.place_page(self.pages[self.tab])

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
        uses = p.uses
        if uses:
            out.append(self.t("uses_folders", ", ".join(self.t("optional_mark", self.folder_label(k)) if u["optional"] else
                                                         self.folder_label(k) for k, u in uses.items())))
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
        page = self.pages[tab] = CardPage(self.deck)
        if tab != self.tab:
            page.lower()
        if engine.find_source() is None:
            box = RoundBox(page.canvas, "#2a2418", "#5a4a26", 14, (18, 14))
            page.add_widget(box, dp(14), dp(8), dp(6))
            b = box.inner
            RoundButton(b, self.t("choose_game"), lambda: self.pick("game", "folder"), "primary",
                        icon=ICONS["folder"]).pack(side="right", padx=(dp(12), 0))
            txt = tk.Frame(b, bg=b["bg"])
            txt.pack(side="left", fill="x", expand=True)
            self.line(txt, self.t("start_title"), AMBER, 11, True)
            self.line(txt, self.t("start_body"), TEXT, 10, pady=(dp(2), 0))
        groups = engine.sections(self.pats, tab)
        for group, pats in groups:
            if len(groups) > 1:
                name = engine.LAYOUT.group_name(tab, group)[1 if self.lang == "pt" else 0]
                page.add(Text(page.canvas, name, TEXT, 11, True), dp(18), dp(14), dp(2))
            for p in pats:
                card = self.cards[p.id] = Card(page, self, p)
                card.paint(p.id in self.on)
                card.set_open(p.id in self.expanded)
                page.add(card, dp(14), dp(5), dp(5))
        self.place_page(page)
        if self.panel and self.panel[1].master is self.deck:
            self.panel[1].tkraise()

    def set_option(self, pid, o, value):
        if self.busy or not o.valid(value):
            return
        self.options.setdefault(pid, {})[o.id] = value
        if o.type == "text" and not self.built:     # while typing
            self.settings.update(self.state())
            return
        self.built = False
        if pid in self.cards:
            self.cards[pid].show_choices()
        self.refresh_state()

    def expand(self, pid):
        self.expanded ^= {pid}
        self.cards[pid].set_open(pid in self.expanded)

    # ---------- technical details ----------
    def show_details(self, pid):
        p = self.by.get(pid)
        if not p:
            return
        self.open_panel("details", lambda w: self.fill_details(w, self.by.get(pid) or p), lambda: self.show_details(pid))

    def fill_details(self, w, p):
        sc = Scroll(w)
        sc.pack(fill="both", expand=True)
        box = tk.Frame(sc.inner, bg=BG)
        box.pack(fill="both", expand=True, padx=dp(16), pady=(dp(6), dp(20)))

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

    def load_patches(self, saved):
        """Read the patches folder; saved (settings.json, or the state of this window) says what is on and what was seen.
        waiting: ids that are on but not here now (no download yet, or a newer program is needed): kept for later."""
        self.pats, self.errs = engine.scan()
        self.by = {p.id: p for p in self.pats}
        on, known, self.options = engine.restore(saved, self.pats)
        self.waiting = {i for i in on or [] if i not in self.by}
        self.on = self.defaults() if on is None else engine.closure(self.pats, set(on) - self.waiting)
        self.on = engine.drop_unmet(self.pats, self.on, self.folder_ok)[0]   # saved patches whose folders are gone
        self.known = set(known if known is not None else self.by)
        self.add_new_defaults(self.pats)
        self.on = engine.resolve_conflicts(self.pats, self.on)[0]   # saved pairs that cannot go together
        self.optvars.clear()

    def state(self):
        """What settings.json keeps about the patches."""
        return dict(on=sorted(self.on | self.waiting), known=sorted(self.known), options=self.options)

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
        self.set_on({i for i in self.defaults() if self.by[i].status in engine.LAYOUT.tested})

    def preset_none(self):
        self.set_on(set())

    def set_on(self, on):
        if not self.busy:
            self.on, self.waiting = set(on), set()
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
        for pid, card in self.cards.items():
            card.paint(pid in self.on)
        self.fill_tabs()
        self.draw_steps()
        n = len(self.on)
        self.count.configure(text=self.t("count", n) if n > 1 else self.t("count1" if n else "count0"))
        if not self.busy:
            errs = self.problems()
            newer = engine.NEED_APP or max(engine.HELD.values(), key=engine._vtuple, default="")
            if not self.pats:
                self.set_status(self.t("no_patches"), AMBER)
            elif note:
                self.set_status(note, TEXT)
            elif errs:
                self.set_status("⚠  " + errs[0] + ("  (+%d)" % (len(errs) - 1) if len(errs) > 1 else ""), AMBER)
            elif newer and not self.built:
                self.set_status(self.t("need_app", newer), AMBER)
            elif not self.on:
                self.set_status(self.t("pick_one"), MUTED)
            elif not self.built:
                self.set_status(self.t("ready" if engine.resigner() else "ready_unsigned"), GREEN)
            self.build_btn.set(self.t("build"), "primary" if self.on and not errs else "off")
        self.settings.update(self.state())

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
        bar = tk.Frame(win, bg=BG)                  # as the main window: one surface, no bar of its own
        bar.pack(fill="x")
        ch.controls(bar, BG, win.destroy).pack(side="right", anchor="n")
        name = self.label(bar, title, TEXT, 15, True)
        name.pack(side="left", padx=dp(24), pady=(dp(16), 0))
        ch.draggable(bar, name)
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

    # Help, Game folders and the like open in place of the cards; a category, Back or Esc leads back.
    def open_panel(self, key, fill, again, leave=None, back=True):
        """fill(frame) puts the contents in; again() opens it anew (other language); leave(): where Back leads."""
        leave = leave or self.close_panel

        def make():
            self.drop_panel()
            w = tk.Frame(self.deck, bg=BG)
            self.panel = (key, w, again, leave)
            if back:
                bar = tk.Frame(w, bg=BG)
                bar.pack(fill="x", padx=dp(6), pady=(0, dp(4)))
                RoundButton(bar, self.t("back"), leave, "ghost", icon=ICONS["back"]).pack(side="left")
                self.tabnote.pack_forget()          # Back takes its place
                self.deck.pack_configure(pady=(dp(8), 0))
            fill(w)
            w.place(x=0, y=0, relwidth=1, relheight=1)
            self.fill_tabs()
        self.still(make)

    def drop_panel(self):
        if self.panel:
            self.panel[1].destroy()
            self.panel = None
            if not self.tabnote.winfo_manager():
                self.deck.pack_configure(pady=0)
                self.tabnote.pack(fill="x", padx=dp(24), pady=(dp(14), dp(4)), before=self.deck)

    def close_panel(self):
        self.drop_panel()
        self.fill_tabs()

    def show_help(self):
        if self.panel and self.panel[0] == "help":
            return self.close_panel()
        self.open_panel("help", self.fill_help, self.show_help)

    def fill_help(self, w):
        page = CardPage(w)
        page.pack(fill="both", expand=True)
        for para in self.t("help_text").strip().split("\n\n"):
            first, _, rest = para.partition("\n")
            out = ""                                # its line breaks are only for the source file, but for numbered lines
            for ln in rest.split("\n"):
                out += ("\n" if out and ln[:2].rstrip(".").isdigit() else " " if out else "") + ln
            page.add(Note(page, first, out) if rest else Note(page, "", para), dp(14), dp(5), dp(5))
        row = tk.Frame(page.canvas, bg=BG)
        doc = "TUTORIAL.pt-BR.md" if self.lang == "pt" else "TUTORIAL.md"
        RoundButton(row, self.t("tutorial_link"), lambda: webbrowser.open(REPO_URL + "/blob/main/docs/" + doc),
                    "secondary", icon=ICONS["link"]).pack(side="left")
        page.add_widget(row, dp(14), dp(8), dp(6))

    # ---------- the log, between the cards and the build button ----------
    def add_log(self, text, clear=False):
        fresh = clear or not self.log_lines
        self.log_lines = [text] if clear else self.log_lines + [text]
        for box in [self.logbox] + [v["logbox"] for lang, v in self.views.items() if lang != self.lang]:
            box.write(text + "\n", clear=fresh)

    def place_log(self):
        self.log_btn.set(self.t("log") + ("  ▾" if self.log_open else "  ▴"))
        if self.log_open:
            self.logpane.pack(side="bottom", fill="x", before=self.body)
        else:
            self.logpane.pack_forget()

    def toggle_log(self):
        if self.chrome.changing:
            return
        self.log_open = not self.log_open
        self.settings["log_open"] = self.log_open
        self.chrome.changing = True
        try:
            in_one_go(self.root, change=self.place_log)
        finally:
            self.chrome.changing = False
        self.logbox.canvas.see("end")

    def open_log(self):
        if not self.log_open:
            self.toggle_log()
            if not self.log_open:                   # the window is being resized
                self.root.after(200, self.open_log)

    # ---------- the build's name ----------
    def fill_name(self, edit=False):
        """The name the next build gets, a pencil to change it, and its folder."""
        row = self.name_row
        for w in row.winfo_children():
            w.destroy()
        tk.Frame(row, bg=PANEL, width=1, height=dp(30)).pack(side="left")
        hint = lambda key: (lambda: [(self.t(key), "m")])
        if not edit:
            Info(row, hint("open_out"), self.open_out, icon="folder", plain="[…]").pack(side="left", padx=(0, dp(12)))
            Info(row, hint("name_edit"), lambda: self.fill_name(True), icon="edit", plain="✎").pack(side="right", padx=(dp(8), dp(4)))
            name = self.label(row, engine.free_name(self.name or engine.DEFAULT_NAME), TEXT, 10)
            name.configure(cursor="hand2")
            name.bind("<Button-1>", lambda e: self.fill_name(True))
            name.pack(side="right")
            return
        var = tk.StringVar(value=self.name or engine.DEFAULT_NAME)

        def use(e=None):
            name = engine.clean_name(var.get())
            self.name = "" if name == engine.DEFAULT_NAME else name
            self.store()
            self.fill_name()
            return "break"

        def leave(e=None):
            self.fill_name()
            return "break"
        Info(row, hint("name_ok"), use, icon="check", plain="✓", color=GREEN).pack(side="right", padx=(dp(8), dp(4)))
        field = self.entry(row, var, 24)
        field.configure(font=font(10))
        field.pack(side="right", ipady=dp(2))
        field.bind("<Return>", use)
        field.bind("<Escape>", leave)
        field.select_range(0, "end")
        field.icursor("end")
        field.focus_set()

    def open_out(self):
        """The last build's folder (EBOOT + patches.txt) if there is one, else EBOOTs."""
        os.makedirs(engine.OUTDIR, exist_ok=True)
        os.startfile(self.last_build if self.last_build and os.path.isdir(self.last_build) else engine.OUTDIR)

    # ---------- the user's folders and tools ----------
    def options_changed(self):
        self.store()
        self.refresh_state()

    def store(self):
        self.settings.update(paths=self.paths, install_on=self.install_on.get(), name=self.name)
        save_settings(self.settings)
        engine.apply_paths()

    def path_state(self, key):
        """(colour, text) under a path field."""
        v = self.paths.get(key)
        if not v:
            if key in dict(PATHS[:1] + PATHS[3:5]) or "none_" + key in engine.LAYOUT.texts:
                return MUTED, self.t("none_" + key)
            users = engine.folder_users(self.pats, key)
            need = sum(not u["optional"] for _, u in users)
            return MUTED, self.t("none_needed", need) if need else self.t("none_optional" if users else "none_unused")
        if key == "game":
            usr = engine.game_usrdir(v)
            return (GREEN, "✓  " + usr) if usr else (RED, self.t("bad_game"))
        if key in ("resigner", "eboot"):
            fault = "" if os.path.isfile(os.path.join(v, "scetool.exe") if key == "resigner" else v) else "file"
        else:
            fault = engine.folder_fault(key, v)
        return (GREEN, "✓") if not fault else (RED, self.t("bad_file") if fault == "file" else self.t("bad_ps2", fault))

    def path_fields(self):
        """[(key, "folder" or the file names to look for)]: PATHS, the folders of layout.json, and any other a patch
        asks for."""
        own = [k for k, _ in PATHS]
        more = [(k, f["kind"] if f["kind"] == "folder" else " ".join(f["files"]) or "*.*")
                for k, f in engine.LAYOUT.folders.items() if k not in own]
        asked = {k for p in self.pats for k in p.folder_needs} - set(own) - set(engine.LAYOUT.folders)
        return PATHS + more + [(k, "folder") for k in sorted(asked)]

    def folder_facts(self, key):
        """Rows for the info button of a folder: which patches use it and what they read there. All of it comes with the
        patches (STEP_FILES in gamesteps.py, "files" in a patch's JSON)."""
        rows, users = [], engine.folder_users(self.pats, key)
        for optional, title in ((False, "info_needed"), (True, "info_optional")):
            mine = [(p, u) for p, u in users if u["optional"] == optional]
            if mine:
                rows.append((self.t(title), "h"))
            for p, u in mine:
                rows.append((self.pname(p.id) + (self.t("info_on") if p.id in self.on else ""), "b"))
                if u["files"]:
                    rows.append((self.t("info_reads", ", ".join(u["files"])), "m"))
                rows += [(w[1 if self.lang == "pt" else 0], "m") for w in u["why"]]
        return rows or [(self.t("info_unused"), "m")]

    def eboot_facts(self):
        """Rows for the info button of the original EBOOT: the hashes it must have, and those of the user's file."""
        def table(f):
            return [("%-9s%s" % (n, v), "c") for n, v in
                    ((self.t("size"), "%d bytes" % f["size"]), ("CRC32", f["crc32"]), ("MD5", f["md5"]), ("SHA-1", f["sha1"]),
                     ("SHA-256", f["sha256"]))]
        rows = []
        for name, f in engine.ORIGINAL_FILES.items():
            rows += [(self.t("info_original", name), "h")] + table(f)
        path = engine.find_source()
        if not path:
            return rows + [(self.t("info_no_file"), "bad")]
        try:
            f = engine.file_facts(path)
        except OSError as e:
            return rows + [(str(e), "bad")]
        same = [n for n, o in engine.ORIGINAL_FILES.items() if o["sha256"] == f["sha256"]]
        rows += [(self.t("info_yours", path), "h")] + table(f)
        if same:
            rows.append((self.t("info_same", same[0]), "ok"))
        else:
            rows.append((self.t("info_inside"), "ok") if engine.is_original(path) else (self.t("info_other"), "bad"))
        return rows

    def show_facts(self, title, facts):
        def fill(w):
            rows = facts()
            bar = w.winfo_children()[0]

            def copy():
                self.root.clipboard_clear()
                self.root.clipboard_append("\n".join(t for t, _ in rows))
                b.set(self.t("copied"))
            b = RoundButton(bar, self.t("copy"), copy)
            b.pack(side="right", padx=dp(16))
            box = TextArea(w, padx=dp(16), pady=dp(6))
            box.pack(fill="both", expand=True)
            for style, (color, size, bold) in Info.STYLE.items():
                box.canvas.tag_configure(style, foreground=color, font=("Consolas", size + 1) if style == "c" else
                                         font(size + 1, "bold" if bold else "normal"), spacing1=dp(8) if style in "hb" else dp(2))
            box.write(title() + "\n", "title", clear=True)
            box.canvas.tag_configure("title", foreground=TEXT, font=font(15, "bold"))
            for text, style in rows:
                box.write(text + "\n", style)
            box.canvas.yview_moveto(0)
        self.open_panel("facts", fill, lambda: self.show_facts(title, facts), self.show_paths)

    def pick(self, key, kind):
        start = self.paths.get(key) or engine.APPDIR
        if not os.path.isdir(start):
            start = os.path.dirname(start) or engine.APPDIR
        parent = self.root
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
        if self.panel and self.panel[0] == "paths":
            return

        def fill(w):
            sc = Scroll(w)
            sc.pack(fill="both", expand=True)
            self.paths_box = tk.Frame(sc.inner, bg=BG)
            self.paths_box.pack(fill="both", expand=True, padx=dp(14), pady=(dp(3), dp(12)))
            self.fill_paths()
        self.open_panel("paths", fill, self.show_paths, back=False)

    def fill_paths(self):
        if not self.panel or self.panel[0] != "paths":
            return
        for child in self.paths_box.winfo_children():
            child.destroy()
        box = self.paths_box
        for key, kind in self.path_fields():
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
            top = tk.Frame(txt, bg=CARD)
            top.pack(fill="x")
            self.label(top, self.t("p_" + key), TEXT, 11, True).pack(side="left")
            facts = self.eboot_facts if key == "eboot" else (lambda k=key: self.folder_facts(k)) \
                if key not in ("game", "resigner") else None
            if facts:
                Info(top, facts, lambda f=facts, k=key: self.show_facts(lambda: self.t("p_" + k), f), self.t("info_click")).pack(
                    side="left", padx=(dp(8), 0))
            if shown:
                self.line(txt, shown, MUTED, 9)
            color, text = self.path_state(key)
            self.line(txt, text, color, 9, pady=(dp(2), 0))

    # ---------- startup: patches from GitHub, then check the user's EBOOT ----------
    def ask_update(self):
        if not self.busy:
            self.asked = True
            self.offered.clear()                    # a new program is offered again, also after "Later"
            self.start_update()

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
        w = self.dialog(self.t("app_title"), 560, 270)
        box = tk.Frame(w, bg=BG)
        box.pack(fill="both", expand=True, padx=dp(24), pady=(dp(12), dp(20)))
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
        for d, ext in ((engine.PATCHDIR, ".json"), (engine.SCRIPTS, ".py"), (os.path.join(engine.PATCHDIR, "steps"), ".py")):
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
        self.load_patches(self.state())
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
        name = self.name or engine.DEFAULT_NAME
        game = self.paths.get("game")
        install = game if self.install_on.get() and game else None
        if install and not engine.game_usrdir(install):
            self.set_status(self.t("bad_game"), RED)
            return
        self.store()
        self.busy, self.cancel, self.built = True, False, False
        self.build_btn.set(self.t("cancel"), "danger")
        self.add_log("%s: %d patches, source %s" % (engine.free_name(name), len(self.on), engine.find_source()), clear=True)
        on, pats = set(self.on), list(self.pats)
        options = dict(noupdate=engine.UPDATE_BLOCK in on if engine.UPDATE_BLOCK in self.by else None, game=game,
                       steps={k for i in on for k in self.by[i].steps}, paths=dict(self.paths), patches=on,
                       choices=json.loads(json.dumps(self.options)))
        threading.Thread(target=self.worker, args=(name, on, pats, install, options), daemon=True).start()

    def worker(self, name, on, pats, install, options):
        t0 = time.time()
        try:
            elf = engine.build(pats, on, log=lambda s: self.q.put(("log", s)),
                               progress=lambda i, n, s: self.q.put(("prog", i, n, s)), cancel=lambda: self.cancel,
                               options=options["choices"])
            self.q.put(("prog", 1, 1, "resigner" if engine.resigner() else "EBOOT.ELF"))
            binary = engine.sign(elf, log=lambda s: self.q.put(("log", s)))
            real, pe, pb = engine.save(name, elf, binary, pats, on, install, log=lambda s: self.q.put(("log", s)),
                                       options=options["choices"])
            notes = self.game_folder_steps(options)
            data = sorted({d for p in pats if p.id in on for d in p.data})
            self.q.put(("done", real, pb, time.time() - t0, install, data, binary is not None, notes))
        except Exception as e:
            self.q.put(("fail", str(e) if isinstance(e, RuntimeError) else traceback.format_exc()))
            engine.log_error(traceback.format_exc())

    def game_folder_steps(self, o):
        """After the EBOOT: the update block and the files in the game folder. Returns (key, args) notes."""
        notes = []
        usr = engine.game_usrdir(o["game"]) if o["game"] else None
        log = lambda s: self.q.put(("log", s))
        if usr and o["noupdate"] is not None and engine.set_updates_blocked(usr, o["noupdate"], log):
            notes.append(("blocked_done" if o["noupdate"] else "unblocked_done", ()))
        if o["steps"]:
            if not usr:
                notes.append(("steps_skipped", ()))
            else:
                self.q.put(("prog", 1, 1, "mods"))
                notes += engine.run_steps(o["steps"], usr, o["paths"], "", log, o["patches"],
                                          lambda i, n, text: self.q.put(("prog", i, n, text)), lambda: self.cancel,
                                          o["choices"])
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
                    self.add_log(m[1])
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
                    self.add_log("done: " + pb)
                    self.last_build = os.path.dirname(pb)
                    self.fill_name()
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
                    self.add_log("patches: " + msg)
                    asked, self.asked = self.asked, False
                    if changed or engine.DAMAGED:
                        self.rescan()
                        new = [self.pname(i) for i in changed if i in self.by][:4]
                        self.refresh_state(self.t("updated", ", ".join(new)) if new else "")
                    elif asked and not engine.NEED_APP:
                        self.refresh_state(self.t("not_updated", msg) if msg.startswith(("offline", "update ")) else self.t("up_to_date"))
                    else:
                        self.refresh_state()
                elif m[0] == "fail":
                    self.finish()
                    self.draw_prog(1, RED)
                    self.add_log(m[1].rstrip())
                    self.set_status(self.t("failed", m[1].strip().splitlines()[0][:150]), RED)
                    self.open_log()
        except queue.Empty:
            pass
        self.root.after(60, self.poll)

    def finish(self):
        self.busy = False
        self.build_btn.set(self.t("build"), "primary")

    def close(self):
        self.settings.update(self.state(), name=self.name, paths=self.paths, install_on=self.install_on.get(),
                             geometry=self.chrome.saved_geometry(), lang=self.lang, tab=self.tab)
        save_settings(self.settings)
        self.root.destroy()


def main():
    global SCALE, FONT_SB, ICON_FONT
    if len(sys.argv) > 1 and sys.argv[1] in ("list", "build", "update", "selfupdate", "mods", "steps"):    # command line: SA_Patcher.exe build NAME [ids]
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
