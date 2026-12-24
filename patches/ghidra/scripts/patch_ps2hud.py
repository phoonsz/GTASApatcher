"""The PS2's screen display. Args: IN.ELF OUT.ELF.

PS2 (SLUS-20946) CHud 0x2a90b0..0x2b0230: clock, money with zeros ($%08d, -$%07d), bars with a black border of 2
(CSprite2d::DrawBarChart 0x2b0b00), weapon and ammunition, stars, radar ring, height bar, names of places and vehicles.
PS3: the mobile game's widgets: money as $%d, bars without a border, other sizes and places.
ps2hud/ps2hud.c is the PS2's code; notes in ghidra/PS2HUD.md.
 1. CWidgetPlayerInfo::Draw 0x114300 goes to ours (the flags that hide the HUD, the betting mode and the widget's fading stay).
 2. DrawRadar: the widget gets the PS2's place before DrawMap (call at 0x3a0fa0); horizon, height bar and ring are the PS2's
    (0x3a0fd0, back at 0x3a152c, the blips). The hooks of patch_ps2tabs.py (0x3a0ed8, 0x3a0fcc) stay in front of them.
 3. Vehicle name (print at 0x3a1bd4) and place name (0x3a3860): the PS2's size and place; both keep their fading.
The C code is PPC32 (clang)."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2hud")
TOOLS = r"C:\msys64\ucrt64\bin"
NOP, BLR, MFLR, MTLR = 0x60000000, 0x4E800020, 0x7C0802A6, 0x7C0803A6
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
addi = lambda t, a, v: D(14, t, a, v)
std = lambda t, o, a: D(62, t, a, o)
stdu = lambda t, o, a: D(62, t, a, o | 1)
ld = lambda t, o, a: D(58, t, a, o)
mr = lambda t, a: 31 << 26 | a << 21 | t << 16 | a << 11 | 444 << 1
BR = {"b": 0x48000000, "bl": 0x48000001, "beq": 0x41820000, "bne": 0x40820000}

GAME = {"player_ped": 0x361574, "player_vehicle": 0x361354, "player_wanted": 0x3615BC, "weapon_info": 0x627FC8,
        "weapon_skill": 0x431CD4, "in_water": 0x459EE0, "menu_mode": 0x1E2C40, "sprintf_": 0x64B5D0, "stat_modifier": 0x378780,
        "atan2_": 0x62BFA4, "gamma_set": 0x3AC60, "render_state": 0x73D2C, "draw_rect": 0x601E94, "draw_sprite": 0x601304,
        "font_flush": 0x5D4880, "font_back": 0x5D6A48, "font_centre": 0x5D6AC8, "font_rjwrap": 0x5D6AA8, "font_orient": 0x5D6D50,
        "font_prop": 0x5D6A38, "font_style": 0x5D6AD8, "font_edge": 0x5D6CF8, "font_dropcolour": 0x5D6C78,
        "font_colour": 0x5D4F48, "ascii_to_gxt": 0x5D28E0}

def compiled():
    """ps2hud.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2hud_"), "ps2hud.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Os", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-c",
                    os.path.join(HERE, "ps2hud.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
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
            for (w,) in struct.iter_unpack(">I", o[s[4]:s[4] + s[5]]) if nm == ".text" else ():
                # add. subf. neg. addic.: in 64 bits their flags are not those of the 32 bit number
                assert w >> 26 != 13 and not (w >> 26 == 31 and w & 1 and w >> 1 & 511 in (266, 40, 104, 10, 8, 235)), hex(w)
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


# a game function called from the C code: same registers, but for what "before" moves (in the PPC64 calls a float takes a
# number's register away and small structures travel in registers)
def stub(name, to, before=()):
    return [name + ":", stdu(1, -0xB0, 1), MFLR, std(0, 0xA0, 1), *before, ("bl", to), NOP, ld(0, 0xA0, 1), MTLR,
            addi(1, 1, 0xB0), BLR]


STUBS = [w for n, a in GAME.items() for w in stub(n, a)] + [
    *stub("font_print", 0x5D66F0, [mr(5, 3)]), *stub("font_bottom", 0x5D6890, [mr(5, 3)]), *stub("sine", 0x62E2BC, [mr(4, 3)]),
    *stub("draw_quad", 0x601554, [std(4, 0x78, 1)]),                     # the colour is the call's tenth argument
    *stub("weapon_icon", 0x1138F8, [ld(6, 8, 5), ld(5, 0, 5)])]          # the box travels in two registers

F, SAVE = 0x120, 0x80                                    # the C code is PPC32: it keeps only the low halves of r14..r31
ENTER = [stdu(1, -F, 1), MFLR, std(0, F + 0x10, 1)] + [std(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
LEAVE = [ld(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)] + [ld(0, F + 0x10, 1), MTLR, addi(1, 1, F)]


def glue(c):
    return ["info:", *ENTER, ("bl", c["player_info"]), *LEAVE, BLR,
            "place:", *ENTER, ("bl", c["radar_place"]), *LEAVE, ("b", 0x3AB4C0),      # called with bl: DrawMap returns there
            "over:", *ENTER, ("bl", c["radar_over"]), *LEAVE, ("b", 0x3A152C),
            "vehicle:", *ENTER, mr(3, 5), ("bl", c["vehicle_name"]), *LEAVE, BLR,
            "area:", *ENTER, mr(3, 5), ("bl", c["area_name"]), *LEAVE, BLR]


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    stubs, at = asm(base, STUBS)
    blob, c = link32(compiled(), base + len(stubs), at)
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(stubs) + len(blob), glue(c))
    blob = stubs + blob + code
    cavelib.commit(d, base, blob)

    def put(va, old, kind, to):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == old, hex(va)
        struct.pack_into(">I", d, off, BR[kind] | (to - va) & 0x3FFFFFC)
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    put(0x114300, stdu(1, -0x360, 1), "b", lab["info"])
    put(0x3A0FA0, call(0x3A0FA0, 0x3AB4C0), "bl", lab["place"])
    put(0x3A0FD0, D(12, 3, 30, 0x20), "b", lab["over"])                  # addic r3, r30, 0x20
    put(0x3A1BD4, call(0x3A1BD4, 0x5D66F0), "bl", lab["vehicle"])
    put(0x3A3860, call(0x3A3860, 0x5D66F0), "bl", lab["area"])
    open(dst, "wb").write(d)
    print("ps2hud: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
