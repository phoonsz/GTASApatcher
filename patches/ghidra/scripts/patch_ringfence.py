"""No full stop of the graphics chip when a frame has much grass (2026-12-31). Args: IN.ELF OUT.ELF

What is made anew for every frame (grass, effects, 2D) goes into a ring of 3 MB (0x77edf0) that the RSX reads. 0x194b8 puts it there. When more
than 1.5 MB came together since the last picture, it wrote label 0x46 and waited until the RSX had finished everything it had been given
(0x19568..0x195dc). Then the RSX had nothing to do until the next commands came, and the drawing thread had lost that time. Thick grass passes
1.5 MB in every frame. ringfence\\ringfence.c leaves a mark (the same label) every 256 KB and waits only for the mark behind the part that is
overwritten next: the ring, its size and what is drawn stay the same. 0x194b8 goes to it; 0x19600 (same code, no caller) is left alone.
Writable state: 80 bytes in the gap 0xC2D200 (no code refers to it). The C code is PPC32 (clang)."""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib
from patch_ps2hud import TOOLS, checked, link32

HERE = os.path.dirname(os.path.abspath(__file__))
PUT, STATE = 0x194B8, 0xC2D200
STOCK = {0x194B8: 0xF821FF71, 0x194BC: 0x7C0802A6, 0x19574: 0x38800046, 0x195FC: 0x4E800020}


def compiled():
    tmp = tempfile.mkdtemp(prefix="ringfence_")
    obj = os.path.join(tmp, "ringfence.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec", "-O2", "-ffreestanding",
                    "-fno-builtin", "-fno-pic", "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-fno-unroll-loops", "-msoft-float",
                    "-DSTATE=0xC2D200u", "-c", os.path.join(HERE, "ringfence", "ringfence.c"), "-o", obj], check=True, env=env,
                   capture_output=True, text=True)
    o = open(obj, "rb").read()
    os.remove(obj)
    os.rmdir(tmp)
    checked(o)
    return o


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    for va, w in STOCK.items():
        assert struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0] == w, hex(va)
    b = lambda at, to: 0x48000000 | (to - at) & 0x3FFFFFC
    std = lambda r, o: 62 << 26 | r << 21 | 1 << 16 | o
    ld = lambda r, o: 58 << 26 | r << 21 | 1 << 16 | o
    stdu = lambda n: 62 << 26 | 1 << 21 | 1 << 16 | -n & 0xFFFF | 1
    up = lambda n: 14 << 26 | 1 << 21 | 1 << 16 | n
    clr = lambda a, s: 30 << 26 | s << 21 | a << 16 | 0x20                      # clrldi a, s, 32
    MFLR, MTLR, BLR, SC, NOP = 0x7C0802A6, 0x7C0803A6, 0x4E800020, 0x44000002, 0x60000000
    at = cavelib.cave(d)
    # the way in: the C code saves only the low halves of the kept registers
    enter = [stdu(0x120), MFLR, std(0, 0x130)] + [std(r, 0x80 + 8 * (r - 14)) for r in range(14, 32)] + [clr(3, 3), clr(4, 4)]
    leave = [NOP] + [ld(r, 0x80 + 8 * (r - 14)) for r in range(14, 32)] + [ld(0, 0x130), MTLR, up(0x120), clr(3, 3), BLR]
    call = at + 4 * (len(enter) + 1 + len(leave))
    call3 = [stdu(0x90), MFLR, std(0, 0xA0), 0x7C6903A6, clr(3, 4), clr(4, 5), clr(5, 6), 0x4E800421, NOP, ld(0, 0xA0), MTLR, up(0x90), BLR]
    nap_at = call + 4 * len(call3)
    nap = [stdu(0x90), MFLR, std(0, 0xA0), 0x39600000 | 0x8D, 0x38600000 | 30, SC, ld(0, 0xA0), MTLR, up(0x90), BLR]
    code_at = nap_at + 4 * len(nap)
    blob, c = link32(compiled(), code_at, {"call3": call, "nap": nap_at})
    enter.append(b(at + 4 * len(enter), c["ring_put"]) | 1)
    glue = enter + leave + call3 + nap
    assert at + 4 * len(glue) == code_at
    blob = struct.pack(">%dI" % len(glue), *glue) + blob
    cavelib.commit(d, at, blob)
    struct.pack_into(">I", d, cavelib.fileoff(d, PUT), b(PUT, at))
    open(dst, "wb").write(d)
    print("ringfence: %d bytes at %#x" % (len(blob), at))


if __name__ == "__main__":
    main(*sys.argv[1:3])
