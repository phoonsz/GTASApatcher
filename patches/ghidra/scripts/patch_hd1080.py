"""The game in 1920x1080 (2027-01-01; takes up patch_1080p.py of 2026-12-10). Args: IN.ELF OUT.ELF
Before patch_gputile.py and patch_halfclouds.py: they look for this patch and make their second form. PARAM.SFO must list 1080p (step hd1080).

0x17a30 asks the console for 720p, then 576p and 480p; every buffer of the screen has the size it finds, and the 3D scene has its own, at most 1280 wide.
  0x17a84  asks for 1080p first; where the television has none, all goes on as before
  0xfa420  the scene may be 1920 wide
Only these two were changed in 2026-12: 15 to 18 pictures a second on a PS3 with all effects. What was wasted there:
  0x17828, 0x17834  the buffers kept for the screen (0x177e4) had lines of 1920 * 4 = 0x1e00 bytes. That is no size of a line for tiled memory: the display asks
                    for 0x2000 (cellGcmGetTiledPitchSize, 0x7cd498), found nothing that fits and took 26 MB more. They get the display's own size now
  0x556d4, 0x557ac, 0x557fc, 0x55854  render targets (0x555c4) 1920 wide: lines of 0x2000 too, so that they fit there and can be tiled
For a screen 1280 wide every number is the same as before."""
import struct, sys
import cavelib

b = lambda at, to, link=0: 0x48000000 | (to - at) & 0x3FFFFFC | link
ASK, CHOSEN, STUB = 0x17A84, 0x17B40, 0x6FD12C                      # cellVideoOutGetResolutionAvailability(0, id, aspect, 0)
PITCH = {0x556D4: (5, 5), 0x557AC: (3, 5), 0x557FC: (4, 5), 0x55854: (3, 3)}


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    at = cavelib.cave(d); code = []
    here = lambda: at + 4 * len(code)
    edits = {ASK: (b(ASK, STUB, 1), b(ASK, at, 1))}
    code += [0xF821FF81, 0x7C0802A6, 0xF8010090, 0x38600000, 0x38800001, 0x38A00002, 0x38C00000]         # stdu -0x80; mflr; std; (0, 1 = 1080p, 2, 0)
    code.append(b(here(), STUB, 1))
    code += [0xE8410028, 0xE8010090, 0x7C0803A6, 0x38210080, 0x2C030000, 0x40820018,                     # ld r2; ld r0; mtlr; addi; cmpwi r3, 0; bne there
             0x38600000, 0x38800002, 0x38A00002, 0x38C00000]                                             # not there: the game's own question
    code.append(b(here(), STUB))
    code.append(0x3BE00001); code.append(b(here(), CHOSEN))                                              # there: li r31, 1
    for va, (to, of) in PITCH.items():
        edits[va] = (0x5400103A | of << 21 | to << 16, b(va, here(), 1))                                 # slwi to, of, 2
        code += [edits[va][0], 0x28001E00 | to << 16, 0x4C820020, 0x38002000 | to << 21, 0x4E800020]     # cmplwi to, 0x1e00; bnelr; li to, 0x2000; blr
    edits |= {0x17828: (0x5463103A, 0x807FD498), 0x17834: (0x78A51764, 0x80BFD498),                      # lwz r3 / r5, 0x7cd498 (r31 = 0x7d0000 there)
              0xFA420: (0x3BE00500, 0x3BE00780), 0xFA42C: (0x28030500, 0x28030780)}
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    assert word(0x17820) == 0x3FE0007D and word(0x17868) == 0x33FFCD60 and word(0x17A94) == 0x3BE00002 and word(CHOSEN) == 0x63E30000, "the game's code moved"
    cavelib.commit(d, at, struct.pack(">%dI" % len(code), *code))
    for va, (old, new) in edits.items():
        assert word(va) == old, "%x: %08x" % (va, word(va))
        struct.pack_into(">I", d, cavelib.fileoff(d, va), new)
    open(dst, "wb").write(d)
    print("hd1080: %d bytes at %#x" % (4 * len(code), at))


if __name__ == "__main__":
    main(*sys.argv[1:3])
