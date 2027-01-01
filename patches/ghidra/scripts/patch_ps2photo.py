"""The camera's photos for the Gallery of the PS2's menu. Args: IN.ELF OUT.ELF. Runs before patch_ps2tabs.py (same patch).

PS2 (SLUS-20946): a photo taken with L1 held, or by a script that asks for it, is kept: 0x515d00 has the screen written as a
JPEG (JPEG.NM 0x8a1b90: the whole screen, libjpeg's defaults, at most 0x14000 bytes) and opens the pause menu on the gallery.
PS3: Android's "Gallery\\gallery%d.jpg" is left in a function that nothing calls (0x5e5a80), and there is no JPEG code.
 1. 0x345040 (RenderEffects, before the last pass) sees the shot; 0x34504c (after it, before the HUD) puts the command
    rqReadPixels (0x2e) in the drawing queue. Its handler (descriptor 0x7528b8) only skipped its 0x14 bytes; ours lets the
    graphics chip shrink the screen to 640x448 into the 3 MB of the uploads (0x77edf0) and keeps it as YCbCr 4:2:0.
 2. The white flash (0x5e7990) reads our byte: in the frame that is copied it waits for the next one, as on the PS2, where
    the flash comes after the copy.
 3. ps2photo.c has the JPEG writer and reader (tables of JPEG.NM), the texture and the files: PHOTO000.JPG.. in the saved
    data folder of the settings (%sSETTINGS, one for all saves, as the PS2's one folder with GALLERY.DAT), through AutoSave2 /
    AutoLoad2, which open no window of the console. Photos of 1.4.1 (folder NPUB31790GALLERY) are moved there.
 4. The threads that write (0x417a58) and read (0x417bdc) the settings had room for 3 files, and the reader's callback
    (0x417ef0) refuses a folder with more: they get room for 110.
State: 0xa9ea80.., behind that of ps2tabs. The C code is PPC32 (clang)."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib
import patch_ps2tabs as tabs
from patch_ps2tabs import TOC, NOP, BLR, MFLR, MTLR, BR, AUTO, ENTER, LEAVE, addi, asm, hi, lbz, ld, li, link32, lis, lwz, std, stdu, stub

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2photo")
PSTATE, FLASH, FILES = 0xA9EA80, 15, 110
GAME = {"malloc_": 0x653B68, "free_": 0x653B3C, "pad_get": 0x3489E0, "needs_target": 0x34238, "set_target": 0x35318,
        "sprintf_": 0x64B5D0, "mutex_lock": 0x1AEE4, "mutex_unlock": 0x1AF10, "queue_run": 0x56EEC, "queue_wrap": 0x57A70,
        "wait_a_bit": 0x1A6F4, "gcm_label": 0x6368AC, "gcm_flush": 0x634A44, "raster_new": 0x64F70, "texture_new": 0x66438,
        "image_new": 0x56048, "image_wrap": 0x59C08, "image_filter": 0x59DAC, "image_level": 0x65F2A8}
STUBS = tabs.STUBS + [w for n, a in GAME.items() if n not in tabs.GAME for w in stub(n, a)] + [      # both patches' calls: the menu's slot is full
    *stub("gcm_offset", 0x6FD1EC, (), True),
    *stub("save_auto", 0x6FD0CC, [li(7, 0)] + AUTO + [li(5, 0)], True),
    *stub("save_load", 0x6FD16C, [li(7, 0)] + AUTO + [li(5, 0)], True),
    # gcm_room(r3 context, r4 words): the context's own callback makes room, as in 0x631438
    "gcm_room:", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), std(2, 0x28, 1), lwz(9, 0xC, 3), lwz(0, 0, 9), 0x7C0903A6, lwz(2, 4, 9),
    0x4E800421, ld(2, 0x28, 1), ld(0, 0x80, 1), MTLR, addi(1, 1, 0x90), BLR]
SHARED = ("photo_pack", "photo_drop", "photo_waits", "photo_show", "photo_job")


def compiled():
    """ps2photo.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2photo_"), "ps2photo.o")
    env = dict(os.environ, PATH=tabs.TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(tabs.TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Os", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-DPSTATE=%#xu" % PSTATE, "-c",
                    os.path.join(HERE, "ps2photo.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    tabs.checked(o)
    return o


def glue(c):
    g = ["start:", *ENTER, ("bl", 0x36BFDC), NOP, ("bl", c["frame_start"]), *LEAVE, BLR]
    for lab, fn in (("end", "frame_end"), ("read", "read_pixels"), ("stat_cb", "stat"), ("put_cb", "put_file"),
                    ("get_cb", "get_file"), ("names_cb", "names"), ("old_cb", "old_folder")):
        g += [lab + ":", *ENTER, ("bl", c[fn]), *LEAVE, BLR]
    g += ["bind:", 0x80980004, *ENTER, 0x7F03C378, 0x7F24CB78, ("bl", c["settings_bind"]), 0x7C651B78, *LEAVE, 0x80980004, addi(3, 24, 0x40), BLR]     # r24 the get, r25 the result; r3 (0x418a28, where a new folder's names are written), r4 and r5 as the game has them
    return g


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    desc = {n: base + 8 * i for i, n in enumerate(("desc_stat", "desc_put", "desc_get", "desc_names", "desc_old"))}
    stubs, at = asm(base + 40, STUBS)
    blob, c = link32(compiled(), base + 40 + len(stubs), dict(at, **desc))
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + 40 + len(stubs) + len(blob), glue(c))
    table = struct.pack(">10I", lab["stat_cb"], TOC, lab["put_cb"], TOC, lab["get_cb"], TOC, lab["names_cb"], TOC, lab["old_cb"], TOC)
    blob = table + stubs + blob + code
    cavelib.commit(d, base, blob)
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    flash = PSTATE + FLASH
    for va, old, new in ((0x345040, call(0x345040, 0x36BFDC), call(0x345040, lab["start"])),
                         (0x34504C, NOP, call(0x34504C, lab["end"])),
                         (0x5E7990, lis(3, 0xC1), lis(3, hi(flash))), (0x5E7994, lbz(3, 0x26E9, 3), lbz(3, flash, 3)),
                         (0x7528B8, 0x4E9E4, lab["read"]), (0x418A38, 0x80B80650, call(0x418A38, lab["bind"])),
                         *((va + k, li(r, old), li(r, new)) for va in (0x417AD0, 0x417C54)
                           for k, r, old, new in ((0, 5, 3, FILES), (4, 3, 0xA8, FILES * 0x38), (8, 6, 0xA8, FILES * 0x38)))):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == old, hex(va)
        struct.pack_into(">I", d, off, new)
    for n in SHARED:
        cavelib.define("ps2photo." + n, c[n])
    for n in (w[:-1] for w in tabs.STUBS if isinstance(w, str)):
        cavelib.define("ps2tabs." + n, at[n])
    open(dst, "wb").write(d)
    print("ps2photo: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
