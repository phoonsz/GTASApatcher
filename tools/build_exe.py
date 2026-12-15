"""Builds SA_Patcher.exe from the program's sources (Windows).

    pip install pyinstaller pillow
    python tools/build_exe.py                -> dist/SA_Patcher.exe (in the repository's folder)

Only the program is packed. No signing tool (scetool), no keys, no game files and no gtatool go into the exe: the
program looks for the user's own at run time."""
import argparse, os, subprocess, sys, time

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
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
           "--name", "SA_Patcher", "--distpath", out, "--workpath", work, "--specpath", work, "--icon", icon,
           "--paths", src]
    for unused in ("numpy", "charset_normalizer"):     # pulled in by Pillow's optional imports
        cmd += ["--exclude-module", unused]
    subprocess.run(cmd + [os.path.join(src, "app.pyw")], check=True)
    return target


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--src", default=os.path.join(HERE, "app"))
    p.add_argument("--out", default=os.path.join(HERE, "dist"))
    p.add_argument("--work", default=os.path.join(HERE, "_build"))
    a = p.parse_args()
    print("built", build(a.src, a.out, a.work))
