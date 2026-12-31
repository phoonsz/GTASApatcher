"""Vertex programs from main memory instead of video memory (2026-12-31). Args: IN.ELF OUT.ELF

The RSX holds four vertex programs at a time; the render thread sends another one with 0x4ece4 whenever a draw needs it (about 80 times
a frame in a busy street, about 35 instructions of 16 bytes each). It reads the program from shader+8, a copy in the RSX's own memory:
some 20 000 loads a frame in that street. The PPU reads that memory at only about 16 MB/s, and an emulator does not show it.
The same instructions are in main memory: shader+4 is the program as loaded (profile 0x1b5b), its instructions are at +[0x1c], and 0x642500
keeps them moved to the same place in the RSX as the copy (compared in a memory copy of the game: 756 of 756 equal, byte for byte).
So 0x63595c gets that address, and the second move (0x62f9d0 on the copy) goes away. What the RSX receives is the same.
No new code: six instructions that are no longer needed make room."""
import struct, sys

SITE = 0x4ED98
OLD = {0x4ED84: 0x807F0004, 0x4ED98: 0x4182002C, 0x4EDA4: 0x485F375D, 0x4EDAC: 0x80BF0018, 0x4EDB0: 0x63830000, 0x4EDB4: 0x80DF0008,
       0x4EDB8: 0x63440000, 0x4EDBC: 0x485E0C15, 0x4EDC0: 0x60000000, 0x4EDC4: 0x3C6000C2, 0x4EDC8: 0x63840000, 0x4EDCC: 0x806355A8,
       0x4EDD0: 0x80BF0018, 0x4EDD4: 0x80DF0008, 0x4EDD8: 0x485E6B85}
NOP = 0x60000000
NEW = {0x4ED98: 0x41820014,                      # beq 0x4edac: both ways come through the new address
       0x4EDAC: 0x80DF0004,                      # lwz r6, 4(r31)      the program in main memory
       0x4EDB0: 0x80A6001C,                      # lwz r5, 0x1c(r6)    where its instructions start
       0x4EDB4: 0x7CC62A14,                      # add r6, r6, r5
       0x4EDB8: NOP, 0x4EDBC: NOP, 0x4EDC0: NOP,
       0x4EDD4: NOP}                             # was: lwz r6, 8(r31)


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    for va, w in OLD.items():
        assert struct.unpack_from(">I", d, va - 0x10000)[0] == w, hex(va)
    for va, w in NEW.items():
        struct.pack_into(">I", d, va - 0x10000, w)
    open(dst, "wb").write(d)
    print("shadercopy: vertex programs are read from main memory")


if __name__ == "__main__":
    main(*sys.argv[1:3])
