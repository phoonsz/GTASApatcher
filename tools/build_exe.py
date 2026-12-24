"""Builds SA_Patcher.exe from the program's sources (Windows).

    pip install pyinstaller pillow
    python tools/build_exe.py                -> dist/SA_Patcher.exe (in the repository's folder)

Only the program is packed. No signing tool (scetool), no keys, no game files and no gtatool go into the exe: the
program looks for the user's own at run time."""
import argparse, ast, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repository


def build(src, out, work):
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    icon = os.path.join(work, "icon.ico")
    subprocess.run([sys.executable, os.path.join(src, "art.py"), icon], check=True)
    target = os.path.join(out, "SA_Patcher.exe")
    if os.path.exists(target):                         # a running copy cannot be overwritten, but can be renamed
        try:
            os.remove(target)
        except OSError:
            old = os.path.join(out, "SA_Patcher_old_%s.exe" % time.strftime("%H%M%S"))
            os.rename(target, old)
            print("SA_Patcher.exe is open: the running copy was renamed to", os.path.basename(old))
    # A one-file exe unpacks everything at every start, so each file left out opens it sooner. Left out: Pillow's
    # optional parts (numpy, AVIF, WebP, fonts, colour profiles), OpenSSL (downloads use Windows' own HTTPS, hashes
    # Python's built-in SHA), Tcl's time zones and clock translations (609 + 127 files the window never reads) and
    # the C runtime DLLs Windows 10/11 already has (Python 3.14 needs Windows 10 anyway).
    excludes = ["numpy", "charset_normalizer", "PIL._avif", "PIL.AvifImagePlugin", "PIL._webp", "PIL.WebPImagePlugin",
                "PIL._imagingft", "PIL._imagingcms", "PIL.ImageCms", "_ssl", "ssl", "_hashlib"]
    # Patches and their game folder steps come from GitHub later and may import any module of steploader.STDLIB, so all of
    # them go in. The program's own copy of the steps is patches/steps (in the maintainer's folder, next to app.pyw).
    text = open(os.path.join(src, "steploader.py"), encoding="utf-8").read()
    promised = ast.literal_eval(re.search(r'^STDLIB = (""".*?""")', text, re.M | re.S)[1]).split()
    paths = [os.path.abspath(p) for p in (src, os.path.join(HERE, "patches", "steps")) if os.path.isdir(p)]
    spec = os.path.join(work, "SA_Patcher.spec")
    with open(spec, "w", encoding="utf-8") as f:
        f.write("""
DROP_DIRS = ("_tcl_data/tzdata/", "_tcl_data/msgs/")
DROP_DLLS = ("api-ms-win-crt-", "api-ms-win-core-", "ucrtbase.dll", "libcrypto", "libssl")

def keep(entry):
    name = entry[0].replace("\\\\", "/")
    return not name.startswith(DROP_DIRS) and not name.lower().startswith(DROP_DLLS)

a = Analysis([%r], pathex=%r, hiddenimports=%r, excludes=%r)
a.datas = [d for d in a.datas if keep(d)]
a.binaries = [b for b in a.binaries if keep(b)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="SA_Patcher", console=False, icon=%r, upx=False)
""" % (os.path.abspath(os.path.join(src, "app.pyw")), paths, promised, excludes, os.path.abspath(icon)))
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", out,
                    "--workpath", work, spec], check=True)
    return target


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--src", default=os.path.join(HERE, "app"))
    p.add_argument("--out", default=os.path.join(HERE, "dist"))
    p.add_argument("--work", default=os.path.join(HERE, "_build"))
    a = p.parse_args()
    print("built", build(a.src, a.out, a.work))
