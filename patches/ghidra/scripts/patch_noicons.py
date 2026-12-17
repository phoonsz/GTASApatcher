"""No mobile touch icons on screen (2026-12-16). Args: IN.ELF OUT.ELF

The PS3 port keeps the mobile touch interface (android FrontEnd/TouchInterface.cpp, CTouchInterface). Its widgets are
made by CTouchInterface::CreateAll 0xfc428 (textures named by 0xffa30, 0x80 bytes per widget from 0x78971c) and live in
m_pWidgets 0x789428 (0xbd entries; the PS3 enum is the android one up to 0x9e, then one lower: WIDGET_REPLAY is
missing, so 0x9f PLAYER_INFO, 0xa0 RADAR, 0xa1 HELP_TEXT, 0xa2 TAP_METER ... 0xba PARACHUTE, 0xbb TATTOO_PREVIEW,
0xbc SAVE_NOTIFICATION). Widget fields: +4 HID mapping, +0x80 flags (0x10 DRAW_AFTER_FADE, 0x400
RENDER_WHEN_IMPLEMENT_HID, 0x800 DRAW_HELP_ICON), +0x4d enabled, +0x4e cached enabled, vtable +0x14 Draw.

CTouchInterface::DrawAll(bool bAfterFade) 0x100318 draws widget i when CHID::Replaces(mapping) 0xdea20 is false (the
pad has no button for it, or the mapping is one the joystick never "replaces": mission start/cancel, accept, cancel,
menu left/right, gym, gang, blackjack, bets, magnet, grab, stinger, vital stats, zoom ...) or when the widget has flag
0x400 (mission start/cancel incl. vigilante, minigame start/cancel, purchase, vehicle bomb, grab, magnet, stinger,
store / race / gym / roulette / bet / blackjack / school / gambling buttons, train next station, heli magnet,
parachute). Those are the round mobile buttons with a pad glyph on their corner. The PS3 build already skips
0x25-0x29 (arcade, skip cutscene), 0x2b (tap meter button), 0x30/0x31 (gym), 0x69-0x6f (gang) and 0xa2 (tap meter)
with a chain of compares at 0x100428..0x1004ac.

Change: the word at 0x100428 (`cmpwi cr6,r25,0x31`, first of that chain) becomes `b CAVE`. CAVE tests bit r25 of a
0xbd-bit table (in this script's slot): set -> 0x1004d8 (no Draw; the cached-enabled copy still runs, as for the
stock exclusions), clear -> 0x1004b0 (the virtual Draw call). The table = the stock exclusions + every touch button.
Input is untouched: the actions are read by CWidget::IsReleased/IsTouched -> CHID (the pad tables, patch_controls),
CWidget::Update still runs, and the PS3 has no touch screen, so no drawn widget ever added an action.
Help text glyphs (~widget_...~ through CWidget::DrawHelpIcon) and CHud are not on this path and stay.
Registers: r3/r5/r6/cr0 only; at 0x1004b0 r3 and r5 are rewritten before use, at 0x1004d8 r3 is reloaded, cr0 is
next set at 0x1004e8; cr1/cr6/cr7 were only read by the replaced chain.
Kept (drawn as before): info and menu widgets (map 0x96, cheat lists 0x97-0x9b, shop 0x9c, player info, radar, help
text, mission timers, racing, results, wager, pool, vital stats, roulette spin, poker payout, save notice), the
driving/flight/boat/bike school menu (0x4b-0x56), video poker 0x79-0x86 and inside-track betting 0x87-0x95 screens,
and the touch regions (they have no sprite or draw only under a finger)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

HOOK = 0x100428      # cmpwi cr6, r25, 0x31
DRAW = 0x1004b0      # ori r3, r4, 0 (start of the virtual Draw call)
SKIP = 0x1004d8      # lbz r3, 0x4d(r4) (cached-enabled copy, no Draw)
NUM = 0xbd

STOCK = [0x25, 0x26, 0x27, 0x28, 0x29, 0x2b, 0x30, 0x31, 0x69, 0x6a, 0x6b, 0x6c, 0x6d, 0x6e, 0x6f, 0xa2]
REMOVE = (
    list(range(0x00, 0x23))     # enter car .. swim: driving, attack, horn, phone, gift, kiss, hydraulics, crane drop,
                                # drop item, vehicle shoot, cam toggle, targeting, VC shoot, air gun, rocket,
                                # vehicle bomb, turrets, purchase, swap weapons, nitro, sprint, crouch, dive, swim
    + list(range(0x2a, 0x40))   # train next station, crane up/down, heli magnet up/down, zoom in/out, race left/right,
                                # store accept/cancel/back/buy, roulette arrows, place/remove bet
    + list(range(0x40, 0x4b))   # steering / touch layout selection, grab, magnet, stinger, mission start, vigilante
                                # start, mission cancel, vigilante cancel, minigame start, minigame cancel
    + list(range(0x57, 0x5f))   # basketball shoot/trick, gambling quit/continue, blackjack split/double/hit/stand
    + list(range(0x61, 0x67))   # rhythm up/down/left/right/select/exit (lowrider and dance)
    + [0x71, 0x72]              # vehicle slider buttons
    + list(range(0x73, 0x79))   # wheel of fortune bets
    + [0xba]                    # parachute
)
BITS = sorted(set(STOCK) | set(REMOVE))
assert max(BITS) < NUM

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
written = set()


def get(va):
    return struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]


def put(va, w, old):
    assert get(va) == old, "%x: %08x, expected %08x" % (va, get(va), old)
    assert va not in written
    written.add(va)
    struct.pack_into(">I", d, cavelib.fileoff(d, va), w)


def b(frm, to):
    return 0x48000000 | ((to - frm) & 0x3FFFFFC)


# the original DrawAll words this patch relies on
for va, w in ((0x100390, 0x7F7A07B4),   # extsw r26, r27  (loop top)
              (0x100394, 0x7C9DD02E),   # lwzx r4, r29, r26
              (0x100424, 0x40820000 | (0x1004d8 - 0x100424)),  # bne -> SKIP (draw-after-fade test)
              (HOOK, 0x2F190031),       # cmpwi cr6, r25, 0x31
              (0x10042c, 0x2F9900A2),   # cmpwi cr7, r25, 0xa2
              (0x1004ac, 0x41860000 | (SKIP - 0x1004ac)),      # beq cr1, SKIP (last stock compare)
              (DRAW, 0x60830000),       # ori r3, r4, 0
              (0x1004b4, 0x80840000),   # lwz r4, 0(r4)
              (0x1004bc, 0x80840014),   # lwz r4, 0x14(r4)  (vtable Draw)
              (0x1004c0, 0x80A40000),   # lwz r5, 0(r4)
              (SKIP, 0x8864004D),       # lbz r3, 0x4d(r4)
              (0x1004e8, 0x2C1900BD)):  # cmpwi r25, 0xbd
    assert get(va) == w, "%x: %08x, expected %08x (not the original DrawAll)" % (va, get(va), w)

table = bytearray((NUM + 7) // 8)
for i in BITS:
    table[i >> 3] |= 0x80 >> (i & 7)

at = cavelib.cave(d)
TABLE = at + 10 * 4
hi, lo = (TABLE + 0x8000) >> 16, TABLE & 0xFFFF
rlwinm = lambda a, s, sh, mb, me: 21 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1
code = [
    15 << 26 | 3 << 21 | hi,             # lis    r3, TABLE@ha
    14 << 26 | 3 << 21 | 3 << 16 | lo,   # addi   r3, r3, TABLE@l
    rlwinm(5, 25, 29, 3, 31),            # srwi   r5, r25, 3
    31 << 26 | 5 << 21 | 3 << 16 | 5 << 11 | 87 << 1,   # lbzx r5, r3, r5
    rlwinm(6, 25, 0, 29, 31),            # clrlwi r6, r25, 29  (bit 0..7, MSB first)
    31 << 26 | 5 << 21 | 5 << 16 | 6 << 11 | 24 << 1,   # slw r5, r5, r6
    28 << 26 | 5 << 21 | 5 << 16 | 0x80, # andi.  r5, r5, 0x80
    0x41820008,                          # beq    +8  (bit clear -> draw)
    b(at + 8 * 4, SKIP),                 # b      SKIP
    b(at + 9 * 4, DRAW),                 # b      DRAW
]
blob = b"".join(struct.pack(">I", w) for w in code) + bytes(table)
cavelib.commit(d, at, blob)
put(HOOK, b(HOOK, at), 0x2F190031)
open(dst, "wb").write(d)
print("noicons: hook %x -> %x, table %x (%d widgets hidden: %s)" % (
    HOOK, at, TABLE, len(BITS), " ".join("%x" % i for i in BITS)))
