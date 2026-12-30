"""PS2 car FX values for the shaders (2026-12-11). Input is never changed. Args: IN.ELF OUT.ELF
Needs C:\\msys64\\ucrt64\\bin (clang, ld.lld, llvm-objcopy). Pairs with the cache patch patch_carfxcache.py v4.

PS2 car FX pass (SkyGfx CustomPipeRenderCB_PS2 / ps2CarFxVS, see ghidra\\CARFX-PS2-PLAN.md) needs per material:
the env matrix (clump LTM x inverse env1Frame), the env offset/scale (envXform), 192/128 x shininess x lightmult and
96/128 x specularity x lightmult. The PS3 sends the shader only EnvMapCoefficient. This patch:
  1. carfx\\carfx.c (compiled here, PPC32, absolute addresses) computes the values for the mesh about to be drawn
     into a state added at the end of .bss (data segment memsz + 0x3180): 0x70 bytes of values, the env2 stamp counter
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
SIZE = 0x80 + 512 * 24 + 0x100                         # 512 * 24: unused since 2.6.0, kept so that no other patch's memory moves
CL = STATE + 0x80 + 512 * 24  # carlight_begin / carlight_end state (0x100 bytes)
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
def lbz(rt, off, ra): return 34 << 26 | rt << 21 | ra << 16 | (off & 0xFFFF)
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
GETATOMICID = 0x611F78                                # CVisibilityPlugins::GetAtomicId


RSSET, RSGET, MATPROPS, LIGHTING = 0x73D2C, 0x73DAC, 0xCE068, 0x7E5098
assert word(RSSET) == 0xF821FF81 and word(RSGET) == 0xF821FF91, "RwRenderStateSet/Get prologues differ"
assert word(0x12AF98) == 0x807C0030 and word(0x12AF9C) == 0xE8810070 and word(0x12AFA0) == bl(0x12AFA0, MATPROPS), \
    "car pipe material properties call differs"
assert word(0x12B3E4) == 0x887E0003, "r30 is not the material colour at the draw"


def car_glue(at, c_addr, cl_begin, cl_end):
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
    # a burnt part (r24 = bRenderBlownUpAtomic, 0x12add8): the game darkens the material at 0x12aecc (colour / 8,
    # surface ambient and diffuse 0) but puts it back at 0x12b2e4, before this draw; Android
    # (CustomCarEnvMapPipeline) keeps it dark until the mesh is drawn, so the same is done again here around the draw
    # burnt = the atomic's VEHICLE_ATOMIC_PIPE_NO_EXTRA_PASSES 0x4000 (set only by BlowUpCar; GetAtomicId 0x611f78,
    # as 0x12ada0). The game's own test (r24) also needs pDirect off, but the PS3 draws a wreck's body a second time
    # with the normal lights on, which then came out in its paint colour over the dark first draw (owner's test)
    w += [ori(3, 17, 0)]; calladdr(GETATOMICID)
    w += [andi_(0, 3, 0x4000), stw(0, 0xDC, 1), cmpwi(0, 0)]; br("beq", "notburnt")
    w += [lwz(11, 0x30, 28), lwz(12, 4, 11), stw(12, 0xD0, 1), lwz(0, 0xC, 11), stw(0, 0xD4, 1),
          lwz(0, 0x14, 11), stw(0, 0xD8, 1), rlwinm(0, 12, 29, 3, 31), lis(10, 0x1F1F), ori(10, 10, 0x1F00),
          and_nd(0, 0, 10), andi_(12, 12, 0xFF), or_(12, 0, 12), stw(12, 4, 11), li(0, 0), stw(0, 0xC, 11),
          stw(0, 0x14, 11)]
    # the game sent this material to the shader at 0x12afa0 (0xce068) before this glue; send it again darkened
    w += [ori(3, 11, 0), ld(4, F + 0x70, 1)]; calladdr(MATPROPS)
    L("notburnt")
    w += [ori(3, 17, 0), ori(4, 28, 0), lis(5, ha(STATE)), addi(5, 5, lo(STATE))]
    calladdr(c_addr)
    w += [ld(r, 0x30 + 8 * (r - 14), 1) for r in range(14, 32)]     # the C code keeps only the low halves
    # a wrecked part: the PS2 draws no FX at all (SkyGfx CustomPipeRenderCB_PS2 noFx = atomic id & 0x6000). The C
    # code zeroes the colours only when the material has env data; without it the select glue took the stock
    # reflection (coefficient in c11). All FX registers 0 (what the stock path sends for c23/c3/c17), flag 1
    w += [lwz(0, 0xDC, 1), cmpwi(0, 0)]; br("beq", "fxkept")
    w += [lis(11, ha(STATE)), addi(11, 11, lo(STATE)), li(0, 0)] + [stw(0, 4 * k, 11) for k in range(16)]
    w += [li(0, 1), stw(0, FLAG - STATE, 11)]
    L("fxkept")
    w += [lwz(3, 0x30, 28), lwz(4, F + 0x74, 1), lis(5, ha(CL)), addi(5, 5, lo(CL)), ori(6, 17, 0)]
    calladdr(cl_begin)                                               # PS2 car light values, flag 0x20000000
    w += [ld(r, 0x30 + 8 * (r - 14), 1) for r in range(14, 32)]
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
    w += [lwz(3, 0x30, 28), lwz(4, F + 0x74, 1), lis(5, ha(CL)), addi(5, 5, lo(CL)), ori(6, 17, 0)]
    calladdr(cl_begin)                                               # light values for material colour 0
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
    w += [lwz(0, 0xDC, 1), cmpwi(0, 0)]; br("beq", "notburnt2")
    w += [lwz(11, 0x30, 28), lwz(12, 0xD0, 1), stw(12, 4, 11), lwz(12, 0xD4, 1), stw(12, 0xC, 11),
          lwz(12, 0xD8, 1), stw(12, 0x14, 11)]
    L("notburnt2")
    w += [lis(3, ha(CL)), addi(3, 3, lo(CL))]
    calladdr(cl_end)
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
            out.append({"beq": beq(pc, to), "bne": bne(pc, to), "b": b(pc, to), "bl": bl(pc, to)}[kind])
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


# ---- shader twins for the car light (patch_ps2carcache.py): with shader flag 0x20000000 the text hashes are XORed
# with CARKEY and a missing twin falls back to the program without the flag. Chained onto whatever the call sites
# call now (the hash 0x7af44 / lookup 0x53824, or patch_ps2bld.py's wrappers for its flag 0x10000000), so the two
# patches work in either order and alone (the same sites and registers as patch_ps2bld.py).
HASH, LOOKUP = 0x7AF44, 0x53824
HASH26 = (0x4F968, 0x4FAAC)                           # in RQ shader create 0x4f918, flags in r26
HASH30 = 0x53844                                      # in the cache lookup 0x53824, flags in r30
LOOKUPS = (0x4F9EC, 0x4FB2C)
CARBIT, CARKEY = 0x20000000, 0x50533243               # "PS2C"; patch_ps2carcache.py uses the same pair
BLR = 0x4E800020


def andis_(ra, rs, v): return 29 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def xoris(ra, rs, v): return 27 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def xori(ra, rs, v): return 26 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def andc(ra, rs, rb): return 31 << 26 | rs << 21 | ra << 16 | rb << 11 | 60 << 1
def bne(frm, to): return 16 << 26 | 4 << 21 | 2 << 16 | ((to - frm) & 0xFFFC)


def bl_target(a):
    w = word(a)
    assert w >> 26 == 18 and w & 3 == 1 and word(a + 4) == NOP, "not bl + nop at %x" % a
    return (a + ((w & 0x03FFFFFC) ^ 0x02000000) - 0x02000000) & 0xFFFFFFFF


PREV26 = bl_target(HASH26[0])
assert bl_target(HASH26[1]) == PREV26, "the two shader-create hash calls go to different places"
PREV30 = bl_target(HASH30)
PREVL = bl_target(LOOKUPS[0])
assert bl_target(LOOKUPS[1]) == PREVL, "the two lookups go to different places"
for t, stock in ((PREV26, HASH), (PREV30, HASH), (PREVL, LOOKUP)):
    assert t == stock or word(t) == MFLR0, "hash / lookup call goes to %x, neither the game's nor a wrapper" % t


def rlwinm(ra, rs, sh, mb, me): return 21 << 26 | rs << 21 | ra << 16 | sh << 11 | mb << 6 | me << 1
def and_nd(ra, rs, rb): return 31 << 26 | rs << 21 | ra << 16 | rb << 11 | 28 << 1
def or_(ra, rs, rb): return 31 << 26 | rs << 21 | ra << 16 | rb << 11 | 444 << 1
def and_(ra, rs, rb): return 31 << 26 | rs << 21 | ra << 16 | rb << 11 | 28 << 1 | 1
def andi_dot(ra, rs, v): return 28 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)


def hash_chain(at, reg, prev):
    """r3 = prev(r3); with flag CARBIT in reg (reg != -1) and a program patch_ps2carcache.car_flags gives a twin
    (lit 0x2, none of 0x400380): r3 ^= CARKEY. The same rule for the fragment and the vertex text of a shader, so
    a twin fragment program (colour x 255/128) never runs with a stock vertex program."""
    w = [MFLR0, std(0, 0x10, 1), stdu(1, -0x70, 1), bl(at + 12, prev), NOP,
         cmpwi(reg, -1), None, andis_(0, reg, CARBIT >> 16), None,
         andi_dot(0, reg, 0x2), None,
         lis(0, 0x40), ori(0, 0, 0x380), and_(0, reg, 0), None,
         xoris(3, 3, CARKEY >> 16), xori(3, 3, CARKEY & 0xFFFF),
         addi(1, 1, 0x70), ld(0, 0x10, 1), MTLR0, BLR]
    x = at + 4 * 17
    w[6] = beq(at + 24, x)
    w[8] = beq(at + 32, x)
    w[10] = beq(at + 40, x)
    w[14] = bne(at + 56, x)
    return w


def lookup_chain(at, prev):
    """lookup(type r3, text r4, flags r5) through prev; a missing twin (0) with CARBIT: again without the bit."""
    w = [MFLR0, std(0, 0x10, 1), stdu(1, -0x90, 1), std(3, 0x70, 1), std(4, 0x78, 1), std(5, 0x80, 1),
         bl(at + 24, prev), NOP,
         cmpwi(3, 0), None,
         ld(5, 0x80, 1), cmpwi(5, -1), None, andis_(0, 5, CARBIT >> 16), None,
         lis(0, CARBIT >> 16), andc(5, 5, 0), ld(3, 0x70, 1), ld(4, 0x78, 1), bl(at + 76, prev), NOP,
         addi(1, 1, 0x90), ld(0, 0x10, 1), MTLR0, BLR]
    y = at + 4 * 21
    w[9] = bne(at + 36, y)
    w[12] = beq(at + 48, y)
    w[14] = beq(at + 56, y)
    return w


n_car = len(car_glue(A, A, A, A))
SEL = A + 4 * n_car
n_sel = len(sel_glue(SEL))
HC26 = SEL + 4 * n_sel
HC30 = HC26 + 4 * len(hash_chain(0, 26, 0))
LC = HC30 + 4 * len(hash_chain(0, 30, 0))
C_ADDR = (LC + 4 * len(lookup_chain(0, 0)) + 15) & ~15

# ---- compile and link the C code at C_ADDR
tmp = tempfile.mkdtemp()
env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
obj = os.path.join(tmp, "carfx.o")
run = lambda exe, *a: subprocess.run((os.path.join(TOOLS, exe + ".exe"),) + a, check=True, env=env, capture_output=True, text=True)
run("clang", "--target=powerpc-unknown-none-elf", "-mcpu=970", "-O2", "-ffreestanding", "-fno-builtin", "-fno-pic",
    "-fno-jump-tables", "-fno-math-errno", "-I", os.path.join(HERE, "carfx"), "-c", os.path.join(HERE, "carfx", "carfx.c"), "-o", obj)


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
    entry = {}
    for sy in syms:
        nm = name(sy[0], secs[symtab[6]])
        if nm in ("carfx_compute", "carlight_begin", "carlight_end"):
            entry[nm] = place[sy[5]] + sy[1]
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
assert entry["carfx_compute"] == C_ADDR and len(entry) == 3, entry

blob = b"".join(struct.pack(">I", w) for w in car_glue(A, C_ADDR, entry["carlight_begin"], entry["carlight_end"])
                + sel_glue(SEL) + hash_chain(HC26, 26, PREV26) + hash_chain(HC30, 30, PREV30) + lookup_chain(LC, PREVL))
assert len(blob) <= C_ADDR - A
blob += b"\0" * (C_ADDR - A - len(blob)) + cbin
cavelib.commit(d, A, blob)
struct.pack_into(">I", d, cavelib.fileoff(d, CAR_HOOK), b(CAR_HOOK, A))
struct.pack_into(">I", d, cavelib.fileoff(d, SEL_HOOK), b(SEL_HOOK, SEL))
for a in HASH26:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, HC26))
struct.pack_into(">I", d, cavelib.fileoff(d, HASH30), bl(HASH30, HC30))
for a in LOOKUPS:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, LC))
# Cutscene cars: CCutsceneObject::SetModelIndex (0x3e33f0) gives six models the car pipeline by name (0x7c1b78). The PS2 draws two of them,
# cscopcarsf and csvoodoo, with its default pipeline, without reflections (2026-12-25). Their names become the first one's.
_name = lambda k: struct.unpack_from(">Q", d, ph1 + 8)[0] + 0x7C1B78 + 4 * k - struct.unpack_from(">Q", d, ph1 + 16)[0]
for _k, _text in ((0, b"cscopcarla92"), (1, b"cscopcarsf"), (5, b"CsVoodoo")):
    _at = struct.unpack_from(">I", d, _name(_k))[0]
    _file = _at - 0x10000                                 # the names lie in the first segment
    assert d[_file:_file + len(_text) + 1] == _text + b"\0", "the list of cutscene cars moved"
for _k in (1, 5):
    d[_name(_k):_name(_k) + 4] = d[_name(0):_name(0) + 4]
# Reflections at every distance (2026-12-25). The phone version fades them: carLodLerp (0x7c83dc) = (distance - 10) / 20 or (distance - 20) / 30
# metres, set by CVehicle::Render (0x5997a8) and to 1 by the shadow camera (0x5e9114); from 1 on 0x12b0f8 leaves them out. The PS2 has
# nothing like it. Cutscene cars never set it, so they had the value of the last ordinary car: the prologue's police car had no reflection.
# Without the four writes it stays at its start value -1. Shadows leave reflections out by another test (m_updatingShadows).
for _at, _old in ((0x5998F8, 0xD02383DC), (0x59991C, 0xD02383DC), (0x599940, 0xD02383DC), (0x5E9114, 0x908383DC)):
    assert word(_at) == _old, "%x: %08x, not a write of carLodLerp" % (_at, word(_at))
    struct.pack_into(">I", d, cavelib.fileoff(d, _at), 0x60000000)
_start = struct.unpack_from(">Q", d, ph1 + 8)[0] + 0x7C83DC - struct.unpack_from(">Q", d, ph1 + 16)[0]
assert bytes(d[_start:_start + 4]) == struct.pack(">f", -1.0), "carLodLerp does not start at -1"
# A reflection of strength 0 stays 0 (2026-12-30). SetFxEnvTexture (0x12a888, PS2 0x507b90) gives such a material's record back and points it to the shared
# default one, which has strength 1.0 and no picture. Setting a material up once is harmless; CCutsceneObject::SetModelIndex does it for every object of a
# model, and the second time copies the default and finds the picture: full strength. The prologue's police car had orange window and lamp frames
# (frame capture: 66 / 128, should be 0). The record is kept now, so any number of times gives what the first one does on the PS2, and the material keeps the
# picture patch_carspeconly.py asks for, so it gets its sun glint. The pool has 4096 records, the largest car needs 133.
assert word(0x12A948) == 0x41820038 and word(0x12A94C) == 0x88650004 and word(0x12A9F0) == 0x80A50008, "SetFxEnvTexture changed"
struct.pack_into(">I", d, cavelib.fileoff(d, 0x12A94C), b(0x12A94C, 0x12A9F0))
open(dst, "wb").write(d)
print("carfx ps2: car glue %x, select glue %x, twin hash %x/%x lookup %x, C %x (%d bytes), carlight %x/%x, state %x, code %d bytes" % (
    A, SEL, HC26, HC30, LC, C_ADDR, len(cbin), entry["carlight_begin"], entry["carlight_end"], STATE, C_ADDR - A + len(cbin)))
