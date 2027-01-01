"""The PS2's screen display. Args: IN.ELF OUT.ELF.

PS2 (SLUS-20946) CHud 0x2a90b0..0x2b0230: clock, money with zeros ($%08d, -$%07d), bars with a black border of 2
(CSprite2d::DrawBarChart 0x2b0b00), weapon and ammunition, stars, radar ring, height bar, names of places and vehicles.
PS3: the mobile game's widgets: money as $%d, bars without a border, other sizes and places.
ps2hud/ps2hud.c is the PS2's code; notes in ghidra/PS2HUD.md.
 1. CWidgetPlayerInfo::Draw 0x114300 goes to ours (the flags that hide the HUD, the betting mode and the widget's fading stay). The
    stock one drew with the shader flag for colours x 1.5 (0x3ac60): off, the colours are the PS2's 0x581770 as they are.
 2. DrawRadar: the widget gets the PS2's place before DrawMap (call at 0x3a0fa0); horizon, height bar and ring are the PS2's
    (0x3a0fd0, back at 0x3a152c, the blips). The hooks of patch_ps2tabs.py (0x3a0ed8, 0x3a0fcc) stay in front of them.
 3. Vehicle name (print at 0x3a1bd4) and place name (0x3a3860): the PS2's size and place; both keep their fading.
 4. Mission clock and counters: CWidgetMissionTimers::Draw 0x1120b8 goes to ours. The PS2 shows them with CJ's stats open, too: the
    test at 0x3a29ec and the one in the widget's Update (0x112d44) go.
 5. CJ's stats: CWidgetVitalStats::Draw 0x1248f0 goes to ours. As in the PS2 not in a vehicle (0x3a2a8c) and instead of the radar
    (call at 0x3a2ac8). L1 shows them at once: the mobile game waited for a long touch (0x114fac), and hid them for nothing else;
    the PS2 leaves them out while CJ aims.
 6. Help texts: the PS2 has one message, not a queue of ten. SetHelpMessage (0x3a2c10; 0x3a2bd8 and 0x3a2c00 lost "quick", its r5), the message
    about a stat (0x3a3f30), the clearing 0x10c150 and the widget's drawing 0x10af58 go to ours.
 7. Subtitles: CHud::DrawSubtitles 0x3a0360 goes to ours.
 8. The big messages: mission passed 0x39f3b8, wasted / busted 0x39f028, words in the middle 0x39f9c0, mission name 0x3a2ce0 go to ours.
 9. Script command 0x989 SET_HELP_MESSAGE_BOX_SIZE, which the PS3 had switched off (0x230440), sets the help box's width again.
10. The dot in the gun crosshair: the four quarters (calls at 0x3a20e8, 0x3a212c, 0x3a2170, 0x3a21b0) are drawn without the white corner
    that touches the middle, then one round soft point as large as the PS2's; the box under the smallest crosshair (0x3a2044) goes.
    patch_ps2aim.py (the box's size, 0x3a2014) may be on or off.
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
        "set_vertices": 0x601128, "draw_vertices": 0x60BF50,
        "font_flush": 0x5D4880, "font_back": 0x5D6A48, "font_centre": 0x5D6AC8, "font_rjwrap": 0x5D6AA8, "font_orient": 0x5D6D50,
        "font_prop": 0x5D6A38, "font_style": 0x5D6AD8, "font_edge": 0x5D6CF8, "font_dropcolour": 0x5D6C78,
        "font_colour": 0x5D4F48, "ascii_to_gxt": 0x5D28E0, "font_wrap": 0x5D6AB8, "font_shadow": 0x5D2EE4, "font_justify": 0x5D6D40,
        "sound": 0x2F8E20, "number": 0x64910C, "weapon_stat": 0x628038, "members": 0x44E0C4, "coop": 0x1E8270,
        "font_width": 0x5D5A28, "stat_value": 0x371FB4, "floor_": 0x62C418, "text_": 0x54C7E8, "stats_button": 0x34E620,
        "active_task": 0x521DC8}

def compiled():
    """ps2hud.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2hud_"), "ps2hud.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Oz", "-fno-inline-functions", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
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
    *stub("font_print", 0x5D66F0, [mr(5, 3)]), *stub("font_lines", 0x5D6590, [mr(5, 3)]),
    *stub("font_bottom", 0x5D6890, [mr(5, 3)]), *stub("sine", 0x62E2BC, [mr(4, 3)]),
    "task_type:", stdu(1, -0xB0, 1), MFLR, std(0, 0xA0, 1), std(2, 0x28, 1), D(32, 4, 3, 0), D(32, 4, 4, 0x14), D(32, 5, 4, 0),
    D(32, 2, 4, 4), 0x7CA903A6, 0x4E800421, ld(2, 0x28, 1), ld(0, 0xA0, 1), MTLR, addi(1, 1, 0xB0), BLR,   # CTask::GetTaskType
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
            "area:", *ENTER, mr(3, 5), ("bl", c["area_name"]), *LEAVE, BLR,
            "timers:", *ENTER, ("bl", c["mission_timers"]), *LEAVE, BLR,
            "rampage:", *ENTER, ("bl", c["rampage"]), *LEAVE, BLR,
            "stats:", *ENTER, ("bl", c["vital_stats"]), *LEAVE, BLR,
            "stats_on:", *ENTER, ("bl", c["stats_on"]), *LEAVE, BLR,
            "radar:", D(15, 3, 0, 0xAA), D(34, 3, 3, -0x173C), D(11, 0, 3, 0), ("beq", "map"), BLR, "map:", ("b", 0x3A0ED8),
            "help:", *ENTER, mr(4, 30), mr(7, 9), mr(8, 29), ("bl", c["help_set"]), *LEAVE, ("b", 0x3A2C40),
            "help_stat:", *ENTER, mr(5, 6), ("bl", c["help_stat"]), *LEAVE, BLR,
            "help_clear:", *ENTER, ("bl", c["help_clear"]), *LEAVE, BLR,
            "help_draw:", *ENTER, ("bl", c["help_draw"]), *LEAVE, BLR,
            "help_size:", mr(3, 27), D(14, 4, 0, 1), ("bl", 0x215F88), NOP, D(15, 3, 0, 0x8C), D(32, 3, 3, 0x3E10),
            *ENTER, ("bl", c["help_size"]), *LEAVE, D(14, 3, 0, 0), ("b", 0x232AE0),     # script command 0x989
            "quarter:", *ENTER, ("bl", c["aim_quarter"]), *LEAVE, BLR,
            "subtitles:", *ENTER, ("bl", c["subtitles"]), *LEAVE, BLR,
            *(w for n in BIG for w in (n + ":", *ENTER, ("bl", c[n]), *LEAVE, BLR))]


# the four functions of the big messages, and their first instructions
BIG = {"big_passed": 0x39F3B8, "big_wasted": 0x39F028, "big_words": 0x39F9C0, "big_title": 0x3A2CE0}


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
        struct.pack_into(">I", d, off, BR[kind] | (to - va) & 0x3FFFFFC if kind else to or NOP)
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    put(0x114300, stdu(1, -0x360, 1), "b", lab["info"])
    put(0x3A0FA0, call(0x3A0FA0, 0x3AB4C0), "bl", lab["place"])
    put(0x3A0FD0, D(12, 3, 30, 0x20), "b", lab["over"])                  # addic r3, r30, 0x20
    put(0x3A1BD4, call(0x3A1BD4, 0x5D66F0), "bl", lab["vehicle"])
    put(0x3A3860, call(0x3A3860, 0x5D66F0), "bl", lab["area"])
    put(0x1120B8, stdu(1, -0x1640, 1), "b", lab["timers"])
    put(0x1E18BC, D(15, 3, 0, 0x79), "bl", lab["rampage"])               # CDarkel::DrawMessages: the box TIME / KILLS of the phones
    put(0x1E18C0, D(12, 29, 3, -0x6BD8), "b", 0x1E1DA8)
    put(0x3A29EC, 0x40820060, None, 0)                                   # bne 0x3a2a4c: stats open, no counters
    put(0x112D44, D(11, 0, 3, 0), "b", 0x112DB0)                         # Update: the same, and a touch widget in the way
    put(0x1248F0, stdu(1, -0x1C0, 1), "b", lab["stats"])
    put(0x3A2A8C, call(0x3A2A8C, 0x34E620), "bl", lab["stats_on"])
    for i, (old, new) in enumerate(((0xF821FF81, 0x80630044), (0x7C0802A6, 0x7C630034), (0xF8010090, 0x5463D97E),
                                    (0xFBE10078, 0x68630001), (0x607F0000, BLR))):
        put(0x114FAC + 4 * i, old, None, new)                            # L1 held at all (it was: for so many seconds)
    put(0x3A2AC8, call(0x3A2AC8, 0x3A0ED8), "bl", lab["radar"])
    put(0x3A2BD8, D(15, 5, 0, 0x79), None, D(15, 11, 0, 0x79))           # lis r5 -> r11: r5 is "quick"
    put(0x3A2BE4, D(12, 4, 5, -0x6BD8), None, D(12, 4, 11, -0x6BD8))
    put(0x3A2C00, 0x54C5063E, None, 0)                                   # clrlwi r5, r6, 24; r6 = for ever
    put(0x3A2C10, D(15, 4, 0, 0x3A), "b", lab["help"])                   # lis r4, 0x3a
    put(0x3A3F30, call(0x3A3F30, 0x10BF28), "bl", lab["help_stat"])
    put(0x10C150, stdu(1, -0xB0, 1), "b", lab["help_clear"])
    put(0x230440, BR["b"] | (0x232ADC - 0x230440), "b", lab["help_size"])
    put(0x10AF58, stdu(1, -0x100, 1), "b", lab["help_draw"])
    put(0x3A0360, stdu(1, -0xC0, 1), "b", lab["subtitles"])
    put(0x3A2044, call(0x3A2044, 0x601E94), None, 0)
    for va in (0x3A20E8, 0x3A212C, 0x3A2170, 0x3A21B0):
        put(va, call(va, 0x601304), "bl", lab["quarter"])
    for n, va in BIG.items():
        old, = struct.unpack_from(">I", d, cavelib.fileoff(d, va))
        assert old >> 16 == 0xF821, hex(va)                              # stdu r1, -x(r1)
        put(va, old, "b", lab[n])
    open(dst, "wb").write(d)
    print("ps2hud: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
