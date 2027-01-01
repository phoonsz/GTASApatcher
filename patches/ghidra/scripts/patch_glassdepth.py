"""See-through glass of vehicles no longer hides the glass behind it (2026-12-31). Args: IN.ELF OUT.ELF

PS2: its GS test is GEQUAL 64 with AFAIL = FB_ONLY (RenderWare's start value, measured in 31,400 of 39,611 primitives of a GS dump, see
ghidra\\SKYGFX-DISSECTION.md): a point with alpha under 64 of 128 is blended but writes no depth. Glass of vehicles is one alpha for the whole
part, the material's: 77 (Hydra, many bikes) to 102 of 255 (Hunter, NRG-500, Comet) = 38 to 51 of 128, so it writes none; 128 = 64 still does.
PS3: the car pipeline 0x12acc0 has no test for these textures, all glass writes depth. What is drawn after it and lies behind is then left out:
from some sides the canopy of the Hydra (door, drawn after the body with its own glass), other panes, what is drawn later in the scene.
 0x12af68 (material alpha on, r30 = its colour): alpha under 128 -> depth write off, if it was on.
 0x12b378, 0x12b414 (material alpha off, after the draw or without one): on again.
Both passes of patch_carfxps2.py's glass lie between the two.
With the headlights on, glass showed from one side only (1.1.0, 2027-01-01): CVehicle::SetupRender 0x599968 draws vehicles from both sides, but the
light beam CVehicle::DoHeadLightBeam 0x5a8f68, drawn by CAutomobile / CBike::Render, ends with culling on (0x5a94c0). What has glass comes after it
(CVisibilityPlugins::RenderAlphaAtomics), and its glass is one layer that faces outwards: an open door's pane was gone from inside.
 0x5a94c0: state 0x14 (culling) = 1 (none), as before the beam; ResetAfterRender 0x599a88 turns it on again after the vehicle."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

STATE = 0xC2D264                                        # 1 = depth write is to come back
ON, OFF, RSSET, RSGET = 0x32CC8, 0x32C98, 0x73D2C, 0x73DAC
SITES = {0x12AF68: ON, 0x12B378: OFF, 0x12B414: OFF}
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
li, lis, addi = (lambda r, v: D(14, r, 0, v)), (lambda r, v: D(15, r, 0, v)), (lambda t, a, v: D(14, t, a, v))
lwz, stw, lbz, std, ld = ((lambda r, o, a, op=op: D(op, r, a, o)) for op in (32, 36, 34, 62, 58))
NOP, HI = 0x60000000, STATE + 0x8000 >> 16
ENTER = [D(62, 1, 1, -0x80 | 1), 0x7C0802A6, std(0, 0x90, 1)]
LEAVE = ["out", ld(0, 0x90, 1), 0x7C0803A6, addi(1, 1, 0x80), 0x4E800020]
BEGIN = ENTER + [("bl", ON), NOP, lbz(0, 3, 30), D(10, 0, 0, 128), ("bge", "out"), li(3, 8), addi(4, 1, 0x70), ("bl", RSGET), NOP,
                 lwz(0, 0x70, 1), D(11, 0, 0, 0), ("beq", "out"), li(3, 8), li(4, 0), ("bl", RSSET), NOP, lis(9, HI), li(0, 1), stw(0, STATE, 9)] + LEAVE
END = ENTER + [("bl", OFF), NOP, lis(9, HI), lwz(0, STATE, 9), D(11, 0, 0, 0), ("beq", "out"), li(0, 0), stw(0, STATE, 9),
               li(3, 8), li(4, 1), ("bl", RSSET), NOP] + LEAVE


def asm(at, code):
    lab, pc, out = {}, at, []
    for x in code:
        if isinstance(x, str): lab[x] = pc
        else: pc += 4
    for x in code:
        if isinstance(x, str): continue
        pc = at + 4 * len(out)
        if isinstance(x, tuple):
            to = lab.get(x[1], x[1]) - pc
            x = 0x48000001 | to & 0x3FFFFFC if x[0] == "bl" else {"beq": 0x41820000, "bge": 0x40800000}[x[0]] | to & 0xFFFC
        out.append(x)
    return out


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    bl = lambda a, t: 0x48000001 | (t - a) & 0x3FFFFFC
    for a, t in SITES.items(): assert word(a) == bl(a, t) and word(a + 4) == NOP, hex(a)
    assert word(0x12B3E4) == lbz(3, 3, 30) and word(0x12B410) == 0x4182000C, "r30 = colour, r27 = alpha"
    assert word(0x5A94BC) == li(3, 0x14) and word(0x5A94C0) == li(4, 2) and word(0x5A94C4) == bl(0x5A94C4, RSSET), "end of DoHeadLightBeam"
    struct.pack_into(">I", d, cavelib.fileoff(d, 0x5A94C0), li(4, 1))
    at = cavelib.cave(d); a = asm(at, BEGIN); b = asm(at + 4 * len(a), END)
    cavelib.commit(d, at, struct.pack(">%dI" % len(a + b), *a + b))
    for s, t in SITES.items(): struct.pack_into(">I", d, cavelib.fileoff(d, s), bl(s, at if t == ON else at + 4 * len(a)))
    open(dst, "wb").write(d)
    print("glassdepth: %d words at %x" % (len(a + b), at))


if __name__ == "__main__":
    main(*sys.argv[1:3])
