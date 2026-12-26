"""PS2 ped light, EBOOT side (2026-12-21). Input is never changed. Args: IN.ELF OUT.ELF
Needs C:\\msys64\\ucrt64\\bin (clang). Pairs with the cache patch patch_ps2pedcache.py (PEDBIT, PEDKEY).
  1. The default render callback 0xce998 (peds and CJ: skinned geometry) draws each mesh inline. Hooks: 0xceb88 (the
     join right before the draw; r26 = instance data, material at +0x30, r28 = geometry flags) calls
     ps2ped\\ps2ped.c ps2ped_begin (car light values into uniform ids 15/16/20 = c36..c38, old contents saved,
     shader flag PEDBIT set), 0xcec1c (the join after the draw) calls ps2ped_end (flag cleared, table put back).
     The skinned shader flags are only set inside the draw, so begin runs for every mesh of this callback.
     The MatFX callback 0x40c50 (peds with environment / effect materials) gets the same pair: 0x40cb4 (loop top,
     r26 = instance data, r28 = flags) and 0x40f18 (join after every draw path, effect functions included).
  2. Hash wrappers (chained after patch_carfxps2.py / patch_ps2bld.py) XOR PEDKEY only for PEDBIT + lit 0x2 +
     (skinned 0x180 or no vertex colours 0x10) and none of 0x400200, the same rule for vertex and fragment text; the
     lookup wrapper falls back to the stock program when a twin is missing.
  3. Unskinned meshes without vertex colours (2026-12-23: weapons, items in the hand, pickups): on the PS2 they use
     the RenderWare default pipeline (table 0x604990 in v1.03), whose light code is the car's formula. World objects
     (lamps, fences, doors) use the PS2 BUILDING pipelines and have vertex colours (flag 0x8): not touched here.
  4. (2026-12-24) The mobile code also stores the ambient of peds / cars / objects and the sun x1.5
     (LIGHTS_FRAME_BRIGHTNESS_MULT, 0x60c3e8, in SetLightsWithTimeOfDayColour 0x60c400); the PS2 v1.03 (0x111330) does
     not: a savestate holds the frame colour 0x6794a0 = the time cycle's 0x7067cc. The shader twins only remove the
     shaders' own x1.5, so peds stayed 1.5x too bright. As patch_carlight.py does for cars, the light multiplier given to
     SetLightColoursForPedsCarsAndObjects 0x60d0e0 is divided by 1.5 for CObject 0x36e608, CCutsceneObject 0x36e790 and
     CPed 0x36e908 (`fmr f1,f31` -> bl to f1 = f31 / 1.5; lr is free there, the next instruction is a bl), and the 0.5 of
     CEntity (0x36e274, one reader) becomes 0.5 / 1.5. Point lights (not x1.5) and the factor of the reflections stay.
State: 0x80 bytes added at the end of .bss."""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = r"C:\msys64\ucrt64\bin"
HASHKEY = 0x50533250                 # "PS2P", patch_ps2pedcache.py PEDKEY
BIT = 0x08000000                     # PEDBIT, also in ps2ped.c
src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
b = lambda frm, to: 0x48000000 | ((to - frm) & 0x03FFFFFC)
bl = lambda frm, to: b(frm, to) | 1


def li(r, v): return 14 << 26 | r << 21 | (v & 0xFFFF)
def lis(r, v): return 15 << 26 | r << 21 | (v & 0xFFFF)
def addi(rt, ra, v): return 14 << 26 | rt << 21 | ra << 16 | (v & 0xFFFF)
def ori(ra, rs, v): return 24 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def xori(ra, rs, v): return 26 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def xoris(ra, rs, v): return 27 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def andis_(ra, rs, v): return 29 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
def andc(ra, rs, rb): return 31 << 26 | rs << 21 | ra << 16 | rb << 11 | 60 << 1
def lwz(rt, off, ra): return 32 << 26 | rt << 21 | ra << 16 | (off & 0xFFFF)
def stw(rs, off, ra): return 36 << 26 | rs << 21 | ra << 16 | (off & 0xFFFF)
def ld(rt, off, ra): return 58 << 26 | rt << 21 | ra << 16 | (off & 0xFFFC)
def std(rs, off, ra): return 62 << 26 | rs << 21 | ra << 16 | (off & 0xFFFC)
def stdu(rs, off, ra): return 62 << 26 | rs << 21 | ra << 16 | (off & 0xFFFC) | 1
def cmpwi(ra, v): return 11 << 26 | ra << 16 | (v & 0xFFFF)
MFLR0, MTLR0, NOP, BLR = 0x7C0802A6, 0x7C0803A6, 0x60000000, 0x4E800020
BEQ, BNE = (12, 2), (4, 2)                            # (BO, BI) on cr0

DRAW, HASH, LOOKUP = 0xCE8DC, 0x7AF44, 0x53824
BEGIN, END = 0xCEB88, 0xCEC1C
MBEGIN, MEND = 0x40CB4, 0x40F18                       # MatFX callback 0x40c50 mesh loop: top / join after the draw
HASH26 = (0x4F968, 0x4FAAC)                           # in RQ shader create 0x4f918, flags in r26
HASH30 = 0x53844                                      # in the cache lookup 0x53824, flags in r30
LOOKUPS = (0x4F9EC, 0x4FB2C)

assert word(BEGIN) == lis(3, 0x7E) and word(END) == 0x335A0038, "hook instructions moved"
assert word(0xCEBEC) == bl(0xCEBEC, 0x379C0) and word(0xCEC00) == bl(0xCEC00, 0x37758)
assert word(MBEGIN) == lwz(3, 0x30, 26) and word(MEND) == ori(3, 27, 0), "MatFX hook instructions moved"
assert word(0x40C64) == ori(28, 6, 0) and word(0x40F10) == bl(0x40F10, DRAW), "MatFX r28 / draw"
assert word(0xCEC14) == bl(0xCEC14, 0x37758)
FMR_F1_F31 = 63 << 26 | 1 << 21 | 31 << 11 | 72 << 1
SETCOL, MULTS, HALF = 0x60D0E0, (0x36E608, 0x36E790, 0x36E908), 0x36E274
for a in MULTS:
    assert word(a) == FMR_F1_F31 and word(a + 4) == bl(a + 4, SETCOL), "light multiplier hook at %x" % a
assert word(HALF) == 0x3F000000 and word(0x36E2D4) == 48 << 26 | 2 << 21 | 3 << 16 and word(0x36E2DC) == bl(0x36E2DC, SETCOL)
assert word(0x60C3E8) == 0x3FC00000, "the frame light factor is not 1.5"
fn = [word(a) for a in range(0xCE998, BEGIN, 4)]
assert ori(28, 6, 0) in fn and any(w & 0xFC1FFFFF == lwz(0, 0x30, 26) for w in fn), "r28 / material"
def bl_target(a):
    w = word(a)
    assert w >> 26 == 18 and w & 3 == 1 and word(a + 4) == NOP, "not bl + nop at %x" % a
    return (a + ((w & 0x03FFFFFC) ^ 0x02000000) - 0x02000000) & 0xFFFFFFFF


# the hash / lookup calls may already go to patch_carfxps2.py's wrappers (its flag 0x20000000): chain onto them
PREV26, PREV30, PREVL = bl_target(HASH26[0]), bl_target(HASH30), bl_target(LOOKUPS[0])
assert bl_target(HASH26[1]) == PREV26 and bl_target(LOOKUPS[1]) == PREVL
for t, stock in ((PREV26, HASH), (PREV30, HASH), (PREVL, LOOKUP)):
    assert t == stock or word(t) == MFLR0, "hash / lookup call goes to %x, neither the game's nor a wrapper" % t
assert word(0x4F94C) == ori(26, 6, 0) and word(0x4F9E8) == ori(5, 26, 0) and word(0x4FB28) == ori(5, 26, 0)
assert word(0x53840) == ori(30, 5, 0) and word(0x538C0) == cmpwi(30, -1)
assert word(0x4FC94) == bl(0x4FC94, 0x4F918), "shader create call moved"
# uniform table registers: id 15 -> c36, 16 -> c37, 20 -> c38 (init 0x4ea54, r8 = 0x7db5e0)
assert word(0x4EB14) == li(9, 0x24) and word(0x4EB38) == stw(9, 0x1A4, 8)
assert word(0x4EB1C) == li(5, 0x25) and word(0x4EB3C) == stw(5, 0x1C0, 8)
assert word(0x4EB24) == li(4, 0x26) and word(0x4EB40) == stw(4, 0x230, 8)
assert word(0x4EA74) == 0x3104B5E0, "table base is not 0x7db5e0"
# Select: queues the table when the shader changed or 0x77eb90 is set, then clears it
assert word(0x3B850) == bl(0x3B850, 0x2C188) and word(0x2C188) == lis(3, 0x78) and word(0x2C18C) == 0x3063EB90
assert word(0x3B8B8) == 0x9BE30000, "Select no longer clears the uniforms-changed byte"
# shader flags word 0x7d9938 (glEnable(GL_LIGHTING) path: lwz/stw -0x66c8)
assert word(0x3C880) == lwz(29, -0x66C8, 30)

# ---- .bss state (end of the data segment)
phoff = struct.unpack_from(">Q", d, 0x20)[0]
phentsize = struct.unpack_from(">H", d, 0x36)[0]
ph1 = phoff + phentsize
va1, memsz1 = struct.unpack_from(">Q", d, ph1 + 16)[0], struct.unpack_from(">Q", d, ph1 + 40)[0]
STATE = (va1 + memsz1 + 15) & ~15
SIZE = 0x400 if os.environ.get("PS2PED_DIAG") else 0x80
assert (STATE + SIZE) >> 16 == (va1 + memsz1 - 1) >> 16, "state would cross into an unmapped page"
struct.pack_into(">Q", d, ph1 + 40, STATE + SIZE - va1)
ha = lambda a: ((a + 0x8000) >> 16) & 0xFFFF
lo = lambda a: a & 0xFFFF

A = cavelib.cave(d)
def asm(items, at, names):
    """items: words, ("b"/"bl", target), ("bc", (BO, BI), label), ("label", name); targets are addresses or names."""
    labels, pc = {}, at
    for x in items:
        if isinstance(x, tuple) and x[0] == "label":
            labels[x[1]] = pc
        else:
            pc += 4
    out, pc = [], at
    for x in items:
        if isinstance(x, tuple) and x[0] == "label":
            continue
        if isinstance(x, tuple):
            if x[0] == "bc":
                (bo, bi), t = x[1], labels[x[2]]
                assert -0x8000 <= t - pc < 0x8000
                out.append(16 << 26 | bo << 21 | bi << 16 | ((t - pc) & 0xFFFC))
            else:
                t = x[1] if isinstance(x[1], int) else names[x[1]]
                out.append({"bl": bl, "b": b}[x[0]](pc, t))
        else:
            out.append(x)
        pc += 4
    return out


# lookup(type r3, text r4, flags r5); a missing twin falls back to the stock program
LOOKUPF = [MFLR0, std(0, 0x10, 1), stdu(1, -0x90, 1), std(3, 0x70, 1), std(4, 0x78, 1), std(5, 0x80, 1),
           ("bl", PREVL), NOP,
           cmpwi(3, 0), ("bc", BNE, "y"),
           ld(5, 0x80, 1), cmpwi(5, -1), ("bc", BEQ, "y"), andis_(0, 5, BIT >> 16), ("bc", BEQ, "y"),
           lis(0, BIT >> 16), andc(5, 5, 0), ld(3, 0x70, 1), ld(4, 0x78, 1), ("bl", PREVL), NOP,
           ("label", "y"), addi(1, 1, 0x90), ld(0, 0x10, 1), MTLR0, BLR]

count = lambda items: sum(1 for x in items if not (isinstance(x, tuple) and x[0] == "label"))
def link32(path, base, entry_names):
    """Place .text then .rodata* at base and apply the ELF32 PPC relocations (as patch_carfxps2.py)."""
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
    entries = {}
    for sy in syms:
        nm = name(sy[0], secs[symtab[6]])
        if nm in entry_names:
            entries[nm] = place[sy[5]] + sy[1]
    for s in secs:
        if s[1] != 4:
            continue
        tsec = s[7]
        if tsec not in place:
            continue
        for k in range(s[5] // 12):
            off, info, add = struct.unpack_from(">IIi", o, s[4] + k * 12)
            sy = syms[info >> 8]
            S = place[sy[5]] + sy[1] + add
            P = place[tsec] + off
            at = P - base
            t = info & 0xFF
            if t == 4:
                struct.pack_into(">H", out, at, S & 0xFFFF)
            elif t == 6:
                struct.pack_into(">H", out, at, ((S + 0x8000) >> 16) & 0xFFFF)
            elif t == 5:
                struct.pack_into(">H", out, at, (S >> 16) & 0xFFFF)
            elif t == 10:
                w, = struct.unpack_from(">I", out, at)
                struct.pack_into(">I", out, at, (w & 0xFC000003) | ((S - P) & 0x03FFFFFC))
            elif t == 1:
                struct.pack_into(">I", out, at, S)
            else:
                raise SystemExit("unhandled relocation type %d" % t)
    assert set(entries) == set(entry_names), entries
    return entries, bytes(out)


FRAME = 0x1E0
GP = [0] + list(range(3, 13)) + list(range(14, 32))   # r0, r3..r12, r14..r31 at 0x70 + 8k
CRS, CTRS, FPS = 0x158, 0x160, 0x168                 # cr, ctr, f0..f13
def stfd(f, off, ra): return 54 << 26 | f << 21 | ra << 16 | (off & 0xFFFF)
def lfd(f, off, ra): return 50 << 26 | f << 21 | ra << 16 | (off & 0xFFFF)
def andi_(ra, rs, v): return 28 << 26 | rs << 21 | ra << 16 | (v & 0xFFFF)
MFCR0, MTCR0, MFCTR0, MTCTR0 = 0x7C000026, 0x7C0FF120, 0x7C0902A6, 0x7C0903A6


def glue(call_args, fn, displaced, back):
    """Mid-function hook: every volatile register, cr, ctr and f0..f13 kept; the C code keeps only the low halves
    of r14..r31, so those are saved too. Then the displaced instruction and back."""
    w = [stdu(1, -FRAME, 1), std(0, 0x70, 1), MFLR0, std(0, FRAME + 0x10, 1)]
    w += [std(r, 0x70 + 8 * k, 1) for k, r in enumerate(GP) if r]
    w += [MFCR0, std(0, CRS, 1), MFCTR0, std(0, CTRS, 1)] + [stfd(f, FPS + 8 * f, 1) for f in range(14)]
    w += call_args + [("bl", fn)]
    w += [lfd(f, FPS + 8 * f, 1) for f in range(14)]
    w += [ld(0, CRS, 1), MTCR0, ld(0, CTRS, 1), MTCTR0, ld(0, FRAME + 0x10, 1), MTLR0]
    w += [ld(r, 0x70 + 8 * k, 1) for k, r in enumerate(GP) if r] + [ld(0, 0x70, 1), addi(1, 1, FRAME)]
    return w + [displaced, ("b", back)]


def hashx(reg, prev):
    """r3 = hash(r3) (through prev); flags in reg: not -1, BIT, lit 0x2, skinned 0x180 or no vertex colours 0x10,
    none of 0x400200 (patch_ps2pedcache.py ped_flags / obj_flags)."""
    return [MFLR0, std(0, 0x10, 1), stdu(1, -0x70, 1), ("bl", prev), NOP,
            cmpwi(reg, -1), ("bc", BEQ, "x"), andis_(0, reg, BIT >> 16), ("bc", BEQ, "x"),
            andi_(0, reg, 2), ("bc", BEQ, "x"), andi_(0, reg, 0x190), ("bc", BEQ, "x"),
            andi_(0, reg, 0x200), ("bc", BNE, "x"), andis_(0, reg, 0x40), ("bc", BNE, "x"),
            xoris(3, 3, HASHKEY >> 16), xori(3, 3, HASHKEY & 0xFFFF),
            ("label", "x"), addi(1, 1, 0x70), ld(0, 0x10, 1), MTLR0, BLR]


STP = [lis(5, ha(STATE)), addi(5, 5, lo(STATE))]
GB = glue([lwz(3, 0x30, 26), ori(4, 28, 0)] + STP, "begin", word(BEGIN), BEGIN + 4)
GE = glue([lis(3, ha(STATE)), addi(3, 3, lo(STATE))], "end", word(END), END + 4)
MB = glue([lwz(3, 0x30, 26), ori(4, 28, 0)] + STP, "begin", word(MBEGIN), MBEGIN + 4)
ME = glue([lis(3, ha(STATE)), addi(3, 3, lo(STATE))], "end", word(MEND), MEND + 4)
names = {}
pc = A
for nm, items in (("gb", GB), ("ge", GE), ("mb", MB), ("me", ME), ("hash26", hashx(26, PREV26)), ("hash30", hashx(30, PREV30)),
                  ("lookupf", LOOKUPF)):
    names[nm] = pc
    pc += 4 * count(items)
C_ADDR = (pc + 15) & ~15
tmp = tempfile.mkdtemp()
env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
obj = os.path.join(tmp, "ps2ped.o")
subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-O2",
                "-ffreestanding", "-fno-builtin", "-fno-pic", "-fno-jump-tables", "-c"] +
               (["-DPS2PED_DIAG"] if os.environ.get("PS2PED_DIAG") else []) + [
                os.path.join(HERE, "ps2ped", "ps2ped.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
entries, cbin = link32(obj, C_ADDR, ("ps2ped_begin", "ps2ped_end"))
names["begin"], names["end"] = entries["ps2ped_begin"], entries["ps2ped_end"]
code = []
for nm, items in (("gb", GB), ("ge", GE), ("mb", MB), ("me", ME), ("hash26", hashx(26, PREV26)), ("hash30", hashx(30, PREV30)),
                  ("lookupf", LOOKUPF)):
    code += asm(items, names[nm], names)
blob = b"".join(struct.pack(">I", w) for w in code)
assert A + len(blob) <= C_ADDR
blob += b"\0" * (C_ADDR - A - len(blob)) + cbin
blob += b"\0" * (-len(blob) % 4)
MULT = A + len(blob)                                  # f1 = f31 / 1.5
lit = MULT + 16
blob += struct.pack(">4If", lis(12, ha(lit)), 48 << 26 | 1 << 21 | 12 << 16 | lo(lit),
                    59 << 26 | 1 << 21 | 31 << 16 | 1 << 6 | 25 << 1, BLR, 1 / 1.5)
cavelib.commit(d, A, blob)
for a in MULTS:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, MULT))
struct.pack_into(">f", d, cavelib.fileoff(d, HALF), 0.5 / 1.5)
struct.pack_into(">I", d, cavelib.fileoff(d, BEGIN), b(BEGIN, names["gb"]))
struct.pack_into(">I", d, cavelib.fileoff(d, END), b(END, names["ge"]))
struct.pack_into(">I", d, cavelib.fileoff(d, MBEGIN), b(MBEGIN, names["mb"]))
struct.pack_into(">I", d, cavelib.fileoff(d, MEND), b(MEND, names["me"]))
for a in HASH26:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, names["hash26"]))
struct.pack_into(">I", d, cavelib.fileoff(d, HASH30), bl(HASH30, names["hash30"]))
for a in LOOKUPS:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, names["lookupf"]))
open(dst, "wb").write(d)
print("ps2 ped light: begin glue %x, end glue %x, hash26 %x, hash30 %x, lookupf %x, C %x (%d bytes), state %x" % (
    names["gb"], names["ge"], names["hash26"], names["hash30"], names["lookupf"], C_ADDR, len(cbin), STATE))
