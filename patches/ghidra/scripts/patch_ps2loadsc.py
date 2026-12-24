"""The PS2's loading screen at the start of the game. Args: IN.ELF OUT.ELF.

PS2 (SLUS-20946) CLoadingScreen, 0x592430..0x5931f0, a thread that draws at every vsync: the title picture with the legal
text (loadsc0) for 6 s, then six other pictures in random order, one after another over 36 s, with 2 s of
cross-fade, the bar and the loading music (event 50, volume follows the fades). Always 36 s, then 2 s to black; here
12 s in all, with three pictures (diechrist, 2026-12-23), and Cross ends it as soon as the loading is over.
PS3: one mobile picture that stands still. The music is there and starts (0x2faea0), but nobody turns its volume up.
 1. State 8 of the start (0x62877c) runs our Init; ps2loadsc.c is the PS2's class.
 2. The places where the loading code drew the stock screen (0x3a51ec, 0x3a5298, 0x3a5794) call ours while it is up, and
    the shutdowns in between (0x3a49b8) do nothing. The title is a texture in texdb/menu (step "loadscreens"), the others
    are the PS3 version's own mobilesc0..6 (1280x960, there already), whole or cut as the stock screen does it (0x3a4e70).
 3. When the save is loaded (0x6289f0) or the new game is ready (0x6287e0): our Shutdown, then InitialisePostLoading
    0x2f9198, which stops the music (PS2 0x580730). The stock game called it before loading the save.
 4. Loading or starting a game from the pause menu, or a mission again: the PS2's line of text on black (0x2430f0).
State: the text buffer 0xa9e9d4 of the stock class, which only 0x3a4b18 writes and nothing reads; that one returns now.
The C code is PPC32 (clang); each game function it calls has a stub with a PPC64 frame."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2loadsc")
TOOLS = r"C:\msys64\ucrt64\bin"
STATE, ACTIVE, ONCE = 0xA9E9D8, 0x2C, 0x50
AUDIO, NOP, BLR, MFLR, MTLR = 0xA5B7B8, 0x60000000, 0x4E800020, 0x7C0802A6, 0x7C0803A6
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
li = lambda t, v: D(14, t, 0, v)
lis = lambda t, v: D(15, t, 0, v)
addi = lambda t, a, v: D(14, t, a, v)
lwz = lambda t, o, a: D(32, t, a, o)
lbz = lambda t, o, a: D(34, t, a, o)
std = lambda t, o, a: D(62, t, a, o)
stdu = lambda t, o, a: D(62, t, a, o | 1)
ld = lambda t, o, a: D(58, t, a, o)
mr = lambda t, a: 31 << 26 | a << 21 | t << 16 | a << 11 | 444 << 1
cmpwi = lambda a, v: D(11, 0, a, v)
hi = lambda v: v + 0x8000 >> 16
BR = {"b": 0x48000000, "bl": 0x48000001, "beq": 0x41820000, "bne": 0x40820000}

GAME = {"seconds": 0x1B288, "sleep_us": 0x1A6F4, "pads": 0x349BB8, "get_pad": 0x3489E0, "rand_": 0x645DFC, "set_dir": 0x33CFD0, "txd_add": 0x60F984,
        "txd_load": 0x6100EC, "txd_ref": 0x610470, "txd_push": 0x610350, "txd_current": 0x610240, "txd_pop": 0x610394,
        "db_get": 0x81B20, "db_register": 0x81D2C, "db_unregister": 0x81E44, "set_texture": 0x600C8C,
        "delete_sprite": 0x60081C, "begin": 0x5D0B0, "default_state": 0x60AE98, "render_state": 0x73D2C,
        "drop_target": 0x35D58, "init_frame": 0x6008F0, "gamma": 0x3AC60, "end": 0x5D078, "show": 0x482770,
        "draw_sprite": 0x601304, "draw_rect": 0x601E94, "audio_hardware": 0x2BAC64, "start_tune": 0x2FAEA0,
        "stock_shutdown": 0x3A49B8, "font_init": 0x5D2F00, "font_flush": 0x5D4880, "font_back": 0x5D6A48,
        "font_wrap": 0x5D6AB8, "font_centre": 0x5D6AC8, "font_orient": 0x5D6D50, "font_justify": 0x5D6D40,
        "font_prop": 0x5D6A38, "font_style": 0x5D6AD8, "font_edge": 0x5D6CF8, "font_drop": 0x5D2EE4,
        "font_dropcolour": 0x5D6C78, "font_colour": 0x5D4F48, "font_alpha": 0x5D6C48, "text_get": 0x54C7E8}


def compiled():
    """ps2loadsc.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2loadsc_"), "ps2loadsc.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Os", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-DSTATE=%#xu" % STATE, "-c",
                    os.path.join(HERE, "ps2loadsc.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    checked(o)
    return o


def checked(o):
    """The code is made for 32 bits but runs in 64-bit mode, where rlwimi with a mask that wraps around also copies the
    low word into the high one. Some clang builds write "address + 0x10" that way: the pointer is broken and the game (and
    RPCS3) dies at its first use. Such output is refused; record it with another clang."""
    shoff, = struct.unpack_from(">I", o, 0x20)
    size, num = struct.unpack_from(">HH", o, 0x2E)
    for i in range(num):
        s = struct.unpack_from(">10I", o, shoff + i * size)
        if s[1] == 1 and s[2] & 4:                       # code
            for (w,) in struct.iter_unpack(">I", o[s[4]:s[4] + (s[5] & ~3)]):
                if w >> 26 == 20 and (w >> 6 & 31) > (w >> 1 & 31):
                    raise RuntimeError("this clang wrote a wrapping rlwimi (%08x), which breaks addresses in 64-bit mode" % w)


def link32(o, base, ext):
    """.text and .rodata* of an ELF32 PPC object placed at base, undefined names from ext: (bytes, {function: address})"""
    shoff, = struct.unpack_from(">I", o, 0x20)
    size, num, strndx = struct.unpack_from(">HHH", o, 0x2E)
    secs = [struct.unpack_from(">10I", o, shoff + i * size) for i in range(num)]
    name = lambda off, t: o[t[4] + off:o.index(b"\0", t[4] + off)].decode()
    place, out = {}, bytearray()
    for i, s in enumerate(secs):
        nm = name(s[0], secs[strndx])
        if nm == ".text" or nm.startswith(".rodata"):
            out += bytes(-(base + len(out)) % max(s[8], 4))
            place[i] = base + len(out)
            out += o[s[4]:s[4] + s[5]]
        assert not (nm.startswith((".data", ".bss", ".sdata", ".sbss", ".got", ".toc")) and s[5]), nm
    tab = [s for s in secs if s[1] == 2][0]
    syms = [struct.unpack_from(">IIIBBH", o, tab[4] + k) for k in range(0, tab[5], 16)]
    for s in secs:
        for k in range(0, s[5] if s[1] == 4 and s[7] in place else 0, 12):
            off, info, more = struct.unpack_from(">IIi", o, s[4] + k)
            sy, kind = syms[info >> 8], info & 255
            to = (place[sy[5]] + sy[1] if sy[5] else ext[name(sy[0], secs[tab[6]])]) + more
            p = place[s[7]] + off
            if kind == 10:
                w, = struct.unpack_from(">I", out, p - base)
                struct.pack_into(">I", out, p - base, w & 0xFC000003 | (to - p) & 0x3FFFFFC)
            else:
                struct.pack_into(">H", out, p - base, {4: to, 5: to >> 16, 6: (to + 0x8000) >> 16}[kind] & 0xFFFF)
    return bytes(out), {name(sy[0], secs[tab[6]]): place[sy[5]] + sy[1] for sy in syms if sy[3] & 15 == 2}


def asm(base, items):
    """items: words, "label:" strings or (branch, target) with a label or an address."""
    lab, va, out = {}, base, []
    for it in items:
        if isinstance(it, str):
            lab[it[:-1]] = va
        else:
            va += 4
    va = base
    for it in items:
        if isinstance(it, str):
            continue
        if isinstance(it, tuple):
            to = lab[it[1]] if isinstance(it[1], str) else it[1]
            off, op = to - va, BR[it[0]]
            assert abs(off) < (0x2000000 if op >> 26 == 18 else 0x8000)
            it = op | off & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC)
        out.append(it)
        va += 4
    return struct.pack(">%dI" % len(out), *out), lab


# a game function called from the C code: same registers (none of them mixes numbers and floats, but the two below)
def stub(name, to, *before):
    return [name + ":", *before, lis(12, hi(to)), addi(12, 12, to), ("b", "call")]


CALL = ["call:", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), 0x7D8903A6, 0x4E800421, NOP, ld(0, 0x80, 1), MTLR, addi(1, 1, 0x90), BLR]


STUBS = CALL + [w for n, a in GAME.items() for w in stub(n, a)] + [
    *stub("font_print", 0x5D66F0, mr(5, 3)), *stub("font_lines", 0x5D6590, mr(5, 3)),     # a float uses up a register
    # service_tune(volume, audio): a float takes a number's register away in the PPC64 calls
    "service_tune:", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), mr(4, 3), ("bl", 0x2F90D8), NOP, ld(0, 0x80, 1), MTLR,
    addi(1, 1, 0x90), BLR,
    # bar_chart(r3 colour, r4 colour that is added, r5 w, r6 h, f1 x, f2 y, f3 percent): 0x602070 as 0x3a4dc0 calls it
    "bar_chart:", stdu(1, -0xB0, 1), MFLR, std(0, 0xA0, 1), std(3, 0x70, 1), std(4, 0x78, 1), li(8, 0), li(9, 0), li(10, 1),
    ("bl", 0x602070), NOP, ld(0, 0xA0, 1), MTLR, addi(1, 1, 0xB0), BLR]

F, SAVE = 0x160, 0x80                                    # the C code is PPC32: it keeps only the low halves of r14..r31
ENTER = [stdu(1, -F, 1), MFLR, std(0, F + 0x10, 1)] + [std(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
LEAVE = [ld(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)] + [ld(0, F + 0x10, 1), MTLR, addi(1, 1, F)]
flag = lambda off: [lis(11, hi(STATE + off)), lbz(11, STATE + off, 11), cmpwi(11, 0)]
DRAWN = {0x3A51EC: stdu(1, -0x80, 1), 0x3A5298: stdu(1, -0x80, 1), 0x3A5794: stdu(1, -0x90, 1)}
STOP = stdu(1, -0x90, 1)


def glue(c):
    g = ["tick:", *ENTER, ("bl", c["tick"]), *LEAVE, BLR]
    for va, first in DRAWN.items():     # 0x3a5794(r3: 0 a game is loaded, 1 a new one) begins, the others go on
        g += ["at_%x:" % va, *flag(ACTIVE), ("bne", "tick"), *flag(ONCE), ("bne", "again" if va == 0x3A5794 else "on"),
              first, ("b", va + 4)]
    g += ["on:", li(3, -1), "again:", *ENTER, ("bl", c["restart"]), *LEAVE, BLR]
    g += ["shutdown:", *flag(ACTIVE), ("bne", "back"), "stock_stop:", STOP, ("b", 0x3A49BC), "back:", BLR,
          # state 8 of the start: r3 = the audio engine. Only the first time, as on the PS2
          "begin:", *flag(ONCE), ("bne", "music"), *ENTER, ("bl", c["init"]), *LEAVE, BLR, "music:", ("b", 0x2FAEA0),
          # InitialisePostLoading: later, when a save is still to be loaded
          "post:", *flag(ACTIVE), ("beq", "go"), lis(11, 0x7E), lbz(11, 0x52C5, 11), cmpwi(11, 0), ("bne", "back"),
          "end:", *ENTER, ("bl", c["finish"]), *LEAVE, lis(3, hi(AUDIO)), addi(3, 3, AUDIO), "go:", ("b", 0x2F9198),
          # the save is loaded
          "loaded:", *flag(ACTIVE), ("bne", "end"), ("b", 0x3A49B8)]
    return g


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    # the C code's stock_shutdown must not run into the hook at its entry: by then "active" is 0
    stubs, at = asm(base, STUBS)
    blob, c = link32(compiled(), base + len(stubs), at)
    blob = stubs + blob
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(blob), glue(c))
    cavelib.commit(d, base, blob + code)

    def put(va, old, kind, to):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == old, hex(va)
        struct.pack_into(">I", d, off, BLR if kind == "blr" else BR[kind] | (to - va) & 0x3FFFFFC)
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    for va, first in DRAWN.items():
        put(va, first, "b", lab["at_%x" % va])
    put(0x3A49B8, STOP, "b", lab["shutdown"])
    put(0x3A4B18, stdu(1, -0x80, 1), "blr", 0)
    put(0x62877C, call(0x62877C, 0x2FAEA0), "bl", lab["begin"])
    put(0x6287E0, call(0x6287E0, 0x2F9198), "bl", lab["post"])
    put(0x6289F0, call(0x6289F0, 0x3A49B8), "bl", lab["loaded"])
    open(dst, "wb").write(d)
    print("ps2loadsc: %d bytes at %#x" % (len(blob) + len(code), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
