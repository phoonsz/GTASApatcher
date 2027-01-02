"""The clouds seen from above, as on the PS2. Input is never changed. Args: IN.ELF OUT.ELF

CClouds::... 0x5c6e78 (PS2 0x2ef050) draws the flat clouds 160 to 190 m high and the soft ones around them, in the "fluffy clouds" colour and the cloud
alpha of timecyc.dat. The phone version, and so the PS3, draws less of them than the PS2, to spare the graphics chip:
                              PS2                          PS3
  flat clouds                 28 (slti at 0x2efb04)        16 (cmpwi at 0x5c77e4)
  their alpha                 timecyc (0x2ef310)           timecyc * 2 / 3 (0x5c714c)
  colour (3 corners of 4,     timecyc (s4, s3, s2)         timecyc * 3 / 4 (0x5c6f00 .. 0x5c6f9c)
  and the soft clouds)
Everything else (sizes, heights, wind, fading, 30 soft clouds) is the same in both. Six words change; no new code:
  0x5c6f08, 0x5c6f74, 0x5c6f88   (2x + x) / 4 -> (2x + 2x) / 4 = x, for green, red and blue
  0x5c714c, 0x5c7150             alpha * 2 / 3 -> alpha
  0x5c77e4                       16 -> 28"""
import struct, sys

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
BASE = 0x10000
addc = lambda t, a, b: 31 << 26 | t << 21 | a << 16 | b << 11 | 10 << 1
WORDS = {
    0x5C6F08: (addc(5, 5, 9), addc(5, 9, 9)),                  # r9 = 2 green
    0x5C6F74: (addc(3, 4, 6), addc(3, 6, 6)),                  # r6 = 2 red
    0x5C6F88: (addc(4, 7, 4), addc(4, 4, 4)),                  # r4 = 2 blue
    0x5C714C: (0x78840FA4, 0x60000000),                        # sldi r4,r4,1 -> nop
    0x5C7150: (0x7EA32096, 0x7C952378),                        # mulhw r21,r3,r4 -> mr r21,r4
    0x5C77E4: (0x2C0B0010, 0x2C0B001C),                        # cmpwi r11,16 -> 28
}
for va, (old, new) in WORDS.items():
    assert struct.unpack_from(">I", d, va - BASE)[0] == old, "unexpected word at %x: %08x, not %08x" % (va, struct.unpack_from(">I", d, va - BASE)[0], old)
    struct.pack_into(">I", d, va - BASE, new)
open(dst, "wb").write(d)
print("patched", len(WORDS), "words")
