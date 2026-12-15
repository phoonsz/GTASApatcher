"""PS2 fog: let the distance fog reach 100% at the far clip. Input is never changed. Args: IN PS3Cache.dat OUT

PS2 / PC: linear fog from the camera fog plane (timecyc FogStart) to the far clip, up to full fog colour, so map
models near the far clip fade out completely.
PS3: the vertex shaders (shader text in the EBOOT, work\\shader\\gen.c line 275) compute
  Output.Fog.w = clamp((distance - FogDistances.x) * FogDistances.z, 0.0, 0.90)
so the far city always shows through at 10%. The shaders are precompiled in PS3Cache.dat (PS3Data.obb root): the
0.90 is a component of an 'internal-constant-N' parameter default in each vertex program (0.9 occurs nowhere else
in the shader text). This sets every 0.9 component of those defaults in vertex programs (0x1b5b) to 1.0; sizes and
layout unchanged (133 programs: the vertex programs that use fog; the other 108 declare
FogDistances but do not use it). Install as USRDIR/mods/PS3Cache.dat (needs the modsmem EBOOT)."""
import collections, struct, sys

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
u = lambda a: struct.unpack_from(">I", d, a)[0]
NINE, ONE = struct.pack(">f", 0.9), struct.pack(">f", 1.0)

progs, at = [], d.find(b"\x00\x00\x1b", 0)
while at >= 0:
    if u(at) in (0x1B5B, 0x1B5C) and u(at + 4) == 6:
        progs.append((at, u(at)))
    at = d.find(b"\x00\x00\x1b", at + 1)
vertex = [at for at, p in progs if p == 0x1B5B]
assert len(vertex) == 242, "unexpected cache (%d vertex programs)" % len(vertex)

changed, programs = 0, set()
for at in vertex:
    n, arr = u(at + 12), u(at + 16)
    for i in range(n):
        f = struct.unpack_from(">12I", d, at + arr + 48 * i)
        if not (f[4] and f[5]):
            continue
        name = bytes(d[at + f[4]:d.index(b"\0", at + f[4])]).decode("latin1")
        if not name.startswith("internal-constant"):
            continue
        for k in range(4):
            a = at + f[5] + 4 * k
            if d[a:a + 4] == NINE:
                d[a:a + 4] = ONE
                changed += 1
                programs.add(at)
assert len(programs) == 133, "fog constant found in %d programs" % len(programs)
open(dst, "wb").write(d)
print("%d constants 0.9 -> 1.0 in %d of %d vertex programs" % (changed, len(programs), len(vertex)))
