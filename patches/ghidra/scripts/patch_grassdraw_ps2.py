"""Grass drawing as on the PS2: compiles ../grassdraw/grass_ps2.rs and calls it from RenderScene (0x344b20) where the empty
CPlantMgr::Render (0x12f27c) was called. Input is never changed.
Args: IN.ELF OUT.ELF PLANTS.DAT SURFINFO.DAT WORKDIR   (apply after patch_plants.py; give the PS2 PLANTS.DAT)
Needs `rustup target add powerpc64-unknown-linux-gnu`.
2026-12-12 (v20): also compiles ../grassdraw/spu/grass_spu.c for the SPU (spubuild.py: spu-gcc 9.5 in WSL ~/spu) and puts
its image in the code; grass_ps2.rs starts it and draws what it makes (GRASS-PS2-PIPELINE.md section 10). Needs
patch_grassmem.py (order 99) for its state at 0xC2FF00."""
import json, os, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst, plants, surfinfo, work = sys.argv[1:6]
# --no-submit (diagnostic): everything is computed and written to the buffers, nothing is sent to the GPU
NO_SUBMIT = "--no-submit" in sys.argv or os.environ.get("PATCH_DIAG") == "grass-nosubmit"
# --degenerate (diagnostic): submitted as usual, but every plant has zero size (no pixels)
DEGENERATE = "--degenerate" in sys.argv or os.environ.get("PATCH_DIAG") == "grass-degenerate"
# --no-spu (diagnostic, 2026-12-12): never start the SPU; the PPU code (v19) draws
NO_SPU = "--no-spu" in sys.argv or os.environ.get("PATCH_DIAG") == "grass-nospu"
# PATCH_DIAG=grass-measure (2026-12-12): another way to draw the grass every 40 frames, frame time per way at 0xC2FF80
MEASURE = os.environ.get("PATCH_DIAG") == "grass-measure"
here = os.path.dirname(os.path.abspath(__file__))
d = bytearray(open(src, "rb").read())
BASE = 0x10000
STUB_SITE, RENDER_STUB = None, 0x12F27C
CAVE = cavelib.cave(d, 0x74B000)
SCENE, SCENE_END = 0x344B20, 0x345000
word = lambda va: struct.unpack_from(">I", d, va - BASE)[0]
bl = lambda at, to: 0x48000001 | ((to - at) & 0x03FFFFFC)
sites = [va for va in range(SCENE, SCENE_END, 4) if word(va) == bl(va, RENDER_STUB)]
assert len(sites) == 1, sites
os.makedirs(work, exist_ok=True)

# ---- the table
PS2_GRASS = os.path.join(here, "..", "..", "ps2", "MODELS", "GRASS")


def grass_model(slot, shape):
    """(32 x (x, y, z, u, v), 48 indices) of PS2 GRASS{slot+2}_{shape+1}.DFF (RW 3.5 PC-style geometry, 1 UV set)."""
    g = open(os.path.join(PS2_GRASS, "GRASS%d_%d.DFF" % (slot + 2, shape + 1)), "rb").read()

    def find(a, b, want):
        while a + 12 <= b:
            kind, size = struct.unpack_from("<II", g, a)
            if kind == want:
                return a
            a += 12 + size
        raise ValueError(want)
    end = lambda h: h + 12 + struct.unpack_from("<I", g, h + 4)[0]
    clump = find(0, len(g), 0x10)
    glist = find(clump + 12, end(clump), 0x1A)
    geo = find(glist + 12, end(glist), 0x0F)
    st = find(geo + 12, end(geo), 0x01)
    mesh = find(find(geo + 12, end(geo), 0x03) + 12, end(find(geo + 12, end(geo), 0x03)), 0x50E)
    flags, tris, nverts, morphs = struct.unpack_from("<IIII", g, st + 12)
    sets = (flags >> 16) & 0xFF or (2 if flags & 0x80 else 1 if flags & 0x04 else 0)
    assert nverts == 32 and morphs == 1 and sets >= 1 and not flags & 0x01000000
    at = st + 28 + (4 * nverts if flags & 0x08 else 0)
    uvs = [struct.unpack_from("<2f", g, at + 8 * i) for i in range(nverts)]
    morph = at + 8 * nverts * sets + 8 * tris
    assert struct.unpack_from("<I", g, morph + 16)[0] == 1
    pos = [struct.unpack_from("<3f", g, morph + 24 + 12 * i) for i in range(nverts)]
    strip_flags, meshes, total = struct.unpack_from("<III", g, mesh + 12)
    count, _ = struct.unpack_from("<II", g, mesh + 24)
    assert (strip_flags, meshes, total, count) == (1, 1, 32, 32)
    s32 = struct.unpack_from("<32I", g, mesh + 32)
    indices = []
    for k in range(0, 32, 4):
        a, b, c, e = s32[k:k + 4]
        indices += [a, b, c, c, b, e]
    return [p + u for p, u in zip(pos, uvs)], indices


sys.path.insert(0, here)
import grassvar_ps2 as grassvar
surfaces = [r.split()[0].upper() for r in open(surfinfo, encoding="latin1") if r.split() and not r.split()[0].startswith("#")]
assert len(surfaces) == 179
ids = grassvar.variants(plants)
none = (0, (0, 0, 0), 0, 0, 0) + (0.0,) * 6
table = {}
for name, pcd, key, rgb, intensity, var, alpha, sizes in grassvar.entries(plants):
    e = table.setdefault(surfaces.index(name), [none] * 3)
    e[pcd] = (ids[key], rgb, intensity, var, alpha) + tuple(sizes)
with open(os.path.join(work, "table.rs"), "w") as f:
    print("pub struct Plant { model: u16, rgb: [u8; 3], intensity: u8, intensity_var: u8, alpha: u8, scale_xy: f32, scale_z: f32,"
          " var_xy: f32, var_z: f32, bend: f32, bend_var: f32 }", file=f)
    print("pub struct Surface { id: u8, plants: [Plant; 3] }", file=f)
    print("static SURFACES: [Surface; %d] = [" % len(table), file=f)
    for sid, ps in sorted(table.items()):
        inner = ", ".join("Plant { model: %d, rgb: [%d, %d, %d], intensity: %d, intensity_var: %d, alpha: %d, scale_xy: %r, scale_z: %r,"
                          " var_xy: %r, var_z: %r, bend: %r, bend_var: %r }" % ((p[0],) + p[1] + p[2:]) for p in ps)
        print("    Surface { id: %d, plants: [%s] }," % (sid, inner), file=f)
    print("];", file=f)
    # the models' triangles for the batched drawing: what tools/grassbuild_ps2.py puts in gta3.img, read from the same
    # PS2 files (grass2_x / grass3_x for slots 0 / 1): 32 vertices (x, y, z, u, v), the 8 cards of the strip as 16
    # triangles (4k, 4k+1, 4k+2), (4k+2, 4k+1, 4k+3)
    print("pub const NO_SUBMIT: bool = %s;" % ("true" if NO_SUBMIT else "false"), file=f)
    print("pub const DEGENERATE: bool = %s;" % ("true" if DEGENERATE else "false"), file=f)
    print("pub const MEASURE: bool = %s;" % ("true" if MEASURE else "false"), file=f)
    print("pub const NO_SPU: bool = %s;" % ("true" if NO_SPU else "false"), file=f)
    gains = json.load(open(os.path.join(here, "grass_texgain_ps2.json")))
    print("pub struct Model { id: u16, gain: f32, slot: f32, band: f32, verts: [[f32; 5]; 32], indices: [u16; 48] }", file=f)
    # atlas (txgrass0_0 = 128x256, tools/grasstex_gain.py --atlas): the texture of the (slot 0, shape 0, band 0) model
    print("pub const ATLAS_MODEL: u16 = %d;" % ids[(0, 0, 0)], file=f)
    pattern = grass_model(0, 0)[1]
    assert all(grass_model(k[0], k[1])[1] == pattern for k in ids), "grass models with different triangles"
    print("static INDICES: [u16; %d] = [%s];" % (113 * 48, ", ".join(str(32 * p + i) for p in range(113) for i in pattern)), file=f)
    print("static MODELS: [Model; %d] = [" % len(ids), file=f)
    for key, ident in sorted(ids.items(), key=lambda kv: kv[1]):
        verts, indices = grass_model(key[0], key[1])
        gain = 255.0 / 128.0 / gains["txgrass%d_%d" % (key[0], key[2])]
        print("    Model { id: %d, gain: %r, slot: %r, band: %r, verts: [%s], indices: [%s] }," % (
            ident, gain, float(key[0]), float(key[2]), ", ".join("[%r, %r, %r, %r, %r]" % v for v in verts), ", ".join(map(str, indices))), file=f)
    print("];", file=f)

# ---- 2026-12-12 (v20): the plants are made on an SPU (../grassdraw/spu/grass_spu.c), the same code as draw_plant.
# Its tables come from the same data, in the same order as MODELS (the PPU passes the index in MODELS).
import spubuild


def lfsr_step(s):
    return ((s << 1) ^ ((s >> 4) & 1) ^ ((s >> 22) & 1)) & 0x7FFFFF


def jump_table(n):
    out = []
    for j in range(23):
        s = 1 << j
        for _ in range(n):
            s = lfsr_step(s)
        out.append(s)
    return out


models = sorted(ids.items(), key=lambda kv: kv[1])
h = ["/* generated by patch_grassdraw_ps2.py: the models in MODELS order, the random-stream jump tables */",
     "#define NMODELS %d" % len(models), "static const float MODEL_VERTS[NMODELS][32][5] = {"]
for key, ident in models:
    verts = grass_model(key[0], key[1])[0]
    h.append("  {" + ", ".join("{" + ", ".join(spubuild.c_float(x) for x in v) + "}" for v in verts) + "},")
h.append("};")
gains = json.load(open(os.path.join(here, "grass_texgain_ps2.json")))
h.append("static const float MODEL_GAIN[NMODELS] = {%s};" % ", ".join(
    spubuild.c_float(255.0 / 128.0 / gains["txgrass%d_%d" % (key[0], key[2])]) for key, _ in models))
h.append("static const float MODEL_SLOT[NMODELS] = {%s};" % ", ".join(spubuild.c_float(key[0]) for key, _ in models))
h.append("static const float MODEL_BAND[NMODELS] = {%s};" % ", ".join(spubuild.c_float(key[2]) for key, _ in models))
for name, n in (("JUMP_2", 2), ("JUMP_4", 4), ("JUMP_5", 5), ("JUMP_VERTEX_REST", 274 - 18)):
    h.append("static const unsigned int %s[23] = {%s};" % (name, ", ".join("0x%xu" % x for x in jump_table(n))))
spu = spubuild.build(os.path.join(here, "..", "grassdraw", "spu"), work, "grass_spu", {"spu_table.h": "\n".join(h) + "\n"})
open(os.path.join(work, "grass_spu.bin"), "wb").write(spu["image"])
# small routines in the stub area (after print and entry): syscall (sync first), lwsync, time base
LWSYNC_AT, MFTB_AT, SYSCALL_AT, HALF_AT = CAVE + 0x90, CAVE + 0xA0, CAVE + 0xB0, CAVE + 0xE0      # HALF_AT: for patch_halfclouds.py
with open(os.path.join(work, "table.rs"), "a") as f:
    print("pub const SPU_IMAGE_LEN: usize = %d;" % len(spu["image"]), file=f)
    print("pub const SPU_BSS_START: u32 = %#x;" % spu["bss"][0], file=f)
    print("pub const SPU_BSS_SIZE: u32 = %#x;" % spu["bss"][1], file=f)
    print("pub const SYSCALL: u64 = %#x;" % SYSCALL_AT, file=f)
    print("pub const LWSYNC: u64 = %#x;" % LWSYNC_AT, file=f)
    print("pub const MFTB: u64 = %#x;" % MFTB_AT, file=f)
    print("pub const HALF_AT: u32 = %#x;" % HALF_AT, file=f)
print("spu program: %d bytes, bss %#x + %#x" % (len(spu["image"]), spu["bss"][0], spu["bss"][1]))

# ---- the stub: print routine, then the entry that swaps in our TOC
D = lambda op, rt, ra, imm: op << 26 | rt << 21 | ra << 16 | (imm & 0xFFFF)
lis = lambda r, v: D(15, r, 0, v)
ori = lambda r, s, v: D(24, s, r, v)
li = lambda r, v: D(14, r, 0, v)
ld = lambda r, off, a: D(58, r, a, off)
std = lambda r, off, a: D(62, r, a, off)
stdu = lambda r, off, a: D(62, r, a, off) | 1
addi = lambda r, a, v: D(14, r, a, v)
mflr, mtlr, blr, nop, sc = 0x7C0802A6, 0x7C0803A6, 0x4E800020, 0x60000000, 0x44000002
STUB_SIZE = 0x100
CODE = CAVE + STUB_SIZE
SYNC, LWSYNC_W, MFTB_R3, MR_R11_R9 = 0x7C0004AC, 0x7C2004AC, 0x7C6C42E6, 0x7D2B4B78

def stub(code, toc):
    # print(text=r3, length=r4): sys_tty_write(0, text, length, &written)
    s = [mflr, std(0, 16, 1), stdu(1, -0x90, 1), ori(5, 4, 0), ori(4, 3, 0), li(3, 0), addi(6, 1, 0x70), li(11, 403), sc,
         addi(1, 1, 0x90), ld(0, 16, 1), mtlr, blr]
    entry = CAVE + 4 * len(s)
    e = [mflr, std(0, 16, 1), stdu(1, -0x90, 1), std(2, 0x28, 1),
         lis(2, toc >> 16), ori(2, 2, toc & 0xFFFF), lis(3, CAVE >> 16), ori(3, 3, CAVE & 0xFFFF)]
    at = entry + 4 * len(e)
    e += [bl(at, code), nop, ld(2, 0x28, 1), addi(1, 1, 0x90), ld(0, 16, 1), mtlr, blr]
    out = struct.pack(">%dI" % len(s + e), *(s + e))
    assert len(out) <= 0x80
    out = out.ljust(0x80, b"\0")
    out = out.ljust(LWSYNC_AT - CAVE, b"\0")
    out += struct.pack(">2I", LWSYNC_W, blr).ljust(16, b"\0")
    out += struct.pack(">2I", MFTB_R3, blr).ljust(16, b"\0")
    # syscall(r3..r8 = arguments, r9 = number): sync (our stores reach memory first), sc; result in r3.
    # LV2 clobbers LR in sc (PSL1GHT lv2syscall: "r0","r12","lr","ctr","xer",cr0/1/5/6/7); RPCS3 does not. v20 had
    # "sc; blr" and returned to a garbage address on the real PS3 (2026-12-12): LR is kept in the caller's LR slot.
    out += struct.pack(">8I", mflr, std(0, 16, 1), SYNC, MR_R11_R9, sc, ld(0, 16, 1), mtlr, blr)
    assert len(out) == SYSCALL_AT + 32 - CAVE
    out = out.ljust(HALF_AT - CAVE, b"\0") + b"HALF" + bytes(12)
    return out.ljust(STUB_SIZE, b"\0"), entry

# ---- compile and link at the address
env = dict(os.environ, GRASS_GEN=os.path.abspath(work).replace("\\", "/"))
sysroot = subprocess.run(["rustc", "--print", "sysroot"], capture_output=True, text=True, check=True).stdout.strip()
lld = os.path.join(sysroot, "lib", "rustlib", "x86_64-pc-windows-msvc", "bin", "rust-lld.exe")
lib, elf, script = (os.path.join(work, n) for n in ("libgrass.a", "grass.elf", "link.ld"))
subprocess.run(["rustc", "--target", "powerpc64-unknown-linux-gnu", "--edition", "2021", "--crate-type=staticlib",
                "--crate-name", "grass", "-C", "opt-level=2", "-C", "panic=abort", "-C", "relocation-model=static",
                "-C", "target-cpu=ppc64", "-C", "target-feature=-altivec,-vsx", "-o", lib,
                os.path.join(here, "..", "grassdraw", "grass_ps2.rs")], env=env, check=True)
open(script, "w").write("SECTIONS { . = %#x; .text : { *(.text*) } .rodata : { *(.rodata*) *(.data.rel.ro*) } "
                        ".opd : { *(.opd*) } .got : { *(.got*) *(.toc*) } .data : { *(.data*) } .bss : { *(.bss*) *(COMMON) } "
                        "/DISCARD/ : { *(.eh_frame*) *(.note*) *(.comment) *(.debug*) } }\n" % CODE)
subprocess.run([lld, "-flavor", "gnu", "-T", script, "--gc-sections", "-u", "grass_render", "-e", "grass_render",
                "-o", elf, lib], check=True)

e = open(elf, "rb").read()
shoff, = struct.unpack_from(">Q", e, 40)
shentsize, shnum, shstrndx = struct.unpack_from(">HHH", e, 58)
sections = [struct.unpack_from(">IIQQQQIIQQ", e, shoff + i * shentsize) for i in range(shnum)]
names = e[sections[shstrndx][4]:]
image = bytearray()
for name, kind, flags, addr, off, size, *_ in sections:
    label = names[name:names.index(b"\0", name)].decode()
    if flags & 2 and size:
        assert label not in (".data", ".bss"), "writable data cannot be used"
        at = addr - CODE
        assert at >= 0
        image.extend(bytes(max(0, at + size - len(image))))
        if kind != 8:
            image[at:at + size] = e[off:off + size]
entry_descriptor, = struct.unpack_from(">Q", e, 24)
code, toc = struct.unpack_from(">QQ", image, entry_descriptor - CODE)

# lld does not handle this ABI's direct calls (they end up in a descriptor: grass8 crashed so), so no call may leave .text
text = next((x[3], x[5]) for x in sections if names[x[0]:names.index(b"\0", x[0])] == b".text")
for at in range(text[0], text[0] + text[1], 4):
    w, = struct.unpack_from(">I", image, at - CODE)
    if w >> 26 == 18:
        off = (w & 0x03FFFFFC) - ((w & 0x02000000) << 1)
        to = off if w & 2 else at + off
        assert text[0] <= to < text[0] + text[1], "branch from %x to %x: a function was not inlined" % (at, to)
head_bytes, entry = stub(code, toc)
blob = head_bytes + bytes(image)
blob += bytes(-len(blob) % 16)
# v22: wrapper of the render-thread handler rqSetAlphaTest (0x53fc8, descriptor 0x752ac0). Function 0x100 = the grass
# starts: GEQUAL 1 and every later change is ignored; 0x101 = the grass ends: test off, changes count again.
# The lock word is 0xC2FF74 (patch_grassmem.py). r3 = address of the argument pointer.
HANDLER, HANDLER_OPD = 0x53FC8, 0x752AC0
wrap = CAVE + len(blob)
LOCK = 0xC2FF74 - 0xC30000
beq = lambda n: 0x41820000 | 4 * n                              # n instructions ahead
lwz_, stw_, cmpwi_ = (lambda r, o, a: 32 << 26 | r << 21 | a << 16 | (o & 0xFFFF),
                      lambda r, o, a: 36 << 26 | r << 21 | a << 16 | (o & 0xFFFF),
                      lambda r, v: 11 << 26 | r << 16 | (v & 0xFFFF))
jump = lambda i: 0x48000000 | ((HANDLER - (wrap + 4 * i)) & 0x03FFFFFC)
w_ = [lwz_(4, 0, 3), lwz_(5, 0, 4), lis(6, 0xC3), cmpwi_(5, 0x100), beq(10), cmpwi_(5, 0x101), beq(13),
      lwz_(0, LOCK, 6), cmpwi_(0, 0), beq(4), addi(4, 4, 8), stw_(4, 0, 3), blr,
      None,                                                     # 13: the game's handler
      li(0, 1), stw_(0, LOCK, 6), li(5, 6), stw_(5, 0, 4), None,   # 14: on (RDF_GEqual)
      li(0, 0), stw_(0, LOCK, 6), stw_(0, 0, 4), None]             # 19: off (RDF_Never)
w_ = [jump(i) if x is None else x for i, x in enumerate(w_)]
blob += struct.pack(">%dI" % len(w_), *w_)
dph = struct.unpack_from(">Q", d, 32)[0] + 56                    # program header 1 = data
doff, dva = struct.unpack_from(">QQ", d, dph + 8)
opd_at = doff + HANDLER_OPD - dva
assert struct.unpack_from(">I", d, opd_at)[0] == HANDLER, "not the rqSetAlphaTest descriptor"
# v23: the triangle draw inside the game's indexed-draw handler (0x4e26c: r3 context, r4 5, r5 count, r6 1, r7 location,
# r8 offset). While the grass holds the lock it goes to grass_render(0, count, location, offset), else to the game's.
DRAW_SITE, DRAW = 0x4E26C, 0x63379C
assert word(DRAW_SITE) == bl(DRAW_SITE, DRAW), "not the triangle draw"
blob += bytes(-len(blob) % 16)
split = CAVE + len(blob)
at_ = lambda i: split + 4 * i
w_ = [lis(9, 0xC3), lwz_(0, LOCK, 9), cmpwi_(0, 0), 0x40820008,                            # bne +2
      0x48000000 | ((DRAW - at_(4)) & 0x03FFFFFC),
      mflr, std(0, 16, 1), stdu(1, -0x90, 1), std(2, 0x28, 1), li(3, 0),
      ori(4, 5, 0), ori(5, 7, 0), ori(6, 8, 0), lis(2, toc >> 16), ori(2, 2, toc & 0xFFFF)]
w_ += [bl(at_(len(w_)), code), nop, ld(2, 0x28, 1), addi(1, 1, 0x90), ld(0, 16, 1), mtlr, blr]
blob += struct.pack(">%dI" % len(w_), *w_)
# 2026-12-31 (2.1.0): the first call that only the full scene makes (0x127308, as the grass: not in mode 3) first lets the SPUs start.
EARLY_TO = 0x127308
early = [va for va in range(SCENE, sites[0], 4) if word(va) == bl(va, EARLY_TO)]
assert len(early) == 1, early
blob += bytes(-len(blob) % 16)
start = CAVE + len(blob)
w_ = [mflr, std(0, 16, 1), stdu(1, -0x90, 1), std(2, 0x28, 1), li(3, 1), li(4, 0), li(5, 0), li(6, 0), lis(2, toc >> 16), ori(2, 2, toc & 0xFFFF)]
w_ += [bl(start + 4 * len(w_), code), nop, ld(2, 0x28, 1), addi(1, 1, 0x90), ld(0, 16, 1), mtlr]
w_ += [bl(start + 4 * len(w_), EARLY_TO) & ~1]
blob += struct.pack(">%dI" % len(w_), *w_)
cavelib.commit(d, CAVE, blob)
struct.pack_into(">I", d, early[0] - BASE, bl(early[0], start))
struct.pack_into(">I", d, opd_at, wrap)
struct.pack_into(">I", d, DRAW_SITE - BASE, bl(DRAW_SITE, split))
struct.pack_into(">I", d, sites[0] - BASE, bl(sites[0], entry))
# the PS2 keeps grass triangles up to 80 m (0x48acc0), this build up to 100 m: squared, for adding and removing
for at in (0x12DBB0, 0x12E008):
    assert struct.unpack_from(">f", d, at - BASE)[0] == 10000.0
    struct.pack_into(">f", d, at - BASE, 6400.0)
open(dst, "wb").write(d)
print("site %x -> %x, code %x toc %x, end %x" % (sites[0], entry, code, toc, CAVE + len(blob)))
