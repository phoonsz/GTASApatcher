"""Small RSX (NV40) fragment-program toolkit for PS3Cache.dat (2026-12-11): parse the cache, decode / encode the
microcode, an interpreter to check edits, and a record rewriter (programs may grow: the cache is a plain stream).

Cache file (all big endian): u32 count, u32 version(1), then per record
    u32 key, u32 kind, u32 size, <size bytes: CgBinaryProgram>, u32 trailer (none after the last record)
Program blob: u32 profile (0x1b5b vertex / 0x1b5c fragment), rev 6, totalSize, paramCount, paramArray(0x20),
    programStruct, ucodeSize, ucodeOffset; the ucode is the LAST thing in the blob (so it can grow).
Fragment struct (5 words): instructionCount (16-byte slots incl. inline constants), attributeInputMask, partialTexType,
    texCoordsInputMask<<16 | texCoords2D, centroid<<16 | registerCount<<8 | flags.
Fragment instruction = 4 dwords, each stored with its 16-bit halves swapped (sw):
    w0: end 0, dest 1..6, fp16 dest 7, setcond 8, mask xyzw 9..12, attr 13..16 (1 COL0, 2 COL1, 3 FOGC,
        4+n TEXCOORDn), tex unit 17..20, exp_tex 21, prec 22..23 (0 fp32, 1 fp16, 2 fixed), opcode 24..29, no_dest 30,
        saturate 31
    w1/w2/w3 = src0/src1/src2: type 0..1 (0 temp, 1 input, 2 inline constant), reg 2..7, fp16 8,
        swizzle 9..16 (2 bits per component, x lowest), neg 17.
    w1 also: condition 18..20 (18 less, 19 equal, 20 greater; 7 = always, 0 = NEVER), condition swizzle 21..28, abs 29,
        condition register 30, 31.  w2: abs 18, precision modifiers 19..24, scale 28..30 (1 x2, 2 x4, 3 x8, 5 /2, 6 /4,
        7 /8), branch 31.  w3: abs 18, address 19..29, use index 30, perspective 31.
    run() does what these say or raises NotImplementedError; it does not model the rounding of fp16 (H registers).
    An inline constant (any source of type 2) is the next 16 bytes (4 floats, halves swapped).
Opcodes: MOV 1 MUL 2 ADD 3 MAD 4 DP3 5 DP4 6 MIN 8 MAX 9 SLT 0xA KIL 0x12 TEX 0x17 TXP 0x18 RCP 0x1A RSQ 0x1B EX2 0x1C
LG2 0x1D LRP 0x1F TXB 0x31 FRC 0x10 FLR 0x11 FENCT 0x3D FENCB 0x3E."""
import math
import struct

OP = dict(NOP=0, MOV=1, MUL=2, ADD=3, MAD=4, DP3=5, DP4=6, MIN=8, MAX=9, SLT=0xA, FRC=0x10, FLR=0x11, KIL=0x12, TEX=0x17, TXP=0x18, RCP=0x1A,
          RSQ=0x1B, EX2=0x1C, LG2=0x1D, LRP=0x1F, TXB=0x31, DP2=0x38, SGE=0xB, DIV=0x3A, DIVSQ=0x3B, FENCT=0x3D, FENCB=0x3E)
OPN = {v: k for k, v in OP.items()}
ATTR_COL0, ATTR_FOG = 1, 3


def sw(w):
    return ((w & 0xFFFF) << 16) | (w >> 16)


def attr_tex(n):
    return 4 + n


# ---------------- cache stream ----------------
class Cache:
    def __init__(self, data):
        self.head = bytes(data[:8])
        self.recs = []                       # [key, kind, blob(bytearray), trailer]
        u = lambda a: struct.unpack_from(">I", data, a)[0]
        pos = 8
        for _ in range(u(0)):
            key, kind, size = u(pos), u(pos + 4), u(pos + 8)
            end = pos + 12 + size
            self.recs.append([key, kind, bytearray(data[pos + 12:end]), u(end) if end < len(data) else None])
            pos = end + (4 if end < len(data) else 0)
        assert pos == len(data) or self.recs[-1][3] is None, "cache walk ended at %x of %x" % (pos, len(data))

    def tobytes(self):
        out = bytearray(self.head)
        for key, kind, blob, tr in self.recs:
            out += struct.pack(">III", key, kind, len(blob)) + blob + (struct.pack(">I", tr) if tr is not None else b"")
        return bytes(out)


class Prog:
    """View on a program blob (bytearray)."""

    def __init__(self, blob):
        self.b = blob

    u = property(lambda self: (lambda a: struct.unpack_from(">I", self.b, a)[0]))
    profile = property(lambda self: self.u(0))
    nparams = property(lambda self: self.u(12))
    pstruct = property(lambda self: self.u(20))
    ucsize = property(lambda self: self.u(24))
    ucoff = property(lambda self: self.u(28))

    def params(self):
        out = []
        for i in range(self.nparams):
            f = struct.unpack_from(">12I", self.b, self.u(16) + 48 * i)
            name = bytes(self.b[f[4]:self.b.index(b"\0", f[4])]).decode("latin1") if f[4] else ""
            out.append((name, f))
        return out

    def pdict(self):
        return {n: f for n, f in self.params()}

    # fragment
    def regcount(self):
        return (self.u(self.pstruct + 16) >> 8) & 0xFF

    def set_ucode(self, ucode, regcount=None):
        assert self.profile == 0x1B5C and len(ucode) % 16 == 0
        assert self.ucoff + self.ucsize == len(self.b), "ucode is not last in the blob"
        del self.b[self.ucoff:]
        self.b += ucode
        struct.pack_into(">I", self.b, 8, len(self.b))
        struct.pack_into(">I", self.b, 24, len(ucode))
        struct.pack_into(">I", self.b, self.pstruct, len(ucode) // 16)
        if regcount is not None:
            w = self.u(self.pstruct + 16)
            struct.pack_into(">I", self.b, self.pstruct + 16, (w & ~0xFF00) | (regcount << 8))


# ---------------- fragment instructions ----------------
class Ins:
    def __init__(self, w, const=None):
        self.w = list(w)                     # decoded (un-swapped) dwords
        self.const = const                   # 4 floats or None

    op = property(lambda s: (s.w[0] >> 24) & 0x3F)
    dest = property(lambda s: (s.w[0] >> 1) & 0x3F)
    dhalf = property(lambda s: (s.w[0] >> 7) & 1)
    mask = property(lambda s: (s.w[0] >> 9) & 0xF)
    attr = property(lambda s: (s.w[0] >> 13) & 0xF)
    unit = property(lambda s: (s.w[0] >> 17) & 0xF)
    sat = property(lambda s: (s.w[0] >> 31) & 1)

    def src(self, n):
        s = self.w[1 + n]
        return dict(type=s & 3, reg=(s >> 2) & 0x3F, half=(s >> 8) & 1, swz=[(s >> (9 + 2 * i)) & 3 for i in range(4)],
                    neg=(s >> 17) & 1)

    def has_const(self):
        return any((self.w[1 + n] & 3) == 2 for n in range(3))

    def raw(self):
        out = b"".join(struct.pack(">I", sw(x)) for x in self.w)
        if self.const is not None:
            out += b"".join(struct.pack(">I", sw(struct.unpack(">I", struct.pack(">f", f))[0])) for f in self.const)
        return out


def parse_ucode(data):
    ins, i = [], 0
    while i < len(data):
        w = [sw(struct.unpack_from(">I", data, i + 4 * k)[0]) for k in range(4)]
        i += 16
        c = None
        if any((x & 3) == 2 for x in w[1:4]) and (w[0] >> 24) & 0x3F not in (OP["FENCT"], OP["FENCB"]):
            c = [struct.unpack(">f", struct.pack(">I", sw(struct.unpack_from(">I", data, i + 4 * k)[0])))[0]
                 for k in range(4)]
            i += 16
        ins.append(Ins(w, c))
        if w[0] & 1:
            break
    assert i == len(data), "ucode parse ended at %d of %d" % (i, len(data))
    return ins


def check_fp(ins):
    """A program that is about to be written: every instruction can run, END on the last one only. The GS rounding of
    the PS2 twins was never executed (condition 0) from 2026-12-18 to 2026-12-24 because nothing looked."""
    for k, i in enumerate(ins):
        if i.op not in (OP["FENCT"], OP["FENCB"], OP["NOP"]):
            assert (i.w[1] >> 18) & 7, "fragment instruction %d (%s) has condition 0: it never runs" % (k, OPN.get(i.op, i.op))
        assert (i.w[0] & 1) == (k == len(ins) - 1), "fragment instruction %d: wrong END bit" % k


def build_ucode(ins):
    check_fp(ins)
    for i in ins:                                        # address field as in every stock instruction: 0x7FC with an input, else 0
        if i.op not in (OP["FENCT"], OP["FENCB"]) and not i.w[3] >> 30:
            i.w[3] = (i.w[3] & ~(0x7FF << 19)) | ((0x7FC << 19) if any(w & 3 == 1 for w in i.w[1:4]) else 0)
    out = b"".join(x.raw() for x in ins)
    return out


def enc_src(typ, reg, half, swz, neg=0):
    return typ | (reg << 2) | (half << 8) | sum(s << (9 + 2 * i) for i, s in enumerate(swz)) | (neg << 17)


def enc_w0(op, dest, mask, attr=0, unit=0, dhalf=0, prec=0, sat=0, end=0):
    return (end | (dest << 1) | (dhalf << 7) | (mask << 9) | (attr << 13) | (unit << 17) | (prec << 22) | (op << 24)
            | (sat << 31))


# ---------------- interpreter ----------------
def run(ins, inputs, tex, nreg=64, init=None):
    """inputs: {attr: [4 floats]}, tex(unit, coord)->[4 floats]. Returns dict of registers used as outputs
    (R0 / H0 final = colour: returns both). init: register state to start from (a copy is used), e.g. the state a
    run of the first instructions returned, to run the rest."""
    R = {k: list(v) for k, v in (init or {}).items()}
    zero = [0.0] * 4
    CC = R.setdefault(("CC", 0), [0.0] * 4)                  # condition register; ("KIL", 0) = 1: the pixel was dropped
    absbit = (1 << 29, 1 << 18, 1 << 18)

    def rd(kind, n):
        return list(R.get((kind, n), zero))

    def getsrc(i, s, const):
        d = i.src(s)
        if d["type"] == 0:
            v = rd("H" if d["half"] else "R", d["reg"])
        elif d["type"] == 1:
            v = list(inputs[i.attr])
        else:
            v = list(const)
        v = [v[d["swz"][k]] for k in range(4)]
        if i.w[1 + s] & absbit[s]:
            v = [abs(x) for x in v]
        if d["neg"]:
            v = [-x for x in v]
        return v

    for i in ins:
        op = i.op
        if op in (OP["FENCT"], OP["FENCB"]):
            continue
        cond, scale = (i.w[1] >> 18) & 7, (i.w[2] >> 28) & 7
        if op != OP["NOP"] and not cond:
            raise NotImplementedError("condition 0: this %s never runs" % OPN.get(op, op))
        if (i.w[0] >> 21) & 1 or i.w[1] >> 30 or i.w[2] & 0x8FF80000 or i.w[3] >> 30 or scale == 4:
            raise NotImplementedError("unknown bits in %s" % " ".join("%08x" % x for x in i.w))
        go = [(lambda x: bool(cond & (1 if x < 0 else 2 if x == 0 else 4)))(CC[(i.w[1] >> (21 + 2 * k)) & 3])
              for k in range(4)] if cond != 7 else [True] * 4
        if op == OP["KIL"]:
            if any(go[k] and i.mask >> k & 1 for k in range(4)):
                R[("KIL", 0)] = [1.0] * 4
            continue
        a = getsrc(i, 0, i.const) if op != OP["NOP"] else zero
        if op == OP["MOV"]:
            res = a
        elif op == OP["RSQ"]:
            res = [1.0 / abs(a[0]) ** 0.5 if a[0] else float("inf")] * 4
        elif op == OP["FLR"]:
            res = [float(math.floor(x)) for x in a]
        elif op == OP["FRC"]:
            res = [x - math.floor(x) for x in a]
        elif op == OP["RCP"]:
            res = [1.0 / a[0] if a[0] else float("inf")] * 4
        elif op in (OP["TEX"], OP["TXB"]):
            res = tex(i.unit, a)
        elif op == OP["SLT"]:
            b = getsrc(i, 1, i.const)
            res = [1.0 if x < y else 0.0 for x, y in zip(a, b)]
        else:
            b = getsrc(i, 1, i.const)
            if op == OP["MUL"]:
                res = [x * y for x, y in zip(a, b)]
            elif op == OP["ADD"]:
                res = [x + y for x, y in zip(a, b)]
            elif op == OP["MAD"]:
                c = getsrc(i, 2, i.const)
                res = [x * y + z for x, y, z in zip(a, b, c)]
            elif op == OP["DIV"]:
                res = [x / b[0] if b[0] else float("inf") for x in a]
            elif op == OP["DIVSQ"]:
                res = [x / abs(b[0]) ** 0.5 if b[0] else float("inf") for x in a]
            elif op == OP["DP2"]:
                res = [a[0] * b[0] + a[1] * b[1]] * 4
            elif op == OP["DP3"]:
                res = [sum(a[k] * b[k] for k in range(3))] * 4
            elif op == OP["DP4"]:
                res = [sum(a[k] * b[k] for k in range(4))] * 4
            elif op == OP["MIN"]:
                res = [min(x, y) for x, y in zip(a, b)]
            elif op == OP["MAX"]:
                res = [max(x, y) for x, y in zip(a, b)]
            elif op == OP["SGE"]:
                res = [1.0 if x >= y else 0.0 for x, y in zip(a, b)]
            elif op == OP["LRP"]:
                c = getsrc(i, 2, i.const)
                res = [x * y + (1 - x) * z for x, y, z in zip(a, b, c)]
            else:
                raise NotImplementedError("op %x" % op)
        if scale:
            res = [x * (1, 2, 4, 8, 0, 0.5, 0.25, 0.125)[scale] for x in res]
        if i.sat:
            res = [min(max(x, 0.0), 1.0) for x in res]
        key = ("H" if i.dhalf else "R", i.dest)
        cur = zero[:] if (i.w[0] >> 30) & 1 else R.setdefault(key, [0.0] * 4)
        setcc = (i.w[0] >> 8) & 1
        for k in range(4):
            if i.mask >> k & 1 and go[k]:
                cur[k] = res[k]
                if setcc:
                    CC[k] = res[k]
    return R


# ---------------- vertex programs (NV40) ----------------
# D0 (w0): address swizzle 0..1, condition swizzle w 2..3, z 4..5, y 6..7, x 8..9, condition 10..12 (10 less, 11 equal,
# 12 greater; 7 always), test on 13, update 14 and 29, dst_tmp 15..20, abs of src0..2 21..23, address register 24,
# condition register 25, saturate 26, indexed input 27, vec_result 30.
# vp_run() does what these say or raises NotImplementedError.
# D1 (w1): src0h 0..7, input 8..11, const 12..21, vec op 22..26, sca op 27..31.
# D2 (w2): src2h 0..5, src1 6..22, src0l 23..31.   D3 (w3): end 0, index_const 1, dst 2..6, sca_dst_tmp 7..12,
# vec mask w,z,y,x 13..16, sca mask w,z,y,x 17..20, src2l 21..31.  Source: type 0..1 (1 temp, 2 input, 3 const),
# reg 2..7, swizzle w 8..9, z 10..11, y 12..13, x 14..15, neg 16.
VEC = dict(NOP=0, MOV=1, MUL=2, ADD=3, MAD=4, DP3=5, DPH=6, DP4=7, DST=8, MIN=9, MAX=10, SLT=11, SGE=12, ARL=13, FRC=14,
           FLR=15, SEQ=16, SGT=18, SLE=19, SNE=20)
SCA = dict(NOP=0, MOV=1, RCP=2, RCC=3, RSQ=4, EXP=5, LOG=6, LG2=13, EX2=14)


def vp_src(w, n):
    s = (((w[1] & 0xFF) << 9) | (w[2] >> 23), (w[2] >> 6) & 0x1FFFF, ((w[2] & 0x3F) << 11) | (w[3] >> 21))[n]
    return s


def vp_set_src(w, n, s):
    if n == 0:
        w[1] = (w[1] & ~0xFF) | (s >> 9)
        w[2] = (w[2] & ~(0x1FF << 23)) | ((s & 0x1FF) << 23)
    elif n == 1:
        w[2] = (w[2] & ~(0x1FFFF << 6)) | (s << 6)
    else:
        w[2] = (w[2] & ~0x3F) | (s >> 11)
        w[3] = (w[3] & 0x1FFFFF) | ((s & 0x7FF) << 21)


def vp_enc_src(typ, reg, swz, neg=0):
    """swz: components for x,y,z,w (0..3)."""
    return typ | (reg << 2) | (swz[3] << 8) | (swz[2] << 10) | (swz[1] << 12) | (swz[0] << 14) | (neg << 16)


def vp_parse(blob, p):
    n = p.ucsize // 16
    return [list(struct.unpack_from(">4I", blob, p.ucoff + 16 * i)) for i in range(n)]


def vp_build(words):
    return b"".join(struct.pack(">4I", *w) for w in words)


def vp_set_ucode(p, words):
    assert p.profile == 0x1B5B and p.ucoff + p.ucsize == len(p.b)
    # the game loads 4 programs at 128-instruction steps (0x4ed6c): a longer one overwrites its neighbour
    assert len(words) <= 128, "vertex program of %d instructions, the game's slots hold 128" % len(words)
    for k, w in enumerate(words):
        assert (w[3] & 1) == (k == len(words) - 1), "vertex instruction %d: wrong END bit" % k
        assert (w[0] >> 10) & 7 == 7 or (w[0] >> 13) & 1 and (w[0] >> 10) & 7, "vertex instruction %d: condition" % k
        # none of the game's own 740 double instructions does it, and a real RSX draws black (console, 2026-12-30); RPCS3 does not mind
        assert not ((w[1] >> 22) & 0x1F and (w[1] >> 27) & 0x1F and not (w[0] >> 30) & 1 and (w[0] >> 15) & 0x3F == (w[3] >> 7) & 0x3F != 0x3F), \
            "vertex instruction %d: both operations write the same register" % k
    del p.b[p.ucoff:]
    p.b += vp_build(words)
    struct.pack_into(">I", p.b, 8, len(p.b))
    struct.pack_into(">I", p.b, 24, 16 * len(words))
    struct.pack_into(">I", p.b, p.pstruct, len(words))          # instruction count (first word of the struct)


def vp_run(words, inputs, consts):
    """inputs: {index: 4 floats}, consts: {index: 4 floats}. Returns (temps, outputs)."""
    import math
    T, O = {}, {}
    CC, ADR = [0.0] * 4, [[0] * 4, [0] * 4]

    def rd(w, n):
        s = vp_src(w, n)
        t, reg = s & 3, (s >> 2) & 0x3F
        if t == 1:
            v = list(T.get(reg, [0.0] * 4))
        elif t == 2:
            v = list(inputs[(w[1] >> 8) & 0xF])
        elif t == 3:
            v = list(consts[((w[1] >> 12) & 0x3FF) + (ADR[(w[0] >> 24) & 1][w[0] & 3] if (w[3] >> 1) & 1 else 0)])
        else:
            v = [0.0] * 4
        sw = [(s >> 14) & 3, (s >> 12) & 3, (s >> 10) & 3, (s >> 8) & 3]
        v = [v[k] for k in sw]
        if (w[0] >> (21 + n)) & 1:
            v = [abs(x) for x in v]
        return [-x for x in v] if (s >> 16) & 1 else v

    def scal(op, x):
        if op == SCA["MOV"]:
            return x
        if op == SCA["RCP"]:
            return 1.0 / x if x else math.inf
        if op == SCA["RSQ"]:
            return 1.0 / math.sqrt(abs(x)) if x else math.inf
        if op == SCA["LG2"]:
            return math.log2(x) if x > 0 else -math.inf
        if op == SCA["EX2"]:
            return 2.0 ** x if x > -1e30 else 0.0
        raise NotImplementedError("sca op %d" % op)

    for w in words:
        vop, sop = (w[1] >> 22) & 0x1F, (w[1] >> 27) & 0x1F
        cond, test, upd = (w[0] >> 10) & 7, (w[0] >> 13) & 1, ((w[0] >> 14) & 1, (w[0] >> 29) & 1)
        if not cond or cond != 7 and not test or upd[0] != upd[1] or w[0] & 0x9A000000:
            raise NotImplementedError("condition or unknown bits in %s" % " ".join("%08x" % x for x in w))
        if (upd[0] or test or (w[0] >> 26) & 1) and sop != SCA["NOP"]:
            raise NotImplementedError("condition / saturate together with a scalar operation")
        go = [(lambda x: bool(cond & (1 if x < 0 else 2 if x == 0 else 4)))(CC[(w[0] >> s) & 3]) for s in (8, 6, 4, 2)] \
            if test else [True] * 4
        a, b, c = rd(w, 0), rd(w, 1), rd(w, 2)
        if vop in (VEC["NOP"], VEC["ARL"]):
            vres = None
        elif vop == VEC["MOV"]:
            vres = a
        elif vop == VEC["MUL"]:
            vres = [x * y for x, y in zip(a, b)]
        elif vop == VEC["ADD"]:
            vres = [x + z for x, z in zip(a, c)]
        elif vop == VEC["MAD"]:
            vres = [x * y + z for x, y, z in zip(a, b, c)]
        elif vop == VEC["DP3"]:
            vres = [sum(a[k] * b[k] for k in range(3))] * 4
        elif vop == VEC["DPH"]:
            vres = [sum(a[k] * b[k] for k in range(3)) + b[3]] * 4
        elif vop == VEC["SEQ"]:
            vres = [1.0 if x == y else 0.0 for x, y in zip(a, b)]
        elif vop == VEC["SNE"]:
            vres = [1.0 if x != y else 0.0 for x, y in zip(a, b)]
        elif vop == VEC["SLE"]:
            vres = [1.0 if x <= y else 0.0 for x, y in zip(a, b)]
        elif vop == VEC["DP4"]:
            vres = [sum(a[k] * b[k] for k in range(4))] * 4
        elif vop == VEC["MAX"]:
            vres = [max(x, y) for x, y in zip(a, b)]
        elif vop == VEC["MIN"]:
            vres = [min(x, y) for x, y in zip(a, b)]
        elif vop == VEC["SLT"]:
            vres = [1.0 if x < y else 0.0 for x, y in zip(a, b)]
        elif vop == VEC["SGE"]:
            vres = [1.0 if x >= y else 0.0 for x, y in zip(a, b)]
        elif vop == VEC["SGT"]:
            vres = [1.0 if x > y else 0.0 for x, y in zip(a, b)]
        elif vop == VEC["FLR"]:
            vres = [float(math.floor(x)) for x in a]
        elif vop == VEC["FRC"]:
            vres = [x - math.floor(x) for x in a]
        else:
            raise NotImplementedError("vec op %d" % vop)
        if vres is not None and (w[0] >> 26) & 1:
            vres = [min(max(x, 0.0), 1.0) for x in vres]
        sres = None if sop == SCA["NOP"] else scal(sop, c[0])
        vmask = [(w[3] >> 16) & 1, (w[3] >> 15) & 1, (w[3] >> 14) & 1, (w[3] >> 13) & 1]
        smask = [(w[3] >> 20) & 1, (w[3] >> 19) & 1, (w[3] >> 18) & 1, (w[3] >> 17) & 1]
        if vop == VEC["ARL"]:
            for k in range(4):
                if vmask[k]:
                    ADR[(w[0] >> 15) & 1][k] = int(math.floor(a[k]))
        if upd[0]:
            for k in range(4):
                if vmask[k] and go[k]:
                    CC[k] = vres[k]
        if vres is not None and ((w[0] >> 30) & 1 or (w[0] >> 15) & 0x3F != 0x3F):
            tgt = O.setdefault((w[3] >> 2) & 0x1F, [0.0] * 4) if (w[0] >> 30) & 1 else \
                T.setdefault((w[0] >> 15) & 0x3F, [0.0] * 4)
            for k in range(4):
                if vmask[k] and go[k]:
                    tgt[k] = vres[k]
        if sres is not None:                                 # sca_dst_tmp 0x3f = the scalar goes to output o[dst]
            tgt = O.setdefault((w[3] >> 2) & 0x1F, [0.0] * 4) if (w[3] >> 7) & 0x3F == 0x3F else \
                T.setdefault((w[3] >> 7) & 0x3F, [0.0] * 4)
            for k in range(4):
                if smask[k]:
                    tgt[k] = sres
    return T, O


def vp_ins(vop, dst, vmask, srcs, const=0, inp=0, out=False, end=False):
    """One NV40 vertex instruction, vector op only. dst: temp index, or output index with out=True.
    vmask: 'xyzw' subset. srcs: 3 encoded sources (vp_enc_src); unused ones should repeat a harmless input."""
    w0 = 0x1C6C | ((0x3F if out else dst) << 15) | ((1 << 30) if out else 0)
    s0, s1, s2 = srcs
    w1 = (vop << 22) | (const << 12) | (inp << 8) | (s0 >> 9)
    w2 = ((s0 & 0x1FF) << 23) | (s1 << 6) | (s2 >> 11)
    vm = sum(1 << b for c, b in zip("xyzw", (16, 15, 14, 13)) if c in vmask)
    w3 = ((s2 & 0x7FF) << 21) | vm | (0x3F << 7) | ((dst if out else 0x1F) << 2) | (1 if end else 0)
    return [w0, w1, w2, w3]
