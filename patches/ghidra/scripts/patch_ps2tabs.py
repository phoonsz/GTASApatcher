"""The PS2's pause menu. Args: IN.ELF OUT.ELF.

PS2 (SLUS-20946) CMenuManager, 0x233600..0x2424xx: eight tabs (Game, Brief, Map, Stats, Controller, Audio, Gallery, Display)
over black with the pictures of FRONTEN2.TXD, the map with zoom, cursor, legend and blip menu, the save and load pages.
PS3: the mobile game's list of rows. ps2tabs.c is the PS2's menu; notes in ghidra/PS2MENU-TABS.md.
 1. The stock menu still opens (it pauses the game): at Start (0xf489c) for the script's save (0x244f14, whose list of
    the system is not opened) and for the question after a failed mission (0xf5e64). Ours lies over it: its update (0xf48a4) and its draw (0xf3be8) go to ours while it is up.
 2. Saves: a thread with the calls of the stock one (AutoLoad2 / AutoSave2 on the eight folders NPUB3179xx). Nothing opens
    a window of the console: 1.0.0 .. 1.3.0 left the job "list save" (2) in 0xb79634 when the script's save opened the menu,
    and the main loop's 0x416d98 then put the system's list over ours. That job, "list load" (3) and "list delete" (8) do
    nothing now (0x416d98), the saves ask for no error window (their third argument; the menu has its own messages), and a
    save is deleted with cellSaveDataFixedDelete and "no confirmation". The game does not import that one: it takes the
    place of cellSaveDataListSave2 in the table of cellSysutil, whose numbers stay in rising order (IMPORTS).
 3. The switches of the PS2's Display page and blip menu: radar 0x3a0ed8 and 0x3ab7c8, HUD (0xf486c), blips 0x3ac4ac, 0x3ac938,
    0x3ad138, gang areas 0x3a9fe8. They are saved in the setting MOB_HUD (19), which the PS3 version never reads.
 4. "Free Aim" is free: GetFreeAimAssistance 0x34edc8 (not on the PS2) pulled the stick to the nearest target, so it felt like
    the lock-on. Its result is 0, 0, the same two words as patch_noaimassist.py (part of ps2aim), which may have run before.
 5. The gallery: the photos are patch_ps2photo.py's. With one waiting, the hook at 0xf486c opens the menu on it.
State: 0xa9ea30.. (ps2photo 0xa9ea80..), behind that of ps2loadsc: the text buffer 0xa9e9d4 .. 0xa9eb14 of the stock loading screen. Only 0x3a4b18
writes there and nothing reads it. ps2loadsc makes it return at once; without ps2loadsc the loading text landed in our state, a photo was
"asked for" and its 430 KB went over the game's data (crash seconds after the world appeared). So 1.4.4 does the same here. The C code is PPC32 (clang)."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2tabs")
TOOLS = r"C:\msys64\ucrt64\bin"
STATE, ACTIVE, TOC = 0xA9EA30, 4, 0x7855E8
NOP, BLR, MFLR, MTLR = 0x60000000, 0x4E800020, 0x7C0802A6, 0x7C0803A6
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
li = lambda t, v: D(14, t, 0, v)
lis = lambda t, v: D(15, t, 0, v)
addi = lambda t, a, v: D(14, t, a, v)
lbz = lambda t, o, a: D(34, t, a, o)
lwz = lambda t, o, a: D(32, t, a, o)
std = lambda t, o, a: D(62, t, a, o)
stdu = lambda t, o, a: D(62, t, a, o | 1)
ld = lambda t, o, a: D(58, t, a, o)
mr = lambda t, a: 31 << 26 | a << 21 | t << 16 | a << 11 | 444 << 1
cmpwi = lambda a, v: D(11, 0, a, v)
hi = lambda v: v + 0x8000 >> 16
BR = {"b": 0x48000000, "bl": 0x48000001, "beq": 0x41820000, "bne": 0x40820000}

GAME = {"ms": 0x1B23C, "new_": 0x65AA0C, "malloc_": 0x653B68, "free_": 0x653B3C, "pad_get": 0x3489E0, "db_get": 0x81B20,
        "db_register": 0x81D2C, "db_texture": 0x81EF0, "delete_sprite": 0x60081C, "sprintf_": 0x64B5D0, "strcmp_": 0x64A91C,
        "draw_sprite": 0x601304, "draw_rect": 0x601E94, "default_state": 0x60AE98, "render_state": 0x73D2C,
        "init_frame": 0x6008F0, "needs_target": 0x34238, "set_target": 0x35318, "font_init": 0x5D2F00, "font_flush": 0x5D4880,
        "font_back": 0x5D6A48, "font_wrap": 0x5D6AB8, "font_centre": 0x5D6AC8, "font_rjwrap": 0x5D6AA8,
        "font_orient": 0x5D6D50, "font_justify": 0x5D6D40, "font_prop": 0x5D6A38, "font_style": 0x5D6AD8,
        "font_edge": 0x5D6CF8, "font_drop": 0x5D2EE4, "font_dropcolour": 0x5D6C78, "font_colour": 0x5D4F48,
        "font_alpha": 0x5D6C48, "font_width": 0x5D5A28, "text_get": 0x54C7E8, "ascii_to_gxt": 0x5D28E0,
        "insert_numbers": 0x549D34, "insert_string": 0x549B74, "fe_event": 0x2F8E20, "radio_start": 0x2F9F78,
        "radio_stop": 0x2FA058, "radio_tune": 0x2FA088, "radio_bass": 0x2FA10C, "radio_auto": 0x2FA0DC,
        "set_music": 0x2F9C50, "set_sfx": 0x2F9CA8, "radio_name": 0x2FA234, "stat_line": 0x3741E8, "stat_value": 0x371FB4,
        "crime_number": 0x3764A8, "crime_name": 0x376780, "map_init": 0x3AB7E8, "map_request": 0x3A9528, "map_gangs": 0x3A9FE8,
        "map_blips": 0x3AF388, "map_legend": 0x3AE4D0, "zone_name": 0x37F9C8, "zone_open": 0x390950, "blip_clear": 0x3AEDF4,
        "blip_sprite": 0x3B09C0, "player_ped": 0x361574, "map_place": 0x361870, "player_vehicle": 0x361354, "shake": 0x349FB8,
        "save_settings": 0xF5738, "pending": 0xED540, "close_all": 0xF52AC, "new_game": 0xF61C0, "start_loading": 0xF5CB8,
        "load_slot": 0xF5D0C, "retry_mission": 0xF5D98, "new_buttons": 0xDDDCC, "thread_start": 0x1A90C, "mutex_new": 0x1ADB4, "mutex_lock": 0x1AEE4, "mutex_unlock": 0x1AF10}
THREAD_EXIT = 0x6FDB4C

def compiled():
    """ps2tabs.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2tabs_"), "ps2tabs.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Os", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-DSTATE=%#xu" % STATE, "-c",
                    os.path.join(HERE, "ps2tabs.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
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
# number's register away and small structures travel in registers). "toc": the imports' stubs leave r2 to the caller
def stub(name, to, before=(), toc=False):
    return [name + ":", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), *([std(2, 0x28, 1)] if toc else []), *before, ("bl", to),
            ld(2, 0x28, 1) if toc else NOP, ld(0, 0x80, 1), MTLR, addi(1, 1, 0x90), BLR]


LOW = lambda r: 30 << 26 | r << 21 | r << 16 | 32          # clrldi r, r, 32
AUTO = [mr(10, 7), mr(8, 6), mr(7, 5), mr(6, 4), mr(4, 3), li(3, 1), li(9, -1), LOW(9)]
STUBS = [w for n, a in GAME.items() for w in stub(n, a)] + [
    *stub("font_print", 0x5D66F0, [mr(5, 3)]), *stub("font_lines", 0x5D6590, [mr(5, 3)]),
    *stub("map_stream", 0x804BC, [mr(4, 3)]),
    *stub("map_tile", 0x3B0D50, [ld(6, 8, 5), ld(5, 0, 5)]),
    *stub("blip_coord", 0x3AEE68, [mr(8, 7), mr(7, 6), mr(6, 5), ld(5, 8, 4), ld(4, 0, 4)]),
    *stub("auto_load", 0x6FD16C, AUTO + [li(5, 0)], True), *stub("auto_save", 0x6FD0CC, AUTO + [li(5, 0)], True),
    *stub("fixed_delete", 0x6FCFEC, [LOW(7)], True), *stub("system_param", 0x6FD00C, (), True),
    # bar_chart(r3 colour, r4 colour that is added, r5 w, r6 h, f1 x, f2 y, f3 percent): 0x602070 as 0x3a4dc0 calls it
    "bar_chart:", stdu(1, -0xB0, 1), MFLR, std(0, 0xA0, 1), std(3, 0x70, 1), std(4, 0x78, 1), li(8, 0), li(9, 0), li(10, 1),
    ("bl", 0x602070), NOP, ld(0, 0xA0, 1), MTLR, addi(1, 1, 0xB0), BLR]

F, SAVE = 0x160, 0x80                                    # the C code is PPC32: it keeps only the low halves of r14..r31
ENTER = [stdu(1, -F, 1), MFLR, std(0, F + 0x10, 1)] + [std(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
LEAVE = [ld(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)] + [ld(0, F + 0x10, 1), MTLR, addi(1, 1, F)]
# hooks in the middle of the game's code or at a function's entry: what the C code may destroy is put back
KEEP = [std(r, 0x110 + 8 * (r - 3), 1) for r in range(3, 11)] + [D(54, f, 1, o) for f, o in zip(range(1, 5), (0x150, 0x158, 0x70, 0x78))]
BACK = [ld(r, 0x110 + 8 * (r - 3), 1) for r in range(3, 11)] + [D(50, f, 1, o) for f, o in zip(range(1, 5), (0x150, 0x158, 0x70, 0x78))]
flag = lambda off: [lis(11, hi(STATE + off)), lbz(11, STATE + off, 11), cmpwi(11, 0)]
ENTRY = {0x3AC938: (-0x120, "trace_hidden"), 0x3AD138: (-0x1C0, "trace_hidden"), 0x3A9FE8: (-0xE0, "gangs_hidden")}
RADAR = stdu(1, -0x170, 1)


def glue(c):
    g = ["update:", *flag(ACTIVE), ("bne", "ours"), ("b", 0x1B288), "ours:", *ENTER, ("bl", c["update"]), *LEAVE, ("b", 0xF5228),
         "draw:", *flag(ACTIVE), ("bne", "draws"), stdu(1, -0x100, 1), ("b", 0xF3BEC), "draws:", *ENTER, ("bl", c["draw"]), *LEAVE, BLR,
         # 0xc24cec asked for the menu when the XMB opened (1.4.3). Since 1.5.0 (diechrist, 2026-12-31) the PS button opens no menu: the game already stands still behind the XMB
         # (0x62981c: UserPause on event 8, off on event 9), and 0xc24cec only says that the XMB is open, set by event 8, cleared here by event 9
         "closed:", lis(11, 0xC2), li(0, 0), D(38, 0, 11, 0x4CEC), ("b", 0x1912C),
         # the HUD is left out while the game is paused (0xa77e2c), but not behind the XMB: the picture stays as it was
         "hud:", lis(3, 0xA7), lbz(3, 0x7E2C, 3), cmpwi(3, 0), ("beq", "back"), lis(3, 0xC2), lbz(3, 0x4CEC, 3), D(26, 3, 3, 1), BLR,
         "open:", *ENTER, ("bl", 0xF3398), NOP, li(3, 0), ("bl", c["open_"]), *LEAVE, BLR,
         "save:", *ENTER, ("bl", 0xF3398), NOP, li(3, 1), ("bl", c["open_"]), *LEAVE, BLR,
         "retry:", *ENTER, ("bl", 0xF3398), NOP, li(3, 2), ("bl", c["open_"]), *LEAVE, BLR,
         "idle:", *ENTER, ("bl", c["idle"]), cmpwi(3, 0), ("bne", "photo"), *LEAVE, li(3, 0), ("b", 0xF4870),
         "photo:", ld(3, SAVE + 8 * (27 - 14), 1), ("bl", 0xF3398), NOP, li(3, 3), ("bl", c["open_"]), *LEAVE, ("b", 0xF5228),
         # DisplayThisBlip(sprite): the PS2 asks its switches outdoors (CurrArea 0xa66068 = 0)
         "blip:", *ENTER, std(3, 0x70, 1), ("bl", 0x3AC31C), NOP, cmpwi(3, 0), ("beq", "seen"),
         lis(11, hi(0xA66068)), lwz(11, 0xA66068, 11), cmpwi(11, 0), ("bne", "seen"), ld(3, 0x70, 1), ("bl", c["blip_shown"]),
         "seen:", *LEAVE, BLR]
    for va, (frame, ask) in ENTRY.items():
        g += ["at_%x:" % va, *ENTER, *KEEP, ("bl", c[ask]), cmpwi(3, 0), *BACK, *LEAVE, ("bne", "back"), stdu(1, frame, 1), ("b", va + 4)]
    g += ["back:", BLR,
          "radar:", *ENTER, *KEEP, ("bl", c["radar_mode"]), cmpwi(3, 2), *BACK, *LEAVE, ("beq", "back"), RADAR, ("b", 0x3A0EDC),
          "radar_map:", *ENTER, *KEEP, ("bl", c["radar_mode"]), cmpwi(3, 0), *BACK, *LEAVE, ("bne", "back"), ("b", 0x3AACD8),
          "disc:", ("beq", "blips"), *ENTER, *KEEP, ("bl", c["radar_mode"]), cmpwi(3, 0), *BACK, *LEAVE, ("bne", "blips"), ("b", 0x3A0FD0),
          "blips:", ("b", 0x3A152C),
          "stat_cb:", *ENTER, ("bl", c["scan_stat"]), *LEAVE, BLR,
          "list_cb:", *ENTER, ("bl", c["delete_list"]), *LEAVE, BLR,
          "thread:", *ENTER, ("bl", c["job"]), li(3, 0), ("bl", THREAD_EXIT), ld(2, 0x28, 1), *LEAVE, BLR]
    return g


# cellSysutil's imports 6..16: numbers at 0x6fdcbc, slots at 0x750630, stubs from 0x6fcf2c in steps of 0x20 (their third word
# loads the slot). cellSaveDataListSave2 goes, cellSaveDataFixedDelete comes in where it belongs; the ones between move up
IMPORTS = [0x2DE0D663, 0x40E895D3, 0x4692AB35, 0x744C1544, 0x75BBB672, 0x7603D3DB, 0x887572D5, 0x8B7ED64B, 0x9D6AF72A,
           0x9D98AFA0, 0xA322DB75]
FIXED_DELETE = 0xCED17573


def no_windows(d):
    def word(va, old, new):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == old, hex(va)
        struct.pack_into(">I", d, off, new)
    new = IMPORTS[1:] + [FIXED_DELETE]
    for i, nid in enumerate(IMPORTS):
        k = 6 + i
        word(0x6FDCBC + 4 * k, nid, new[i])
        slot = 0x0630 + 4 * (16 if i == 0 else k - 1)
        word(0x6FCF2C + 0x20 * k + 8, lwz(12, 0x0630 + 4 * k, 12), lwz(12, slot, 12))
    for va, to in ((0x416DF0, 0x416E28), (0x416DF8, 0x416E7C), (0x416E20, 0x417008)):
        word(va, 0x40810000 | to - va, 0x40810000 | 0x41705C - va)
    for va in (0x417B50, 0x41783C):                      # settings, autosave
        word(va, li(5, 1), li(5, 0))


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    photo = {n: cavelib.lookup("ps2photo." + n, 0) for n in ("photo_pack", "photo_drop", "photo_waits", "photo_show", "photo_job")}
    assert all(photo.values()), "patch_ps2photo.py runs first"
    desc = {"desc_stat": base, "desc_list": base + 8, "desc_job": base + 16}
    at = {w[:-1]: cavelib.lookup("ps2tabs." + w[:-1], 0) for w in STUBS if isinstance(w, str)}      # they are in ps2photo's slot
    blob, c = link32(compiled(), base + 24, dict(at, **desc, **photo))
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + 24 + len(blob), glue(c))
    table = struct.pack(">6I", lab["stat_cb"], TOC, lab["list_cb"], TOC, lab["thread"], TOC)
    blob = table + blob + code
    cavelib.commit(d, base, blob)

    def put(va, old, kind, to):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == old, hex(va)
        struct.pack_into(">I", d, off, BR[kind] | (to - va) & 0x3FFFFFC)
    call = lambda va, to: BR["bl"] | (to - va) & 0x3FFFFFC
    put(0xF48A4, call(0xF48A4, 0x1B288), "bl", lab["update"])
    put(0xF3BE8, stdu(1, -0x100, 1), "b", lab["draw"])
    put(0xF489C, call(0xF489C, 0xF3398), "bl", lab["open"])
    put(0x3457AC, BR["beq"] | 0x20, "b", 0x3457CC)      # the PS button: no menu
    put(0x629918, call(0x629918, 0x1912C), "bl", lab["closed"])
    put(0x3A38EC, lis(3, 0xA7), "bl", lab["hud"])
    off = cavelib.fileoff(d, 0x3A38F0)
    assert struct.unpack_from(">I", d, off)[0] == lbz(3, 0x7E2C, 3)
    struct.pack_into(">I", d, off, 0x60000000)
    put(0x244F14, call(0x244F14, 0xF36B4), "bl", lab["save"])
    put(0xF5E64, call(0xF5E64, 0xF3AE8), "bl", lab["retry"])
    put(0xF486C, li(3, 0), "b", lab["idle"])
    put(0x3AC4AC, call(0x3AC4AC, 0x3AC31C), "bl", lab["blip"])
    for va, (frame, _) in ENTRY.items():
        put(va, stdu(1, frame, 1), "b", lab["at_%x" % va])
    put(0x3A0ED8, RADAR, "b", lab["radar"])
    put(0x3AB7C8, call(0x3AB7C8, 0x3AACD8), "bl", lab["radar_map"])
    put(0x3A0FCC, BR["beq"] | 0x3A152C - 0x3A0FCC, "b", lab["disc"])
    for va, old, new in ((0x34F018, 0xD3DE0000, li(4, 0)), (0x34F01C, 0xD3FE0004, std(4, 0, 30))):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] in (old, new), hex(va)
        struct.pack_into(">I", d, off, new)
    off = cavelib.fileoff(d, 0x3A4B18)
    assert struct.unpack_from(">I", d, off)[0] in (stdu(1, -0x80, 1), BLR), "0x3a4b18"      # BLR: ps2loadsc was here
    struct.pack_into(">I", d, off, BLR)
    no_windows(d)
    open(dst, "wb").write(d)
    print("ps2tabs: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
