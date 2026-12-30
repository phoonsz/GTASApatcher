"""The grab of GTA Vice City Stories (PS2) as animations of San Andreas (2026-12-29). Args: IN OUT GAME.DTZ. IN = anim/ped.ifp (block ped).
Used with patch_vcsgrab.py.

GAME.DTZ (PS2/GAME.DTZ on the player's own disc) is zlib data. An animation there is { u32 sequences; char name[24]; u16 count; u16; f32 length },
a sequence { u16 type (2 = has a place, 8 = the key is a hash of the bone's name); u16 frames; u32 frames at; u32 key }, a frame of half floats:
quaternion, time since the frame before, and in the root the place. San Andreas (ANP3, compressed) keeps the quaternion * 4096, the time from the
start * 60 and the place * 1024 as s16. BONE (hash -> bone number) comes from 64 animations that both games have.

Those animations also show how one becomes the other (as in lcs_sprint.py): the values are the same, but collar bones = value * C and
upper arms = C^-1 * value. San Andreas has longer legs, so the root goes up by what puts the feet where San Andreas' own fightidle has them
(2 to 7 cm, measured at the start and the end of each animation on the ped's skeleton; Fight_grb_r at each key); lying on the floor nothing is added.
Vice City Stories has no fingers, toes, jaw, brows, breasts and belly. The game sets a bone that a whole-body animation leaves out to zero turn, not to
its rest: faces came apart and the bodies of 180 of the 265 peds bent by up to 47 cm (2026-12-29). So all of them are written: the fist, face and body
of fightidle and the straight toes of idle_stance (feet are stiff in Vice City Stories). On CJ the game itself turns 301 and 302 (upper arm muscles). The new animations keep their names and go last in the block;
a second run replaces them."""
import struct, sys, zlib
from lcs_sprint import COLLAR, inv, mul, read_block, text, unit, write_block

BONE = {3751673856: 0, 3096051713: 1, 2590244866: 2, 3170631683: 3, 3917152260: 4, 1855520773: 5, 2958163999: 31, 674234400: 32, 508690465: 33,
        3352625186: 34, 2301952021: 21, 290914326: 22, 2052063255: 23, 4262002712: 24, 3453157417: 41, 3438018602: 42, 691535915: 43,
        4197580851: 51, 4113563700: 52, 283377717: 53}
FIST, TOES = (25, 26, 35, 36), (44, 54)
FACE = (8, 6, 7, 302, 301, 201)              # jaw, brows, breasts, belly
# name in Vice City Stories: root raised at the start and at the end (metres); more than two: at each key of the root, measured on CJ's soles
CLIPS = {
    "Fight_grab": (-0.005, 0.017),
    "Fight_grab_idle": (0.018, 0.018),
    "Fight_grabbed": (0.015, 0.048),
    "Fight_grabbed_idle": (0.052, 0.052),
    "Fight_shove": (0.018, 0.024),
    "Fight_shoved": (0.048, 0.000),
    "Fight_grab_jab": (0.017, 0.017),
    "Fight_grabbed_jab": (0.051, 0.051),
    "Fight_grab_stom": (0.017, 0.017),
    "Fight_grabbed_stom": (0.051, 0.051),
    "Fight_shove_re": (0.024, -0.005),
    "Fight_shoved_fall": (0.000, 0.000),
    "Fight_shoved_end": (0.000, 0.000),
    "Fight_grab_ko": (0.017, 0.082),
    "Fight_grabbed_ko": (0.052, 0.029),
    "Fight_grab_ko_re": (0.082, -0.005),
    "Fight_grabbed_ko_re": (0.029, 0.000),
    "Fight_grab_fwd": (0.070, 0.070),
    "Fight_grabbed_fwd": (0.101, 0.103),
    "Fight_grb_idl": (0.067, 0.067),
    "Fight_grbd_idl": (0.071, 0.071),
    "Fight_grb_r_end": (0.075, 0.036),
    "Fight_grbd_r_end": (0.131, 0.000),
    "Fight_grb_snap": (0.067, 0.075),
    "Fight_grbd_r_snap": (0.073, 0.131),
    "Fight_grb_r": (-0.051, 0.010, 0.030, 0.088, 0.092, -0.039, -0.051),
    "Fight_grb_r_hi": (0.073, 0.073),
    "Fight_grbd_r_hi": (0.071, 0.071),
    "Fight_grb_r_lo": (0.073, 0.073),
    "Fight_grbd_r_lo": (0.071, 0.071),
    "Fight_grb_r_knee": (0.073, 0.073),
    "Fight_grbd_r_knee": (0.071, 0.071),
}


def clips(path):
    g = zlib.decompress(open(path, "rb").read())
    out = {}
    for name in CLIPS:
        key, at = name.encode() + b"\0", -1
        while True:
            at = g.find(key, at + 1)
            assert at >= 0, name + " is not in this GAME.DTZ"
            if at % 4 or at < 4:
                continue
            first, count, length = struct.unpack_from("<I", g, at - 4)[0], struct.unpack_from("<H", g, at + 24)[0], struct.unpack_from("<f", g, at + 28)[0]
            if count == 20 and first < len(g) and 0 < length < 5:
                break
        rows = {}
        for i in range(count):
            kind, n, where, k = struct.unpack_from("<HHII", g, first + 12 * i)
            t, step, r = 0.0, 16 if kind & 2 else 10, []
            for j in range(n):
                v = struct.unpack_from("<5e", g, where + step * j)
                t += v[4]
                r.append((t, unit(v[:4]), struct.unpack_from("<3e", g, where + step * j + 10) if kind & 2 else None))
            rows[BONE[k]] = r
        assert len(rows) == 20 and rows[0][0][2], name + ": unexpected bones"
        out[name] = rows, length
    return out


def check(path):
    """Stops with a plain sentence when this is not the file of the disc this was written for."""
    try:
        clips(path)
    except (OSError, zlib.error, struct.error, AssertionError, KeyError) as e:
        raise SystemExit("Vice City Stories: %s cannot be used (%s). The American PS2 disc, SLUS_215.90, is the one that was tried." % (path, e))


def turn(bone, q):
    if bone in COLLAR:
        return mul(q, unit(COLLAR[bone]))
    if bone - 1 in COLLAR:
        return mul(inv(unit(COLLAR[bone - 1])), q)
    return q


def add(d, source):
    head, anims = read_block(d)
    assert text(head) == b"ped"
    new = {n.lower().encode() for n in source}
    anims = [a for a in anims if text(a[0]) not in new]
    model = next(b for a, b in anims if text(a) == b"fightidle")
    flat = {b[2]: b[3] for b in next(b for a, b in anims if text(a) == b"idle_stance")}
    assert all(b in [x[2] for x in model] for b in FIST + TOES + FACE), "fightidle has other bones"
    for name, (rows, length) in source.items():
        bones, up = [], CLIPS[name]
        assert len(up) == 2 or len(up) == len(rows[0]), name
        for bn, _, bone, data in model:
            if bone in rows:
                out, last, used = b"", None, -1
                for i, (t, q, p) in enumerate(rows[bone]):
                    s = round(t * 60)
                    if s <= used:
                        continue
                    q = turn(bone, q)
                    if last and sum(x * y for x, y in zip(q, last)) < 0:
                        q = tuple(-x for x in q)                                     # neighbours on the same side
                    last, used = q, s
                    out += struct.pack("<5h", *(round(x * 4096) for x in q), s)
                    if bone == 0:
                        out += struct.pack("<3h", *(round(x * 1024) for x in (p[0], p[1], p[2] + (up[0] + (up[1] - up[0]) * t / length if len(up) == 2 else up[i]))))
                bones.append([bn, 4 if bone == 0 else 3, bone, out])
            else:
                bones.append([bn, 3, bone, (flat[bone] if bone in TOES else data)[:8] + b"\0\0"])
        assert len(bones) == 32, name
        anims.append((name.encode().ljust(24, b"\0"), bones))
    return write_block(head, anims), len(anims)


def main(src, dst, dtz):
    d, n = add(open(src, "rb").read(), clips(dtz))
    open(dst, "wb").write(d)
    print("ped: %d animations, %d of them the grab of Vice City Stories" % (n, len(CLIPS)))


if __name__ == "__main__":
    main(*sys.argv[1:4])
