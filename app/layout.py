"""patches\\layout.json: how the window shows the patches. It comes with the patches, so new tabs, groups, statuses and folders
need no new SA_Patcher.exe. Every part is optional; without the file the window uses its own tabs and the groups' plain names.

  {"format": 1,
   "tabs": [{"id": "gameplay", "en": "Controls", "pt": "Controles", "note_en": "...", "note_pt": "...", "icon": "E7FC",
             "groups": [{"id": "Jetpack", "en": "Jetpack", "pt": "Jetpack"}, ...]}, ...],
   "statuses": [{"id": "tested", "en": "Works", "pt": "Funciona", "colors": ["#20382a", "#86d898"], "tested": true}, ...],
   "folders": [{"id": "xbox", "kind": "folder", "en": "Your Xbox game folder", "pt": "...", "label_en": "your Xbox game folder",
                "label_pt": "...", "none_en": "Not chosen. ...", "none_pt": "...", "files": ["default.xbe"]}, ...]}

tabs      in this order; id = "tab" of the patch JSONs. icon: hexadecimal code of a Segoe MDL2 Assets character
groups    in this order inside the tab; id = "group" of the patch JSONs (upper and lower case count the same)
statuses  id = "status" of the patch JSONs; colors: background, text; tested: counts for "Only tested"
folders   what the user picks in Game folders; id = the key a step (STEP_NEEDS) or a patch ("folders") asks for.
          kind: "folder" (files: what must be in it) or "file" (files: the names to look for). An id the program already
          has (ps2, pc, gtatool) changes its texts and files.
A tab or group that is not listed goes last. An entry this program does not understand is left out, never an error for the user."""
import json, re

TABS = ["base", "image", "world", "gameplay", "performance"]        # the order without the file
LANGS = ("en", "pt")


def _texts(e, prefix=""):
    """(English, Portuguese) of an entry, or None; a missing language falls back to the other."""
    a, b = (e.get(prefix + x) for x in LANGS)
    a, b = (x if isinstance(x, str) and x else None for x in (a, b))
    return (a or b, b or a) if a or b else None


class Layout:
    def __init__(self, m=None):
        self.tabs, self.groups = list(TABS), {}      # groups: (tab, group in lower case) -> (place, (en, pt) or None)
        self.texts, self.icons = {}, {}              # texts: the keys of strings.py -> (en, pt)
        self.colors, self.tested = {}, {"tested", "approved"}
        self.folders = {}                            # id -> {"kind", "files"}
        self.problems = []
        m = m if isinstance(m, dict) else {}
        listed = [t["id"] for t in self._entries(m, "tabs", self._tab)]
        if listed:
            self.tabs = listed + [t for t in TABS if t not in listed]
        self._entries(m, "statuses", self._status)
        self._entries(m, "folders", self._folder)

    def _entries(self, m, key, use):
        out = []
        for e in m.get(key) if isinstance(m.get(key), list) else []:
            try:
                if not isinstance(e["id"], str) or not e["id"]:
                    raise ValueError("no id")
                use(e)
                out.append(e)
            except (KeyError, TypeError, ValueError, AttributeError) as err:
                self.problems.append("layout.json, %s: %r: %s" % (key, e, err))
        return out

    def _text(self, key, pair):
        if pair:
            self.texts[key] = pair

    def _tab(self, e):
        tab = e["id"]
        self._text("tab_" + tab, _texts(e))
        self._text("note_" + tab, _texts(e, "note_"))
        if "icon" in e:
            self.icons[tab] = chr(int(e["icon"], 16))
        for n, g in enumerate(e.get("groups") or []):
            g = {"id": g} if isinstance(g, str) else g
            if isinstance(g, dict) and isinstance(g.get("id"), str):
                self.groups[tab, g["id"].lower()] = (n, _texts(g))
            else:
                self.problems.append("layout.json, tab %s: group %r left out" % (tab, g))

    def _status(self, e):
        self._text("st_" + e["id"], _texts(e))
        if "colors" in e:
            bg, fg = e["colors"]
            if not all(re.fullmatch("#[0-9a-fA-F]{6}", c) for c in (bg, fg)):
                raise ValueError("colors are two #rrggbb")
            self.colors[e["id"]] = (bg, fg)
        (self.tested.add if e.get("tested", e["id"] in self.tested) else self.tested.discard)(e["id"])

    def _folder(self, e):
        kind, files = e.get("kind", "folder"), e.get("files") or []
        if not re.fullmatch(r"[a-z0-9_]+", e["id"]) or kind not in ("folder", "file") or \
                not all(isinstance(f, str) for f in files):
            raise ValueError("wrong id, kind or files")
        self.folders[e["id"]] = {"kind": kind, "files": files}
        self._text("p_" + e["id"], _texts(e))
        self._text("folder_" + e["id"], _texts(e, "label_") or _texts(e))
        self._text("none_" + e["id"], _texts(e, "none_"))

    def place(self, tab, group):
        """Sort key of a patch's tab and group."""
        t = self.tabs.index(tab) if tab in self.tabs else len(self.tabs)
        g = self.groups.get((tab, group.lower()))
        return (t, tab, g[0] if g else len(self.groups) + 1)

    def tab_order(self, tabs):
        return sorted(set(tabs), key=lambda t: (self.tabs.index(t) if t in self.tabs else len(self.tabs), t))

    def group_name(self, tab, group):
        """(English, Portuguese) heading of a group."""
        g = self.groups.get((tab, group.lower()))
        return g[1] if g and g[1] else (group, group)


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return Layout(json.load(f))
    except FileNotFoundError:
        return Layout()
    except (OSError, ValueError) as e:
        out = Layout()
        out.problems.append("layout.json: %s" % e)
        return out
