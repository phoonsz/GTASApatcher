"""Memory for the grass SPU state (grass_ps2.rs v20): the data segment's .bss is made to end at 0xC30000, so the 256
bytes at 0xC2FF00 are zero at start and belong to the grass code (status, SPU thread id, frame number, control block,
error). Runs LAST (order 99): earlier patches put their own .bss at the end of the data segment (grain 0xC271A0,
radiosity 0xC271A4, carfxps2 after them) and check that end; this one only extends it past theirs.
Args: IN.ELF OUT.ELF. Input is never changed."""
import struct, sys

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
STATE, END = 0xC2FF00, 0xC30000
phoff, = struct.unpack_from(">Q", d, 0x20)
ph = lambda i: phoff + 56 * i
va, memsz = struct.unpack_from(">Q", d, ph(1) + 16)[0], struct.unpack_from(">Q", d, ph(1) + 40)[0]
assert struct.unpack_from(">I", d, ph(1))[0] == 1 and va == 0x750000, "program header 1 is not the data segment"
assert va + memsz <= STATE, "the data segment already reaches the grass state (%#x)" % (va + memsz)
for i in range(struct.unpack_from(">H", d, 0x38)[0]):
    kind, = struct.unpack_from(">I", d, ph(i))
    start, size = struct.unpack_from(">Q", d, ph(i) + 16)[0], struct.unpack_from(">Q", d, ph(i) + 40)[0]
    if kind == 1 and i != 1 and size:
        assert start >= END or start + size <= va, "segment %d overlaps %#x..%#x" % (i, va, END)
struct.pack_into(">Q", d, ph(1) + 40, END - va)
open(dst, "wb").write(d)
print("data segment .bss end %#x -> %#x (grass state %#x)" % (va + memsz, END, STATE))
