"""Texts on signs: number of lines, letters and colour as written in the model (2026-12-25). Args: IN.ELF OUT.ELF. In place, no code cave.

A sign's text (2d effect 7) has a 16 bit field: bits 0-1 lines (0 = 4), 2-3 letters a line (0 = 16), 4-5 colour (0 white, 1 black, 2 grey,
3 red). The PS3 turns the field's two bytes round when it reads the file (0x5c1e1c), but C2dEffect::Roadsign_GetNumLines / NumLetters /
PaletteID (0x5c2038, 0x5c2084, 0x5c20d0) take their bits from the other end of the number (>> 14, >> 12, >> 10: a C bit field on this
processor), which is always 0. So every sign was 4 lines of white text. Lines are height / lines high (0x5cf760): signs of 1 to 3 lines had
smaller letters in the wrong place. In the PS2 v1.03 files 396 of 523 texts have 1 to 3 lines, 25 are not white (Come-A-Lot, driving school...).
Now >> 0, >> 2, >> 4."""
import struct, sys

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
take = lambda right: 21 << 26 | 3 << 21 | 3 << 16 | ((32 - right) & 31) << 11 | 30 << 6 | 31 << 1      # r3 = r3 >> right & 3
for va, old, new in ((0x5C2038, 14, 0), (0x5C2084, 12, 2), (0x5C20D0, 10, 4)):
    o = va - 0x10000
    assert struct.unpack_from(">I", d, o)[0] == take(old), "0x%x is not the stock word" % va
    struct.pack_into(">I", d, o, take(new))
open(dst, "wb").write(d)
print("ps2signs: lines, letters and colour of the texts on signs come from the model")
