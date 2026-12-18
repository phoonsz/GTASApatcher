"""PS2 building lighting, EBOOT side (v4, 2026-12-17). Input is never changed. Args: IN.ELF OUT.ELF
Needs C:\\msys64\\ucrt64\\bin (clang). Pairs with the cache patch patch_ps2bldcache.py v4.

v4 uses the game's own shader path (v1..v3 wrote c39..c41 beside it: those registers belong to the colour grading,
GreenGrade/BlueGrade, ids 21/22 of the uniform table, which is what flickered and went black).
  1. Both building pipelines draw each mesh with `ori r3,r26,0; bl 0xce8dc (DrawStored); nop` (the bl may already
     call patch_uvanimbld.py's uvdraw, a DrawStored wrapper; the glue calls whatever it names):
     DN pipeline CustomPipeRenderCB 0x1287d0 at 0x128a84, CustomBuildingPipeline CB 0x129b18 at 0x129cf8.
     r26 = the mesh's instance data (material at +0x30), r28 = geometry flags. The glue calls
     ps2bld\\ps2bld.c ps2bld_begin(material, flags, state) before the draw and ps2bld_end(state) after it.
     begin (prelit meshes only): PS2 values into the game's uniform table (ids 15, 16, 20 = c36..c38), the old
     contents saved; "uniforms changed" byte 0x77eb90 = 1; shader flag 0x10000000 set. end: flag cleared, the
     table entries written back. Main thread only, like every SetVectorConstant: the values travel to the GPU
     inside the game's own shader-select command (0x504e8 -> 0x4f0d0), in order with the draws.
  2. With flag 0x10000000 the shader text hashes are XORed with HASHKEY (only that flag, never for custom shaders,
     flags 0xffffffff): RQ shader create 0x4f918 (render thread, flags in r26) at its two hash calls 0x4f968
     (fragment text) and 0x4faac (vertex text), and the cache lookup 0x53824 (flags in r30) at 0x53844. So a
     building draw gets its own programs: the cache twins (type, hash ^ HASHKEY, flags | 0x10000000).
  3. The two lookups 0x4f9ec / 0x4fb2c (bl 0x53824) go through a wrapper: when the twin is missing (0 returned),
     it looks again without the flag, so the stock program is used instead of none.
State: 0x80 bytes added at the end of .bss."""
import os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = r"C:\msys64\ucrt64\bin"
HASHKEY = 0x50533242                 # patch_ps2bldcache.py uses the same key
BIT = 0x10000000                     # patch_ps2bldcache.py and ps2bld.c use the same bit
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
HOOKS = (0x128A84, 0x129CF8)
HASH26 = (0x4F968, 0x4FAAC)                           # in RQ shader create 0x4f918, flags in r26
HASH30 = 0x53844                                      # in the cache lookup 0x53824, flags in r30
LOOKUPS = (0x4F9EC, 0x4FB2C)

# ---- every assumption, checked on the input
for h in HOOKS:
    assert word(h) == 0x63430000, "not ori r3,r26,0 at %x" % h
    assert word(h + 4) >> 26 == 18 and word(h + 4) & 3 == 1, "not a bl at %x" % (h + 4)
    assert word(h + 8) == 0x60000000, "not nop at %x" % (h + 8)
assert word(0x1287FC) == 0x60DC0000 and word(0x129B30) == 0x60DC0000, "r28 is not the flags argument"
assert word(0x1289FC) == 0x82FA0030 and word(0x129C70) == 0x831A0030, "material is not at instance + 0x30"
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
SIZE = 0x80
assert (STATE + SIZE) >> 16 == (va1 + memsz1 - 1) >> 16, "state would cross into an unmapped page"
struct.pack_into(">Q", d, ph1 + 40, STATE + SIZE - va1)
ha = lambda a: ((a + 0x8000) >> 16) & 0xFFFF
lo = lambda a: a & 0xFFFF

A = cavelib.cave(d)
FRAME = 0x140
SAVE = 0x70                                          # above the callee's parameter save area (0x30..0x70)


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


def target(h):
    """What the hooked bl calls: DrawStored 0xce8dc, or patch_uvanimbld.py's uvdraw wrapper (same contract)."""
    w = word(h + 4)
    t = (h + 4 + ((w & 0x03FFFFFC) ^ 0x02000000) - 0x02000000) & 0xFFFFFFFF
    assert t == DRAW or word(t) == 0xF821FF81, "bl at %x calls %x, neither DrawStored nor uvdraw" % (h + 4, t)
    return t


def glue(back):
    """Hook: begin, draw, end. The C code is PPC32: it keeps only the low halves of r14..r31, so all are saved."""
    w = [stdu(1, -FRAME, 1), MFLR0, std(0, FRAME + 0x10, 1)]
    w += [std(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
    w += [lwz(3, 0x30, 26), ori(4, 28, 0), lis(5, ha(STATE)), addi(5, 5, lo(STATE)), ("bl", "begin")]
    w += [ld(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
    w += [ori(3, 26, 0), ("bl", target(back - 12)), NOP]
    w += [lis(3, ha(STATE)), addi(3, 3, lo(STATE)), ("bl", "end")]
    w += [ld(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
    w += [ld(0, FRAME + 0x10, 1), MTLR0, addi(1, 1, FRAME), ("b", back)]
    return w


def hashx(reg, prev):
    """r3 = hash(r3) (through prev); with flag BIT in reg (and reg != -1): r3 ^= HASHKEY."""
    return [MFLR0, std(0, 0x10, 1), stdu(1, -0x70, 1), ("bl", prev), NOP,
            cmpwi(reg, -1), ("bc", BEQ, "x"), andis_(0, reg, BIT >> 16), ("bc", BEQ, "x"),
            xoris(3, 3, HASHKEY >> 16), xori(3, 3, HASHKEY & 0xFFFF),
            ("label", "x"), addi(1, 1, 0x70), ld(0, 0x10, 1), MTLR0, BLR]


# lookup(type r3, text r4, flags r5); a missing twin falls back to the stock program
LOOKUPF = [MFLR0, std(0, 0x10, 1), stdu(1, -0x90, 1), std(3, 0x70, 1), std(4, 0x78, 1), std(5, 0x80, 1),
           ("bl", PREVL), NOP,
           cmpwi(3, 0), ("bc", BNE, "y"),
           ld(5, 0x80, 1), cmpwi(5, -1), ("bc", BEQ, "y"), andis_(0, 5, BIT >> 16), ("bc", BEQ, "y"),
           lis(0, BIT >> 16), andc(5, 5, 0), ld(3, 0x70, 1), ld(4, 0x78, 1), ("bl", PREVL), NOP,
           ("label", "y"), addi(1, 1, 0x90), ld(0, 0x10, 1), MTLR0, BLR]

count = lambda items: sum(1 for x in items if not (isinstance(x, tuple) and x[0] == "label"))
names = {}
pc = A
G = []
for h in HOOKS:
    G.append(pc)
    pc += 4 * count(glue(h + 12))
names["hash26"] = pc
pc += 4 * count(hashx(26, PREV26))
names["hash30"] = pc
pc += 4 * count(hashx(30, PREV30))
names["lookupf"] = pc
pc += 4 * count(LOOKUPF)
C_ADDR = (pc + 15) & ~15

# ---- compile and link the C code at C_ADDR
tmp = tempfile.mkdtemp()
env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
obj = os.path.join(tmp, "ps2bld.o")
subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-O2",
                "-ffreestanding"] + (["-DPS2BLD_DIAG"] if os.environ.get("PS2BLD_DIAG") else []) + [ "-fno-builtin", "-fno-pic", "-fno-jump-tables", "-c",
                os.path.join(HERE, "ps2bld", "ps2bld.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)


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


entries, cbin = link32(obj, C_ADDR, ("ps2bld_begin", "ps2bld_end"))
names["begin"], names["end"] = entries["ps2bld_begin"], entries["ps2bld_end"]

code = []
for g, h in zip(G, HOOKS):
    code += asm(glue(h + 12), g, names)
code += asm(hashx(26, PREV26), names["hash26"], names) + asm(hashx(30, PREV30), names["hash30"], names)
code += asm(LOOKUPF, names["lookupf"], names)
blob = b"".join(struct.pack(">I", w) for w in code)
assert A + len(blob) <= C_ADDR
blob += b"\0" * (C_ADDR - A - len(blob)) + cbin
cavelib.commit(d, A, blob)
for g, h in zip(G, HOOKS):
    struct.pack_into(">I", d, cavelib.fileoff(d, h), b(h, g))
for a in HASH26:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, names["hash26"]))
struct.pack_into(">I", d, cavelib.fileoff(d, HASH30), bl(HASH30, names["hash30"]))
for a in LOOKUPS:
    struct.pack_into(">I", d, cavelib.fileoff(d, a), bl(a, names["lookupf"]))
open(dst, "wb").write(d)
print("ps2 building light v4: glue %s, hash26 %x, hash30 %x, lookupf %x, begin %x, end %x (%d bytes C), state %x" % (
    " ".join("%x" % g for g in G), names["hash26"], names["hash30"], names["lookupf"], names["begin"], names["end"],
    len(cbin), STATE))
