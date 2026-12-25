"""The PS2's own scripts for the horse betting shop (mission 7), the four schools (71 driving, 83 flying, 119 boats, 120 bikes)
the video poker and slot machines, the card table, the roulette, the wheel of fortune, the airports, the the airports, the dance, the pool table (8) and the lowriders' contest (9), in the PS3's game.

usage: ps2missions.py PS3_SCRIPTPS3.IMG OUT.IMG PS3_MAINPS3.SCM OUT.SCM PS2_MAIN.SCM PS2_SCRIPT.IMG
       ps2missions.py PS3_AMERICAN.GXT OUT.GXT --text PS2_AMERICAN.GXT

PS3: these screens were drawn again for touch (buttons to tap, other places, sizes and words, taps instead of the pad). Here the PS2's
commands take the place of the PS3's. What must change so that they run on the PS3:
- a script has 40 variables of its own before the two clocks, not 32: every local variable from 32 on moves 8 places;
- global variables have the PS3's numbers;
- script button 16 (Cross) is 32 and 15 (Triangle) is 35 (as patch_ps2chute.py lets scripts read the pad); where the PS2 asks for
  Cross or Square to know whether the player drives, 72 and 70: the game's own accelerate and brake, whatever button they are on
  (64 + the action's number, patch_ps2menus.py); the d-pad is 40 to 43, L1 R1 38 39, L2 R2 46 47 (SIDES);
- the HUD's colours from the fifth on are one further in the PS3's list;
- the commands that write to the makers' debug file are left out (the poker script would not fit), jumps follow their commands;
- the PS2's pictures that the PS3's game has with another look or not at all come in under the names of PICTURES (gamesteps.py).
The trophies and saves that the PS3 has at these places and the PS2 has not stay (the roulette's trophy is cut from the PS3's script).
A mission has a fixed place in the main script; when the new one is longer it goes to the end of the file and the table of missions
points there (the game reads a mission from its place in this table, always 69000 bytes).
--text: the words of these screens (tables OTB, DS, DSERT5, BOAT, BS, and MAIN for the poker), as the PS2 has them (patch_ps2menus.py draws the buttons
in them)."""
import re, struct, sys, zlib

u = struct.unpack_from
SIZE = {0: 0, 1: 4, 2: 2, 3: 2, 4: 1, 5: 2, 6: 4, 7: 6, 8: 6, 9: 8, 10: 2, 11: 2, 12: 6, 13: 6, 15: 16, 16: 2, 17: 2, 18: 6, 19: 6}
GLOBAL, LOCAL, ARRAY = (2, 7, 10, 12, 16, 18), (3, 8, 11, 13, 17, 19), (7, 8, 12, 13, 18, 19)
# the commands of the two scripts by their number of values
COUNT = {n: k for k, v in {
    0: (0x4E, 0x51, 0xBE, 0xD8, 0x112, 0x16B, 0x1B7, 0x2EB, 0x317, 0x373, 0x38B, 0x391, 0x3A9, 0x3E6, 0x88E, 0x595, 0x5D6, 0x701,
        0x971, 0x253, 0x254, 0x9BE,),
    1: (0x111, 0x4ED, 0x4EE, 0x4EF, 0x633, 0x7D0, 0x93D, 0x977, 0xA48, 0x1, 0x2, 0x4D, 0x50, 0x9B, 0xA6, 0xA9, 0xD6, 0xDF, 0x108, 0x110, 0x118, 0x119, 0x14F, 0x164, 0x1B6, 0x1BD, 0x1C1,
        0x1C2, 0x1C3, 0x1EB, 0x1F0, 0x1F3, 0x1F4, 0x247, 0x248, 0x249, 0x256, 0x299, 0x2A3, 0x2B9, 0x2BF, 0x2D4, 0x30C, 0x318,
        0x341, 0x342, 0x343, 0x345, 0x348, 0x349, 0x366, 0x390, 0x394, 0x396, 0x3A4, 0x3A7, 0x3A8, 0x3CA, 0x3D0, 0x3D1, 0x3D2,
        0x3D5, 0x3D6, 0x3DE, 0x3E0, 0x3E3, 0x3E4, 0x3E5, 0x3F0, 0x40D, 0x459, 0x4BB, 0x4FA, 0x50F, 0x512, 0x541, 0x54C, 0x581,
        0x59D, 0x59E, 0x5EC, 0x60E, 0x615, 0x616, 0x61B, 0x662, 0x687, 0x6D6, 0x707, 0x70C, 0x735, 0x736, 0x792, 0x7A8, 0x7C0,
        0x7C1, 0x7F1, 0x7F2, 0x825, 0x826, 0x844, 0x873, 0x8A8, 0x8A9, 0x8AB, 0x8DA, 0x8F8, 0x90F, 0x968, 0x96A, 0x998, 0x9B9, 0x9BA,
        0x9BD, 0x9D2, 0x9EC, 0x9F5, 0x9FB, 0xA0E, 0xA14, 0xA39,),
    2: (0x2C, 0x68, 0x1B9, 0x513, 0x5A9, 0x706, 0x7CC, 0x4, 0x5, 0x6, 0x7, 0x8, 0x9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19,
        0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2A, 0x2B, 0x2D, 0x2F, 0x30, 0x31,
        0x32, 0x33, 0x35, 0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x42, 0x43, 0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x60, 0x61, 0x62, 0x63, 0x64,
        0x66, 0x67, 0x69, 0x6A, 0x6B, 0x72, 0x77, 0x79, 0x7B, 0x7F, 0x81, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x8B, 0x8C,
        0x8D, 0x8F, 0x91, 0x92, 0x93, 0xAD, 0xC0, 0xDB, 0xE1, 0x109, 0x10A, 0x10B, 0x14C, 0x14E, 0x165, 0x168, 0x16A,
        0x173, 0x174, 0x175, 0x176, 0x177, 0x186, 0x188, 0x18B, 0x1B4, 0x1C0, 0x20A, 0x221, 0x224, 0x227, 0x2E3, 0x2F6, 0x2F7,
        0x323, 0x33F, 0x36A, 0x382, 0x38F, 0x392, 0x39C, 0x3CF, 0x460, 0x496, 0x4A3, 0x4A4, 0x4AF, 0x4BA, 0x4D7, 0x4D8, 0x4E4,
        0x4FE, 0x501, 0x519, 0x555, 0x560, 0x568, 0x5AA, 0x5BA, 0x5D4, 0x5EB, 0x60B, 0x611, 0x618, 0x623, 0x624, 0x627, 0x629,
        0x643, 0x652, 0x653, 0x65D, 0x663, 0x6AB, 0x6BE, 0x729, 0x77D, 0x7D6, 0x7E5, 0x83F, 0x852, 0x860, 0x890, 0x8E6, 0x8F3,
        0x91F, 0x961, 0x967, 0x984, 0x9FD, 0xA09, 0xA10, 0xA17, 0xA1F,),
    3: (0xBA, 0xBB, 0xBC, 0x158, 0x169, 0x1B2, 0x208, 0x209, 0x229, 0x33E, 0x3C3, 0x3CB, 0x477, 0x5D7, 0x6BB, 0x8D6, 0x9DB,),
    4: (0x453, 0xA0, 0xA1, 0xAA, 0xAB, 0x129, 0x160, 0x18A, 0x18C, 0x1BB, 0x1BC, 0x1E3, 0x1E5, 0x2CE, 0x340, 0x362, 0x376, 0x45A,
        0x97A, 0xA0B,),
    5: (0x80A, 0xA5, 0x107, 0x29B, 0x2A7, 0x35C, 0x395, 0x45B, 0x472, 0x494, 0x509, 0x570, 0x60D, 0x7FC, 0x81C, 0x8EE, 0x904,),
    6: (0x9A, 0xA3, 0xB0, 0xEC, 0xEE, 0x15F, 0x1AB, 0x1E8, 0x3BA, 0x4A2, 0x91D, 0x937,),
    7: (0x91C, 0xA3E, 0x400, 0x407, 0x5F8, 0x67A, 0x67E, 0x7E4,),
    8: (0xB1, 0xFE, 0xFF, 0x100, 0x1AC, 0x1AF, 0x1B0, 0x38E,),
    9: (0x38D, 0x5D1, 0x5FE, 0x6D5, 0x8D4,),
    14: (0x804,),
    15: (0x8DB,),
    18: (0x871, 0x872,)}.items() for n in v}
# what the dance and the lowriders use besides
COUNT.update({n: k for k, v in {
    0: (0x954, 0x955), 1: (0x151, 0x3F4, 0x56D, 0x56E, 0x6C9, 0x803, 0x846, 0x94D, 0x94F, 0x952, 0x953, 0x991, 0x9EE, 0xA32),
    2: (0x5E, 0x65, 0x73, 0x137, 0x172, 0x2F2, 0x3BF, 0x3C0, 0x4AE, 0x5AE, 0x665, 0x6D1, 0x6EE, 0x7FF, 0x8BA, 0x8C0, 0x949, 0x94E),
    3: (0x15B, 0x3C4, 0x612, 0x613, 0x61A, 0x62E, 0x96D), 4: (0x4F7, 0x7B1), 5: (0x5A4, 0x7F5), 6: (0x1AD, 0x2AC), 9: (0x812,),
    7: (0x4C4, 0x7D5)}.items() for n in v})
# the card table, the roulette and the wheel of fortune
COUNT.update({n: k for k, v in {
    0: (0x0, 0x15A, 0x86A, 0x8FE, 0xA2B, 0x76F), 1: (0x3AD, 0x44B, 0x989, 0xA2A, 0x3EE, 0x41D, 0x1C4, 0x2CC),
    2: (0x41, 0x5D, 0x638, 0x639, 0x6D, 0xA0A, 0x44, 0x74, 0x750, 0x5F, 0x664, 0x90, 0x97B), 3: (0x454, 0x463, 0x947),
    4: (0x6BA,), 5: (0x9D6, 0x471), 8: (0x1A6,), 9: (0x605,)}.items() for n in v})
# the pool table and the lowriders' contest
COUNT.update({n: k for k, v in {
    0: (0x8F5, 0x8F6,),
    1: (0x647, 0x65C, 0x732, 0x733, 0x75C, 0x77E, 0x900, 0x96E, 0x9D8, 0x9FE, 0xA3F,),
    2: (0x26, 0x27, 0x71, 0x75, 0xD9, 0x1FB, 0x226, 0x2A9, 0x2AA, 0x3A2, 0x3FE, 0x418, 0x431, 0x51A, 0x51C, 0x550, 0x5A8, 0x5B9, 0x5CD,
        0x60A, 0x619, 0x65E, 0x70B, 0x737, 0x837, 0x8D2, 0x8FF, 0x908, 0x909, 0x917,),
    3: (0x159, 0x393, 0x430, 0x432, 0x604, 0x614, 0x655, 0x68D, 0x68E, 0x77A, 0x836, 0x83A, 0xA08,),
    4: (0x381, 0x59F, 0x5A2, 0x5A6, 0x5A7, 0x677, 0x6C7,),
    5: (0x6A9,),
    6: (0x52, 0x2AB, 0x42B, 0x5D3, 0x75A, 0x830,),
    8: (0x464,),
    10: (0x5B0, 0x70A,)}.items() for n in v})
DEBUG = {0x3A7, 0x3A8, 0x3A9, 0x5B6, 0x65D, 0x65E, 0x662, 0x663, 0x664, 0x86A}       # 0x5B6: 128 letters without a kind
GOTO, SPRITE, BUTTON, SWITCH = (2, 0x4D, 0x50, 0x707), 0x38F, 0xE1, {0x871: 3, 0x872: 1}
HUD_COLOUR = 0x904
HELP_NUMBER, STAKES = 0x513, (1, 5, 10, 20, 50)          # PRINT_HELP_FOREVER_WITH_NUMBER, what a slot machine costs
NEW, NEW_STREAMED, MAIN_PLACES = 0x4F, 0x913, {100094: 106212, 108477: 115276, 119408: 126276, 120147: 127015, 120249: 127208}
#   START_NEW_SCRIPT, and the parts of the main script that are started: the slot machine's, the dancing
#   cars, a spoken line and its end, the beat bar
PICTURES = {"BACKBET": "2BACKB", "BUTNA": "2BUTA", "BUTNAO": "2BUTAO", "BUTNB": "2BUTB", "BUTNBO": "2BUTBO", "BUTNC": "2BUTC",
            "RIC1": "2RIC1", "RIC2": "2RIC2", "RIC3": "2RIC3", "RIC4": "2RIC4", "RIC5": "2RIC5",
            "BRONZE": "2BRONZ", "SILVER": "2SILVR", "GOLD": "2GOLD", "BRFLY": "2BRFLY", "SILFLY": "2SILFL", "GOLFLY": "2GOLFL",
            "NAWARD": "2NAWAR", "NAWTXT": "2NAWTX", "RIBB": "2RIBB", "TVBASE": "2TVBAS"}
# the four schools: numbers of sounds that the PS3 changed, and of keys of a keyboard (USB numbers on the PS2)
SOUNDS = {31400: 3800, 28200: 23000, 32000: 6200, **{35602 + i: 26002 + i for i in range(5)},
          **{n: 29618 + i for i, n in enumerate((4811, 4840, 4841, 4812, 4813, 4842, 4814, 4815, 4816, 4817, 4843, 4818))}}
# the pad's buttons as patch_ps2chute.py and patch_ps2menus.py number them (32 + the number in the PS3's own list): L1 L2 R1 R2, the
# D-pad; the PS3 never fills the numbers of the PS2
SIDES = {4: 38, 5: 46, 6: 39, 7: 47, 8: 40, 9: 41, 10: 42, 11: 43}
PAD = {**SIDES, 14: 34, 15: 35, 16: 32, 17: 33}     # the dance and the casino's tables: the four buttons themselves
# The pool table and the lowriders' contest: the sticks (0 to 3), START and SELECT, L3 and R3 too
GAMES = {**PAD, 0: 0, 1: 1, 2: 2, 3: 3, 12: 36, 13: 37, 18: 44, 19: 45}
KEYBOARD, SOUND, SAY, TALK, AT_PLACE, LINE = (0x735, 0x736), 0x18C, 0x9D6, (0x3CF, 0x4AF), 0x97A, 0x4AE
TROPHY, SAVE = bytes.fromhex("8e0a040f"), bytes.fromhex("770a0402")


def commands(d, size):
    """[(place, command, [(place of a value, kind)], end)]"""
    out, o = [], 0
    while o < size:
        op, p, vals = u("<H", d, o)[0], o + 2, []
        if op == 0x5B6:
            p += 128
        elif op in (NEW, NEW_STREAMED):                                 # as many values as it likes, then a 0
            while d[p]:
                vals.append((p, d[p]))
                p += 1 + SIZE[d[p]]
            p += 1
        else:
            for _ in range(COUNT[op & 0x7FFF]):
                vals.append((p, d[p]))
                p += 2 + d[p + 1] if d[p] == 14 else 1 + SIZE[d[p]]
        out.append((o, op, vals, p))
        o = p
    assert o == size, (o, size)
    return out


def port(d, size, var, extra=None, school=False, local=lambda n: n + 8 if n >= 32 else n, pad=None, talk=None, main=None, lines=None):
    """the PS2's script d for the PS3; var: global number -> bytes of the value's kind and number; extra {place: bytes put before};
    pad: other numbers for the buttons; talk: what is added to the numbers of spoken lines; lines: what is added to those that go to
    the script which speaks them; main: a part of the main script, whose
    jumps count from the file's start: (its place in the PS2's, in the PS3's)"""
    out, place, jumps, fixed = bytearray(), {}, [], []
    cmds = commands(d, size)
    # Cross with Square next to it: "is the player driving?"; elsewhere a button of a menu
    press = {o: d[vals[1][0] + 1] for o, op, vals, _ in cmds if op & 0x7FFF == BUTTON and vals[1][1] == 4}
    drive = {o for i, (o, *_) in enumerate(cmds) if press.get(o) in (14, 16)
             and any(press.get(c[0]) == 30 - press[o] for c in cmds[max(i - 1, 0):i + 2])}
    for o, op, vals, end in cmds:
        place[o] = len(out)
        if extra and o in extra:
            more, inside = extra[o] if isinstance(extra[o], tuple) else (extra[o], ())
            fixed += [(len(out) + p, len(out) + t) for p, t in inside]
            out += more
        if op & 0x7FFF in DEBUG:
            continue
        if op == HELP_NUMBER:       # a message with a number: the PS3 has the command switched off and does not even read its values
            assert d[o + 2:end - 2] == b"\x09SLOT_02\0\x03" and jumps is not None
            for n in STAKES:        # one message for each: if (14@ == n) message
                test = b"\xd6\0\x04\0\x39\0\x03" + d[end - 2:end] + bytes([4, n]) + b"\x4d\0\x01"
                say = b"\x12\x05\x0e" + bytes([len("SLOTP%d" % n)]) + b"SLOTP%d" % n
                out += test + struct.pack("<i", -(len(out) + len(test) + 4 + len(say))) + say
            continue
        out += struct.pack("<H", AT_PLACE) if school and op == SOUND else d[o:o + 2]
        to = [0] if op in GOTO else range(SWITCH[op], 18, 2) if op in SWITCH else ()
        for i, (p, k) in enumerate(vals):
            q = p + (2 + d[p + 1] if k == 14 else 1 + SIZE[k])
            v = bytearray(d[p:q])
            if i in to:
                t = u("<i", v, 1)[0] if k == 1 else 1
                if main:
                    t = main[0] - t
                assert k == 1 and -size < t <= 0 or op in SWITCH and t == 1, (o, t)
                jumps.append((len(out) + 1, -t))
            elif k in GLOBAL or k in LOCAL:
                n = u("<H", v, 1)[0]
                kind, n = var(k, n) if k in GLOBAL else (k, local(n))
                v[0] = kind
                struct.pack_into("<H", v, 1, n)
                if k in ARRAY:
                    n = u("<H", v, 3)[0]
                    kind, n = var(2, n) if v[6] & 0x80 else (3, local(n))
                    v[6] = v[6] & 0x7F | (0x80 if kind == 2 else 0)
                    struct.pack_into("<H", v, 3, n)
            elif op & 0x7FFF == BUTTON and i == 1:
                assert k == 4
                v[1] = pad[v[1]] if pad else {16: 72, 14: 70}[v[1]] if o in drive else {**SIDES, 16: 32, 15: 35, 17: 65}.get(v[1], v[1])
            elif op == HUD_COLOUR and i == 0:       # the PS3 has one more colour in its list, the fifth
                assert k == 4
                v[1] += v[1] > 3
            elif op == NEW and i == 0:
                struct.pack_into("<i", v, 1, MAIN_PLACES[u("<i", v, 1)[0]])
            elif op & 0x7FFF in KEYBOARD and k == 4:        # letters, digits, the space bar, and the keys that have no letter
                n = v[1]
                v = bytearray(b"\x05" + struct.pack("<h", 32 if n == 44 else n + (61 if n < 30 else 19 if n < 79 else 49)))
            elif op == LINE and i == 1 and lines:
                assert k == 5 and lines < 32768 - u("<h", v, 1)[0]
                struct.pack_into("<h", v, 1, u("<h", v, 1)[0] + lines)
            elif op in (TALK[0], SAY) and i == 1 and talk and k in (1, 5):
                n = u("<i" if k == 1 else "<H", v, 1)[0]
                if n != 65535:
                    small = -32768 <= n + talk < 32768
                    v = bytearray((b"\x05" if small else b"\x01") + struct.pack("<h" if small else "<i", n + talk))
            elif op in TALK and i == 1 and school and k in (1, 5):
                n = u("<i" if k == 1 else "<h", v, 1)[0]
                v = bytearray(b"\x01" + struct.pack("<i", SOUNDS[n]))
            elif op == SPRITE and i == 1:
                name = bytes(v[2:] if k == 14 else v[1:]).split(b"\0")[0].decode()
                if name in PICTURES:
                    new = PICTURES[name].encode()
                    v = bytearray(b"\x0e" + bytes([len(new)]) + new)
            out += v
        if op in (NEW, NEW_STREAMED):
            out += b"\0"
    for a, t in fixed:
        struct.pack_into("<i", out, a, -t)
    for a, t in jumps:
        struct.pack_into("<i", out, a, main[1] + place[t] if main else -place[t])
    return bytes(out)


def horse_var(k, n):
    assert n in (8, 12) or 64 <= n <= 1664, n
    return k, n if n < 64 else n - 4


def other_var(k, n):
    if n < 64: return k, n
    for a, b, more in ((64, 2832, -4), (5988, 6040, 5548), (7464, 8804, 5552), (13580, 13892, 5544), (20708, 20864, 5544),
                       (29664, 33088, 5476), (37912, 38040, 5440), (38044, 38084, 5444)):
        if a <= n <= b: return k, n + more
    raise AssertionError(n)


# The dance's own script, and the lowriders' contest: in the PS3's hits counted from further off, the notes went to another list
def dance_var(k, n):
    if n < 64: return k, n
    if n < 768: return k, n - 4
    if 21176 <= n <= 21372: return k, n + 5544
    return k, {4172: 4228, 4176: 4244, 38104: 43548, 38108: 43552, 38112: 43556}[n]


def low_var(k, n):
    if n < 64: return k, n
    if n < 768: return k, n - 4
    if 4068 <= n <= 4140: return k, n + (32 if n < 4124 else 36)
    return k, {4172: 4228, 4176: 4244}[n]


def table_var(k, n):
    if n < 64: return k, n
    for a, b, more in ((64, 2832, -4), (4996, 5024, 100), (6092, 6092, 5548), (13580, 15700, 5544), (33588, 34240, 5476), (36280, 37876, 5440)):
        if a <= n <= b: return k, n + more
    raise AssertionError(n)


# The pool table (8) and the lowriders' contest (9): what is added to their spoken lines, a word of the PS3's, and what only the PS3 has
GAME_MISSIONS = {8: ("pool", 6200, b"PLHID1", {24816: bytes.fromhex("8e0a040a")}), 9: ("lowriders' contest", 13600, b"WAGRHID", {9453: bytes.fromhex("770a0401")})}


def game_var(k, n):
    if n < 64: return k, n
    for a, b, more in ((64, 2832, -4), (4068, 4123, 32), (4124, 4140, 36), (4172, 4172, 56), (4176, 4176, 68), (7464, 8804, 5552),
                       (13580, 15700, 5544), (25768, 25884, 5476), (36280, 37876, 5440)):
        if a <= n <= b: return k, n + more
    raise AssertionError(n)


def roulette_trophy(d):
    """the PS3's test at the end of the roulette's count (black and red covered, nothing else): its commands and their jumps, for
    any place in the script; it uses the script's own variables 31..34, which the PS2's script leaves free"""
    end = d.index(bytes.fromhex("8e0a0411")) + 4
    at = d.rindex(bytes.fromhex("0b01020800032200"), 0, end)
    block, jumps, o = bytearray(d[at:end]), [], 0
    while o < len(block):
        op, p = u("<H", block, o)[0], o + 2
        for _ in range({0x10B: 2, 0xA8E: 1}.get(op) or COUNT[op & 0x7FFF]):
            if op in GOTO: jumps.append((p + 1, -u("<i", block, p + 1)[0] - at))
            p += 1 + SIZE[block[p]]
        o = p
    assert o == len(block) and all(0 <= t <= o for _, t in jumps)
    return bytes(block), jumps


TABLES = {"blackj": -24600, "roulette": 0, "wheelo": 3600}      # what the numbers of their spoken lines moved by
LOW = (108477, 119408, 115276, 126276)          # LOWGAME in the PS2's main script and in the PS3's


# The driving, flying, boat and bike schools: {mission: {place in the PS2's: what only the PS3 has there (saves, trophy)}}
SCHOOLS = {71: {11: "UU", 24493: "UU", 24513: "TT"}, 83: {29992: "TT"}, 119: {11: "SS", 37331: "SS", 37333: "TT"},
           120: {11: "SS", 11898: "SS", 11925: "TT"}}
ONLY_PS3 = {"SS": bytes.fromhex("770a0402"), "UU": bytes.fromhex("6f0a0401"), "TT": bytes.fromhex("8e0a0417")}


# The poker's own numbers: the PS3's block for them is 40 bytes shorter. Ten single ones become variables of the script itself.
POKER = (35300, 36280)


def poker_vars(d, size):
    arrays, single = {}, set()
    for o, op, vals, _ in commands(d, size):
        for p, k in vals:
            if k in GLOBAL:
                n = u("<H", d, p + 1)[0]
                if k in ARRAY:
                    arrays[n] = max(arrays.get(n, 0), d[p + 5])
                    if d[p + 6] & 0x80: single.add(u("<H", d, p + 3)[0])
                else:
                    single.add(n)
    inside = {n + 4 * i for n, c in arrays.items() for i in range(c)}
    mine = sorted(n for n in single - inside if 35476 < n < POKER[1])[:10]
    assert len(mine) == 10
    own = {n: 27 + i for i, n in enumerate(mine)}

    def var(k, n):
        if n < 64: return k, n
        if n < 2000: return k, n - 4
        if n in own:
            assert k == 2
            return 3, own[n]
        if n >= POKER[1]: return k, n + 5440
        assert n >= POKER[0]
        return k, n + 5480 - 4 * sum(m < n for m in mine)
    return var


def missions(m):
    """(place of the table, places of the missions, place of the size of the main part)"""
    a = 0
    for _ in range(2):
        a = u("<i", m, a + 3)[0]
    main, _, n = u("<IIH", m, a + 8)
    at = m.index(struct.pack("<I", main), a + 12)
    return at, u("<%dI" % n, m, at)


def row(d, name):
    for i in range(u("<I", d, 4)[0]):
        if d[16 + 32 * i:40 + 32 * i].split(b"\0")[0].lower() == name:
            a, n, _ = u("<IHH", d, 8 + 32 * i)
            return a * 2048, n * 2048
    raise AssertionError("no %s" % name.decode())


def place_mission(m, i, new, mark, name):
    table, ours = missions(m)
    a, room = ours[i], min(x for x in ours + (len(m),) if x > ours[i]) - ours[i]
    if m[a:a + len(new)] == new:
        print("%s: already done" % name)
        return
    assert mark in m[a:a + room], "not the PS3's %s" % name
    if len(new) > room:
        a = len(m)
        m += new
        struct.pack_into("<I", m, table + 4 * i, a)
    else:
        m[a:a + room] = new.ljust(room, b"\0")
    print("%s: %d bytes for %d%s" % (name, len(new), room, "" if len(new) <= room else ", at the end"))


def lowriders(m, q):
    a, b, at, end = LOW
    new = port(q[a:b], b - a, low_var, school=True, pad=PAD, main=(a, at))
    if m[at:at + len(new)] == new:
        print("lowriders: already done")
        return
    head = b"\xa4\x03\x09LOWGAME\0"
    assert new.startswith(head) and m[at:].startswith(head) and m[end:].startswith(b"\xa4\x03\x09AUDIOL\0"), "not the PS3's main script"
    assert len(new) <= end - at, len(new)
    assert not any(m[i + 1] == 0 and m[i + 2] == 1 and at < u("<i", m, i + 3)[0] < end
                   for i in (*range(at - 7), *range(end, len(m) - 7)) if m[i] in (2, 0x4D, 0x50, 0x4F)), "a jump into the lowriders"
    m[at:end] = new.ljust(end - at, b"\0")
    print("lowriders: %d bytes for %d" % (len(new), end - at))


def main(img, img_out, scm, scm_out, ps2_scm, ps2_img):
    d, m, q, w = (bytearray(open(p, "rb").read()) for p in (img, scm, ps2_scm, ps2_img))
    # the betting shop
    _, theirs = missions(q)
    old = bytes(q[theirs[7]:theirs[8]])
    won = next(o for o, op, vals, _ in commands(old, len(old)) if op == 0x627 and old[vals[0][0] + 1] == 38)
    new = port(old, len(old), horse_var, {won: TROPHY})
    place_mission(m, 7, new, b"RACINGSCREENBG", "betting shop")
    for n, extra in SCHOOLS.items():
        old = bytes(q[theirs[n]:min(x for x in theirs + (len(q),) if x > theirs[n])])
        place_mission(m, n, port(old, len(old), other_var, {o: ONLY_PS3[x] for o, x in extra.items()}, True), b"TVBASE", "school %d" % n)
    for n, (name, lines, mark, extra) in GAME_MISSIONS.items():
        old = bytes(q[theirs[n]:min(x for x in theirs + (len(q),) if x > theirs[n])])
        place_mission(m, n, port(old, len(old), game_var, extra, pad=GAMES, lines=lines), mark, name)
    lowriders(m, q)
    # the scripts of their own: poker and slot machines, the airports, the dance
    for name, mark in (("dance", b"DNC_001"), ("vidpok", b"VP22"), ("planes", b"PLHID12"), ("slot_machine", b"SLOT1DX"),
                       ("blackj", b"BJ_1AX"), ("roulette", b"SLOT06X"), ("wheelo", b"WOF06AX")):
        a, size = row(w, name.encode() + b".scm")
        old = bytes(w[a:a + size]).rstrip(b"\0") + b"\0"
        old = old[:-1] if old[-3:-1] == b"\x4e\0" else old
        while True:             # the last command is TERMINATE_THIS_SCRIPT, whose number ends in 0
            try:
                commands(old, len(old))
                break
            except (IndexError, KeyError, AssertionError, struct.error):
                old = old[:-1]
                assert len(old) > size - 4000
        var, extra, more = other_var, None, {}
        if name == "dance":
            var, more = dance_var, {"pad": PAD, "talk": -29000}
        if name in TABLES:
            var, more = table_var, {"pad": PAD, "talk": TABLES[name]}
        if name == "vidpok":
            var = poker_vars(old, len(old))
        if name == "vidpok" or name in TABLES:
            press = next(o for o, op, vals, _ in commands(old, len(old)) if op == BUTTON) + 13  # after the first test of the button
            assert press in {c[0] for c in commands(old, len(old))}
            extra = {press: SAVE}
        a, room = row(d, name.encode() + b".scm")
        if name == "roulette":
            cs = commands(old, len(old))
            extra[max(c[0] for c, n in zip(cs, cs[1:]) if c[1] == 0x51 and n[1] == 0x340)] = roulette_trophy(bytes(d[a:a + room]))
        new = port(old, len(old), var, extra, **more)
        at = -1
        while True:             # its line in the table of these scripts: name (20 letters), place, size
            at = m.index(name.upper().encode() + b"\0", at + 1)
            have = u("<I", m, at + 24)[0]
            if m[at:at + 20].rstrip(b"\0") == name.upper().encode() and 0 < have <= room:
                break
        if d[a:a + have] == new:
            print("%s: already done" % name)
        else:
            assert mark in d[a:a + have], name
            if len(new) > room:                             # its directory line (place, size in blocks of 2048) goes to the end
                assert len(d) % 2048 == 0
                a, room = len(d), -(-len(new) // 2048) * 2048
                i = next(i for i in range(u("<I", d, 4)[0]) if d[16 + 32 * i:40 + 32 * i].split(b"\0")[0].lower() == name.encode() + b".scm")
                struct.pack_into("<IH", d, 8 + 32 * i, a // 2048, room // 2048)
                d += bytes(room)
            d[a:a + room] = new.ljust(room, b"\0")
            struct.pack_into("<I", m, at + 24, len(new))
            print("%s: %d bytes for %d" % (name, len(new), have))
    open(img_out, "wb").write(d)
    open(scm_out, "wb").write(m)


# ---- the words ----
TABLE_WORDS = ("BJ_1A BJ_1B BJ_1C BJ_1D BJ_1E BJ_H1 BJ_H2 BJ_H3 BJ_H4 BJ_H5 WOF_06A WOF_06B WOF_06C WOF_06D WOF_06E WOF_06 WOF_09 WOFHD01 "
               "SLOT_06 SLOT_07 SLOT_08 SLOT_09 SLOT_10 ROUHELP X_CONT").split()
KEYS = {"OTB": ("XSELECT", "TRIEXIT", "TRIBACK", "DPADNUD", "DPADNAV", "YOURSTK", "YOUWIN", "XTOCONT"),
        "MAIN": (*TABLE_WORDS, *("DNC_%03d" % n for n in range(5, 12)), "DNC_H1", "DNC_H2", "VP01", "VP02", "VP03", "VP04", "VP17", "PLA_11", "PLA_12", "PLA_23", "PLA_24") + tuple("SLOTP%d" % n for n in STAKES),
        "DS": ("DS1_10 DS1_23 DS1_28 DS1_29 DS1_30 DS1_33 DS1_45 DS1_5 DS1_6 DS1_60 DS1_61 DS1_63 DS1_64 DS1_7 DS1_72 DS1_73 DS1_88 "
               "DSREVE DSTART").split(),
        "DSERT5": ("DES5_1A DES5_1B DES5_1C DES5_1G DES5_1H DES5_1J DES5_2D DES5_2E DES5_2G DES5_2I DES5_2J DES5_3C DES5_3E DES5_3F "
                   "DES5_7A DES5_7C DES5_7D DES5_7F DES5_7G DES5_7H DES5_7I DES5_8A DES5_8C DES5_8D DES5_8E DES5_8G DES5_9B DES5_AA "
                   "DES5_AB DES5_AC DES5_BB DES5_BC DES5_CA DES5_CE DES5_CF DES5_CI DES5_FI DES5_FJ DES5_FL DES5_FM DES5_MD DES5_MJ "
                   "DES5_S3 DES5_S8 DES5_S9 DES5_SE DES5_T4").split(),
        "BOAT": ("BOAT_10 BOAT_11 BOAT_46 BOAT_47 BOAT_7 BOAT_73 BOAT_74 BOAT_9 BOAT_A4 BOAT_A5 BOAT_B4 BOAT_B5 BOAT_H2").split(),
        "POOL": [*("FOUL%d" % n for n in range(1, 7)), "PL_01", "PL_03", *("PL_H%d" % n for n in (1, 3, 4, 5, 6, 7, 8, 9))],
        "LOWR": ("LOW_26", "LOW_37"),
        "BS": "BS_A_1 BS_B_1 BS_C_1 BS_D_1 BS_X04 BS_X05 BS_Y_1 BS_Y_2 BS_Y_3 BS_Y_5".split()}
# While driving the picture is that of the button which does the thing in the chosen controls, not always the PS2's
DOES = {"x": "accelerate", "q": "brake", "j": "handbrake", "c": "explicit_toggle_landing_gear", "m": "vehicle_turret_left",
        "v": "vehicle_turret_right", "k": "air_gun", "o": "rocket"}
MENU = ("OTB", "MAIN", "POOL", "LOWR", "DS1_63", "DS1_64", "DES5_FL", "DES5_FM", "DES5_S8", "DES5_S9", "DES5_SE", "BOAT_73", "BOAT_74", "BOAT_H2",
        "BS_X04", "BS_X05")
key = lambda k: zlib.crc32(k.encode()) ^ 0xFFFFFFFF


def tables(d):
    """[(name, first letters of the table, [(place, hash)], letters)] and the bits of a letter"""
    at = d.index(b"TABL")
    out = []
    for o in range(at + 8, at + 8 + u("<I", d, at + 4)[0], 12):
        name, a = bytes(d[o:o + 8]).split(b"\0")[0].decode(), u("<I", d, o + 8)[0]
        k = a if d[a:a + 4] == b"TKEY" else a + 8
        assert d[k:k + 4] == b"TKEY", name
        n = u("<I", d, k + 4)[0]
        t = k + 8 + n
        assert d[t:t + 4] == b"TDAT", name
        out.append((name, bytes(d[a:k]), [u("<II", d, k + 8 + i) for i in range(0, n, 8)], bytes(d[t + 8:t + 8 + u("<I", d, t + 4)[0]])))
    return out, u("<H", d, 2)[0]


def word(data, a, bits):
    step = bits // 8
    e = a
    while data[e:e + step] != bytes(step): e += step
    return data[a:e].decode("utf-16le" if bits == 16 else "latin1")


def text(gxt, out, ps2):
    d = open(gxt, "rb").read()
    ours, bits = tables(d)
    theirs, his = tables(open(ps2, "rb").read())
    theirs, changed = {t[0]: ({h: a for a, h in t[2]}, t[3]) for t in theirs}, 0
    assert bits == 16
    new = []
    for name, head, keys, data in ours:
        keys, data = {h: a for a, h in keys}, bytearray(data)
        for k in KEYS.get(name, ()):
            s = word(theirs[name][1], theirs[name][0][key("SLOT_02" if k[:5] == "SLOTP" else k)], his)
            if k[:5] == "SLOTP":
                assert "~1~" in s
                s = s.replace("~1~", k[5:])
            if name == "MAIN":                  # the PS3 knows the small letters only
                s = re.sub("~[A-Z]~", lambda t: t[0].lower(), s.replace(" ~N~", "~n~"))
            if name not in MENU and k not in MENU:
                if k == "DS1_28":           # looking back
                    s = s.replace("~M~", "~m~~widget_look_left~").replace("~V~", "~m~~widget_look_right~")
                s = re.sub("~([xqjcmvko])~(?!~widget)", lambda t: "~m~~widget_%s~" % DOES[t[1].lower()], s, flags=re.I)
            if key(k) in keys and word(data, keys[key(k)], 16) == s:
                continue
            keys[key(k)] = len(data)
            data += s.encode("utf-16le") + b"\0\0"
            changed += 1
        data += bytes(-len(data) % 4)
        new.append((name, head, keys, data))
    at = d.index(b"TABL")
    rows, body, a = b"", b"", at + 8 + 12 * len(new)
    for name, head, keys, data in new:
        rows += struct.pack("<8sI", name.encode(), a + len(body))
        body += head + b"TKEY" + struct.pack("<I", 8 * len(keys)) + b"".join(struct.pack("<II", keys[h], h) for h in sorted(keys))
        body += b"TDAT" + struct.pack("<I", len(data)) + data
    open(out, "wb").write(d[:at] + b"TABL" + struct.pack("<I", len(rows)) + rows + body if changed else d)
    print("words of these screens: %s" % (changed or "already done"))


if __name__ == "__main__":
    text(*sys.argv[1:3], sys.argv[4]) if sys.argv[3] == "--text" else main(*sys.argv[1:])
