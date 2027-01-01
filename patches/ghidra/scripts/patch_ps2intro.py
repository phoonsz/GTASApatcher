"""The PS2's start of the game: both films, then straight into the last save. Args: IN.ELF OUT.ELF.

PS2 (SLUS-20946), 0x245710 -> 0x2458a0: plays movies\\vcntsc.pss (the logos; Cross skips it only once 2750000 bytes were
read, which is 10.7368 s into the film by its own clock; 1.2.0 left that wait out, 1.3.0 has it again: diechrist, 2026-12-31) and movies\\open1.pss (the people who made the game; Cross skips
it at any time). Then 0x246610 reads the settings file of the memory card, takes the number of the last save from it
(0x88f5c8 -> gp 0x66c3b4, asked at 0x246690) and loads that save; with none it starts a new game. There is no start menu.
PS3: the state machine 0x628398 plays movies/Logo.bik (state 1, 2), jumps over the state 3 / 4 that plays
movies/GTAtitles.bik (both are in PS3Data.obb), and ends in the mobile title menu (state 7).
 1. State 2 goes on to 3; state 4 also ends when the film does (it only waited for a button). Skip = Cross: the logos only
    when the PS2 would, 10.7368 s after they started (Cross has to be pressed then, not held), the second film at any time.
 2. The number of the last save lives in the settings file too: byte 3 of its 4-byte SYS-DATA, which is written from
    0xb79630 (byte 0 = saving thread at work, 1..3 unused) and read into 0xb79650. 0 = the autosave, 1..10 = the slots of
    the save list. Set after each save or load; a change also writes the settings (as the PS2 does).
       0xb79631 start-up reading done   0xb79632 settings to be written   0xb79633 last save
 3. The start-up thread (0x4178c4, "auto_load") reads the settings first and then that save instead of always the
    autosave; if it is gone, a new game (PS2). Each of the two readers ends the thread, so at start-up that call returns.
 4. State 7 no longer shows the menu: it presses Resume (0x674cc8: slot 8 = the save just read) or, without a save, New
    Game (0x674000) by itself. The pause menu keeps New Game / Load Game.
    The menu's frames were also the first to tell the renderer where the camera is (0x6137d8 -> 0x7ca170). In a room with
    a mirror (CJ's house) the first thing drawn is the reflection, before the game's own call: null pointer. So that
    set-up is done here.
 5. A save made at a save point held the wrong game: the callback of the save list (0x418920) asks the main thread to
    write the game into the buffer (0xb7964b, done in 0xf46b0) and goes on at once, so the file got what the buffer held
    before, usually the save loaded last. It now waits for the main thread (at most 10 s, then the save fails).
 6. The PS2 has no autosave: the ones after a mission (0x628b74) and after a save (0x416aa0) are gone, and the folder of
    the old one is not in the lists any more (it could be overwritten as if it were a slot). The file itself is kept: the
    start loads it as long as no slot was ever saved or loaded. The mission checkpoint is only in memory and stays.
"""
import struct, sys
from cavelib import cave, commit, fileoff

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
get = lambda va: struct.unpack_from(">I", d, fileoff(d, va))[0]
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
li = lambda t, v: D(14, t, 0, v)
lis = lambda t, v: D(15, t, 0, v)
addi = lambda t, a, v: D(14, t, a, v)
lwz = lambda t, o, a: D(32, t, a, o)
lbz = lambda t, o, a: D(34, t, a, o)
lhz = lambda t, o, a: D(40, t, a, o)
stw = lambda t, o, a: D(36, t, a, o)
stb = lambda t, o, a: D(38, t, a, o)
std = lambda t, o, a: D(62, t, a, o)
stdu = lambda t, o, a: D(62, t, a, o | 1)
ld = lambda t, o, a: D(58, t, a, o)
lfs = lambda t, o, a: D(48, t, a, o)
lfd = lambda t, o, a: D(50, t, a, o)
stfd = lambda t, o, a: D(54, t, a, o)
cmpwi = lambda a, v: D(11, 0, a, v)
cmplwi = lambda a, v: D(10, 0, a, v)
mr = lambda t, a: 31 << 26 | a << 21 | t << 16 | a << 11 | 444 << 1
MFLR, MTLR, BLR, NOP = 0x7C0802A6, 0x7C0803A6, 0x4E800020, 0x60000000
BR = {"b": 0x48000000, "bl": 0x48000001, "beq": 0x41820000, "bne": 0x40820000, "blt": 0x41800000, "bge": 0x40800000,
      "bgt": 0x41810000}


def asm(base, items, labels):
    """items: words, "label:" strings or (branch, target) with a label or an address."""
    va = base
    for it in items:
        if isinstance(it, str):
            labels[it[:-1]] = va
        else:
            va += 4
    out, va = [], base
    for it in items:
        if isinstance(it, str):
            continue
        if isinstance(it, tuple):
            to = labels[it[1]] if isinstance(it[1], str) else it[1]
            off, op = to - va, BR[it[0]]
            assert abs(off) < (0x2000000 if op >> 26 == 18 else 0x8000)
            it = op | off & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC)
        out.append(it)
        va += 4
    return out


def put(va, end, items):
    words = asm(va, items, L)
    assert len(words) <= (end - va) // 4, hex(va)
    words += [NOP] * ((end - va) // 4 - len(words))
    struct.pack_into(">%dI" % len(words), d, fileoff(d, va), *words)


def expect(va, *words):
    got = [get(va + 4 * i) for i in range(len(words))]
    assert got == list(words), "%#x: %s" % (va, " ".join("%08x" % x for x in got))


def enter(n):
    return [stdu(1, -n, 1), MFLR, std(0, n + 16, 1)]


def leave(n):
    return [ld(0, n + 16, 1), MTLR, addi(1, 1, n), BLR]


base = cave(d)
L = {}
H, SAVE = 0xB8, -0x69D0                                 # 0xb79630
BUSY, DONE, DIRTY, LAST = SAVE, SAVE + 1, SAVE + 2, SAVE + 3
READ_LAST = -0x69B0 + 3                                 # 0xb79653
REC = 0x7C2108                                          # the ten save slots, 0x4ac bytes each; behind them the autosave
code = [
    # r3 = 1: may the film be skipped now? Cross just pressed. r3 = 1 on entry: the logos.
    "skip:", *enter(0x80), std(31, 0x70, 1), mr(31, 3),
    lis(3, 0xC2), lwz(3, 0x4CC4, 3), cmpwi(3, 0), ("bne", "yes"),          # the system asked for the game (stock)
    li(3, 0), ("bl", 0x3489E0),                                            # CPad::GetPad
    lhz(4, 0x20, 3), cmpwi(4, 0), ("beq", "no"),
    lhz(4, 0x50, 3), cmpwi(4, 0), ("bne", "no"),
    cmpwi(31, 0), ("beq", "yes"),
    ("bl", 0x1B288),                                                       # seconds
    lis(3, 0x7D), lfd(2, -0x2AE0, 3), 0xFC211028,                          # fsub f1, f1, f2
    lis(3, 0), "tm_hi:", addi(3, 3, 0), "tm_lo:", lfd(2, 0, 3), 0xFC011000,  # fcmpu cr0, f1, f2
    ("blt", "no"),
    "yes:", li(3, 1), ("b", "out"),
    "no:", li(3, 0),
    "out:", ld(31, 0x70, 1), *leave(0x80),
    # the logos started: remember when (tail of the film's name buffer, 0x7cd4a8 + 0x78)
    "begin:", *enter(0x70), ("bl", 0x1B288), lis(3, 0x7D), stfd(1, -0x2AE0, 3), *leave(0x70),
    # r5 = save record: it is the last one now
    "last:", lis(6, REC + 0x8000 >> 16), addi(6, 6, REC), 0x7CA62850,      # subf r5, r6, r5
    li(6, 0x4AC), 0x7CA53396,                                              # divwu r5, r5, r6
    addi(5, 5, 1), cmplwi(5, 10), ("bgt", "auto"), ("b", "store"),
    "auto:", li(5, 0),
    "store:", lis(6, H), lbz(7, LAST, 6), 0x7C072800, ("beq", "same"),     # cmpw r7, r5
    stb(5, LAST, 6), li(5, 1), stb(5, DIRTY, 6),
    "same:", BLR,
    # save list / autosave written (not the settings, 6). In: r3 type, r29 record. Out: cr0 = r3 against 2
    "saved:", MFLR, std(0, 0x78, 1), cmpwi(3, 6), ("beq", "nosave"), mr(5, 29), ("bl", "last"),
    "nosave:", ld(0, 0x78, 1), MTLR, cmpwi(3, 2), BLR,
    # a save of the list was read (r29 = record); cr1 and cr6 stay as they are
    "loaded:", stb(4, -0x69B8, 3), mr(5, 29), ("b", "last"),
    # 0x416d98 has nothing to do: write the settings if the last save changed (r31 = 0xb79630)
    "idle:", stw(3, 4, 31), lbz(4, 2, 31), cmpwi(4, 0), ("beq", "idled"), stb(3, 2, 31),
    ("bl", 0xF5738), "idled:", ("b", 0x417078),
    # name of the save the start-up thread reads (r3 buffer, r4 "%sAUTO", r5 id)
    "name:", lis(6, 0xC2), lwz(6, 0x4CC8, 6), cmpwi(6, 9), ("beq", "auto_name"),
    lis(6, H), lbz(6, LAST, 6), cmpwi(6, 0), ("beq", "auto_name"),
    0x1CC604AC, lis(4, REC - 0x4AC + 0x8000 >> 16), addi(4, 4, REC - 0x4AC), 0x7C843214,   # mulli r6; add r4, r4, r6
    ("b", 0x64AA70),                                                       # strcpy
    "auto_name:", ("b", 0x64B5D0),
    # the start-up thread; in the game (after a save was deleted) as it was
    "boot:", lis(3, 0xC2), lwz(3, 0x4CC8, 3), cmpwi(3, 9), ("bne", "boot2"), ("b", 0x4178C4),
    "boot2:", *enter(0x80), std(31, 0x70, 1), ("bl", 0x417BDC),
    lis(31, H), lbz(3, READ_LAST, 31), cmplwi(3, 10), ("bgt", "bad"), ("b", "good"),
    "bad:", li(3, 0),
    "good:", stb(3, LAST, 31), ("bl", 0x4178C4),
    li(3, 1), stb(3, DONE, 31), li(3, 0), ("bl", 0x6FDB4C), ld(2, 0x28, 1),
    li(3, 0), ld(31, 0x70, 1), *leave(0x80),
    # both readers end their thread themselves (sys_ppu_thread_exit): at start-up they return to "boot" instead.
    # The caller reloads r2 from 0x28(r1) behind the call, as for every import
    "quit:", lis(4, 0xC2), lwz(4, 0x4CC8, 4), cmpwi(4, 9), ("beq", "exit"), std(2, 0x28, 1), BLR,
    "exit:", ("b", 0x6FDB4C),
    # save list, a slot was picked: wait until the main thread has written the game into the buffer
    "build:", li(22, 1000),
    "built:", lis(3, H), lbz(3, -0x69B5, 3), cmpwi(3, 0), ("beq", "check"),
    li(3, 0x2710), ("bl", 0x1A6F4), addi(22, 22, -1), cmpwi(22, 0), ("bne", "built"), ("b", 0x418A18),
    "check:", 0x7C2004AC, lis(3, H), lbz(4, -0x69B6, 3), li(5, 0), stb(5, -0x69B6, 3),   # lwsync; 1 = it worked
    cmpwi(4, 0), ("beq", "failed"), ("b", 0x418A24),
    "failed:", ("b", 0x418A18),
    # strcmp of a folder of the lists with the settings': the autosave's is left out too
    "hide:", *enter(0x80), std(31, 0x70, 1), mr(31, 3), ("bl", 0x64A91C), cmpwi(3, 0), ("beq", "hidden"),
    mr(3, 31), lis(4, 0x7C), addi(4, 4, 0x4FC0), ("bl", 0x64A91C),
    "hidden:", ld(31, 0x70, 1), *leave(0x80),
    # settings are read by the thread above, not by the menu (0x788e2c)
    "ask:", lis(4, 0x79), li(5, 1), stb(5, -0x71D4, 4), ("b", 0x416D98),
    # state 7. Out: r3 = 1 a save is to be loaded, 0 not yet or new game
    "start:", *enter(0x70),
    lis(3, H), lbz(3, DONE, 3), cmpwi(3, 0), ("bne", "ready"),
    li(3, 0x2710), ("bl", 0x1A6F4), ("b", "wait"),
    "ready:", ("bl", "camera"), lis(3, 0x7D), lbz(3, -0x5D20, 3), cmpwi(3, 0), ("beq", "open"),
    ("bl", 0xEE040), lis(4, 0x7D), stb(3, -0x5D20, 4), cmpwi(3, 0), ("bne", "wait"),
    "open:", lis(4, 0x7E), lbz(3, 0x52BF, 4), cmpwi(3, 0), ("beq", "set"),
    li(3, 0), stb(3, 0x52BF, 4), ("bl", 0xF5948),                          # the settings that were read
    "set:", lis(4, 0x7E), lbz(3, 0x52BE, 4), cmpwi(3, 0), ("beq", "new"),
    li(3, 8), ("bl", 0xF5D0C), 0x5463063E, cmpwi(3, 0), ("beq", "new"),    # StartGameSlot; clrlwi r3, r3, 24
    ("bl", "close"), li(3, 1), ("b", "back"),
    "new:", ("bl", 0xF61C0), ("bl", "close"),
    "wait:", li(3, 0),
    "back:", *leave(0x70),
    # what the frame of the start menu set up (0x345de0): screen size, then CVisibilityPlugins::SetRenderWareCamera
    "camera:", *enter(0x70), ("bl", 0x5D0260), lis(3, 0x34), lfs(1, 0x5DDC, 3), lis(4, 0x7D), lfs(2, -0x69B4, 4),
    get(0x345E8C), ("bl", 0x62D690), lis(5, 0xBB), lfs(2, 0x319C, 5), lis(3, 0xB9), lwz(3, -0x6D44, 3), li(4, 0),
    ("bl", 0x60EAB8), lis(3, 0xB9), lwz(3, -0x6D44, 3), ("bl", 0x6137D8), *leave(0x70),
    "close:", *enter(0x70), lis(3, 0x7E), addi(3, 3, 0x5274), ("bl", 0xED968),
    lis(3, 0x7E), li(4, 0), stb(4, 0x52CC, 3), *leave(0x70),
]
words = asm(base, code, L)
tm = base + 4 * len(words) + 7 & ~7
words[(L["tm_hi"] - base) // 4 - 1] = lis(3, tm + 0x8000 >> 16)
words[(L["tm_hi"] - base) // 4] = addi(3, 3, tm)
data = struct.pack(">%dI" % len(words), *words)
data += bytes(tm - base - len(data)) + struct.pack(">d", 10.736788888888888)
commit(d, base, data)

# 1. the films
expect(0x628448, NOP)
put(0x628448, 0x62844C, [("bl", "begin")])
expect(0x6284E4, lis(3, 0xC2), lwz(3, 0x4CC4, 3))
expect(0x628560, 0x48000000 | (0x1A108 - 0x628560) & 0x3FFFFFC | 1)
put(0x6284E4, 0x628560, [li(3, 1), ("bl", "skip"), cmpwi(3, 0), ("beq", 0x62856C), ("b", 0x628560)])
expect(0x628590, li(4, 5))
put(0x628590, 0x628594, [li(4, 3)])
expect(0x6285D8, lis(3, 0xC2), lwz(3, 0x4CC4, 3))
expect(0x628654, lis(3, 0xC2), lwz(4, 0x4CC8, 3))
put(0x6285D8, 0x628654, [
    li(3, 0), ("bl", "skip"), cmpwi(3, 0), ("bne", 0x628654),
    li(3, 0x2710), ("bl", 0x1A6F4),
    li(3, 0), ("bl", 0x1A1BC), cmpwi(3, 0), ("beq", 0x628654), ("b", 0x6288E0)])
# 2. the last save
expect(0x4190FC, cmpwi(3, 2))
put(0x4190FC, 0x419100, [("bl", "saved")])
expect(0x4183EC, stb(4, -0x69B8, 3))
put(0x4183EC, 0x4183F0, [("bl", "loaded")])
expect(0x417074, stw(3, 4, 31))
put(0x417074, 0x417078, [("b", "idle")])
# 3. the start-up thread
expect(0x417930, 0x48000000 | (0x64B5D0 - 0x417930) & 0x3FFFFFC | 1)
put(0x417930, 0x417934, [("bl", "name")])
for va in (0x417A38, 0x417D40):
    expect(va, 0x48000000 | (0x6FDB4C - va) & 0x3FFFFFC | 1, ld(2, 0x28, 1))
    put(va, va + 4, [("bl", "quit")])
expect(0xF2E4C, 0x48000000 | (0x416D98 - 0xF2E4C) & 0x3FFFFFC | 1)
put(0xF2E4C, 0xF2E50, [("bl", "ask")])
expect(0x76AD28, 0x4178C4)                              # the thread's descriptor
struct.pack_into(">I", d, fileoff(d, 0x76AD28), L["boot"])
# 4. no start menu
expect(0x62871C, lis(3, 0xB9))
expect(0x628770, lis(30, 0xA6))
put(0x62871C, 0x628770, [("bl", "start"), cmpwi(3, 0), ("beq", 0x6288E0), ("b", 0x628770)])
# 5. the save list
expect(0x4189F4, 0x48000000 | 0x418A24 - 0x4189F4)
put(0x4189F4, 0x4189F8, [("b", "build")])
for va in (0x418554, 0x417DFC):
    expect(va, 0x48000000 | (0x64A91C - va) & 0x3FFFFFC | 1)
    put(va, va + 4, [("bl", "hide")])
# 6. no autosave
expect(0x416AEC, stb(4, 8, 6))
expect(0x628D1C, stw(4, 4, 3), 0x48000000 | (0x416D98 - 0x628D20) & 0x3FFFFFC | 1)
put(0x416AEC, 0x416AF0, [])
put(0x628D1C, 0x628D24, [])
open(dst, "wb").write(d)
print("ps2intro: %d bytes at %#x" % (len(data), base))
if "-v" in sys.argv:
    print({k: hex(v) for k, v in L.items()})
