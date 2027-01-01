"""Points with alpha 0 are not blended any more: trees, smoke, explosions, clouds (2026-12-31). Args: IN.ELF OUT.ELF   (after patch_alphadual.py)

Measured on a PS3 (2026-12-12, wheat): the cost of see-through pictures is the blending (the RSX reads the screen and writes it back), not the
shader, texture or vertices. (Cs-Cd)*0+Cd = Cd: a point with alpha 0 changes nothing, but it was read and written like the rest. 42 to 89 % of the
points of the bushes are such points, about 40 % of the clouds. The alpha test of the RSX now leaves them out; the picture is the same.
Only for blending with SRC_ALPHA and ONE_MINUS_SRC_ALPHA or ONE. All on the render thread, in the wrapper of the two draw handlers:
 1. a draw without the test that blends and writes no depth (effects, particles, clouds, shadows, 2D): test GREATER 0 for this draw. With depth
    writing it stays as it was (an empty point writes its depth).
 2. patch_alphadual.py's draws without depth: GREATER 0 instead of ALWAYS.
 3. patch_alphadual.py's second pass (what the first left out, alpha <= reference, no depth written): it was LEQUAL reference, empty points
    included. Now GREATER 0 with the depth test LESS in place of LEQUAL: the points the first pass drew have exactly the depth that is stored,
    so LESS leaves them out. Different only where two faces lie in the very same place (5 of 12,964 models have such on one side, same picture).
Not with alpha factors of their own (patch_moon.py: the moon's phase is cut out by points that write alpha 0; seen on the PS3 2026-12-31), except
ZERO / ONE_MINUS_SRC_ALPHA (patch_halfclouds.py), which also leaves everything as it is.
Not while the grass holds the test (its function is not NEVER then)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

ALPHAFUNC, ALPHAON, CTX = 0x636ABC, 0x637E34, 0xC255A8                 # (ctx, func, ref), (ctx, on)
STATE = 0xC2D260                                                        # 1 = the depth test was changed
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
lis, li, ori = (lambda r, v: D(15, r, 0, v)), (lambda r, v: D(14, r, 0, v)), (lambda a, s, v: D(24, s, a, v))
lwz, lbz, stw, stb = (lambda r, o, a: D(32, r, a, o)), (lambda r, o, a: D(34, r, a, o)), (lambda r, o, a: D(36, r, a, o)), (lambda r, o, a: D(38, r, a, o))
cmpwi, addi = (lambda r, v: D(11, 0, r, v)), (lambda t, a, v: D(14, t, a, v))
std, ld = (lambda r, o, a: D(62, r, a, o)), (lambda r, o, a: D(58, r, a, o))
MFLR, MTLR, BLR, NOP, MTCTR12, BCTRL, BCTR = 0x7C0802A6, 0x7C0803A6, 0x4E800020, 0x60000000, 0x7D8903A6, 0x4E800421, 0x4E800420
OPD = {"idx": 0x7527F0, "nonidx": 0x7527F8}


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    b = lambda at, to: 0x48000000 | (to - at) & 0x3FFFFFC
    target = lambda at: at + ((word(at) & 0x3FFFFFC) - ((word(at) & 0x2000000) << 1))
    old = {k: word(a) for k, a in OPD.items()}
    assert word(0x5408C) == b(0x5408C, ALPHAFUNC) | 1 and word(0x54070) == b(0x54070, ALPHAON) | 1 and word(0x54014) == lwz(3, -0x11C4, 4), "rqSetAlphaTest"
    assert word(0x53DF0) == stw(3, -0x11D4, 4) and word(0x53C00) == lbz(5, 0x450C, 3) and word(0x53C94) == lbz(5, 0x452B, 3), "state of the handlers"
    # patch_alphadual.py: its body behind the first entry, the calls of AlphaFunc in it by their function
    assert old["idx"] >= 0xC30000 and word(old["idx"] + 8) >> 26 == 18, "patch_alphadual.py must be there first"
    body = target(old["idx"] + 8); calls = {}
    for va in range(body, body + 0x140, 4):
        if word(va) >> 26 == 18 and word(va) & 1 and target(va) == ALPHAFUNC:
            f = [word(v) & 0xFFFF for v in range(va - 32, va, 4) if word(v) >> 16 == 0x3880]
            assert len(f) == 1 and f[0] not in calls; calls[f[0]] = va
    assert sorted(calls) == [0x203, 0x204, 0x207], "patch_alphadual.py: other code"
    at = cavelib.cave(d); code, lab = [], {}
    mark = lambda n: lab.__setitem__(n, len(code))
    emit = lambda *w: code.extend(w)
    # cr0 = equal when the blending lets alpha 0 through unchanged. r9 = 0x7e0000 in; uses r0
    blendok = lambda no: [lwz(0, 0x4500, 9), cmpwi(0, 0), ("beq", 7), D(27, 0, 0, 1), cmpwi(0, 0), ("bne", no),
                          lwz(0, 0x4508, 9), D(27, 0, 0, 1), cmpwi(0, 0x303), ("bne", no), lwz(0, 0x44FC, 9), cmpwi(0, 0x302), ("bne", no), lwz(0, 0x4504, 9), cmpwi(0, 1), ("beq", 2), cmpwi(0, 0x303), ("bne", no)]
    for k in OPD:
        mark(k)
        emit(lis(12, old[k] >> 16), ori(12, 12, old[k] & 0xFFFF))
        if k == "idx": emit(("b", "body"))
    mark("body")
    emit(MTCTR12, lis(9, 0x78), lwz(0, -0x11C4, 9), cmpwi(0, 0x200), ("bne", "plain"),          # no test now
         lis(9, 0x7E), lbz(0, 0x450C, 9), cmpwi(0, 0), ("beq", "plain"),                        # blending
         lbz(0, 0x452A, 9), cmpwi(0, 0), ("beq", 3), lbz(0, 0x452B, 9), cmpwi(0, 0), ("bne", "plain"),    # no depth written
         *blendok("plain"),
         MFLR, std(0, 16, 1), D(62, 1, 1, -0x90 | 1), std(3, 0x70, 1), std(12, 0x78, 1),
         lis(3, CTX >> 16), lwz(3, CTX & 0xFFFF, 3), li(4, 1), ("bl", ALPHAON), NOP,
         lis(3, CTX >> 16), lwz(3, CTX & 0xFFFF, 3), li(4, 0x204), li(5, 0), ("bl", ALPHAFUNC), NOP,
         ld(3, 0x70, 1), ld(12, 0x78, 1), MTCTR12, BCTRL,
         lis(3, CTX >> 16), lwz(3, CTX & 0xFFFF, 3), li(4, 0), ("bl", ALPHAON), NOP,
         addi(1, 1, 0x90), ld(0, 16, 1), MTLR, BLR)
    mark("plain"); emit(BCTR)
    mark("second")                                                                             # in place of AlphaFunc(ctx, LEQUAL, ref)
    emit(lis(9, 0x7E), *blendok("same"), lis(9, 0x78), lwz(0, -0x11D4, 9), cmpwi(0, 0x203), ("bne", "same"),
         li(0, 0x201), stw(0, -0x11D4, 9), li(0, 1), stb(0, -0x11D0, 9), lis(9, STATE + 0x8000 >> 16), stw(0, STATE & 0xFFFF, 9))
    mark("over0"); emit(li(4, 0x204), li(5, 0))
    mark("same"); emit(("b", ALPHAFUNC))
    mark("always")                                                                             # in place of AlphaFunc(ctx, ALWAYS, ref)
    emit(lis(9, 0x7E), *blendok("same"), ("b", "over0"))
    mark("back")                                                                               # at the end, before AlphaFunc(ctx, GREATER, ref)
    emit(lis(9, STATE + 0x8000 >> 16), lwz(0, STATE & 0xFFFF, 9), cmpwi(0, 0), ("beq", "same"), li(0, 0), stw(0, STATE & 0xFFFF, 9),
         lis(9, 0x78), li(0, 0x203), stw(0, -0x11D4, 9), li(0, 1), stb(0, -0x11D0, 9), ("b", "same"))
    out = []
    for i, w in enumerate(code):
        if isinstance(w, tuple):
            me = at + 4 * i; to = at + 4 * lab[w[1]] if isinstance(w[1], str) else w[1] if w[1] > 99 else me + 4 + 4 * w[1]
            w = b(me, to) | (w[0] == "bl") if w[0][:2] in ("b", "bl") else {"beq": 0x41820000, "bne": 0x40820000}[w[0]] | (to - me) & 0xFFFC
        out.append(w)
    blob = struct.pack(">%dI" % len(out), *out)
    cavelib.commit(d, at, blob)
    A = lambda n: at + 4 * lab[n]
    for k, a in OPD.items(): struct.pack_into(">I", d, cavelib.fileoff(d, a), A(k))
    for f, n in ((0x203, "second"), (0x207, "always"), (0x204, "back")): struct.pack_into(">I", d, cavelib.fileoff(d, calls[f]), b(calls[f], A(n)) | 1)
    open(dst, "wb").write(d)
    print("skipempty: %d bytes at %#x; draws %x %x, second pass %x, always %x, back %x" % (len(blob), at, *(A(n) for n in ("idx", "nonidx", "second", "always", "back"))))


if __name__ == "__main__":
    main(*sys.argv[1:3])
