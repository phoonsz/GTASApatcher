"""Spec-only car materials take the FX path (2026-12-11). Input is never changed. Args: IN.ELF OUT.ELF
Needs patch_carfxps2.py (it supplies the PS2 colours; without it these meshes would get the stock reflection).

PS2 (SkyGfx CustomPipeRenderCB_PS2): the FX pass runs when env1, env2 OR spec is set (material flags 1/2/4), so a
material with specularity but no env shininess still gets the sun spec. PS3 car pipeline 0x12acc0: the env path
(SetEnvMapTexture 0x127c78) is taken only when (flags & 3) != 0 (0x12b00c `clrlwi r4,r29,30`), so those materials
get no spec (cheetah 21, admiral 10, sadler 5 such materials in the PS2 DFFs).
Change: 0x12b00c -> cave: r4 = flags & 3; if r4 == 0 and (flags & 4) and env data and its texture (env + 8, read by
0x127c78) are not 0: r4 = 4; b 0x12b010. carfx.c then sends envcolour 0 (shininess only with flags & 3) and the
spec colour, exactly the PS2 FX pass of such a material."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
HOOK, BACK = 0x12B00C, 0x12B010
CLRLWI_R4_R29_30 = 21 << 26 | 29 << 21 | 4 << 16 | 30 << 6 | 31 << 1
LWZX_R31_R3_R31 = 31 << 26 | 31 << 21 | 3 << 16 | 31 << 11 | 23 << 1
assert word(HOOK) == CLRLWI_R4_R29_30, "not clrlwi r4,r29,30 at 0x12b00c"
assert word(BACK) == LWZX_R31_R3_R31, "not lwzx r31,r3,r31 at 0x12b010"
assert word(0x12B004) == 31 << 26 | 4 << 21 | 31 << 16 | 986 << 1, "not extsw r31,r4 at 0x12b004"
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
beq = lambda frm, to: 16 << 26 | 12 << 21 | 2 << 16 | ((to - frm) & 0xFFFC)
at = cavelib.cave(d)
code = [
    CLRLWI_R4_R29_30,                                    # 0  r4 = flags & 3
    28 << 26 | 29 << 21 | 0 << 16 | 0x0003,              # 4  andi. r0, r29, 3
    None,                                                # 8  bne done
    28 << 26 | 29 << 21 | 0 << 16 | 0x0004,              # 12 andi. r0, r29, 4
    None,                                                # 16 beq done
    31 << 26 | 12 << 21 | 3 << 16 | 31 << 11 | 23 << 1,  # 20 lwzx r12, r3, r31   env data
    11 << 26 | 12 << 16,                                 # 24 cmpwi r12, 0
    None,                                                # 28 beq done
    32 << 26 | 12 << 21 | 12 << 16 | 8,                  # 32 lwz r12, 8(r12)     env texture
    11 << 26 | 12 << 16,                                 # 36 cmpwi r12, 0
    None,                                                # 40 beq done
    14 << 26 | 4 << 21 | 4,                              # 44 li r4, 4
    None,                                                # 48 done: b 0x12b010
]
DONE = at + 48
code[2] = 16 << 26 | 4 << 21 | 2 << 16 | ((DONE - (at + 8)) & 0xFFFC)   # bne
code[4] = beq(at + 16, DONE)
code[7] = beq(at + 28, DONE)
code[10] = beq(at + 40, DONE)
code[12] = b(DONE, BACK)
cavelib.commit(d, at, b"".join(struct.pack(">I", w) for w in code))
struct.pack_into(">I", d, cavelib.fileoff(d, HOOK), b(HOOK, at))
open(dst, "wb").write(d)
print("spec-only car materials take the FX path (cave %x)" % at)
