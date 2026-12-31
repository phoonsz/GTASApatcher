"""Controls for the PS3 EBOOT: the menu's control scheme picks "Definitive" or "Classic" (3.0 2026-12-16; 2.0 and 1.0
fixed one scheme: patch_controls.v2.py / .v1.py; 3.1 and 3.2 2026-12-23: sections 7-10, 3.0 / 3.1 are
patch_controls.v3.0.py / .v3.1.py). Args: IN.ELF OUT.ELF (no options).

PS3 gameplay input is the mobile CHID mapping table (button -> action), built by CHID::CheckForInputChange 0xdddcc from
the "Control Scheme" setting (value at 0x7e5810 = 0x7e53c8 + 0x448; android MobileSettings 34, menu row "FEA_CSC"):
  1 -> FUN_000e4e80 "ButtonsPS3" classic table (vtable 0x73b158), else FUN_000e5a78 "Standard" table (vtable 0x73b1b8).
Each table is a list of 20-byte entries {button, mapping, ...} at this+0xc, count this+8, added by AddMapping 0xe0730
(this, button, mapping). Buttons: 0 X, 1 O, 2 Sq, 3 Tri, 4 Start, 5 Select, 6 L1, 7 R1, 8-11 d-pad U D L R, 12 L3,
13 R3, 0x40-0x43 sticks, 0x44 L2, 0x45 R2. Mapping ids = android FrontEnd/HID.h order. A mapping may have several
entries (digital ones are all tried; an analog entry answers at once, so analog entries go last).

1. The menu chooses (owner 2026-12-16): both constructors are edited, so the Standard table becomes the owner's
   "Definitive" layout and the classic table the "Classic" layout; the six reads of the setting are left as they are.
   The menu shows the names: CText::Get (0x54c7e8, r4 = key) answers the two value keys of the scheme row, "MOB_STD"
   (0x70aa68) and "MOB_ORG" (0x70aa70; only pointers: the row's value list 0x788fa8), with "Definitive" / "Classic"
   (UTF-16 big-endian, as the game keeps GXT text after loading; read-only use by MenuScreen::DrawText).
2. Cheats: the PC-style shoulder bits filled by FUN_00629a70 were L1/L2 and R1/R2 swapped; six immediates swapped back.
3. Button tables. The stock entries are edited in place (li r4 / li r5 before each bl 0xe0730); extra entries are added
   by a loop at each constructor's epilogue (0xe6270 standard / 0xe5678 classic).
4. Per-vehicle buttons. One action can have different buttons on foot, in a car, in an aircraft and on a bicycle.
   CHID::Update 0xdf2c4 (once a frame, before the game reads the pad) stores a context byte in 0xa5fbd0 (a keyboard-only
   static of CCam::Process_FollowCar_SA; the PS3 never has input type 2): 0 on foot / swimming, 1 car, bike, boat, RC or
   any vehicle the player does not drive, 2 heli / plane (type +0x5a0 = 3 / 4), 3 bicycle (type 10). Driver = vehicle
   +0x460 (CBmx::ProcessControl 0x575c88 reads it and calls IsPlayer 0x430018 on it); 2.0 read +0x464 (a passenger
   slot), so every vehicle was a "car" and the bicycle took ACCELERATE from R2 and only SPRINT from X: the owner's
   "hold R2 and tap X" bug. The table lookups (Implements df898, DoubleTapped dfa68, JustPressed dfbe4, IsPressed dfd38,
   IsReleased e0058, Released/Pressed Pos/Neg e0228 e0310 e03f8 e0488, IsAnalog e0514, help icon UVs e62a8 / e56b0)
   start with a stub: when the context's bit for that mapping is set in the mask of the scheme in use (setting
   0x7e5810 read as CheckForInputChange does: 1 classic, else standard), the mapping id becomes ctx<<8 | id, and the
   table holds the entries of that context under that id (no entry = the action is off in that context). Replaces df8e8
   is not stubbed: it keeps its list of original ids.
5. Aim-lock fire button: with a lock-on target (ped+0x71c) or the heli cannon camera, IsPressed/IsReleased/
   InternalUpdate also count a fixed pad button as ATTACK (L2 axis 0x44 in the standard branch, L1 in the classic
   branch, chosen by the setting). That button is now the scheme's own fire button (R2 axis 0x45 / Circle 1).
6. Sprint taps as on the PS2 (owner 2026-12-16: holding must not be enough). The PS2 CPad::SprintJustDown is "Cross went
   down this frame" and GetSprint "Cross held", with no vehicle or swimming test. The mobile build changed them:
   SprintJustDown (0x34e320) returned 0 in any vehicle (0x34e34c) and while swimming (0x34e380) and fired on the touch
   widget's release; GetSprint (0x34e1a8) was always 0 on a bicycle; and CBmx::ProcessControl (0x575bd0) added "hold
   accelerate with the bars straight = sprint pedalling" (bSprint, `li r30,1` at 0x5761ec). Now: SprintJustDown =
   CHID::IsJustPressed(SPRINT), GetSprint = CHID::IsPressed(SPRINT) for every type, the two exclusions and bSprint gone.
   CPlayerPed::ControlButtonSprint (0x46e780) and PLAYER_SPRINT_SET (0x7c5f2c) are the PS2 ones, so each tap adds to
   the counter again (foot sprint, bicycle pedalling, fast swimming) and holding gives only the held rate.
7. Jetpack: context 4 = on foot with a jetpack task (0x459e50). Definitive (3.6.0, phoonsz 2026-12-30): as Classic, X up and Square down; L2
   aims, R2 / Circle fire (firing aims too, as before), L1 + R1 together stay in the air (Classic: L2 + R2, there also the two weapon buttons).
   The aim-lock fire button (section 5) is off in this context (hook at 0xdf47c).
   Triggers (3.6.0): L2 / R2 were pressed from 25 % on (IsPressed: more than 0 after the dead zone) but "just pressed" only when they passed 50 %
   (0xdf6b0). The lock-on looks for a target when aim is just pressed, so a slow pull aimed without looking for anybody. Same limit for both now.
8. A tap is a tap (PS2). CPad::GetWeapon (PS2 0x249b60) = the fire button is held, nothing else: the mobile build also
   wanted targeting to be active, and CPad::GetEnterTargeting answered "yes" to the fire button, so a tap switched the
   aim on and shot only while the button stayed down. Now GetWeapon (0x34bf80) = IsPressed(ATTACK) (classic: also L1
   while the gun task runs, as PS2), GetEnterTargeting (0x34d0dc) = the aim button (jetpack: also fire), and
   GetExitTargeting (0x34d500) = the aim button is not held (it wanted the release edge with fire up, so the aim stuck).
   WeaponJustDown (PS2 0x249cb0) and MeleeAttackJustDown (0x249f10) = the button went down this frame (IsJustPressed);
   they were "held", which repeated punches, throws and gadgets. The PS2 hands WeaponJustDown to ControlThrow as it is
   (0x464af0..0x464b04); the mobile build inverted it because of its "held" meaning, so the inversion at 0x52acec goes.
9. First-person weapons (sniper, rocket launchers, camera) are the stock code: both sticks aim and nobody walks. 3.1 made
   the left stick walk; the PS2 cannot (0x24afb0 / 0x24b020 give 0 unless 0x66b8bc is set, and nothing sets it).
10. Classic = the buttons the PS2 v1.03 pad functions, script and help texts use:
   - phone: L1 answers, Triangle hangs up. Both are widget 8 (PHONE); the script makes it pulsate (0A60 8 0x80) while it
     rings and stops that (0A61) during the call, so those two commands also set the widget's action (+4): PHONE / CANCEL.
   - conversation yes / no d-pad Right / Left (0x24b530/0x24b570; the two answer widgets shared their action with recruit
     / ignore and now use the gym level actions 0x49 / 0x48, on the same buttons). Definitive: also d-pad Up / Down.
   - stats L1 held on foot except with a gun or fight task (0x24a8c0); car fire and nitro also L1 (0x2497b0); sniper zoom
     also Square / Cross (0x24acd0 / 0x24ad60).
   - aiming + Triangle = special melee attack (0x249f10 value 4 -> 0x464240); aiming keeps Triangle from entering a car
     (0x261a1c).
   - aircraft guns L1, rockets Circle (0x179d80); the Hydra (context 5) has missiles on L1 and flares on Circle.
   - radio: d-pad Up = next, Down = previous station (0x567140), aircraft too; the stock table had them the other way
     round. Only the Hydra has it on Left / Right.
   - landing gear R3 (0x319d34); car bomb Circle / L1, charges planted on foot Triangle.
   - blackjack hit Circle, stick Cross, split R2; bets up Square, down Circle; basketball shot Cross.
patch_vehcam.py reads GANG_FOLLOW 0x2c (d-pad Up), GANG_HOLD_POSITION 0x2d (Down), VITAL_STATS 0xe (Left) and
HELI_MAGNET_DOWN 0x54 (Right) for the Hydra: those entries keep
their buttons in aircraft in both schemes (classic: VITAL_STATS moves to L1 on foot only).
11. Melee with the aim held, both schemes (3.4.1, PS2 0x464114..0x4642c0). CPad::MeleeAttackJustDown(aiming) 0x249f10 gives
   1 Circle, 2 Cross, 3 Square, 4 Triangle; the player code makes 1 = attack, 4 = special attack, 3 = block, and Cross
   only counts for a stealth kill that is ready (0x464168), so CJ sprints with it and does not hit. The mobile build had
   the special attack on X, and made every attack with the aim held and no target a special one (0x52a098).
12. Hydra missile lock-on (3.5.0, owner 2026-12-25: "should have a button to toggle"). PS2 (0x17a058..0x17a12c, buttons 0x24a4c0 /
   0x24a540): R1 pressed starts a new search, R1 held searches and locks after 1.5 s, R1 let go drops the target. The mobile
   CPad::GetTarget (0x34cfe0) has no button: it is always on and stays on the first target it finds. Its only real caller
   (0x5ae288) now asks our code. Classic = the PS2. Definitive (R1 is the rudder) = Square switches the search on and off.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
written = {}


def get(va):
    return struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]


def put(va, w, old=None):
    if old is not None:
        assert get(va) == old, "%x: %08x, expected %08x" % (va, get(va), old)
    assert va not in written, "%x written twice" % va
    written[va] = w
    struct.pack_into(">I", d, cavelib.fileoff(d, va), w)


# ---- PPC encoders --------------------------------------------------------------------------------------------------
D = lambda op, t, a, imm: op << 26 | t << 21 | a << 16 | (imm & 0xFFFF)
li = lambda t, v: D(14, t, 0, v)
addi = lambda t, a, v: D(14, t, a, v)
lis = lambda t, v: D(15, t, 0, v)
ori = lambda t, a, v: D(24, a, t, v)
mr = lambda t, a: ori(t, a, 0)
lwz = lambda t, o, a: D(32, t, a, o)
lbz = lambda t, o, a: D(34, t, a, o)
lfs = lambda t, o, a: D(48, t, a, o)
stb = lambda t, o, a: D(38, t, a, o)
lhz = lambda t, o, a: D(40, t, a, o)
ld = lambda t, o, a: D(58, t, a, o & ~3)
std = lambda t, o, a: D(62, t, a, o & ~3)
stdu = lambda t, o, a: D(62, t, a, (o & ~3) | 1)
cmpwi = lambda a, v: 11 << 26 | a << 16 | (v & 0xFFFF)
cmplwi = lambda a, v: 10 << 26 | a << 16 | (v & 0xFFFF)
cmpw = lambda a, b: 31 << 26 | a << 16 | b << 11
cmplw = lambda a, b: 31 << 26 | a << 16 | b << 11 | 32 << 1
add = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 266 << 1
lwzx = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 23 << 1
srw = lambda a, s, b: 31 << 26 | s << 21 | a << 16 | b << 11 | 536 << 1
andi_ = lambda a, s, v: 28 << 26 | s << 21 | a << 16 | (v & 0xFFFF)
rlwinm = lambda a, s, sh, mb, me: 21 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1
rlwimi = lambda a, s, sh, mb, me: 20 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1
clrlwi = lambda a, s, n: rlwinm(a, s, 0, n, 31)
MFLR0, MTLR0, NOP, MTCTR12, BCTR, BLR = 0x7C0802A6, 0x7C0803A6, 0x60000000, 0x7D8903A6, 0x4E800420, 0x4E800020
COND = {"beq": (12, 2), "bne": (4, 2), "blt": (12, 0), "bge": (4, 0), "bgt": (12, 1), "ble": (4, 1)}


def bto(frm, to, link=False):
    off = to - frm
    assert -0x2000000 <= off < 0x2000000
    return 18 << 26 | (off & 0x03FFFFFC) | link


def hi_lo(va):
    return (va + 0x8000) >> 16 & 0xFFFF, va & 0xFFFF


class Asm:
    """Label assembler: j(kind, label) for b/bl/conditional branches, la(reg, label) for a lis/addi address pair."""
    def __init__(self, at):
        self.at, self.code, self.labels, self.fix = at, [], {}, []

    def __call__(self, *ws):
        self.code.extend(ws)

    def L(self, n):
        self.labels[n] = self.at + 4 * len(self.code)

    def j(self, kind, target):
        self.fix.append((len(self.code), kind, target))
        self.code.append(0)

    def la(self, reg, target):
        self.fix.append((len(self.code), "hi%d" % reg, target))
        self.fix.append((len(self.code) + 1, "lo%d" % reg, target))
        self.code.extend((0, 0))

    def link(self):
        for i, kind, t in self.fix:
            to, frm = (self.labels[t] if isinstance(t, str) else t), self.at + 4 * i
            if kind in ("b", "bl"):
                self.code[i] = bto(frm, to, kind == "bl")
            elif kind[:2] in ("hi", "lo"):
                r, (h, l) = int(kind[2:]), hi_lo(to)
                self.code[i] = lis(r, h) if kind[:2] == "hi" else addi(r, r, l)
            else:
                bo, bi = COND[kind]
                off = to - frm
                assert -0x8000 <= off < 0x8000
                self.code[i] = 16 << 26 | bo << 21 | bi << 16 | (off & 0xFFFC)
        return b"".join(struct.pack(">I", w) for w in self.code)


# ---- 2. cheat shoulder order -------------------------------------------------------------------------------------
for site, rt, old, new in ((0x629C5C, 3, 32, 128), (0x629C88, 3, 16, 64), (0x629D68, 29, 16, 64),
                           (0x629D7C, 29, 32, 128), (0x629DF4, 3, 64, 16), (0x629E04, 3, 128, 32)):
    put(site, li(rt, new), li(rt, old))

# ---- 3. tables ----------------------------------------------------------------------------------------------------
X, O, SQ, TRI, START, SELECT, L1, R1, DU, DD, DL, DR, L3, R3 = range(14)
L2, R2 = 0x44, 0x45
FOOT, CAR, AIR, BMX, JET, HYDRA = range(6)
CTXS = (CAR, AIR, BMX, JET, HYDRA)              # contexts with a mask
STATS, ZOOM_IN, ZOOM_OUT, ANS_NO, ANS_YES = 0xE, 0x22, 0x23, 0x48, 0x49
ATTACK, SPRINT, BRAKE, HANDBRAKE, ACCEL = 1, 2, 6, 7, 8
RADIO_PREV, RADIO_NEXT, NEXT_WEAPON, PREV_WEAPON = 0xC, 0xD, 0xF, 0x10
LOOK_LEFT, LOOK_RIGHT, VEH_LOOK_BACK = 0x13, 0x14, 0x15
BOMB, NITRO, PRIMARY, SECONDARY, ALT_ATTACK, LANDING_GEAR = 0x25, 0x35, 0x58, 0x59, 0x62, 0x66
BJ_SPLIT, BJ_HIT, BJ_STAND, BET_UP, BET_DOWN, BASKET = 0x4A, 0x4C, 0x4D, 0x4E, 0x4F, 0x5E
AIM, PHONE, CANCEL = 0x24, 0x34, 0x39
v = lambda ctx, m: ctx << 8 | m          # mapping id of a context-split action

SCHEMES = {
    "definitive": dict(        # Standard table (setting 0) -> owner's Definitive layout
        CTOR=0xE5A78, EPI=0xE6270, ICON=0xE62A8,
        edits=[  # (stock button, mapping) -> (new button, mapping)
            ((DL, 0x2A), (DU, 0x2A)),          # recruit gang: d-pad Up (PS2)
            ((DR, 0x2B), (DD, 0x2B)),          # gang ignore / conversation no: d-pad Down
            ((O, 0x20), (L3, 0x20)),           # hydraulics: L3 (with the horn)
            ((SQ, HANDBRAKE), (R1, HANDBRAKE)),
            ((R1, NEXT_WEAPON), (L1, NEXT_WEAPON)),
            ((L1, PREV_WEAPON), (R1, PREV_WEAPON)),   # 3.0: R1 changes weapon on foot (2.0 had no previous weapon)
            ((R2, 0x24), (L2, 0x24)),          # enter/exit targeting: L2
            ((L2, 0x34), (R1, 0x34)),          # phone / reset camera: R1
            ((L2, 0x21), (R1, 0x21)),          # swap weapons / purchase: R1
            ((O, 0x35), (X, 0x35)),            # nitro: X
            ((DU, RADIO_PREV), (R2, ATTACK)),  # radio prev: no button; fire also on R2 (after the Circle entry)
            ((DD, RADIO_NEXT), (DR, RADIO_NEXT)),
            ((R3, 0x17), (DU, 0x17)),          # vehicle sub-mission: d-pad Up
            ((X, 0x5F), (L1, 0x5F)),           # bunny hop: L1
            ((O, 0x58), (X, 0x58)),            # flight primary fire: X
            ((X, 0x59), (O, 0x59)),            # flight secondary fire: Circle
            ((X, ALT_ATTACK), (TRI, ALT_ATTACK)),   # aiming: special melee attack on Triangle, X only sprints (section 11)
        ],
        extra=[
            (R3, VEH_LOOK_BACK),                                   # look behind in vehicles (on foot: PED_LOOK_BACK R3)
            (L1, v(CAR, ATTACK)),                                  # car: fire L1 (drive-by: Square / Circle + L1)
            (SQ, v(CAR, LOOK_LEFT)), (O, v(CAR, LOOK_RIGHT)),
            (X, v(BMX, ACCEL)), (SQ, v(BMX, BRAKE)), (O, v(BMX, ATTACK)),
            (L2, v(BMX, LOOK_LEFT)), (R2, v(BMX, LOOK_RIGHT)),
            (X, v(JET, ACCEL)), (SQ, v(JET, BRAKE)),               # jetpack: up / down as in Classic; L2 aims, R2 / Circle fire as on foot
            (L1, v(JET, LOOK_LEFT)), (R1, v(JET, LOOK_RIGHT)),     # both weapon buttons together: stay in the air (Classic / PS2: L2 + R2)
            (DU, ANS_YES), (DD, ANS_NO),
            (SQ, v(HYDRA, AIM)),                                   # Hydra: missile lock-on (section 12)
        ],
        split={CAR: [ATTACK, NEXT_WEAPON, PREV_WEAPON, LOOK_LEFT, LOOK_RIGHT],
               AIR: [ATTACK, NEXT_WEAPON, PREV_WEAPON],         # aircraft fire with FLIGHT_PRIMARY/SECONDARY
               BMX: [ATTACK, BRAKE, ACCEL, NEXT_WEAPON, PREV_WEAPON, LOOK_LEFT, LOOK_RIGHT],
               JET: [ACCEL, BRAKE, LOOK_LEFT, LOOK_RIGHT], HYDRA: [ATTACK, NEXT_WEAPON, PREV_WEAPON, AIM]},
        HACK=[(0xDF400, 0x44, 0x45), (0xDFFC4, 0x44, 0x45), (0xE08AC, 0x44, 0x45)]),
    "classic": dict(           # classic table (setting 1, already the PS2 layout) -> owner's Classic layout
        CTOR=0xE4E80, EPI=0xE5678, ICON=0xE56B0,
        edits=[
            ((DL, 0x2A), (DU, 0x2A)),
            ((DR, 0x2B), (DD, 0x2B)),
            ((O, 0x20), (L3, 0x20)),
            ((DU, RADIO_PREV), (DU, RADIO_NEXT)), ((DD, RADIO_NEXT), (DD, RADIO_PREV)),     # PS2 0x24a3a0 / 0x24a3d8
            ((DL, STATS), (L1, STATS)),
            ((L2, ZOOM_IN), (SQ, ZOOM_IN)), ((R2, ZOOM_OUT), (X, ZOOM_OUT)),   # L2 / R2 follow as extras (analog last)
            ((X, ALT_ATTACK), (TRI, ALT_ATTACK)),
            ((R1, PRIMARY), (L1, PRIMARY)),                    # aircraft guns; rockets stay on Circle
            ((L3, LANDING_GEAR), (R3, LANDING_GEAR)),
            ((DL, BOMB), (TRI, BOMB)),                         # on foot (in a car: Circle / L1 below)
            ((X, BJ_HIT), (O, BJ_HIT)), ((O, BJ_STAND), (X, BJ_STAND)), ((R1, BJ_SPLIT), (R2, BJ_SPLIT)),
            ((O, BET_UP), (SQ, BET_UP)), ((SQ, BET_DOWN), (O, BET_DOWN)),
            ((O, BASKET), (X, BASKET)),
        ],
        extra=[(DR, v(HYDRA, RADIO_NEXT)),                          # Hydra: Up / Down are the nozzles (patch_vehcam.py)
               (O, v(HYDRA, PRIMARY)), (L1, v(HYDRA, SECONDARY)),       # Hydra: flares, missiles
               (L1, NITRO), (O, v(CAR, BOMB)), (L1, v(CAR, BOMB)),
               (L2, ZOOM_IN), (R2, ZOOM_OUT),
               (O, v(CAR, ATTACK)), (L1, v(CAR, ATTACK))] + [(DL, v(c, STATS)) for c in CTXS],
        split={CAR: [ATTACK, STATS, BOMB], AIR: [STATS], BMX: [STATS], JET: [STATS],
               HYDRA: [RADIO_PREV, RADIO_NEXT, STATS, PRIMARY, SECONDARY]},
        HACK=[(0xDF438, 6, 1), (0xDFFE8, 6, 1), (0xE08DC, 6, 1)]),
}
ORDER = ("definitive", "classic")      # masks: standard first (setting != 1), then classic (setting 1)

for name in ORDER:
    S = SCHEMES[name]
    calls = []
    va = S["CTOR"]
    while va < S["EPI"]:
        if get(va) == bto(va, 0xE0730, True):
            r4 = r5 = None
            for back in range(1, 5):
                w = get(va - 4 * back)
                if w >> 16 == 0x3880 and r4 is None:
                    r4 = va - 4 * back
                if w >> 16 == 0x38A0 and r5 is None:
                    r5 = va - 4 * back
            calls.append((r4, r5, get(r4) & 0xFFFF, get(r5) & 0xFFFF))
        va += 4
    assert len(calls) == 100, "constructor %x: %d AddMapping calls" % (S["CTOR"], len(calls))
    for (ob, om), (nb, nm) in S["edits"]:
        hits = [c for c in calls if (c[2], c[3]) == (ob, om)]
        assert len(hits) == 1, "entry %x,%x found %d times" % (ob, om, len(hits))
        r4, r5 = hits[0][:2]
        if nb != ob:
            put(r4, li(4, nb), li(4, ob))
        if nm != om:
            put(r5, li(5, nm), li(5, om))

# ---- the new code --------------------------------------------------------------------------------------------------
CTX = 0xA5FBD0                      # context byte (keyboard-only static of CCam::Process_FollowCar_SA, 0x310b74)
CH, CL = hi_lo(CTX)
assert get(0x310B74) == lbz(3, CL, 5)            # still that static
SETTING = 0x7E5810                  # control scheme (CheckForInputChange: 1 classic, else standard)
SH, SL = hi_lo(SETTING)
for va in (0xDDE48, 0xDE6C4, 0xDF1BC, 0xDF3EC, 0xDFFB4, 0xE0894):
    assert get(va) == lwz(3, 0x448, 3), "%x: setting read changed" % va
at = cavelib.cave(d)
a = Asm(at)

# masks: scheme (standard, classic) x context 1..5, four words each, bit (id & 31) of word (id >> 5)
a.L("masks")
for name in ORDER:
    for ctx in CTXS:
        words = [0, 0, 0, 0]
        for m in SCHEMES[name]["split"].get(ctx, []):
            words[m >> 5] |= 1 << (m & 31)
        a(*words)
for name in ORDER:
    a.L("list_" + name)
    for b_, m in SCHEMES[name]["extra"]:
        a((b_ << 16 | m) & 0xFFFFFFFF)
    a(0xFFFFFFFF)
TXT = {"txt_def": "Definitive", "txt_cla": "Classic"}
for lab in ("txt_def", "txt_cla"):
    a.L(lab)
    s = TXT[lab].encode("utf-16-be") + b"\0\0"
    s += b"\0" * (-len(s) % 4)
    a(*struct.unpack(">%dI" % (len(s) // 4), s))

# 4a. context, once a frame at CHID::Update 0xdf2d0 (LR already saved there; nothing live)
FIND_VEH, FIND_PED, GET_JETPACK = 0x361354, 0x361574, 0x459E50
a.L("ctx")
a(stdu(1, -0x80, 1), MFLR0, std(0, 0x90, 1), std(31, 0x78, 1))
a(li(3, -1), li(4, 1)); a.j("bl", FIND_VEH)
a(cmpwi(3, 0)); a.j("beq", "ctx_foot")
a(mr(31, 3), li(3, -1)); a.j("bl", FIND_PED)
a(lwz(4, 0x460, 31), li(5, CAR), cmpw(4, 3)); a.j("bne", "ctx_st")      # not the driver: car buttons
a(lwz(4, 0x5A0, 31), li(5, AIR), cmpwi(4, 3)); a.j("beq", "ctx_st")
a(cmpwi(4, 4)); a.j("bne", "ctx_land")
a(lhz(4, 0x22, 31), cmpwi(4, 0x208)); a.j("bne", "ctx_st")
a(li(5, HYDRA)); a.j("b", "ctx_st")
a.L("ctx_land")
a(li(5, BMX), cmpwi(4, 10)); a.j("beq", "ctx_st")
a(li(5, CAR)); a.j("b", "ctx_st")
a.L("ctx_foot")
a(li(3, -1)); a.j("bl", FIND_PED)
a(li(5, FOOT), cmpwi(3, 0)); a.j("beq", "ctx_st")
a(lwz(3, 0x43C, 3), cmpwi(3, 0)); a.j("beq", "ctx_st")
a.j("bl", GET_JETPACK)
a(li(5, FOOT), cmpwi(3, 0)); a.j("beq", "ctx_st")
a(li(5, JET))
a.L("ctx_st")
a(lis(4, CH), stb(5, CL, 4))
a(ld(0, 0x90, 1), MTLR0, ld(31, 0x78, 1), addi(1, 1, 0x80))
a(lis(4, 0x7E)); a.j("b", 0xDF2D4)


# 4b. mapping id translation (r12 = where to go on, moved to ctr; uses r0 r11 r12 ctr cr0 only)
def common(name, R):
    a.L(name)
    a(MTCTR12)
    a(lis(11, CH), lbz(0, CL, 11), cmplwi(0, 0)); a.j("beq", name + "_go")
    a(cmplwi(0, len(CTXS))); a.j("bgt", name + "_go")
    a(cmplwi(R, 0x80)); a.j("bge", name + "_go")
    a(rlwinm(0, 0, 4, 0, 27))                                   # ctx * 16
    a.la(11, ("masks", -16))
    a(lis(12, SH), lwz(12, SL, 12), cmpwi(12, 1)); a.j("bne", name + "_std")   # r12 is free after mtctr
    a(addi(11, 11, 16 * len(CTXS)))                                         # classic masks
    a.L(name + "_std")
    a(add(11, 11, 0))
    a(rlwinm(0, R, 29, 28, 29), lwzx(11, 11, 0))
    a(clrlwi(0, R, 27), srw(11, 11, 0), andi_(11, 11, 1)); a.j("beq", name + "_go")
    a(lis(11, CH), lbz(0, CL, 11), rlwimi(R, 0, 8, 16, 23))
    a.L(name + "_go")
    a(BCTR)


common("x4", 4)
common("x6", 6)
STUBS = [(f, "x4") for f in (0xDF898, 0xDFA68, 0xDFBE4, 0xDFD38, 0xE0058, 0xE0228, 0xE0310, 0xE03F8, 0xE0488, 0xE0514)]
STUBS += [(SCHEMES[n]["ICON"], "x6") for n in ORDER]
orig = {}
for f, com in STUBS:
    orig[f] = get(f)
    w0 = orig[f]
    assert w0 >> 26 != 18 and w0 >> 26 != 16, "%x starts with a branch" % f
    a.L("s%x" % f)
    a.la(12, "t%x" % f); a.j("b", com)
    a.L("t%x" % f)
    a(w0); a.j("b", f + 4)

# 3b. extra entries at each constructor's epilogue (r31 = this; r30 saved in the frame's free slot 0x70)
for name in ORDER:
    EPI = SCHEMES[name]["EPI"]
    assert get(EPI) == ld(0, 0x90, 1) and get(EPI + 8) == ld(31, 0x78, 1) and get(EPI + 12) == addi(1, 1, 0x80)
    a.L("more_" + name)
    a(std(30, 0x70, 1)); a.la(30, "list_" + name)
    a.L("more_l_" + name)
    a(lhz(4, 0, 30), cmplwi(4, 0xFFFF)); a.j("beq", "more_e_" + name)
    a(lhz(5, 2, 30), mr(3, 31)); a.j("bl", 0xE0730)
    a(addi(30, 30, 4)); a.j("b", "more_l_" + name)
    a.L("more_e_" + name)
    a(ld(30, 0x70, 1), ld(0, 0x90, 1)); a.j("b", EPI + 4)

# 1b. scheme names in the menu: CText::Get(this r3, key r4) entry
TEXT_GET, KEY_STD, KEY_ORG, VALUES = 0x54C7E8, 0x70AA68, 0x70AA70, 0x788FA8
assert bytes(d[cavelib.fileoff(d, KEY_STD):][:16]) == b"MOB_STD\0MOB_ORG\0"
assert bytes(d[cavelib.fileoff(d, VALUES):][:8]) == struct.pack(">II", KEY_STD, KEY_ORG)
assert bytes(d[cavelib.fileoff(d, 0x70AC28):][:8]) == b"FEA_CSC\0"
assert get(TEXT_GET) == stdu(1, -0xB0, 1) and get(TEXT_GET + 4) == MFLR0
a.L("txt")
a.la(11, KEY_STD); a(cmplw(4, 11)); a.j("beq", "txt_d")
a(addi(11, 11, 8), cmplw(4, 11)); a.j("beq", "txt_c")
a(stdu(1, -0xB0, 1)); a.j("b", TEXT_GET + 4)
a.L("txt_d")
a.la(3, "txt_def"); a(BLR)
a.L("txt_c")
a.la(3, "txt_cla"); a(BLR)

# 7-10. fire, aim, phone and car entry (joypad branches; IsPressed / IsJustPressed are the CHID wrappers)
IS_JUST_PRESSED, IS_PRESSED = 0xDEB10, 0xDEB94
GET_USEGUN, GET_FIGHT, BUTTON = 0x463768, 0x4636D4, 0x1969C4


def pressed(mapping):
    a(li(3, mapping), li(4, 0)); a.j("bl", IS_PRESSED); a(cmpwi(3, 0))


def classic(reg=3):
    a(lis(reg, SH), lwz(reg, SL, reg), cmpwi(reg, 1))


a.L("lock")                                     # 0xdf47c(this, ped): no aim-lock fire button on the jetpack
a(lis(5, CH), lbz(5, CL, 5), cmpwi(5, JET)); a.j("beq", "lock_no")
a(lis(3, 0x79)); a.j("b", 0xDF480)
a.L("lock_no")
a(li(3, 0), BLR)

a.L("weapon")                                   # GetWeapon 0x34c158: r31 ped, r29 carrying something
a(cmpwi(29, 0)); a.j("bne", "weapon_old")
pressed(ATTACK); a.j("bne", "weapon_1")
classic(); a.j("bne", "weapon_0")
a(lwz(3, 0x43C, 31)); a.j("bl", GET_USEGUN); a(cmpwi(3, 0)); a.j("beq", "weapon_0")
a(lis(3, 0x7E), lwz(3, 0x5228, 3), li(4, L1)); a.j("bl", BUTTON)
a(cmpwi(3, 2)); a.j("beq", "weapon_1")
a(cmpwi(3, 3)); a.j("beq", "weapon_1")
a.L("weapon_0")
a.j("b", 0x34C4BC)
a.L("weapon_1")
a(li(3, 0xFF)); a.j("b", 0x34C4C0)
a.L("weapon_old")
a(lis(3, 0xA6)); a.j("b", 0x34C15C)

a.L("enter")                                    # GetEnterTargeting 0x34d334: r30 ped; aim not held, or on the jetpack
a(lwz(3, 0x43C, 30)); a.j("bl", GET_JETPACK); a(cmpwi(3, 0)); a.j("beq", "enter_0")
pressed(ATTACK); a.j("bne", "enter_1")
pressed(0x24); a.j("beq", "enter_0")
a.L("enter_1")
a.j("b", 0x34D358)
a.L("enter_0")
a.j("b", 0x34D4C8)

a.L("exit")                                     # GetExitTargeting 0x34d71c: r31 ped
a(lwz(3, 0x43C, 31)); a.j("bl", GET_JETPACK); a(cmpwi(3, 0)); a.j("beq", "exit_aim")
pressed(ATTACK); a.j("bne", "exit_0")
a.L("exit_aim")
pressed(0x24); a.j("beq", "exit_1")
a.L("exit_0")
a.j("b", 0x34D99C)
a.L("exit_1")
a.j("b", 0x34D748)

WIDGETS = 0x789428                              # CTouchInterface widget table; a widget's action is at +4
a.L("ring")                                     # 0A60 ADD_WIDGET_FLAG(r3 widget, r4 flag)
a(li(5, PHONE)); a.la(12, 0xFB214); a.j("b", "phone")
a.L("talk")                                     # 0A61 REMOVE_WIDGET_FLAG
a.la(12, 0x1029C0); a(li(5, PHONE)); classic(6); a.j("bne", "phone")
a(li(5, CANCEL))
a.L("phone")
a(MTCTR12, cmpwi(3, 8)); a.j("bne", "phone_go")
a(andi_(0, 4, 0x80)); a.j("beq", "phone_go")
a.la(6, WIDGETS + 4 * 8); a(lwz(6, 0, 6), cmpwi(6, 0)); a.j("beq", "phone_go")
a(D(36, 5, 6, 4))                               # stw
a.L("phone_go")
a(BCTR)

a.L("melee")                                    # 0x529f14 MeleeAttackJustDown(r3 pad): Cross with the aim held = 3 (stealth kill only)
a(stdu(1, -0x80, 1), MFLR0, std(0, 0x90, 1), std(3, 0x70, 1)); a.j("bl", 0x34C938)
a(cmpwi(3, 0)); a.j("bne", "melee_end")
a(ld(3, 0x70, 1), D(40, 3, 3, 0x110), cmpwi(3, 0), li(3, 0)); a.j("bne", "melee_end")      # lhz: controls off
pressed(AIM); a.j("beq", "melee_end")
a(li(3, SPRINT), li(4, 0)); a.j("bl", IS_JUST_PRESSED); a(clrlwi(3, 3, 24), cmpwi(3, 0)); a.j("beq", "melee_end")
a(li(3, 3))
a.L("melee_end")
a(ld(0, 0x90, 1), MTLR0, addi(1, 1, 0x80), BLR)

a.L("hydra")                                    # 0x5ae288 GetTarget(r3 pad): r30 the Hydra (+0x9ec lock time, +0x9f0 target)
a(stdu(1, -0x80, 1), MFLR0, std(0, 0x90, 1), std(3, 0x70, 1), D(40, 4, 3, 0x110), cmpwi(4, 0), li(3, 0)); a.j("bne", "hydra_end")
a(li(3, AIM), li(4, 0)); a.j("bl", IS_JUST_PRESSED); a(clrlwi(0, 3, 24), ld(3, 0x70, 1), lbz(4, 0x146, 3))
a(lwz(5, 0x9EC, 30), cmpwi(5, 0)); a.j("bne", "hydra_same")
a(li(4, 0))                                     # another Hydra than the one it was switched on in
a.L("hydra_same")
a(cmpwi(0, 0)); a.j("beq", "hydra_set")
a(li(5, 0), D(36, 5, 30, 0x9EC), D(36, 5, 30, 0x9F0), D(26, 4, 4, 1))                             # new search; xori r4, r4, 1
a.L("hydra_set")
a(stb(4, 0x146, 3)); classic(5); a(mr(3, 4)); a.j("bne", "hydra_end")
pressed(AIM)
a.L("hydra_end")
a(ld(0, 0x90, 1), MTLR0, addi(1, 1, 0x80), BLR)

a.L("car")                                      # 0x34bd90 IsReleased(ENTER_CAR): not while aiming on foot (PS2 0x261a1c)
a(stdu(1, -0x70, 1), MFLR0, std(0, 0x80, 1))
a(lis(3, CH), lbz(3, CL, 3), cmpwi(3, FOOT)); a.j("bne", "car_go")
pressed(AIM); a(li(3, 0)); a.j("bne", "car_no")
a.L("car_go")
a(li(3, 0), li(4, 0), li(5, 1)); a.j("bl", 0x102220)
a.L("car_no")
a(ld(0, 0x80, 1), MTLR0, addi(1, 1, 0x70), BLR)

a.L("stats")                                    # DisplayVitalStats 0x34c8f4: classic, not with a gun / fight task
classic(); a.j("bne", "stats_go")
a(li(3, -1)); a.j("bl", FIND_PED); a(cmpwi(3, 0)); a.j("beq", "stats_go")
a(lwz(3, 0x43C, 3)); a.j("bl", GET_USEGUN); a(cmpwi(3, 0)); a.j("bne", "stats_no")
a(li(3, -1)); a.j("bl", FIND_PED)
a(lwz(3, 0x43C, 3)); a.j("bl", GET_FIGHT); a(cmpwi(3, 0)); a.j("bne", "stats_no")
a.L("stats_go")
a(li(3, 0x9F)); a.j("b", 0x34C8F8)
a.L("stats_no")
a.j("b", 0x34C914)

a.L("half")                                     # L2 / R2 count as "just pressed" at the value where they count as pressed
a(0x3F000000)
a.L("least")
a(0x3B800000)
a.L("edge")                                     # 0xdf76c: r3 = the button of an axis entry, r5 = the entry, f31 = the limit
a(stb(30, 8, 5), cmpwi(3, L2)); a.la(3, "half"); a(D(48, 31, 3, 0)); a.j("blt", "edge_go")
a(D(48, 31, 3, 4))
a.L("edge_go")
a.j("b", 0xDF770)

# labels given as (label, offset)
for i, (idx, kind, t) in enumerate(a.fix):
    if isinstance(t, tuple):
        a.labels["%s%+d" % t] = a.labels[t[0]] + t[1]
        a.fix[i] = (idx, kind, "%s%+d" % t)
blob = a.link()
cavelib.commit(d, at, blob)

put(0xDF2D0, bto(0xDF2D0, a.labels["ctx"]), lis(4, 0x7E))
for f, com in STUBS:
    put(f, bto(f, a.labels["s%x" % f]), orig[f])
for name in ORDER:
    EPI = SCHEMES[name]["EPI"]
    put(EPI, bto(EPI, a.labels["more_" + name]), ld(0, 0x90, 1))
put(TEXT_GET, bto(TEXT_GET, a.labels["txt"]), stdu(1, -0xB0, 1))

# ---- 5. aim-lock fire button --------------------------------------------------------------------------------------
for name in ORDER:
    for site, old, new in SCHEMES[name]["HACK"]:
        put(site, li(4, new), li(4, old))

# ---- 6. sprint taps (PS2) -----------------------------------------------------------------------------------------
put(0x34E34C, NOP, 0x4082_0048)                          # SprintJustDown: in a vehicle too (bicycle)
put(0x34E380, NOP, 0x4082_0014)                          # ... and while swimming
put(0x34E3B4, li(3, SPRINT), li(3, 0xA7))                # ... = CHID::IsJustPressed(SPRINT)
put(0x34E3B8, bto(0x34E3B8, IS_JUST_PRESSED, True), li(4, 0))
put(0x34E3BC, clrlwi(3, 3, 24), li(5, 1))
put(0x34E3C0, bto(0x34E3C0, 0x34E3F8), bto(0x34E3C0, 0x102220, True))
put(0x34E268, li(3, SPRINT), lis(3, 0x79))               # GetSprint (any type) = CHID::IsPressed(SPRINT, NULL)
put(0x34E26C, li(4, 0), 0x3063_9428)
put(0x34E270, bto(0x34E270, IS_PRESSED, True), lwz(3, 0x7C, 3))
put(0x34E274, clrlwi(3, 3, 24), cmpwi(3, 0))
put(0x34E278, bto(0x34E278, 0x34E30C), 0x4182_0064)
put(0x5761EC, li(30, 0), li(30, 1))                      # CBmx: no "hold accelerate = sprint"

# ---- 7-10. hooks and single instructions --------------------------------------------------------------------------
TOUCHED, RELEASED = 0x102780, 0x102220
for va, lab, old in ((0xDF47C, "lock", lis(3, 0x79)), (0x34C158, "weapon", lis(3, 0xA6)),
                     (0x34D334, "enter", li(3, 1)), (0x34D71C, "exit", li(3, 0x24)),
                     (0x34C8F4, "stats", li(3, 0x9F))):
    put(va, bto(va, a.labels[lab]), old)
for va, lab, old in ((0x2368AC, "ring", 0xFB214), (0x2368E4, "talk", 0x1029C0), (0x34BD90, "car", 0x102220)):
    put(va, bto(va, a.labels[lab], True), bto(va, old, True))
assert get(0xDF6F8) == D(48, 31, 4, 0) and get(0xDF6A8) == 0x3F000000
put(0xDF76C, bto(0xDF76C, a.labels["edge"]), stb(30, 8, 5))
put(0x34C140, bto(0x34C140, TOUCHED, True), bto(0x34C140, RELEASED, True))      # GetWeapon: detonator, goggles held
for va, old in ((0x34C6A4, TOUCHED), (0x34C6D0, RELEASED), (0x34CBD8, TOUCHED)):  # WeaponJustDown x2, MeleeAttackJustDown
    put(va, bto(va, IS_JUST_PRESSED, True), bto(va, old, True))
    assert get(va - 12) == li(3, 1)              # r3 = widget ATTACK 1 = mapping ATTACK 1
put(0x34CC64, bto(0x34CC64, IS_JUST_PRESSED, True), bto(0x34CC64, IS_PRESSED, True))   # ... aim + ALT_ATTACK
put(0x529F14, bto(0x529F14, a.labels["melee"], True), bto(0x529F14, 0x34C938, True))
put(0x5AE288, bto(0x5AE288, a.labels["hydra"], True), bto(0x5AE288, 0x34CFE0, True))
put(0x52A098, cmpwi(3, 2), li(3, 0x24))          # no target: special attack only when the button says so (r3 = 2)
put(0x52A0A0, 0x41820000 | (0x529F98 - 0x52A0A0) & 0xFFFC, li(4, 0))
put(0x52A0A4, bto(0x52A0A4, 0x52A0B8), bto(0x52A0A4, IS_PRESSED, True))
put(0x52ACEC, mr(4, 3), 0x7C640034)              # ControlThrow(WeaponJustDown), not its inverse
put(0x52ACF4, clrlwi(4, 4, 24), 0x5484DFFE)
put(0xFCB9C, li(8, ANS_NO), li(8, 0x2B))               # answer widgets
put(0xFCBF0, li(8, ANS_YES), li(8, 0x2A))

open(dst, "wb").write(d)
print("controls 3.6.0: definitive + classic by the menu; %s; sprint taps; %d bytes at %x"
      % (", ".join("%s %d edits %d extra %d split" % (n, len(SCHEMES[n]["edits"]), len(SCHEMES[n]["extra"]),
                                                     sum(map(len, SCHEMES[n]["split"].values()))) for n in ORDER),
         len(blob), at))
