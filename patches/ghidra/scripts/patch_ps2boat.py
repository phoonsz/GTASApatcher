"""PS2 boat steering (2026-12-23). Args: IN.ELF OUT.ELF.

CBoat::ProcessControlInputs, PS2 0x160280 (SLUS_209.46 v1.03): steer += (-stick / 128 - steer) * 0.2 in every frame.
The PS3 copy 0x579b68 also multiplies by the time step (0x579cb4 `fmadds f1, f1, f4, f31`, f4 = step), 1.668 at 30 fps, so the
rudder moves 0.334 of the way per frame instead of 0.2. Cars and bikes have the step in the PS2 too and are not touched.
Change: that instruction -> `fadds f1, f1, f31`."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
AT = 0x579CB4
off = cavelib.fileoff(d, AT)
assert struct.unpack_from(">3I", d, off - 8) == (0xEC2508B8, 0xEC2100F2, 0xEC21F93A), "boat steering not found"
struct.pack_into(">I", d, off, 0xEC21F82A)
open(dst, "wb").write(d)
print("ps2boat: the rudder moves 0.2 of the way per frame, as on the PS2")
