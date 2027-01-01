"""The program that lays the small picture of the grass over the scene along the edges of what stands in front of it (patch_halfclouds.py, 2027-01-01).
Laid over smoothly, a point right beside a person takes half of its grass from points that lie on the person, where there is none: a bare outline around everybody
in the grass. Here each of the four small points counts by how near its depth (the one it was drawn against: every second point of the scene) is to the depth of
the point itself, in parts of the distance. Is none of the four near, all count as before."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rsxfp
from rsxfp import OP, Ins, enc_src, enc_w0

W, H, UNIT, NEAR, LEAST = 640.0, 360.0, 7, 32.0, 1 / 1024
TOP = 0x1C9C0000, 0, 0x3FE00000
xy = lambda s: ["xyzw".index(c) for c in s.ljust(4, s[-1])]


def ins(op, dest, mask, *srcs, const=None, attr=0, unit=0, end=0):
    w = [enc_w0(OP[op], dest, sum(1 << "xyzw".index(c) for c in mask), attr=attr, unit=unit, end=end)]
    for n in range(3):
        kind, reg, swz, neg = (*srcs[n], 0)[:4] if n < len(srcs) else (0, 0, "xyzw", 0)
        w.append(enc_src(kind, reg, 0, xy(swz), neg) | TOP[n])
    return Ins(w, const)


R = lambda n, s="xyzw", neg=0: (0, n, s, neg)
C = lambda s="xyzw": (2, 0, s)
UV = lambda s="xyzw": (1, 0, s)
DEPTH = [255 * 256 / 16777215., 255 / 16777215., 0., 255 * 65536 / 16777215.]                      # depth in the bytes a, r, g; b = stencil


def program(F=2):
    """F: one small point is F x F of the scene"""
    AT = (.5 + (F == 3)) / F                            # the middle of the point of the scene that gave the depth: 0 of 0, 1, or 1 of 0, 1, 2
    SU, SV = F * W / (W - .5), F * H / (H - .5)         # the square's corner is 639.5 / 1280, 359.5 / 720 (F = 3: / 1920, / 1080)
    t = lambda d, s, u: ins("TEX", d, "xyzw", s, unit=u)
    p = [ins("MUL", 1, "xyzw", UV("xyxy"), C("xyxy"), const=[SU * W, SV * H, 0, 0], attr=4),
         ins("ADD", 1, "xyzw", R(1), C("xxyy"), const=[-.5, .5, 0, 0]),                            # x, y of the first and the last of the four small points
         ins("FRC", 2, "xy", R(1)),
         ins("FLR", 1, "xyzw", R(1)),
         ins("MAX", 1, "xyzw", R(1), C("xxxx"), const=[0, 0, 0, 0]),
         ins("MIN", 1, "xyzw", R(1), C("xyxy"), const=[W - 1, H - 1, 0, 0]),
         ins("ADD", 2, "zw", R(2, "xyxy", 1), C("xxxx"), const=[1, 0, 0, 0]),
         ins("MUL", 2, "xyzw", R(2, "zxzx"), R(2, "wwyy")),                                        # their shares in a smooth picture
         ins("MAD", 3, "xyzw", R(1), C("xyxy"), C("zwzw"), const=[1 / W, 1 / H, AT / W, AT / H]),      # where the scene's depth was taken
         ins("MUL", 0, "xy", UV("xyxy"), C("xyxy"), const=[SU, SV, 0, 0], attr=4)]
    for n, s in enumerate(("xy", "zy", "xw", "zw")): p += [t(4, R(3, s), UNIT), ins("DP4", 5, "xyzw"[n], R(4, "xyzw"), C("xyzw"), const=[DEPTH[0], DEPTH[1], 0., DEPTH[3]])]
    p += [t(4, R(0, "xy"), UNIT), ins("DP4", 3, "x", R(4), C(), const=[DEPTH[0], DEPTH[1], 0., DEPTH[3]]),
          ins("ADD", 5, "xyzw", R(5), R(3, "xxxx", 1)),
          ins("MAX", 5, "xyzw", R(5), R(5, "xyzw", 1)),
          ins("ADD", 3, "x", R(3, "xxxx", 1), C("xxxx"), const=[1.000001, 0, 0, 0]),               # 1 - depth = near / distance
          ins("RCP", 3, "x", R(3, "xxxx")),
          ins("MUL", 3, "x", R(3, "xxxx"), C("xxxx"), const=[NEAR, 0, 0, 0]),
          ins("MAD", 5, "xyzw", R(5, "xyzw", 1), R(3, "xxxx"), C("xxxx"), const=[1, 0, 0, 0]),
          ins("MAX", 5, "xyzw", R(5), C("xxxx"), const=[LEAST, 0, 0, 0]),
          ins("MUL", 5, "xyzw", R(5), R(2)),
          ins("DP4", 3, "x", R(5), C("xxxx"), const=[1, 0, 0, 0]),
          ins("RCP", 3, "x", R(3, "xxxx")),
          ins("MUL", 5, "xyzw", R(5), R(3, "xxxx")),
          ins("MAD", 1, "xyzw", R(1), C("xyxy"), C("zwzw"), const=[1 / F / W, 1 / F / H, .5 / F / W, .5 / F / H]),   # the small points in their picture
          t(4, R(1, "xy"), 0), ins("MUL", 0, "xyzw", R(4), R(5, "xxxx"))]
    for n, s in enumerate(("zy", "xw", "zw")): p += [t(4, R(1, s), 0), ins("MAD", 0, "xyzw", R(4), R(5, "yzw"[n] * 4), R(0), end=n == 2)]
    return p


def blob(F=2):
    """As the game's own cached programs: head, no parameters, the words 0x630a14 reads, the code."""
    code = rsxfp.build_ucode(program(F)); size = 0x40 + len(code)
    head = struct.pack(">8I", 0x1B5C, 6, size, 0, 0x20, 0x20, len(code), 0x40)
    return head + struct.pack(">3I3H4B", len(code) // 16, 0x4005, 0, 0x0001, 0xFFFF, 0, 6, 0, 0, 0).ljust(32, b"\0") + code
