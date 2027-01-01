"""Less work for the processor in every draw (2026-12-31). Args: IN.ELF OUT.ELF

Measured on a real PS3 (Las Venturas, 17 to 24 frames a second): the graphics chip waits, the processor's two threads are full. The game
hands each draw to its render thread as a few commands in a queue. Two things cost much more there than they have to; the commands stay the same:
  1. Every command ends with "sync; lwarx; add; stwcx.": the new words must reach memory before the queue's end moves (+0x294), so that
     the other thread never reads half a command. sync also waits until every earlier access of this processor is done everywhere, which nobody
     needs here; lwsync keeps exactly the order the queue needs. Only the 83 places that move the end forward; the 9 that turn the queue back
     (subf, 0x56ff4, 0x570d4, 0x57a70) keep sync.
  2. The shader select command 0x504e8 writes its constants byte by byte and reads the queue's pointer back after every word. 0x505a0 goes to
     fastdraw\\fastdraw.c, which writes the same words at once and ends at 0x5096c.
The C code is PPC32 (clang)."""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib
from patch_ps2hud import TOOLS, checked, link32

HERE = os.path.dirname(os.path.abspath(__file__))
SYNC, LWSYNC, ISYNC = 0x7C0004AC, 0x7C2004AC, 0x4C00012C
FIRST, LAST = 0x10000, 0x5B000                           # the code of the render queue and of the GL layer above it
HOOK, END = 0x505A0, 0x5096C                             # the loop over the constants; the command's end


def compiled():
    tmp = tempfile.mkdtemp(prefix="fastdraw_")
    obj = os.path.join(tmp, "fastdraw.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec", "-O2", "-ffreestanding",
                    "-fno-builtin", "-fno-pic", "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-fno-unroll-loops", "-c",
                    os.path.join(HERE, "fastdraw", "fastdraw.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    os.remove(obj)
    os.rmdir(tmp)
    checked(o)
    return o


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    put = lambda va, w: struct.pack_into(">I", d, cavelib.fileoff(d, va), w)
    b = lambda at, to: 0x48000000 | (to - at) & 0x3FFFFFC
    # 1. sync; lwarx a,0,p; add/subf b,..; stwcx. b,0,p; bne-; isync
    ends = []
    for va in range(FIRST, LAST, 4):
        if word(va) != SYNC:
            continue
        w = [word(va + 4 * k) for k in range(1, 6)]
        assert w[0] & 0xFC1F07FF == 0x7C000028 and w[2] & 0xFC1F07FF == 0x7C00012D and w[4] == ISYNC, hex(va)
        assert w[0] >> 11 & 31 == w[2] >> 11 & 31, hex(va)
        if w[1] & 0xFC0007FF == 0x7C000214:                                    # add: a command is ready
            ends.append(va)
        else:
            assert w[1] & 0xFC0007FF == 0x7C000050, hex(va)                    # subf: the queue turns back
    assert len(ends) == 83, len(ends)
    for va in ends:
        put(va, LWSYNC)
    # 2. the constants
    assert word(HOOK) == 0x7B7E0020 and word(0x50590) == 0x3BE00000 and word(0x50598) == 0x63FC0000, "0x505a0"       # r30 = r27; r31 = r28 = 0
    assert word(0x50968) >> 16 == 0x4180 and word(END + 4) == 0x38600008, "the end of the loop"
    at = cavelib.cave(d)
    blob, c = link32(compiled(), at + 24, {})
    for (w,) in struct.iter_unpack(">I", blob[:len(blob) & ~3]):                # 32 bit code: of the kept registers only those 0x504e8 saves
        assert not (w >> 26 in (36, 47) and w >> 16 & 31 == 1 and w >> 21 & 31 < 26) and w != 0x7C0802A6, "%08x" % w
    blob = struct.pack(">6I", b(at, c["constants"]) | 1, 0x2C030000, 0x41820008, b(at + 12, END),       # bl; cmpwi r3,0; beq +8; b
                       0x809DEF5C, b(at + 20, END + 4)) + blob                                          # lwz r4,-0x10a4(r29); b
    cavelib.commit(d, at, blob)
    put(HOOK, b(HOOK, at))
    open(dst, "wb").write(d)
    print("fastdraw: %d bytes at %#x, %d places without sync" % (len(blob), at, len(ends)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
