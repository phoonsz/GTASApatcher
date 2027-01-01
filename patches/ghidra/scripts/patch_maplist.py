"""Room for 2700 objects of the map at a time instead of 1500 (2027-01-01). Args: IN.ELF OUT.ELF

CStreaming::Init2 makes the list of the objects that are ready to draw (ms_rwObjectInstances 0x89f0b0) with 1500 places of 12 bytes. When it is full,
AddEntity 0x1a22c0 takes an object apart for each new one, and it is made again when the camera comes back to it. Measured in RPCS3 with
tools/objlist/objlist.py: full in 130 of 671 seconds of play. The PS2 has 1000 places, with its shorter view.
2700 is what the two `li` can hold; the list grows by 14 KB."""
import struct, sys
import cavelib

N = 2700
EDITS = {0x3EBA64: (0x38604650, 0x38600000 | N * 12), 0x3EBA78: (0x388005DC, 0x38800000 | N), 0x3EBA94: (0x38804644, 0x38800000 | (N - 1) * 12)}


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    for va, (old, new) in EDITS.items():
        o = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, o)[0] == old, hex(va)
        struct.pack_into(">I", d, o, new)
    open(dst, "wb").write(d)
    print("maplist: %d places" % N)


if __name__ == "__main__":
    main(*sys.argv[1:3])
