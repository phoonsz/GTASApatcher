"""PS2 car FX values for the shaders (2026-12-11). Input is never changed. Args: IN.ELF OUT.ELF
Needs C:\\msys64\\ucrt64\\bin (clang, ld.lld, llvm-objcopy). Pairs with the cache patch patch_carfxcache.py v4.

PS2 car FX pass (SkyGfx CustomPipeRenderCB_PS2 / ps2CarFxVS, see ghidra\\CARFX-PS2-PLAN.md) needs per material:
the env matrix (clump LTM x inverse env1Frame), the env offset/scale (envXform), 192/128 x shininess x lightmult and
96/128 x specularity x lightmult. The PS3 sends the shader only EnvMapCoefficient. This patch:
  1. carfx\\carfx.c (compiled here, PPC32, absolute addresses) computes the values for the mesh about to be drawn
     into a state added at the end of .bss (data segment memsz + 0x3080): 0x70 bytes of values, the env2 stamp counter
     at +0x70 and the per-atomic env2 table (512 x 24 bytes) at +0x80.
  2. car pipeline 0x12acc0, at the draw `ori r3,r28,0; bl 0xce8dc` (0x12b3f8): cave calls carfx_compute(atomic=r17,
     mesh=r28, state), draws, then clears the state flag. v3: a mesh with vertex alpha (glass, r27) and FX is drawn
     twice like the PS2: without FX, then FX only, ONE/ONE, black fog (RwRenderStateSet 0x73d2c / Get 0x73dac,
     material colour rgb 0 + material properties 0xce068 so the base colour is 0), states restored after.
  3. EmuShader::Select 0x3acd8, at its epilogue (0x3b8bc `ld r0,0xd0(r1)`, r29 = this): for a program with the env
     map flag 0x40: shader->SetVectorConstant (vtable +8, 0x5006c, 4 floats each) of c28 = id 11
     EnvMapCoefficient, c29 = id 23 WaterSpecs, c23 = id 3 DirBackLightDirection, c30 = id 17 DetailTilingFactor
     (registers fixed by the shader generator; no stock env vertex program reads c23 or c29, c30 only for Effects.y).
     Car mesh: the state values (c28.x = the env2 UV2 switch, v2). Any other env draw keeps the stock coefficient
     (read back from the constant table, 0x7db5e0 + 11*28 + 8). Any other env draw: c28 = (coefficient, 0, 0, 0), c29 = c23 = c30 = 0, so the cache patch keeps
     the stock maths (c30.w = 0) and never multiplies left-over values (a 1- or 3-float upload leaves the rest of
     the register undefined).
"""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = r"C:\msys64\ucrt64\bin"
src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
bl = lambda frm, to: b(frm, to) | 1

# ---- hook checks
CAR_HOOK, CAR_BACK, DRAW = 0x12B3F8, 0x12B404, 0xCE8DC
SEL_HOOK, SEL_BACK = 0x3B8BC, 0x3B8C0
assert word(CAR_HOOK) == 0x63830000, "not ori r3,r28,0 at 0x12b3f8"
assert word(CAR_HOOK + 4) == bl(CAR_HOOK + 4, DRAW), "not bl 0xce8dc at 0x12b3fc"
assert word(CAR_HOOK + 8) == 0x60000000, "not nop at 0x12b400"
assert word(SEL_HOOK) == 0xE80100D0 and word(SEL_BACK) == 0x7C0803A6, "Select epilogue differs"
assert word(0x3ACE8) == 0x7C7D1B78 or word(0x3ACE8) == 0x607D0000, "Select does not keep this in r29"
assert word(0x611F78 + 0) is not None

# ---- .bss state (end of the data segment)
phoff = struct.unpack_from(">Q", d, 0x20)[0]
phentsize = struct.unpack_from(">H", d, 0x36)[0]
ph1 = phoff + phentsize
va1, memsz1 = struct.unpack_from(">Q", d, ph1 + 16)[0], struct.unpack_from(">Q", d, ph1 + 40)[0]
STATE = (va1 + memsz1 + 15) & ~15
SIZE = 0x80 + 512 * 24
assert (STATE + SIZE) >> 16 == (va1 + memsz1 - 1) >> 16, "state would cross into an unmapped page"
struct.pack_into(">Q", d, ph1 + 40, STATE + SIZE - va1)
SAN = STATE + 64          # (stock coefficient, 0, 0, 0)
ZERO = STATE + 80
FLAG = STATE + 96
COEF = 0x7DB5E0 + 11 * 28 + 8
ha = lambda a: ((a + 0x8000) >> 16) & 0xFFFF
lo = lambda a: a & 0xFFFF


def li(r, v): return 14 << 26 | r << 21 | (v & 0xFFFF)
def lis(r, v): return 15 << 26 | r << 21 | (v & 0xFFFF)
def addi(rt, ra, v): return 14 << 26 | rt << 21 | ra << 16 | (v & 0xFFFF)
def ori(ra, rs, v): return 24 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def lwz(rt, off, ra): return 32 << 26 | rt << 21 | ra << 16 | (off & 0xFFFF)
def stw(rs, off, ra): return 36 << 26 | rs << 21 | ra << 16 | (off & 0xFFFF)
def ld(rt, off, ra): return 58 << 26 | rt << 21 | ra << 16 | (off & 0xFFFC)
def std(rs, off, ra): return 62 << 26 | rs << 21 | ra << 16 | (off & 0xFFFC)
def stdu(rs, off, ra): return 62 << 26 | rs << 21 | ra << 16 | (off & 0xFFFC) | 1
def andi_(ra, rs, v): return 28 << 26 | rs << 21 | ra << 16 | v
def cmpwi(ra, v): return 11 << 26 | ra << 16 | (v & 0xFFFF)
def beq(frm, to): return 16 << 26 | 12 << 21 | 2 << 16 | ((to - frm) & 0xFFFC)
def OR_DOT(ra, rs, rb): return 31 << 26 | rs << 21 | ra << 16 | rb << 11 | 444 << 1 | 1
MFLR0, MTLR0, MTCTR8, BCTRL, NOP = 0x7C0802A6, 0x7C0803A6, 0x7D0903A6, 0x4E800421, 0x60000000

A = cavelib.cave(d)
FRAME = 0x120


RSSET, RSGET, MATPROPS, LIGHTING = 0x73D2C, 0x73DAC, 0xCE068, 0x7E5098
assert word(RSSET) == 0xF821FF81 and word(RSGET) == 0xF821FF91, "RwRenderStateSet/Get prologues differ"
assert word(0x12AF98) == 0x807C0030 and word(0x12AF9C) == 0xE8810070 and word(0x12AFA0) == bl(0x12AFA0, MATPROPS), \
    "car pipe material properties call differs"
assert word(0x12B3E4) == 0x887E0003, "r30 is not the material colour at the draw"


def car_glue(at, c_addr):
    """compute; one draw, or for a car mesh with vertex alpha (glass) the PS2's two passes: the mesh without FX,
    then the FX alone added ONE/ONE with black fog (SkyGfx CustomPipeRenderCB_PS2). FX alone = material colour
    rgb 0 (MaterialDiffuse 0 -> base colour 0, alpha kept for the same alpha test)."""
    F = FRAME
    w, fix = [], []
    def L(name): w.append(("label", name))
    def br(kind, name): w.append((kind, name))
    def calladdr(target): w.append(("bl", target))
    def setrs(state, val=None, slot=None):
        w.append(li(3, state))
        w.append(li(4, val) if slot is None else lwz(4, slot, 1))
        calladdr(RSSET)
    w += [stdu(1, -F, 1), MFLR0, std(0, F + 0x10, 1)]
    w += [std(r, 0x30 + 8 * (r - 14), 1) for r in range(14, 32)]
    w += [ori(3, 17, 0), ori(4, 28, 0), lis(5, ha(STATE)), addi(5, 5, lo(STATE))]
    calladdr(c_addr)
    w += [ld(r, 0x30 + 8 * (r - 14), 1) for r in range(14, 32)]     # the C code keeps only the low halves
    w += [cmpwi(27, 0)]; br("beq", "single")
    w += [lis(11, ha(FLAG)), lwz(12, lo(FLAG), 11), cmpwi(12, 0)]; br("beq", "single")
    w += [ld(12, F + 0x70, 1), andi_(12, 12, 0x40)]; br("beq", "single")      # rxGEOMETRY_MODULATE
    w += [lis(11, ha(LIGHTING)), lwz(12, lo(LIGHTING), 11), cmpwi(12, 0)]; br("beq", "single")
    w += [lis(14, ha(STATE)), addi(14, 14, lo(STATE)), lwz(15, 28, 14), lwz(16, 44, 14), OR_DOT(0, 15, 16)]
    br("beq", "single")                                              # no env and no spec colour
    w += [li(0, 0), stw(0, 28, 14), stw(0, 44, 14), ori(3, 28, 0)]
    calladdr(DRAW); w.append(NOP)                                    # pass 1: no FX
    w += [stw(15, 28, 14), stw(16, 44, 14)]
    for k, st in enumerate((10, 11, 14, 15)):
        w += [li(3, st), addi(4, 1, 0xC0 + 4 * k)]; calladdr(RSGET)
    setrs(10, 2); setrs(11, 2)                                       # ONE / ONE
    w += [lwz(12, 0xC8, 1), cmpwi(12, 0)]; br("beq", "nofog1")
    setrs(15, 0); setrs(14, 0); setrs(14, 1)                         # black fog (re-setup through FOGENABLE)
    L("nofog1")
    w += [lwz(15, 0x30, 28), lwz(16, 4, 15), andi_(0, 16, 0xFF), stw(0, 4, 15), ori(3, 15, 0), ld(4, F + 0x70, 1)]
    calladdr(MATPROPS)
    w.append(ori(3, 28, 0)); calladdr(DRAW); w.append(NOP)           # pass 2: FX only
    w += [stw(16, 4, 15), ori(3, 15, 0), ld(4, F + 0x70, 1)]; calladdr(MATPROPS)
    setrs(10, slot=0xC0); setrs(11, slot=0xC4)
    w += [lwz(12, 0xC8, 1), cmpwi(12, 0)]; br("beq", "nofog2")
    setrs(15, slot=0xCC); setrs(14, 0); setrs(14, 1)
    L("nofog2")
    br("b", "done")
    L("single")
    w.append(ori(3, 28, 0)); calladdr(DRAW); w.append(NOP)
    L("done")
    w += [lis(11, ha(FLAG)), li(12, 0), stw(12, lo(FLAG), 11)]
    w += [ld(r, 0x30 + 8 * (r - 14), 1) for r in range(14, 32)]
    w += [ld(0, F + 0x10, 1), MTLR0, addi(1, 1, F)]
    br("b", CAR_BACK)
    labels, pc = {}, at
    for x in w:
        if isinstance(x, tuple) and x[0] == "label":
            labels[x[1]] = pc
        else:
            pc += 4
    out, pc = [], at
    for x in w:
        if isinstance(x, tuple):
            kind, t = x
            if kind == "label":
                continue
            to = labels[t] if isinstance(t, str) else t
            out.append({"beq": beq(pc, to), "b": b(pc, to), "bl": bl(pc, to)}[kind])
        else:
            out.append(x)
        pc += 4
    return out


def call(idv, addr):
    return [lwz(3, 0, 29), li(4, idv), lis(5, ha(addr)), addi(5, 5, lo(addr)), li(6, 4),
            lwz(7, 0, 3), lwz(7, 8, 7), std(2, 0x28, 1), lwz(8, 0, 7), lwz(2, 4, 7), MTCTR8, BCTRL, ld(2, 0x28, 1)]


def sel_glue(at):
    head = [lwz(12, 8, 29), andi_(12, 12, 0x40), None, lis(11, ha(FLAG)), lwz(12, lo(FLAG), 11), cmpwi(12, 0), None]
    copy = lambda to: [lis(11, ha(COEF)), lwz(12, lo(COEF), 11), lis(11, ha(to)), stw(12, lo(to), 11)]
    car = call(11, STATE) + call(23, STATE + 16) + call(3, STATE + 32) + call(17, STATE + 48) + [None]
    stock = copy(SAN) + call(11, SAN) + call(23, ZERO) + call(3, ZERO) + call(17, ZERO)
    tail = [ld(0, 0xD0, 1), b(0, 0)]
    done = at + 4 * (len(head) + len(car) + len(stock))
    stock_at = at + 4 * (len(head) + len(car))
    w = head + car + stock + tail
    w[2] = beq(at + 8, done)
    w[6] = beq(at + 24, stock_at)
    w[len(head) + len(car) - 1] = b(at + 4 * (len(head) + len(car) - 1), done)
    w[-1] = b(at + 4 * (len(w) - 1), SEL_BACK)
    return w


n_car = len(car_glue(A, A))
SEL = A + 4 * n_car
n_sel = len(sel_glue(SEL))
C_ADDR = (SEL + 4 * n_sel + 15) & ~15

# ---- compile and link the C code at C_ADDR
tmp = tempfile.mkdtemp()
env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
obj = os.path.join(tmp, "carfx.o")
run = lambda exe, *a: subprocess.run((os.path.join(TOOLS, exe + ".exe"),) + a, check=True, env=env, capture_output=True, text=True)
run("clang", "--target=powerpc-unknown-none-elf", "-mcpu=970", "-O2", "-ffreestanding", "-fno-builtin", "-fno-pic",
    "-fno-jump-tables", "-I", os.path.join(HERE, "carfx"), "-c", os.path.join(HERE, "carfx", "carfx.c"), "-o", obj)


def link32(path, base):
    """Place .text then the .rodata* sections at base and apply the ELF32 PPC relocations (the msys lld has no -T)."""
    o = open(path, "rb").read()
    shoff, = struct.unpack_from(">I", o, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from(">HHH", o, 0x2E)
    secs = [struct.unpack_from(">IIIIIIIIII", o, shoff + i * shentsize) for i in range(shnum)]
    strtab = secs[shstrndx]
    name = lambda off, t=strtab: o[t[4] + off:o.index(b"\0", t[4] + off)].decode()
    place, out = {}, bytearray()
    for i, s in enumerate(secs):
        nm = name(s[0])
        if nm == ".text" or nm.startswith(".rodata"):
            out += b"\0" * ((-len(out)) % max(s[8], 4))
            place[i] = base + len(out)
            out += o[s[4]:s[4] + s[5]]
        elif nm.startswith((".data", ".bss", ".sdata", ".sbss", ".got", ".toc")) and s[5]:
            raise SystemExit("C code must not use writable data: " + nm)
    symtab = [s for s in secs if s[1] == 2][0]
    syms = [struct.unpack_from(">IIIBBH", o, symtab[4] + k * 16) for k in range(symtab[5] // 16)]
    entry = None
    for sy in syms:
        if name(sy[0], secs[symtab[6]]) == "carfx_compute":
            entry = place[sy[5]] + sy[1]
    for s in secs:
        if s[1] != 4:
            continue
        tsec = s[7]
        for k in range(s[5] // 12):
            off, info, add = struct.unpack_from(">IIi", o, s[4] + k * 12)
            sy = syms[info >> 8]
            S = place[sy[5]] + sy[1] + add
            P = place[tsec] + off
            at = P - base
            t = info & 0xFF
            if t == 4:      # ADDR16_LO
                struct.pack_into(">H", out, at, S & 0xFFFF)
            elif t == 6:    # ADDR16_HA
                struct.pack_into(">H", out, at, ((S + 0x8000) >> 16) & 0xFFFF)
            elif t == 5:    # ADDR16_HI
                struct.pack_into(">H", out, at, (S >> 16) & 0xFFFF)
            elif t == 10:   # REL24
                w, = struct.unpack_from(">I", out, at)
                struct.pack_into(">I", out, at, (w & 0xFC000003) | ((S - P) & 0x03FFFFFC))
            elif t == 1:    # ADDR32
                struct.pack_into(">I", out, at, S)
            else:
                raise SystemExit("unhandled relocation type %d" % t)
    return entry, bytes(out)


entry, cbin = link32(obj, C_ADDR)
assert entry == C_ADDR, (hex(entry), hex(C_ADDR))

blob = b"".join(struct.pack(">I", w) for w in car_glue(A, C_ADDR) + sel_glue(SEL))
blob += b"\0" * (C_ADDR - A - len(blob)) + cbin
cavelib.commit(d, A, blob)
struct.pack_into(">I", d, cavelib.fileoff(d, CAR_HOOK), b(CAR_HOOK, A))
struct.pack_into(">I", d, cavelib.fileoff(d, SEL_HOOK), b(SEL_HOOK, SEL))
open(dst, "wb").write(d)
print("carfx ps2: car glue %x, select glue %x, C %x (%d bytes), state %x" % (A, SEL, C_ADDR, len(cbin), STATE))
