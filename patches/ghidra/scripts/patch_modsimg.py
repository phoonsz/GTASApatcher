"""USRDIR/mods/MODS.IMG: one small VER2 archive whose entries replace the same-named entries of the game's IMG
archives, without rebuilding them (2026-12-16). Args: IN.ELF OUT.ELF. Needs nothing else; meant with modsmem.
Without the file the game runs exactly as before (every hook first calls the original function, then finds no
MODS.IMG and returns).

The file is opened by the game's own file layer as "mods/MODS.IMG" (exactly this case on the console): with or
without modsmem that is USRDIR/mods/MODS.IMG on the disk (names starting "mods/" skip the mods lookup, are in no
archive, and are opened from the game folder). Entry names are matched ignoring case, up to 24 characters.

How the game reads its archives (PS3 addresses, Android names):
- CStreaming::ms_files 0x89f0e4, 8 slots of 0x30 bytes: name[0x28], bRegister +0x28, m_lsn +0x2c (= CdStream handle
  index << 24). AddImageToList 0x19f820(name, bRegister) -> slot (0 when all 8 are used); CdStreamOpen 0x127088;
  InitImageList 0x19f8e0 (GTA3 0, GTA_INT 1); gta.dat IMG lines 0x3ed4e0/0x3ed4f4 (cutscene, carrec, scriptps3);
  CClothes::Init 0x3d12b8 adds TEXDB\\PLAYER.IMG with bRegister 0 (id in 0xab3e2c).
- CStreaming::Init2 0x3eb4c0: MInfo Load 0x2a4b5c (call 0x3eb8e4), then LoadCdDirectory(name, img) 0x3eacfc for every
  slot with bRegister (call 0x3eb95c), then MInfo SaveAndFree 0x2a4ba8 (call 0x3eb9c0), then the streaming buffers
  from the largest entry (ms_streamingBufferSize 0x89f0a4, read at 0x3eb9cc).
- LoadCdDirectory 0x3eacfc reads the directory (r29 = entries, byte-swapped; count at 0x80(r1); r30 = image),
  closes the file (call 0x3eae8c), then registers each entry: DFF through MINFO (model id by position) or the extra
  objects directory *0x89f0ac (posn |= image << 24), TXD +20000, COL +25000, IPL +25255, DAT +25511, IFP +25575,
  RRR +25755, SCM +26230. The first image that has a name wins. CStreamingInfo 0x81e6fc, 20 bytes, 26316 of them:
  next on cd +4 (s16), flags +6, image +7, posn +8, size +0xc; GetCdPosn = posn + ms_files[image].m_lsn (0x197980).
  Read-ahead (RequestModelStream) reads a chain of next-on-cd files in ONE read from the first one's position.
- Player clothes: gPlayerImageDir 0xab8320 (CDirectory: entries +0, size +4, count +8), read by ReadDirFile 0x331b38
  at 0x3d4b50 and 0x3d4c10 (again before every clothes rebuild); FindItem(key) 0x331f50, then RequestFile 0x1a1074
  (index, posn, size, image, flags) at 0x3d2bd0 0x3d2cf0 0x3d2d8c with the clothes image.
- Cutscenes: ms_pCutsceneDir *0xa4f528, ReadDirFile at 0x2b6228 and 0x3e2614 ("ANIM\\CUTS.IMG"); the .CUT
  (0x3e15c0) and the .IFP (0x3e0fa0) are read with RwStreamOpen(2, 1, "ANIM\\CUTS.IMG") 0x788b4, RwStreamSkip(stream,
  posn << 11) 0x78584 (calls 0x3e19a8 / 0x3e1074), RwStreamRead 0x780cc; the stream's file is at +0xc
  (RwStreamClose 0x78740 closes it). The cutscene .DAT is NOT read from cuts.img: from "anim/cuts/<name>.DAT"
  (a loose archive file; modsmem's mods folder already covers it).
- anim/anim.img: only in the system-cache list 0x77e358 (0x13924); no loader reads it. Its 133 IFP files are all in
  gta3.img / gta_int.img, which the game streams (covered below).

What the patch adds (all in the patch_modsimg.py slot; no new writable memory):
1. 0x3eb8e4 (MInfo Load) -> init: the original call, then: open mods/MODS.IMG (CFileMgr 0x33d274), read and
   byte-swap its directory into malloc'd memory, AddImageToList("mods/MODS.IMG", 0). The slot is ours only if its
   name is ours and its m_lsn is not 0 (the CdStream open worked); then the directory pointer and count go into the
   unused end of the slot's name field (+0x20 / +0x24; the name is 14 bytes). Otherwise the memory is freed and
   nothing else happens. Slot order: the archive comes after the gta.dat IMG lines and before PLAYER.IMG.
2. 0x3eae8c (CloseFile in LoadCdDirectory) -> prepass: the original call, then every entry of this image whose name
   is in MODS.IMG gets MODS.IMG's position and size, as a position relative to this image:
   posn' = modsPosn + lsn(MODS) - lsn(this image) (mod 2^32), so GetCdPosn gives the MODS.IMG sector and handle.
   Names, order and count are unchanged, so MINFO.BIN still fits and every resource is registered as before.
3. 0x3eb9c0 (MInfo SaveAndFree) -> post: the original call, then
   a. extra objects directory: the items named like a MODS.IMG DFF (stem) get posn = modsPosn | MODS << 24
      (RequestSpecialModel takes the image from the top byte);
   b. ms_streamingBufferSize = max(itself, every MODS.IMG entry's size) (the buffers are made right after);
   c. next-on-cd chains: a link is kept only when the next file starts exactly where this one ends (same handle);
      the stock archives have no gaps, so only links into or out of a replaced entry are cut.
4. ReadDirFile calls of the clothes directory (0x3d4b50, 0x3d4c10) -> the original, then replaced entries get
   posn = modsPosn | MODS << 24. RequestFile calls (0x3d2bd0, 0x3d2cf0, 0x3d2d8c) go through reqfile: a position
   with a non-zero top byte (never the case in player.img) is split into image = top byte, posn = low 24 bits.
5. ReadDirFile calls of the cutscene directory (0x2b6228, 0x3e2614) -> the original, then replaced entries get
   posn = modsPosn | 0x100000 (so posn << 11 has bit 31). RwStreamSkip calls (0x3e1074 .IFP, 0x3e19a8 .CUT) go
   through skip: a negative offset opens mods/MODS.IMG as a second stream, swaps the two streams' files (+0xc),
   closes the second one (that closes ANIM\\CUTS.IMG) and skips bit 31 cleared.
Entries of MODS.IMG at sector 0x100000 or later (2 GB) are ignored. Names in MODS.IMG that no archive has are not
added (the game does not use them).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())


def get(va):
    return struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]


def put(va, w):
    struct.pack_into(">I", d, cavelib.fileoff(d, va), w)


D = lambda op, t, a, imm: op << 26 | t << 21 | a << 16 | (imm & 0xFFFF)
X = lambda t, a, b, xo, rc=0: 31 << 26 | t << 21 | a << 16 | b << 11 | xo << 1 | rc
li = lambda t, v: D(14, t, 0, v)
addi = lambda t, a, v: D(14, t, a, v)
lis = lambda t, v: D(15, t, 0, v)
ori = lambda t, a, v: D(24, a, t, v)
mr = lambda t, a: X(a, t, a, 444)
lwz = lambda t, o, a: D(32, t, a, o)
stw = lambda t, o, a: D(36, t, a, o)
lbz = lambda t, o, a: D(34, t, a, o)
lhz = lambda t, o, a: D(40, t, a, o)
lha = lambda t, o, a: D(42, t, a, o)
sth = lambda t, o, a: D(44, t, a, o)
mulli = lambda t, a, v: D(7, t, a, v)
ld = lambda t, o, a: D(58, t, a, o & ~3)
std = lambda t, o, a: D(62, t, a, o & ~3)
stdu = lambda t, o, a: D(62, t, a, (o & ~3) | 1)
cmpwi = lambda a, v: D(11, 0, a, v)
cmplwi = lambda a, v: D(10, 0, a, v)
cmpw = lambda a, b: X(0, a, b, 0)
cmplw = lambda a, b: X(0, a, b, 32)
add = lambda t, a, b: X(t, a, b, 266)
subf = lambda t, a, b: X(t, a, b, 40)               # t = b - a
lwzx = lambda t, a, b: X(t, a, b, 23)
lwbrx = lambda t, a, b: X(t, a, b, 534)
lhbrx = lambda t, a, b: X(t, a, b, 790)
rlwinm = lambda a, s, sh, mb, me, rc=0: 21 << 26 | s << 21 | a << 16 | sh << 11 | mb << 6 | me << 1 | rc
slwi = lambda a, s, n: rlwinm(a, s, n, 0, 31 - n)
clrldi32 = lambda a, s: 30 << 26 | s << 21 | a << 16 | 0x20     # clrldi a,s,32
mtctr = lambda s: 0x7C0903A6 | s << 21
MFLR0, MTLR0, BLR = 0x7C0802A6, 0x7C0803A6, 0x4E800020
COND = {"beq": (12, 2), "bne": (4, 2), "blt": (12, 0), "bge": (4, 0), "bgt": (12, 1), "ble": (4, 1), "bdnz": (16, 0)}
bl_word = lambda at, to: 0x48000001 | ((to - at) & 0x03FFFFFC)

# ---- game addresses ------------------------------------------------------------------------------------------------
MSF, LSN = 0x89F0E4, 0x89F110                     # ms_files, ms_files[0].m_lsn
OPENF, RB, RAW_READ, CLOSEF = 0x33D274, 0x729E80, 0x134B0, 0x33D7FC
MALLOC, FREE, ADDIMG = 0x653B68, 0x653B3C, 0x19F820
MINFO_LOAD, MINFO_SAVE, READDIR, REQFILE = 0x2A4B5C, 0x2A4BA8, 0x331B38, 0x1A1074
RWOPEN, RWCLOSE, RWSKIP = 0x788B4, 0x78740, 0x78584
EXTRA, BUFMAX, INFO, NINFO = 0x89F0AC, 0x89F0A4, 0x81E6FC, 26316
NAME = b"mods/MODS.IMG\0"
CUTS_FLAG = 0x100000

H_INIT, H_PRE, H_POST = 0x3EB8E4, 0x3EAE8C, 0x3EB9C0
H_RD_PLAYER = (0x3D4B50, 0x3D4C10)
H_RD_CUTS = (0x2B6228, 0x3E2614)
H_REQ = (0x3D2BD0, 0x3D2CF0, 0x3D2D8C)
H_SKIP = (0x3E1074, 0x3E19A8)

# ---- checks on the original code -----------------------------------------------------------------------------------
for at, to in [(H_INIT, MINFO_LOAD), (H_PRE, CLOSEF), (H_POST, MINFO_SAVE)] + [(a, READDIR) for a in H_RD_PLAYER + H_RD_CUTS] \
        + [(a, REQFILE) for a in H_REQ] + [(a, RWSKIP) for a in H_SKIP]:
    assert get(at) == bl_word(at, to), "%x is not the original call to %x" % (at, to)
    assert get(at + 4) == 0x60000000, "no nop after the call at %x" % at
assert get(0x3EAD10) == ori(30, 4, 0), "LoadCdDirectory: image is not kept in r30"
assert get(0x3EAE24) == ori(29, 28, 0) and get(0x3EAE94) == lwz(3, 0x80, 1), "LoadCdDirectory: entries/count moved"
assert get(0x3EB9CC) == lwz(30, -0xF5C, 3), "Init2: buffer size not read right after SaveAndFree"
assert get(0x3D4B44) == lis(4, 0x72) and get(0x3D4C04) == lis(4, 0x72), "clothes ReadDirFile calls moved"
assert get(0x3D2BC8) == lwz(6, 0x3E2C, 6), "RequestFile call of the clothes moved"
assert get(0x3E1070) == slwi(4, 4, 11), "cutscene IFP skip offset moved"
assert get(0x3E19A4) == lwz(4, 0xB4, 1), "cutscene CUT skip offset moved"
off = lambda va: va - 0x10000
assert d[off(RB):off(RB) + 3] == b"rb\0"


class Asm:
    def __init__(self, at):
        self.at, self.code, self.labels, self.fix, self.n = at, [], {}, [], 0

    def __call__(self, *ws):
        self.code.extend(ws)

    def L(self, n):
        assert n not in self.labels, n
        self.labels[n] = self.at + 4 * len(self.code)

    def j(self, kind, target):
        self.fix.append((len(self.code), kind, target))
        self.code.append(0)

    def tmp(self):
        self.n += 1
        return "_t%d" % self.n

    def addr(self, r, va):                         # r = va (lis + addi)
        self(lis(r, (va + 0x8000) >> 16), addi(r, r, ((va & 0xFFFF) ^ 0x8000) - 0x8000))

    def lower(self, r):                            # A-Z -> a-z
        t = self.tmp()
        self(cmplwi(r, 0x41)); self.j("blt", t)
        self(cmplwi(r, 0x5A)); self.j("bgt", t)
        self(ori(r, r, 0x20))
        self.L(t)

    def link(self):
        for i, kind, t in self.fix:
            to = self.labels[t] if isinstance(t, str) else t
            frm = self.at + 4 * i
            o = to - frm
            if kind in ("b", "bl"):
                assert -0x2000000 <= o < 0x2000000
                self.code[i] = 18 << 26 | (o & 0x03FFFFFC) | (kind == "bl")
            else:
                bo, bi = COND[kind]
                assert -0x8000 <= o < 0x8000, "conditional branch too far (%s)" % t
                self.code[i] = 16 << 26 | bo << 21 | bi << 16 | (o & 0xFFFC)
        return b"".join(struct.pack(">I", w) for w in self.code)


at = cavelib.cave(d)
a = Asm(at)
a.L("name")
for k in range(0, 16, 4):
    a(struct.unpack(">I", (NAME + bytes(16))[k:k + 4])[0])
NAME_VA = a.labels["name"]

FRAME = 256          # locals from 112 (callees may write the parameter area 48..111 of our frame)


def prologue(regs):
    a(stdu(1, -FRAME, 1), MFLR0, std(0, FRAME + 16, 1))
    for k, r in enumerate(regs):
        a(std(r, 176 + 8 * k, 1))


def epilogue(regs):
    for k, r in enumerate(regs):
        a(ld(r, 176 + 8 * k, 1))
    a(ld(0, FRAME + 16, 1), MTLR0, addi(1, 1, FRAME), BLR)


# ---- find_slot(r3 = 1: only with a directory) -> r3 = our ms_files slot or 0, r4 = its index. Leaf.
a.L("find_slot")
a.addr(7, MSF); a(li(8, 0))
a.L("fs_slot")
a(mr(9, 7)); a.addr(10, NAME_VA)
a.L("fs_cmp")
a(lbz(11, 0, 9), lbz(12, 0, 10), cmpw(11, 12)); a.j("bne", "fs_next")
a(cmpwi(12, 0)); a.j("beq", "fs_found")
a(addi(9, 9, 1), addi(10, 10, 1)); a.j("b", "fs_cmp")
a.L("fs_found")
a(cmpwi(3, 0)); a.j("beq", "fs_ret")
a(lwz(11, 0x20, 7), cmpwi(11, 0)); a.j("bne", "fs_ret")
a.L("fs_next")
a(addi(7, 7, 0x30), addi(8, 8, 1), cmpwi(8, 8)); a.j("blt", "fs_slot")
a(li(3, 0), BLR)
a.L("fs_ret")
a(mr(3, 7), mr(4, 8), BLR)

# ---- apply_dir(r3 entries, r4 count, r5 add, r6 slot, r7 stem): every entry named like a MODS.IMG entry gets
# posn = modsPosn + add, size = modsSize, second size 0. stem 1: the entry holds the name without ".dff" (extra
# objects directory) and only MODS.IMG DFFs match.  No calls.
SAVE_A = [24, 25, 26, 27, 28, 29, 30, 31]
a.L("apply_dir")
a(stdu(1, -FRAME, 1))
for k, r in enumerate(SAVE_A):
    a(std(r, 176 + 8 * k, 1))
a(mr(31, 3), mr(30, 4), mr(29, 5), mr(28, 7), lwz(27, 0x20, 6), lwz(26, 0x24, 6))
a.L("ad_e")
a(cmpwi(30, 0)); a.j("ble", "ad_done")
a(mr(25, 27), mr(24, 26))
a.L("ad_m")
a(cmpwi(24, 0)); a.j("ble", "ad_next_e")
a(addi(9, 31, 8), addi(10, 25, 8), li(11, 24), mtctr(11))
a.L("ad_c")
a(lbz(11, 0, 9), lbz(12, 0, 10))
a.lower(11); a.lower(12)
a(cmpw(11, 12)); a.j("bne", "ad_stem")
a(cmpwi(11, 0)); a.j("beq", "ad_match")
a(addi(9, 9, 1), addi(10, 10, 1)); a.j("bdnz", "ad_c")
a.j("b", "ad_match")
a.L("ad_stem")                                     # r11 entry char, r12 MODS.IMG char, r10 at that char
a(cmpwi(28, 0)); a.j("beq", "ad_next_m")
a(cmpwi(11, 0)); a.j("bne", "ad_next_m")
a(cmpwi(12, 0x2E)); a.j("bne", "ad_next_m")
for k, c in ((1, "d"), (2, "f"), (3, "f")):
    a(lbz(11, k, 10)); a.lower(11); a(cmpwi(11, ord(c))); a.j("bne", "ad_next_m")
a(lbz(11, 4, 10), cmpwi(11, 0)); a.j("bne", "ad_next_m")
a.L("ad_match")
a(lwz(11, 0, 25), lis(12, CUTS_FLAG >> 16), cmplw(11, 12)); a.j("bge", "ad_next_m")
a(add(11, 11, 29), stw(11, 0, 31), lhz(11, 4, 25), sth(11, 4, 31), li(11, 0), sth(11, 6, 31))
a.j("b", "ad_next_e")
a.L("ad_next_m")
a(addi(25, 25, 32), addi(24, 24, -1)); a.j("b", "ad_m")
a.L("ad_next_e")
a(addi(31, 31, 32), addi(30, 30, -1)); a.j("b", "ad_e")
a.L("ad_done")
for k, r in enumerate(SAVE_A):
    a(ld(r, 176 + 8 * k, 1))
a(addi(1, 1, FRAME), BLR)

# ---- 1. init (r3, r4 = MInfo Load's arguments)
S1 = [28, 29, 30, 31]
a.L("init")
prologue(S1)
a.j("bl", MINFO_LOAD)
a.addr(3, NAME_VA); a.addr(4, RB); a.j("bl", OPENF)
a(mr(31, 3), cmpwi(31, 0)); a.j("beq", "in_out")
a(clrldi32(3, 31), addi(4, 1, 112), li(5, 8)); a.j("bl", RAW_READ)
a(cmpwi(3, 0)); a.j("bne", "in_close")
a(lwz(3, 112, 1), lis(4, 0x5645), ori(4, 4, 0x5232), cmpw(3, 4)); a.j("bne", "in_close")
a(addi(3, 1, 116), lwbrx(30, 0, 3), cmpwi(30, 0)); a.j("ble", "in_close")
a(rlwinm(0, 30, 16, 16, 31, 1)); a.j("bne", "in_close")           # at most 65535 entries
a(slwi(3, 30, 5)); a.j("bl", MALLOC)
a(mr(29, 3), cmpwi(29, 0)); a.j("beq", "in_close")
a(clrldi32(3, 31), mr(4, 29), slwi(5, 30, 5)); a.j("bl", RAW_READ)
a(cmpwi(3, 0)); a.j("bne", "in_free")
a(mr(5, 29), mtctr(30))
a.L("in_swap")
a(lwbrx(6, 0, 5), stw(6, 0, 5), addi(7, 5, 4), lhbrx(6, 0, 7), sth(6, 4, 5), addi(7, 5, 6), lhbrx(6, 0, 7),
  sth(6, 6, 5), addi(5, 5, 32))
a.j("bdnz", "in_swap")
a.addr(3, NAME_VA); a(li(4, 0)); a.j("bl", ADDIMG)
a(li(3, 0)); a.j("bl", "find_slot")
a(mr(28, 3), cmpwi(28, 0)); a.j("beq", "in_free")
a(lwz(3, 0x2C, 28), cmpwi(3, 0)); a.j("beq", "in_free")
a(stw(29, 0x20, 28), stw(30, 0x24, 28)); a.j("b", "in_close")
a.L("in_free")
a(mr(3, 29)); a.j("bl", FREE)
a.L("in_close")
a(mr(3, 31)); a.j("bl", CLOSEF)
a.L("in_out")
epilogue(S1)

# ---- 2. prepass (r3 = file; the caller's r29 = entries, r30 = image, 0x80(caller r1) = count)
a.L("prepass")
prologue([])
a(ld(11, 0, 1), lwz(12, 0x80, 11), stw(12, 112, 1))
a.j("bl", CLOSEF)
a(li(3, 1)); a.j("bl", "find_slot")
a(cmpwi(3, 0)); a.j("beq", "pp_out")
a(cmpw(4, 30)); a.j("beq", "pp_out")
a(mr(6, 3), lwz(5, 0x2C, 6), mulli(4, 30, 0x30)); a.addr(7, LSN)
a(lwzx(4, 7, 4), subf(5, 4, 5))                    # lsn(MODS) - lsn(this image)
a(mr(3, 29), lwz(4, 112, 1), li(7, 0)); a.j("bl", "apply_dir")
a.L("pp_out")
epilogue([])

# ---- 3. post (r3, r4 = MInfo SaveAndFree's arguments)
S3 = [30, 31]
a.L("post")
prologue(S3)
a.j("bl", MINFO_SAVE)
a(li(3, 1)); a.j("bl", "find_slot")
a(cmpwi(3, 0)); a.j("beq", "po_out")
a(mr(31, 3), mr(30, 4))
a(lis(3, (EXTRA + 0x8000) >> 16), lwz(3, ((EXTRA & 0xFFFF) ^ 0x8000) - 0x8000, 3), cmpwi(3, 0)); a.j("beq", "po_buf")
a(mr(6, 31), lwz(4, 8, 3), lwz(3, 0, 3), slwi(5, 30, 24), li(7, 1)); a.j("bl", "apply_dir")
a.L("po_buf")
BH, BL = (BUFMAX + 0x8000) >> 16, ((BUFMAX & 0xFFFF) ^ 0x8000) - 0x8000
a(lwz(3, 0x20, 31), lwz(4, 0x24, 31), lis(5, BH))
a.L("po_b")
a(cmpwi(4, 0)); a.j("ble", "po_chain")
a(lhz(6, 4, 3), lwz(7, BL, 5), cmpw(6, 7)); a.j("ble", "po_b2")
a(stw(6, BL, 5))
a.L("po_b2")
a(addi(3, 3, 32), addi(4, 4, -1)); a.j("b", "po_b")
a.L("po_chain")                                    # keep a next-on-cd link only if the next file follows on
a.addr(3, INFO); a.addr(6, LSN); a(mr(11, 3), li(7, NINFO), mtctr(7))
a.L("po_c")
a(lha(7, 4, 3), cmpwi(7, 0)); a.j("blt", "po_cn")
a(lbz(8, 7, 3), mulli(8, 8, 0x30), lwzx(8, 6, 8), lwz(9, 8, 3), add(8, 8, 9), lwz(9, 0xC, 3), add(8, 8, 9))
a(mulli(9, 7, 20), add(9, 11, 9), lwz(10, 0xC, 9), cmpwi(10, 0)); a.j("beq", "po_cut")
a(lbz(10, 7, 9), mulli(10, 10, 0x30), lwzx(10, 6, 10), lwz(12, 8, 9), add(10, 10, 12), cmpw(8, 10)); a.j("beq", "po_cn")
a.L("po_cut")
a(li(7, -1), sth(7, 4, 3))
a.L("po_cn")
a(addi(3, 3, 20)); a.j("bdnz", "po_c")
a.L("po_out")
epilogue(S3)

# ---- 4/5. ReadDirFile wrappers (r3 = directory, r4 = file name)
S4 = [30, 31]
a.L("rd_player")
a(li(11, 0)); a.j("b", "rd")
a.L("rd_cuts")
a(li(11, 1))
a.L("rd")
prologue(S4)
a(mr(31, 3), mr(30, 11))
a.j("bl", READDIR)
a(li(3, 1)); a.j("bl", "find_slot")
a(cmpwi(3, 0)); a.j("beq", "rd_out")
a(mr(6, 3), slwi(5, 4, 24), cmpwi(30, 0)); a.j("beq", "rd_go")
a(lis(5, CUTS_FLAG >> 16))
a.L("rd_go")
a(lwz(3, 0, 31), lwz(4, 8, 31), li(7, 0)); a.j("bl", "apply_dir")
a.L("rd_out")
epilogue(S4)

# ---- 4. RequestFile for the clothes: a top byte in posn is the image
a.L("reqfile")
a(rlwinm(11, 4, 8, 24, 31, 1)); a.j("beq", "rq_go")
a(mr(6, 11), rlwinm(4, 4, 0, 8, 31))
a.L("rq_go")
a.j("b", REQFILE)

# ---- 5. RwStreamSkip for the cutscene files: a negative offset is in MODS.IMG
a.L("skip")
a(cmpwi(4, 0)); a.j("bge", "sk_plain")
prologue(S4)
a(mr(31, 3), rlwinm(30, 4, 0, 1, 31))
a(li(3, 2), li(4, 1)); a.addr(5, NAME_VA); a.j("bl", RWOPEN)
a(cmpwi(3, 0)); a.j("beq", "sk_do")
a(lwz(4, 0xC, 31), lwz(5, 0xC, 3), stw(5, 0xC, 31), stw(4, 0xC, 3), li(4, 0)); a.j("bl", RWCLOSE)
a.L("sk_do")
a(mr(3, 31), mr(4, 30)); a.j("bl", RWSKIP)
epilogue(S4)
a.L("sk_plain")
a.j("b", RWSKIP)

# ---- 6. stream file name (0x199470, used when a model is loaded): strrchr(name, '\\') + 1. The game's own images are
# "TEXDB\\GTA3.IMG" etc.; ours is "mods/MODS.IMG" (no backslash), so strrchr gave NULL and the name pointer became 1:
# crash reading 0x1 at 0x610240 (RPCS3, 2026-12-16, the first time a MODS.IMG model was used). No backslash = the
# whole name (r31 = the copied name).
FNAME_AT, FNAME_RET = 0x199558, 0x19955C
a.L("fname")
a(cmpwi(3, 0)); a.j("beq", "fn_whole")
a(D(12, 3, 3, 1)); a.j("b", FNAME_RET)              # addic r3,r3,1 (original)
a.L("fn_whole")
a(mr(3, 31)); a.j("b", FNAME_RET)

blob = a.link()
cavelib.commit(d, at, blob)
assert get(FNAME_AT) == D(12, 3, 3, 1) and get(0x199550) == bl_word(0x199550, 0x64A710), "stream file name code moved"
put(FNAME_AT, 18 << 26 | ((L_fname := a.labels["fname"]) - FNAME_AT) & 0x03FFFFFC)
L = a.labels
for site in (H_INIT,):
    put(site, bl_word(site, L["init"]))
put(H_PRE, bl_word(H_PRE, L["prepass"]))
put(H_POST, bl_word(H_POST, L["post"]))
for site in H_RD_PLAYER:
    put(site, bl_word(site, L["rd_player"]))
for site in H_RD_CUTS:
    put(site, bl_word(site, L["rd_cuts"]))
for site in H_REQ:
    put(site, bl_word(site, L["reqfile"]))
for site in H_SKIP:
    put(site, bl_word(site, L["skip"]))
open(dst, "wb").write(d)
print("modsimg: %d bytes at %x; init %x prepass %x post %x rd_player %x rd_cuts %x reqfile %x skip %x" % (
    len(blob), at, L["init"], L["prepass"], L["post"], L["rd_player"], L["rd_cuts"], L["reqfile"], L["skip"]))
