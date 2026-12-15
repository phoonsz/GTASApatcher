"""Fails if the repository holds something that must not be distributed. Run before every commit: python tools/check_repo.py"""
import hashlib, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # the repository
BAD_EXT = (".elf", ".bin", ".self", ".sprx", ".pkg", ".rap", ".edat", ".iso", ".obb", ".img", ".dff", ".txd", ".col",
           ".dat", ".tmb", ".toc", ".ide", ".ipl", ".scm", ".exe", ".dll", ".jpg", ".jpeg", ".png", ".bik", ".pam", ".zip")
BAD_DIRS = ("resigner", "gamefiles", "eboots", "scetool", "mods")
BAD_MAGIC = {b"\x7fELF": "PS3 executable", b"SCE\0": "signed PS3 file", b"VER2": "IMG archive", b"\x89PNG": "picture",
             b"\xff\xd8\xff": "picture", b"MZ": "Windows program", b"PK\x03\x04": "archive"}
MINE = ("eboot.bin", "eboot.elf", "settings.json", "keys", "ldr_curves")


def problems():
    for root, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        ignored = os.path.relpath(root, ROOT).replace("\\", "/")
        if ignored.startswith("app/") or ignored == "app":
            dirs[:] = [d for d in dirs if d not in ("patches", "EBOOTs", "gamefiles", "resigner")]
        for d in dirs:
            if d.lower() in BAD_DIRS:
                yield os.path.join(root, d), "folder that must not be published"
        for n in names:
            p = os.path.join(root, n)
            low = n.lower()
            if ignored == "app" and low in MINE + ("sa_patcher_cli.log",):
                continue                                     # the user's own files, ignored by git
            if low.endswith(BAD_EXT) or low in MINE:
                yield p, "forbidden file type or name"
                continue
            head = open(p, "rb").read(4)
            for magic, what in BAD_MAGIC.items():
                if head.startswith(magic):
                    yield p, what
            text = open(p, "rb").read()
            if n != "check_repo.py" and (b":\\Users\\" in text or b":/Users/" in text):
                yield p, "contains a path of somebody's computer"


if __name__ == "__main__":
    found = list(problems())
    for p, why in found:
        print("%s: %s" % (os.path.relpath(p, ROOT), why))
    print("%d problem(s)" % len(found))
    sys.exit(1 if found else 0)
