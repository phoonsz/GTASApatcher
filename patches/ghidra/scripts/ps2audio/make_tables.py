"""Writes tables.h: the SPU2's interpolation table (psx-spx, values of the chip), the PS2's pan table (0x62c9d0 =
cos(i/2 degrees)) and the low pass between the radio's main and bass tracks, measured on the disc (CR.PAK, least squares
over 860000 bass samples: level at 0, 25, .. 425 Hz, straight phase, one bass sample late).   Args: iop_spu2_gauss.inc OUT"""
import math, re, sys

g = [int(x) for x in re.findall(r"-?\d+", re.sub(r"//.*", "", open(sys.argv[1]).read()))]
assert len(g) == 512
db = [0] * 11 + [-.1, -.7, -3, -7.9, -16.7, -32.6, -53.4]
H = [10 ** (x / 20) for x in db]
low = []
for j in range(384):
    v = H[0] + 2 * sum(H[k] * math.cos(2 * math.pi * k * 25 * j / 24000) for k in range(1, 18))
    low.append(v * (1 if j < 256 else .5 + .5 * math.cos(math.pi * (j - 256) / 128)))
t = low[0] + 2 * sum(low[1:])
f = lambda x: "%.9gf" % x if "." in "%.9g" % x or "e" in "%.9g" % x else "%.9g.f" % x
row = lambda n, v: "static const float %s[%d] = {\n%s};\n" % (n, len(v), "".join(
    "  " + ", ".join(map(f, v[i:i + 8])) + ",\n" for i in range(0, len(v), 8)))
open(sys.argv[2], "w", newline="\n").write("/* made by make_tables.py */\n#define SCALE 3.05185094e-5f\n#define RING 2048\n"
    "#define DELAY 768u\n" + row("GAUSS", [x / 32768 for x in g]) + row("COS", [math.cos(math.radians(i / 2)) for i in range(181)])
    + row("LOW", [x / t for x in low]))
