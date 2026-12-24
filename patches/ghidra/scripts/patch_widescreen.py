"""16:9 picture like PCSX2's widescreen patch for the PS2 game, and the PS2's sky that fills it.
Args: IN.ELF OUT.ELF (IN is never changed).

Camera. Source: the "Widescreen 16:9" patch of PCSX2 for SLUS-20946 v1.03 (PeterDelta, DanielSantos, ThirteenAG,
kesterstudios); its lines for the view, and what this version does instead:
 1. 0x6FF98F = 1: the menu's widescreen flag, 16:9 with the view angle as the camera asks for it (the PS2's CDraw::SetFOV
    only stores it). This version's SetFOV (0x5d0220) adds 11 degrees at 16:9 to every camera. No longer added.
 2. 0x20817C, 70 -> 86 degrees on foot (86 at 16:9 = the height of the picture of 70 at 4:3).
 3. 0x20A498, 70 -> 86: the least angle in vehicles. The PCSX2 patch leaves the speed formula around 70 and the end at 100, so
    the first 16 degrees of the opening are lost and it shows only from about 130 km/h. Here the whole PS2 formula works
    from 86: past speed 0.4 (72 km/h) in cars and on bikes angle += (speed - 0.4) * step, then back by 0.98 ^ step, up to
    30 degrees more = 116. That is the PS2's 70 to 100 at 4:3 seen at 16:9 (86.1 to 115.6). Restart at 86 too.
 4. 0x21DFE0, 70 -> 81: draw distance = 81 / angle.
Its other lines are the PS2's HUD sizes and moon; this version has its own 16:9 HUD.

Sky. CClouds::RenderSkyPolys (0x5c64b8; PS2 0x2edc40) draws the background as five flat quads around the camera: a box of
half size 1 forward and 1.4 to the sides (times 30), top at 0.5. Nothing else clears the picture, so what the quads do not
cover keeps old or white pixels.
 5. The PS2 puts the end of the fog band at -0.1 and the bottom at -0.3, always, and always draws the bottom. The mobile
    version has -0.05 and -0.15 * (z / 40 + 1): the bottom sinks with the height but is not wider, so looking down from high
    up shows past its sides. Now the PS2's values, always drawn.
 6. The half width is 1.4 * tan(116 / 2) / tan(100 / 2): room for 116 degrees with the PS2's margin. The colours change only
    with the height, so a wider quad looks the same.
"""
import math, struct, sys

F = lambda v: struct.unpack(">I", struct.pack(">f", v))[0]
WIDE = 1.4 * math.tan(math.radians(116 / 2)) / math.tan(math.radians(100 / 2))
FOOT, CAR, FAST, LOD = 86.0, 86.0, 116.0, 81.0
EDITS = [  # va, stock words, new words
    (0x5D0228, [0x4082002C], [0x4800002C]),           # bne -> b 0x5d0254: SetFOV stores the angle as it comes
    (0x30D730, [0x3C60428C], [0x3C600000 | F(FOOT) >> 16]),   # on foot, restart
    (0x30D394, [F(70.0)], [F(FOOT)]),                 # on foot, the angle it goes to (used only at 0x30d754)
    (0x30FD60, None, [0x3C600000 | F(CAR) >> 16]),    # vehicle, restart (lis r3, 0x428c)
    (0x328298, [F(70.0)], [F(LOD)]),                  # LODDistMultiplier (used only at 0x329794)
    (0x30F540, [F(70.0)], [F(CAR)]),                  # vehicle, the angle the speed formula works from (used only at 0x30fdf8)
    (0x30FE30, None, [                                # vehicle: angle f1 = min(max(f1, 86), 116)
        0x3C600000 | F(CAR) >> 16,                    #   lis  r3, 86.0
        0x907A008C,                                   #   stw  r3, 0x8c(r26)
        0xC05A008C,                                   #   lfs  f2, 0x8c(r26)
        0xFC611028,                                   #   fsub f3, f1, f2
        0,                                            #   fsel f1, f3, f1, f2 (set below)
        0x3C600000 | F(FAST) >> 16,                   #   lis  r3, 116.0
        0x907A008C,                                   #   stw  r3, 0x8c(r26)
        0xC05A008C,                                   #   lfs  f2, 0x8c(r26)
        0xFC620828,                                   #   fsub f3, f2, f1
        0,                                            #   fsel f1, f3, f1, f2
        0xD03A008C,                                   #   stfs f1, 0x8c(r26)
        0x60000000, 0x60000000]),
    (0x5C6490, [F(0.025)], [F(0.0)]),                 # sky: z / 40 in the height factor, the factor stays 1
    (0x5C6494, [F(1.4)], [F(WIDE)]),                  # half width
    (0x5C64A0, [F(0.05)], [F(0.1)]),                  # end of the fog band
    (0x5C64A4, [F(0.15)], [F(0.3)]),                  # end of the band below the horizon
    (0x5C64B0, [F(-0.15)], [F(-0.3)]),                # the bottom
    (0x5C6B8C, [0x41820208], [0x48000128]),           # beq 0x5c6d94 (no player) -> b 0x5c6cb4: always draw the bottom
]
fsel = lambda t, a, c, b: 63 << 26 | t << 21 | a << 16 | b << 11 | c << 6 | 23 << 1      # t = c if a >= 0 else b
EDITS[6][2][4] = EDITS[6][2][9] = fsel(1, 3, 1, 2)
STOCK = {
    0x30FD60: [0x3C60428C],
    0x30FE30: [0x3C600031, 0xFC81F800, 0x3863F518, 0xC043002C, 0xFC011000, 0x4C401382, 0x41820010, 0x3C6042C8,
               0x907A008C, 0x48000010, 0x4084000C, 0x3C60428C, 0x907A008C]}


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    for va, old, new in EDITS:
        for i, (a, b) in enumerate(zip(old or STOCK[va], new)):
            o = va - 0x10000 + 4 * i
            assert struct.unpack_from(">I", d, o)[0] == a, "0x%x is not the stock word" % (va + 4 * i)
            struct.pack_into(">I", d, o, b)
    open(dst, "wb").write(d)
    print("widescreen: %g degrees on foot, %g to %g in vehicles; PS2 sky, half width %.4f" % (FOOT, CAR, FAST, WIDE))


if __name__ == "__main__":
    main(*sys.argv[1:3])
