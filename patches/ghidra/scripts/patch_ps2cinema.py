"""The PS2's cinematic camera for vehicles. Args: IN.ELF OUT.ELF.

PS2 (SLUS-20946), CCamera::CamControl 0x215164..0x2152b4: SELECT takes one from the car zoom (+180): 3 far, 2, 1 near,
0 bumper, then 5 = cinematic, then 3 again (4 is skipped); 0 is skipped where the first person view is off (+69).
PS3/mobile: the button (0x34cef4) only goes back and forth over 0..3 (0x323268..0x3232b4), so 5 is never reached. The
cinema itself is all there and only the train used it: shot lists, IsItTimeForNewcam 0x31ac58, TryToStartNewCamMode
0x31bfe0, with the PS2's distances and times.
 1. 0x323268: the PS2's order, in place.
 2. CPad::CinemaCamera 0x34ea6c: the PS2 (0x21b1bc) gives the right stick X, -128..127; the mobile version gives 128
    while the camera button is let go, which would change the shot instead of leaving. The stick again, in place: the
    caller still has the PS2's limits (32 and 96) and direction.
 3. The help (GXT key CINCAM, shown twice) says "press the camera button". The PS2's sentence for the languages 0..4
    (byte 0xa9ba48: English, French, German, Italian, Spanish); Russian and Japanese keep the game's text.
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
stw = lambda t, o, a: D(36, t, a, o)
cmpwi = lambda a, v: D(11, 0, a, v)
b = lambda at, to, link=0: 0x48000000 | (to - at) & 0x3FFFFFC | link
bc = lambda op, at, to: op | (to - at) & 0xFFFC
BEQ, BNE, BGE, BGT = 0x41820000, 0x40820000, 0x40800000, 0x41810000
NOP, BLR = 0x60000000, 0x4E800020


def put(va, end, words):
    assert len(words) <= (end - va) // 4
    words = words + [NOP] * ((end - va) // 4 - len(words))
    struct.pack_into(">%dI" % len(words), d, fileoff(d, va), *words)


def expect(va, words):
    got = [get(va + 4 * i) for i in range(len(words))]
    assert got == words, "%#x: %s" % (va, " ".join("%08x" % x for x in got))


# 1. the button; r25 = TheCamera, +0xb0 car zoom, +0x43 no first person here
A, END = 0x323268, 0x3232B8
expect(A, [0x3C80007C, 0x807900B0, 0x80A4C3F8, 0x7C632814, 0x2C830000, 0x2C030004, 0x907900B0])
expect(END - 4, [0x9064C3F8])
at = lambda i: A + 4 * i
put(A, END, [
    lwz(3, 0xB0, 25), addi(3, 3, -1),                # 0, 1
    cmpwi(3, 0), bc(BGE, at(3), at(6)),              # 2, 3
    li(3, 5), b(at(5), at(15)),                      # 4, 5: below 0 -> cinematic
    cmpwi(3, 4), bc(BNE, at(7), at(9)), li(3, 3),    # 6, 7, 8: 4 -> far
    cmpwi(3, 0), bc(BNE, at(10), at(15)),            # 9, 10
    lbz(4, 0x43, 25), cmpwi(4, 0), bc(BEQ, at(13), at(15)), li(3, 5),   # 11..14: no first person -> cinematic
    stw(3, 0xB0, 25)])                               # 15

# 2. the right stick: axis 0x42 of the pad in use (0x7e5228), value / 128
P, C128 = 0x34EA6C, 0xF6C98
expect(P, [0xF821FF91, 0x7C0802A6, 0xF8010080, 0x38600012, 0x38800000, 0x38A00001])
expect(P + 16 * 4, [BLR])
expect(C128, [0x43000000])
put(P, P + 17 * 4, [
    0xF821FF91, 0x7C0802A6, 0xF8010080,              # stdu r1, -0x70(r1); mflr r0; std r0, 0x80(r1)
    lis(3, 0x7E), lwz(3, 0x5228, 3), li(4, 0x42), b(P + 24, 0x16A10, 1),
    lis(3, 0xF), D(48, 0, 3, 0x6C98),                # lfs f0, 128.0
    0xEC210032,                                      # fmuls f1, f1, f0
    0xFC200E5E,                                      # fctidz f1, f1
    0xD8210060, 0xE8610060,                          # stfd f1, 0x60(r1); ld r3, 0x60(r1)
    0xE8010080, 0x7C0803A6, 0x38210070, BLR])

# 3. the help
TEXTS = [
    "Cinematic Camera (Use ~h~right analog stick~w~ to change cinematic camera type.)",
    "Cam\x9era cin\x9ematique (utilise le ~h~stick analogique droit~w~ pour changer le type de cam\x9era.)",
    "Cinematic-Kamera (Benutze den ~h~rechten Analog-Stick~w~, um die Perspektive der Kinokamera zu wechseln.)",
    "Visuale dinamica (usa la ~h~levetta analogica destra~w~ per cambiare inquadratura.)",
    "C\x98mara cinematogr\x98fica (usa el ~h~stick derecho~w~ para cambiar el tipo de c\x98mara.)"]
GET = 0x54C7E8                                       # CText::Get(r3 = TheText, r4 = key)
base = cave(d)
NW = 11
blob, off = b"", []
for t in TEXTS:
    off.append(base + 4 * NW + 4 * len(TEXTS) + len(blob))
    blob += (t + "\0").encode("utf-16-be")
    blob += b"\0" * (-len(blob) % 4)
tab = base + 4 * NW
at = lambda i: base + 4 * i
code = [
    lis(5, 0xAA), lbz(5, 0xBA48 - 0x10000, 5),       # 0, 1: language
    0x28050004, bc(BGT, at(3), at(10)),              # 2, 3: cmplwi r5, 4
    0x54A5103A,                                      # 4: slwi r5, r5, 2
    lis(3, (tab + 0x8000) >> 16), addi(3, 3, tab),   # 5, 6
    0x7C632A14, lwz(3, 0, 3), BLR,                   # 7..9: add r3, r3, r5
    b(at(10), GET)]                                  # 10
assert len(code) == NW
data = struct.pack(">%dI" % NW, *code) + struct.pack(">5I", *off) + blob
commit(d, base, data)
SITES = (0x321E04, 0x322084, 0x3222F0, 0x322588, 0x32289C)     # car, train, boat, helicopter, plane
for va in SITES:
    expect(va, [b(va, GET, 1)])
    put(va, va + 4, [b(va, base, 1)])
open(dst, "wb").write(d)
print("ps2cinema: %d bytes at %#x" % (len(data), base))
