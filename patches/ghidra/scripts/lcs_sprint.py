"""The sprint with a two-handed weapon of GTA Liberty City Stories (PS2) as an animation of San Andreas (2026-12-29).
Args: IN OUT GAME.DTZ. IN = anim/ped.ifp (block ped) or texdb/gta3.img (fat.ifp and muscular.ifp; the PS3 game reads its animations from there,
never from anim/anim.img). Used with patch_lcssprint.py. The order and number of the files in the archive stay, so MINFO.BIN still fits.

GAME.DTZ (CHK/PS2 on the player's own disc) is zlib data. An animation there is { u32 sequences; char name[24]; u16 count; u16; f32 length },
a sequence { u16 type (2 = has a place, 0x10 = the key's lower half is the bone number); u16 frames; u32 frames at; u32 key }, a frame of half
floats: quaternion, time since the frame before, and in the root the place. San Andreas (ANP3, compressed) keeps the quaternion * 4096,
the time from the start * 60 and the place * 1024 as s16. Bone numbers, axes and quaternions are the same in both.

Both games have the plain sprint too (sprint_civi), which shows how one becomes the other:
- root turn, pelvis, spine, neck, head, forearms, hands: the same values.
- collar bones: San Andreas = value * C, upper arms = C^-1 * value, C = COLLAR. The two cancel out: the arms stand as before.
- In Liberty City Stories the armed and the plain sprint have the same root, pelvis and legs (0.05 degrees apart in the world). So those
  bones are taken from the block's own sprint, which is that very movement fitted to the longer legs of San Andreas: feet on the ground,
  the same speed as the plain sprint, as in Liberty City Stories.
fat and muscular do not exist there. Their own sprint gives the root, the legs and the times, and the spine is turned so that the upper body
stands in the world as in Liberty City Stories. The fingers keep the grip of the block's own armed run.
The new animation is called NAME and goes last in its block; a second run replaces it."""
import math, struct, sys, zlib

NAME = b"start_armed"      # the end of the EBOOT's text "walk_start_armed" (patch_lcssprint.py)
SOURCE = b"playersprint_armed\0"
BLOCKS = {b"ped": (b"sprint_civi", b"run_armed"), b"fat": (b"fatsprint", b"fatrun_armed"), b"muscular": (b"musclesprint", b"musclerun_armed")}
UPPER = (2, 3, 4, 5, 31, 32, 33, 34, 21, 22, 23, 24)      # spine, neck, head, arms: from Liberty City Stories
FINGERS = (25, 26, 35, 36)
COLLAR = {31: (0.0, 0.0760, -0.0088, 0.9971), 21: (0.0, -0.0758, -0.0087, 0.9971)}


def unit(q):
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


def mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def inv(q):
    return (-q[0], -q[1], -q[2], q[3])


def at(frames, t):
    """The turn at time t: spherical between two frames, as the game plays it."""
    for (t0, a), (t1, b) in zip(frames, frames[1:]):
        if t <= t1:
            k, c = max(0.0, (t - t0) / (t1 - t0)), sum(x * y for x, y in zip(a, b))
            b, c = (tuple(-x for x in b), -c) if c < 0 else (b, c)
            w = math.acos(min(1.0, c))
            if w < 1e-4:
                return b if k > 0.5 else a
            return unit(tuple((math.sin((1 - k) * w) * x + math.sin(k * w) * y) / math.sin(w) for x, y in zip(a, b)))
    return frames[-1][1]


def lcs(path):
    """{bone: [(time from the start, quaternion)]} and the length."""
    g = zlib.decompress(open(path, "rb").read())
    a = g.find(SOURCE)
    assert a > 0 and g.count(SOURCE) == 1, "the armed sprint is not in this GAME.DTZ"
    first, count, length = struct.unpack_from("<I", g, a - 4)[0], struct.unpack_from("<H", g, a + 24)[0], struct.unpack_from("<f", g, a + 28)[0]
    assert count == 24 and abs(length - 0.533) < 0.001, "unexpected armed sprint: %d bones, %.3f s" % (count, length)
    out = {}
    for i in range(count):
        kind, n, where, key = struct.unpack_from("<HHII", g, first + 12 * i)
        if not kind & 0x10:
            continue                                                                 # the two toes: not used
        t, step, rows = 0.0, 16 if kind & 2 else 10, []
        for k in range(n):
            v = struct.unpack_from("<5e", g, where + step * k)
            t += v[4]
            rows.append((t, unit(v[:4])))
        out[key & 0xffff] = rows
    assert all(b in out and len(out[b]) == 17 for b in UPPER + (0, 1)), "bones missing in the armed sprint"
    return out, length


def check(path):
    """Stops with a plain sentence when this is not the file of the disc lcs() was written for."""
    try:
        lcs(path)
    except (OSError, zlib.error, struct.error, AssertionError) as e:
        raise SystemExit("Liberty City Stories: %s cannot be used (%s). The American PS2 disc, SLUS_214.23, is the one that was tried." % (path, e))


def read_block(d):
    """An ANP3 block: its name and [(name, [[bone name, type, bone, frame bytes]])]."""
    assert d[:4] == b"ANP3"
    name, n, o, out = d[8:32], struct.unpack_from("<I", d, 32)[0], 36, []
    for _ in range(n):
        an, (count, size, flags) = d[o:o + 24], struct.unpack_from("<III", d, o + 24)
        assert flags == 1
        o, bones = o + 36, []
        for _ in range(count):
            bn, (kind, frames, bone) = d[o:o + 24], struct.unpack_from("<IIi", d, o + 24)
            size = {3: 10, 4: 16}[kind] * frames
            bones.append([bn, kind, bone, d[o + 36:o + 36 + size]])
            o += 36 + size
        out.append((an, bones))
    assert o == struct.unpack_from("<I", d, 4)[0] + 8, "block size differs"
    return name, out


def write_block(name, anims):
    b = name + struct.pack("<I", len(anims))
    for an, bones in anims:
        b += an + struct.pack("<III", len(bones), sum(len(x[3]) for x in bones), 1)
        for bn, kind, bone, data in bones:
            b += bn + struct.pack("<IIi", kind, len(data) // {3: 10, 4: 16}[kind], bone) + data
    return b"ANP3" + struct.pack("<I", len(b)) + b


text = lambda b: b.split(b"\0")[0].lower()


def turns(bone):
    step = {3: 10, 4: 16}[bone[1]]
    rows = [struct.unpack_from("<5h", bone[3], i) for i in range(0, len(bone[3]), step)]
    return [(r[4], unit([x / 4096 for x in r[:4]])) for r in rows]


def add(d, source, length):
    head, anims = read_block(d)
    sprint, armed = BLOCKS[text(head)]
    anims = [a for a in anims if text(a[0]) != NAME]
    get = lambda n: next(b for a, b in anims if text(a) == n)
    own, hold = {b[2]: b for b in get(sprint)}, {b[2]: b for b in get(armed)}
    root, pelvis = turns(own[0]), turns(own[1])
    times = [t for t, _ in root]
    new = []
    for bn, kind, bone, data in get(sprint):
        if bone in FINGERS:
            data = hold[bone][3][:8] + b"\0\0"
        elif bone in UPPER:
            data, last = b"", None
            for t in times:
                s = t / times[-1] * source[0][-1][0]
                q = at(source[bone], s)
                if bone == 2:
                    q = mul(mul(inv(mul(at(root, t), at(pelvis, t))), mul(at(source[0], s), at(source[1], s))), q)
                elif bone in COLLAR:
                    q = mul(q, unit(COLLAR[bone]))
                elif bone - 1 in COLLAR:
                    q = mul(inv(unit(COLLAR[bone - 1])), q)
                if last and sum(x * y for x, y in zip(q, last)) < 0:
                    q = tuple(-x for x in q)                                         # neighbours on the same side
                last = q
                data += struct.pack("<5h", *(round(x * 4096) for x in q), t)
        new.append([bn, kind, bone, data])
    anims.append((NAME.ljust(24, b"\0"), new))
    return write_block(head, anims), len(anims), times[-1] / 60


def main(src, dst, dtz):
    d = open(src, "rb").read()
    source, length = lcs(dtz)
    if d[:4] == b"ANP3":
        d, n, t = add(d, source, length)
        print("ped: %d animations, armed sprint %.3f s" % (n, t))
    else:
        assert d[:4] == b"VER2", "neither an IFP nor an IMG"
        d = bytearray(d)
        for i in range(struct.unpack_from("<I", d, 4)[0]):
            at_, size = struct.unpack_from("<IH", d, 8 + 32 * i)
            if text(d[16 + 32 * i:40 + 32 * i]) in (b"fat.ifp", b"muscular.ifp"):
                b, n, t = add(bytes(d[at_ * 2048:(at_ + size) * 2048]), source, length)
                b += bytes(-len(b) % 2048)
                if len(b) > size * 2048:                                             # no room in its place: to the end of the archive
                    d += bytes(-len(d) % 2048)
                    at_ = len(d) // 2048
                    d += b
                else:
                    b = b.ljust(size * 2048, b"\0")
                    d[at_ * 2048:at_ * 2048 + len(b)] = b
                struct.pack_into("<IH", d, 8 + 32 * i, at_, len(b) // 2048)
                print("%s: %d animations, armed sprint %.3f s" % (text(d[16 + 32 * i:40 + 32 * i]).decode(), n, t))
    open(dst, "wb").write(d)


if __name__ == "__main__":
    main(*sys.argv[1:4])
