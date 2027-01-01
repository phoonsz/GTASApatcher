"""The crosshair of the mission Catalyst stays on while the script asks for it (2027-01-01). Args: IN.ELF OUT.ELF

Catalyst (script RYDER3) fixes CJ, unarmed, to the last wagon and calls DRAW_CROSSHAIR 1 (0x92615c = 1; no other mission does): CJ throws the boxes at what the
middle of the screen shows. The crosshair needs the view CPed::AttachPedToEntity 0x43d134 sets once, camera mode 0x2d; whatever clears that
view leaves CJ without both for the rest of the mission. One way found in a simulation
of the original code: 0x529a10 clears it when CJ still has the aiming flag 0x20000000 (player data + 0x34) and no target. In the test in the game the view was never
lost (mark 0), so the repair itself has not been seen at work. The mobile version mends the same thing for the mission Zero 1 (0x3490b0: another mode than 0x2d
-> 0x2d again). Here, while the script's crosshair is on and there are no wide screen bars:
  0x3a29c8  CHud::Draw, before the crosshair: CJ fixed to something and CCamera::PlayerWeaponMode not 0x2d -> 0x2d again (its unused field +0x7be = 1 marks it)
  0x3a21cc  CHud::DrawCrossHairs 0x3a1c50: the script's crosshair (1) is drawn in every camera mode, not in 0x22, 0x29, 0x2a and 0x2d alone"""
import struct, sys
import cavelib

DRAW = 0x3A1C50
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
b = lambda at, to, link=0: 0x48000000 | (to - at) & 0x3FFFFFC | link
BEQ, BNE = 0x41820000, 0x40820000


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    at = cavelib.cave(d)
    w = [D(15, 4, 0, 0x92), D(32, 3, 4, 0x615C), D(11, 0, 3, 1), (BNE, "go"),                          # the script's crosshair
         D(15, 4, 0, 0xA8), D(34, 3, 4, -0x7600), D(7, 3, 3, 0x194), D(14, 4, 4, -0x7928), 0x7C64182E,     # CWorld::Players[PlayerInFocus]
         D(11, 0, 3, 0), (BEQ, "go"), D(32, 3, 3, 0xFC), D(11, 0, 3, 0), (BEQ, "go"),                   # fixed to something
         D(15, 4, 0, 0xA6), D(40, 3, 4, -0xD8C), D(11, 0, 3, 0x2D), (BEQ, "go"),                       # TheCamera 0xa5eac0 + 0x7b4
         D(14, 3, 0, 0x2D), D(44, 3, 4, -0xD8C), D(14, 3, 0, 1), D(44, 3, 4, -0xD82), D(14, 3, 0, 0), D(44, 3, 4, -0xD84), D(36, 3, 4, -0xD88),
         "go", ("b", DRAW),
         "cross", D(11, 0, 3, 1), (BEQ, "on"), D(11, 0, 30, 0x22), ("b", 0x3A21D0), "on", ("b", 0x3A21EC)]
    lab, n = {}, 0
    for x in w:
        if isinstance(x, str): lab[x] = n
        else: n += 1
    code = []
    for x in w:
        if isinstance(x, str): continue
        va = at + 4 * len(code)
        if isinstance(x, tuple):
            to = at + 4 * lab[x[1]] if isinstance(x[1], str) else x[1]
            x = b(va, to) if x[0] == "b" else x[0] | (to - va) & 0xFFFC
        code.append(x)
    cavelib.commit(d, at, struct.pack(">%dI" % len(code), *code))
    for va, old, new in ((0x3A29C8, b(0x3A29C8, DRAW, 1), b(0x3A29C8, at, 1)), (0x3A21CC, D(11, 0, 30, 0x22), b(0x3A21CC, at + 4 * lab["cross"]))):
        o = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, o)[0] == old, hex(va)
        struct.pack_into(">I", d, o, new)
    open(dst, "wb").write(d)
    print("boxaim: %d bytes at %#x" % (4 * len(code), at))


if __name__ == "__main__":
    main(*sys.argv[1:3])
