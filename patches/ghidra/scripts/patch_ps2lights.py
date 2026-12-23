"""PS2 point lights on peds and cars (2026-12-23). Input is never changed. Args: IN.ELF OUT.ELF
Needs C:\\msys64\\ucrt64\\bin (clang), the ped / car shader copies (ps2ped, ps2cars) and patch_ps2lightcache.py.

Street lamps, headlights, fires and so on light a ped or a car as extra directional lights
(CPointLights::GenerateLightsAffectingObject 0x5df478 -> AddAnExtraDirectionalLight 0x60c910). PS2 v1.03: 0x2a3d80 and
0x1117a0 (read from a savestate, ghidra\\ps2code\\ramdis.py). Mobile / PS3 differ in two things:
  1. Falloff, d = distance / range. PS2: d < 0.5 -> 1, else 1 - 2 * (d - 0.5). Mobile: (1 - d)^2.
     0x5df5f4 goes to a cave: min(2 * (1 - d), 1), the same value bit for bit (1 - d and the doubling are exact for
     d in 0.5..1).
  2. How many: PS2 4 outside, 6 in interiors (the weakest is replaced when full); mobile 2 / 3, because the shader has
     3 directional lights (sun + 2). Now the PS2 numbers: lights 1 and 2 stay the game's RpLights, 3..6 go to our own
     table (cave at 0x60c9dc) and to registers c400..c407 (ps2lights\\ps2lights.c, from 0x5096c in the select command
     writer), which patch_ps2lightcache.py adds to the ped / car vertex programs that use 3 lights.
Other lit draws keep the sun + 2 lights. The PS2 also clears the last mantissa bit of some products (its MultNorm);
that is below one colour step and is not copied.
State: 0x180 bytes at the end of .bss."""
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



# ---- the places
ADD = 0x60C910
assert word(0x5DF5F0) == 0xED1B4028 and word(0x5DF5F4) == 0xED080232, "falloff: fsubs f8,f27,f8 / fmuls f8,f8,f8"
assert word(0x5DF5F8) >> 16 == 0x4186 and word(0x5DF6AC) == bl(0x5DF6AC, ADD)
assert word(0x60C948) == li(31, 2) and word(0x60C970) == li(31, 3), "extra light limits"
assert word(0x60C99C) == lis(4, 0xC1) and word(0x60C9A4) == 0x308403A8, "strengths 1"
assert word(0x60CA50) == lis(5, 0xC1) and word(0x60CA54) == 0x30A503A8, "strengths 2"
assert word(0x60C9DC) == lis(4, 0x7D) and word(0x60CA5C) == lwz(3, 0x344, 6), "slot store"
assert word(0x50510) == 0x30630400 and word(0x5096C) == lwz(4, -0x10A4, 29) and word(0x50970) == li(3, 8), "queue writer"
assert word(0x4EA74) == 0x3104B5E0, "table base is not 0x7db5e0"
assert word(0x4EB14) == li(9, 0x24), "table id 15 is not c36"

phoff = struct.unpack_from(">Q", d, 0x20)[0]
ph1 = phoff + struct.unpack_from(">H", d, 0x36)[0]
va1, memsz1 = struct.unpack_from(">Q", d, ph1 + 16)[0], struct.unpack_from(">Q", d, ph1 + 40)[0]
STATE = (va1 + memsz1 + 15) & ~15
SIZE = 0x180
assert (STATE + SIZE) >> 16 == (va1 + memsz1 - 1) >> 16, "state would cross into an unmapped page"
struct.pack_into(">Q", d, ph1 + 40, STATE + SIZE - va1)
ENT = STATE + 0x80 + (0x7DB5E0 - (STATE + 0x80)) % 28            # 28-byte entries the queue index can reach
assert (ENT - 0x7DB5E0) % 28 == 0 and ENT + 8 * 28 <= STATE + SIZE and ENT % 4 == 0
STR = STATE + 0x60                                               # six strengths
ha = lambda a: ((a + 0x8000) >> 16) & 0xFFFF
lo = lambda a: a & 0xFFFF
addic = lambda rt, ra, v: 12 << 26 | rt << 21 | ra << 16 | (v & 0xFFFF)
stfs = lambda f, off, ra: 52 << 26 | f << 21 | ra << 16 | (off & 0xFFFF)
mulli = lambda rt, ra, v: 7 << 26 | rt << 21 | ra << 16 | (v & 0xFFFF)
add = lambda rt, ra, rb: 31 << 26 | rt << 21 | ra << 16 | rb << 11 | 266 << 1
sldi2 = lambda ra, rs: 30 << 26 | rs << 21 | ra << 16 | 2 << 11 | ((63 - 2) & 0x1F) << 6 | (1 << 5) | 1 << 2
BGE = (4, 0)

FALL = [0, 0, 0, ("b", 0x5DF5F8)]
fsel = lambda ft, fa, fc, fb: 63 << 26 | ft << 21 | fa << 16 | fb << 11 | fc << 6 | 23 << 1
FALL[0] = 59 << 26 | 8 << 21 | 8 << 16 | 8 << 11 | 21 << 1       # fadds f8,f8,f8
FALL[1] = 63 << 26 | 1 << 21 | 8 << 16 | 27 << 11 | 20 << 1      # fsub f1,f8,f27 (f27 = 1.0; f1 is free here)
FALL[2] = fsel(8, 1, 27, 8)                                      # f1 >= 0 ? 1.0 : f8
SLOT = [cmpwi(3, 2), ("bc", BGE, "mine"), lis(4, 0x7D), ("b", 0x60C9E0),
        ("label", "mine"),                                       # lights 3..6: colour f4..f6, direction f28..f30
        addi(5, 3, -2), mulli(5, 5, 24), lis(4, ha(STATE)), addi(4, 4, lo(STATE)), add(4, 4, 5),
        stfs(4, 0, 4), stfs(5, 4, 4), stfs(6, 8, 4), stfs(28, 12, 4), stfs(29, 16, 4), stfs(30, 20, 4),
        sldi2(29, 3), lis(6, 0xC1), lis(5, ha(STR)), addi(5, 5, lo(STR)), ("b", 0x60CA5C)]
FLUSH = glue([lis(3, ha(STATE)), addi(3, 3, lo(STATE)), lis(4, ha(ENT)), addi(4, 4, lo(ENT))], "flush",
             word(0x5096C), 0x50970)
parts = (("fall", FALL), ("slot", SLOT), ("flushglue", FLUSH))
A = cavelib.cave(d)
names, pc = {}, A
for nm, items in parts:
    names[nm] = pc
    pc += 4 * count(items)
C_ADDR = (pc + 15) & ~15
tmp = tempfile.mkdtemp()
env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
obj = os.path.join(tmp, "ps2lights.o")
subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-O2",
                "-ffreestanding", "-fno-builtin", "-fno-pic", "-fno-jump-tables", "-c",
                os.path.join(HERE, "ps2lights", "ps2lights.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
entries, cbin = link32(obj, C_ADDR, ("ps2lights_flush",))
names["flush"] = entries["ps2lights_flush"]
code = []
for nm, items in parts:
    code += asm(items, names[nm], names)
blob = b"".join(struct.pack(">I", w) for w in code)
blob += b"\0" * (C_ADDR - A - len(blob)) + cbin
cavelib.commit(d, A, blob)


def put(va, w):
    struct.pack_into(">I", d, cavelib.fileoff(d, va), w)


put(0x5DF5F4, b(0x5DF5F4, names["fall"]))
put(0x60C948, li(31, 4))
put(0x60C970, li(31, 6))
put(0x60C99C, lis(4, ha(STR)))
put(0x60C9A4, addic(4, 4, lo(STR)))
put(0x60CA50, lis(5, ha(STR)))
put(0x60CA54, addic(5, 5, lo(STR)))
put(0x60C9DC, b(0x60C9DC, names["slot"]))
put(0x50510, 0x30630500)                                         # room for 8 more items before the queue wraps
put(0x5096C, b(0x5096C, names["flushglue"]))
open(dst, "wb").write(d)
print("ps2 point lights: falloff %x, slots %x, queue %x, C %x (%d bytes), state %x, entries %x" % (
    names["fall"], names["slot"], names["flushglue"], C_ADDR, len(cbin), STATE, ENT))
