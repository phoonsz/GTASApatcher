"""The program that lays the small picture of the grass over the scene along the edges of what stands in front of it (patch_halfclouds.py, 2027-01-01).
Laid over smoothly, a point right beside a person takes half of its grass from points that lie on the person, where there is none: a bare outline around everybody
in the grass. Here each of the four small points counts by how near its depth (the one it was drawn against: every second point of the scene) is to the depth of
the point itself, in parts of the distance. Is none of the four near, all count as before.
Which of the two points in a row and in a column the small depth holds is the chip's affair: 2 n by the PS3's own rule, 2 n + 1 in RPCS3, where a bare line stayed on
the left and upper side of people. So both, one across from the other, have to be near (2027-01-01)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rsxfp
from rsxfp import OP, Ins, enc_src, enc_w0

W, H, UNIT, NEAR, LEAST = 640.0, 360.0, 7, 32.0, 1 / 1024
SU, SV = 2 * W / (W - .5), 2 * H / (H - .5)             # the square's corner is 639.5 / 1280, 359.5 / 720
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


def program():
    t = lambda d, s, u: ins("TEX", d, "xyzw", s, unit=u)
    p = [ins("MUL", 1, "xyzw", UV("xyxy"), C("xyxy"), const=[SU * W, SV * H, 0, 0], attr=4),
         ins("ADD", 1, "xyzw", R(1), C("xxyy"), const=[-.5, .5, 0, 0]),                            # x, y of the first and the last of the four small points
         ins("FRC", 2, "xy", R(1)),
         ins("FLR", 1, "xyzw", R(1)),
         ins("MAX", 1, "xyzw", R(1), C("xxxx"), const=[0, 0, 0, 0]),
         ins("MIN", 1, "xyzw", R(1), C("xyxy"), const=[W - 1, H - 1, 0, 0]),
         ins("ADD", 2, "zw", R(2, "xyxy", 1), C("xxxx"), const=[1, 0, 0, 0]),
         ins("MUL", 2, "xyzw", R(2, "zxzx"), R(2, "wwyy")),                                        # their shares in a smooth picture
         ins("MAD", 3, "xyzw", R(1), C("xyxy"), C("zwzw"), const=[1 / W, 1 / H, .25 / W, .25 / H]),      # where the scene's depth was taken: here, or one further
         ins("MUL", 0, "xy", UV("xyxy"), C("xyxy"), const=[SU, SV, 0, 0], attr=4)]
    far = lambda reg, s, at: [t(4, R(3, s), UNIT), ins("DP4", reg, at, R(4, "xyzw"), C("xyzw"), const=[DEPTH[0], DEPTH[1], 0., DEPTH[3]])]
    p += [t(4, R(0, "xy"), UNIT), ins("DP4", 0, "z", R(4), C(), const=[DEPTH[0], DEPTH[1], 0., DEPTH[3]])]                                      # the point's own depth
    for reg in (5, 6):
        for n, s in enumerate(("xy", "zy", "xw", "zw")): p += far(reg, s, "xyzw"[n])
        p += [ins("ADD", reg, "xyzw", R(reg), R(0, "zzzz", 1)), ins("MAX", reg, "xyzw", R(reg), R(reg, "xyzw", 1))]
        if reg == 5: p += [ins("ADD", 3, "xyzw", R(3), C("xyxy"), const=[.5 / W, .5 / H, 0, 0])]
    p += [ins("MAX", 5, "xyzw", R(5), R(6)), ins("MOV", 3, "x", R(0, "zzzz")),
          ins("ADD", 3, "x", R(3, "xxxx", 1), C("xxxx"), const=[1.000001, 0, 0, 0]),               # 1 - depth = near / distance
          ins("RCP", 3, "x", R(3, "xxxx")),
          ins("MUL", 3, "x", R(3, "xxxx"), C("xxxx"), const=[NEAR, 0, 0, 0]),
          ins("MAD", 5, "xyzw", R(5, "xyzw", 1), R(3, "xxxx"), C("xxxx"), const=[1, 0, 0, 0]),
          ins("MAX", 5, "xyzw", R(5), C("xxxx"), const=[LEAST, 0, 0, 0]),
          ins("MUL", 5, "xyzw", R(5), R(2)),
          ins("DP4", 3, "x", R(5), C("xxxx"), const=[1, 0, 0, 0]),
          ins("RCP", 3, "x", R(3, "xxxx")),
          ins("MUL", 5, "xyzw", R(5), R(3, "xxxx")),
          ins("MAD", 1, "xyzw", R(1), C("xyxy"), C("zwzw"), const=[.5 / W, .5 / H, .25 / W, .25 / H]),   # the small points in their picture
          t(4, R(1, "xy"), 0), ins("MUL", 0, "xyzw", R(4), R(5, "xxxx"))]
    for n, s in enumerate(("zy", "xw", "zw")): p += [t(4, R(1, s), 0), ins("MAD", 0, "xyzw", R(4), R(5, "yzw"[n] * 4), R(0), end=n == 2)]
    return p


def blob():
    """As the game's own cached programs: head, no parameters, the words 0x630a14 reads, the code."""
    code = rsxfp.build_ucode(program()); size = 0x40 + len(code)
    head = struct.pack(">8I", 0x1B5C, 6, size, 0, 0x20, 0x20, len(code), 0x40)
    return head + struct.pack(">3I3H4B", len(code) // 16, 0x4005, 0, 0x0001, 0xFFFF, 0, 7, 0, 0, 0).ljust(32, b"\0") + code
