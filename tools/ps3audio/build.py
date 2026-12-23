"""PS2 / PC sound files for the PS3 game, made from the owner's own copies. For the patch ps2audio.

  python tools\\ps3audio\\build.py OUTDIR [--kbps 192] [--jobs 8] [--only NAME,NAME] [--ps2 DIR] [--pc DIR] [--ps3 USRDIR]

Writes OUTDIR\\audio\\SFX\\*.osw and OUTDIR\\audio\\STREAMS\\*.osw with their .idx, to be put in USRDIR\\mods. Never
publish them: they are game files. Reads the three games (--ps2, --pc, --ps3), writes only OUTDIR.
Needs MSYS2 gcc in C:\\msys64\\ucrt64\\bin and Windows (its MP3 encoder).

STREAMS (radio, cutscenes, ambience): the PS2 disc's 24000 Hz stereo tracks -> MP3 48000 Hz stereo (adpcm2mp3.c, encoder
  of Windows). The stock PS3 files are 22050 Hz mono at about 50 kbps. All of them, also the 122 radio tracks and one of
  BEATS that this version lost to song licences (silent placeholders; the patch ps2songs lets the radio play them).
  The disc has some cutscenes in another order than the PC and the PS3 and three of MR (ORDER below).
SFX (effects and speech): the samples of the PC game as WAV, the PS2's own before its ADPCM; its table is the one the PS3
  uses (SOUNDINF.DAT: 61993 of 61993 the same). The stock files are MP3, and the game trims those."""
import argparse, concurrent.futures, io, json, os, shutil, struct, subprocess, sys, zipfile

G = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
PS2, PC = os.path.join(G, "games", "ps2", "original", "AUDIO"), os.path.join(G, "games", "pc", "audio")     # --ps2, --pc
OBB = os.path.join(G, "games", "ps3", "original", "PS3_GAME", "USRDIR", "PS3DataMain.obb")     # --ps3
TABLES = [d for d in (os.path.join(G, p, "ghidra", "scripts", "ps2audio") for p in ("", "patches")) if os.path.isdir(d)]
GCC = r"C:\msys64\ucrt64\bin\gcc.exe"
# PS3 track: PS2 track. Found by comparing the loudness curves of all tracks of each pack (0.97 or more; the others have equal numbers).
# The PS3 plays the same recording in 44 and 45, the PS2 another one in 44.
ORDER = {"CUTSCENE": {44: 45, 65: 66, 66: 67, 67: 65, 132: 133, 133: 132, 135: 138, 136: 135, 137: 136, 138: 137},
         "MR": {128: 129, 129: 130, 130: 128}}
SFX = ("FEET", "GENRL", "PAIN_A", "SCRIPT", "SPC_EA", "SPC_FA", "SPC_GA", "SPC_NA", "SPC_PA")
read = lambda *p: open(os.path.join(*p), "rb").read()


def index(path):
    """the .idx of a stored zip: count, then per file: offset of the data, size, name length, name"""
    out = []
    with zipfile.ZipFile(path) as z, open(path, "rb") as f:
        for i in z.infolist():
            if i.filename.endswith("/"):
                continue
            assert i.compress_type == 0
            f.seek(i.header_offset + 26)
            n, x = struct.unpack("<HH", f.read(4))
            name = i.filename.encode()
            out.append(struct.pack("<IIH", i.header_offset + 30 + n + x, i.file_size, len(name)) + name)
    return struct.pack("<I", len(out)) + b"".join(out)


def pack(path, entries):
    """entries: (name, bytes or a file path)"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for name, data in entries:
            if isinstance(data, str):
                data = read(data)
            z.writestr(zipfile.ZipInfo(name, (2015, 1, 1, 0, 0, 0)), data)
    with open(path + ".idx", "wb") as f:
        f.write(index(path))


def stream(name, obb, table, packs, exe, tmp, kbps, out):
    pak = packs.index(name)
    tr = [struct.unpack_from("<B3xII", table, i) for i in range(0, len(table), 12)]
    tr = sorted((o, s) for p, o, s in tr if p == pak)
    stock = zipfile.ZipFile(io.BytesIO(obb.read("audio/STREAMS/%s.osw" % name)))
    names = [i.filename for i in stock.infolist() if not i.filename.endswith("/")]
    todo = [(n, *tr[ORDER.get(name, {}).get(n, n) - 1]) for n in range(1, len(tr) + 1)]
    d = os.path.join(tmp, name)
    os.makedirs(d, exist_ok=True)
    trim = "1" if name in ("AMBIENCE", "BEATS", "CUTSCENE") else "0"
    r = subprocess.run([exe, os.path.join(PS2, "STREAMS", name + ".PAK"), d, str(kbps), trim], text=True,
                       input="".join("%d %d %d\n" % t for t in todo), capture_output=True)
    if r.returncode or len(r.stdout.split("\n")) - 1 != len(todo):
        raise RuntimeError("%s: %s" % (name, r.stderr))
    done = {"Track_%03d.mp3" % t[0] for t in todo}
    pack(os.path.join(out, "audio", "STREAMS", name + ".osw"),
         [(n, os.path.join(d, n) if n in done else stock.read(n)) for n in names])
    shutil.rmtree(d)
    return "%-9s %3d from the PS2, %3d kept" % (name, len(done), len(names) - len(done))


def sfx(name, obb, out):
    bank = read(PC, "CONFIG", "BankLkup.dat")
    pn = SFX.index(name)
    banks = [struct.unpack_from("<II", bank, 12 * k + 4) for k in range(len(bank) // 12) if bank[12 * k] == pn]
    data = read(PC, "SFX", name)
    stock = zipfile.ZipFile(io.BytesIO(obb.read("audio/SFX/%s.osw" % name)))
    have = {i.filename.rsplit(".", 1)[0]: i for i in stock.infolist() if not i.filename.endswith("/")}
    entries, same = [], 0
    for b, (o, size) in enumerate(banks, 1):
        n, = struct.unpack_from("<H", data, o)
        h = [struct.unpack_from("<IiHh", data, o + 4 + 12 * s) for s in range(n)] + [(size,)]
        for s in range(n):
            e = "Bank_%03d/sound_%03d" % (b, s + 1)
            i = have.pop(e)
            pcm = data[o + 4804 + h[s][0]:o + 4804 + h[s + 1][0]]
            pcm = pcm[:len(pcm) & ~1]
            if not i.file_size or not pcm:
                entries.append((i.filename, stock.read(i)))          # an empty sound stays what it was
                continue
            rate = h[s][2]
            w = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack(
                "<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm)) + pcm
            same += i.filename.endswith(".wav") and stock.read(i)[44:44 + len(pcm)] == pcm
            entries.append((e + ".wav", w))
    assert not have, "no PC sound for %s" % sorted(have)[:5]
    pack(os.path.join(out, "audio", "SFX", name + ".osw"), entries)
    return "%-9s %d sounds, %d stock WAVs identical to the PC's" % (name, len(entries), same)


def main():
    global PS2, PC, OBB
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out"), a.add_argument("--kbps", type=int, default=320), a.add_argument("--jobs", type=int, default=6)
    a.add_argument("--only")
    a.add_argument("--ps2", default=os.path.dirname(PS2), help="PS2 game folder (with AUDIO)")
    a.add_argument("--pc", default=os.path.dirname(PC), help="PC game folder (with audio)")
    a.add_argument("--ps3", default=os.path.dirname(OBB), help="PS3 USRDIR folder, original files")
    a = a.parse_args()
    PS2, PC, OBB = os.path.join(a.ps2, "AUDIO"), os.path.join(a.pc, "audio"), os.path.join(a.ps3, "PS3DataMain.obb")
    out = os.path.abspath(a.out)
    if (out + os.sep).lower().startswith(tuple(os.path.abspath(p).lower() + os.sep for p in (a.ps2, a.pc, a.ps3))):
        sys.exit("that is one of the original games")
    tmp = os.path.join(out, "tmp")
    os.makedirs(tmp, exist_ok=True)
    exe = os.path.join(tmp, "adpcm2mp3.exe")
    env = dict(os.environ, PATH=os.path.dirname(GCC) + os.pathsep + os.environ["PATH"])
    subprocess.run([GCC, "-municode", "-O2", "-I", TABLES[0], os.path.join(HERE, "adpcm2mp3.c"), "-o", exe, "-lmfplat", "-lmfreadwrite",
                    "-lmfuuid", "-lole32", "-lm"], check=True, env=env)
    table = read(PS2, "CONFIG", "TRAKLKUP.DAT")
    raw = read(PS2, "CONFIG", "STRMPAKS.DAT")
    packs = [raw[i:i + 16].split(b"\0")[0].decode() for i in range(0, len(raw), 16)]
    want = a.only.split(",") if a.only else list(SFX) + packs
    big = sorted((p for p in packs if p in want), key=lambda p: -os.path.getsize(os.path.join(PS2, "STREAMS", p + ".PAK")))
    for n in SFX:
        if n in want:
            print(sfx(n, zipfile.ZipFile(OBB), out), flush=True)
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for f in concurrent.futures.as_completed(
                [ex.submit(stream, n, zipfile.ZipFile(OBB), table, packs, exe, tmp, a.kbps, out) for n in big]):
            print(f.result(), flush=True)
    shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
