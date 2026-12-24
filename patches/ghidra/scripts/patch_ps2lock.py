"""Lock-on like on the PS2, for the PS3 EBOOT (1.0.2 2026-12-24). Args: IN.ELF OUT.ELF (no options).

The PS3 version aims by the rules of the phone game. With the menu's "lock on" this puts back those of the PS2 v1.03
(SLUS-20946); "free aim" stays as it is. The PS2 code is in ps2lock/ps2lock.c.
 1. CTaskSimplePlayerOnFoot::ProcessPlayerWeapon 0x529898, hook 0x52b0d8 (PS2 0x464efc..0x4654c0): a target is looked for
    once, when aim goes down (PS3: in every frame, so it jumped to the next person by itself). None there: free aim. The
    right stick pushed more than 100 of 128, or a target that dies or gets out of reach: free aim. The buttons for
    the next target act when they go down, and also lock on from free aim.
 2. Who is taken (PS2 0x1a4260, 0x1a5520, 0x1a5420): the way CJ faces, or the left stick when it is pushed, 70 degrees each
    way and 45 seen from 3 m behind him; angle, distance and importance decide. PS3: what the camera sees. People in cars
    are left out, but not on motorbikes and bicycles (0x1a4090); in FindNextWeaponLockOnTarget 0x47014c too (0x470344).
 3. Fists and blades use the same rules: the phone's own search for the nearest person (0x471440) is skipped (0x52aff8),
    and they may lock on while CJ sprints (0x52b048). The phone also let them into the aiming part only when a target was
    there already (0x52b094..0x52b0b4) and left knife and katana out of GetEnterTargeting; now holding aim is enough, and
    letting go ends it at once (PS2 0x464ea8, 0x4656ec): hook 0x52b08c.
 4. CPlayerPed::ProcessControl 0x46d1c0: letting go of the fire button dropped the target (0x46e6ac, made for the touch
    screen). Not while aim is held.
The C code is PPC32 (clang); each game function it calls has a stub with a PPC64 frame."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2lock")
TOOLS = r"C:\msys64\ucrt64\bin"
AIM, NOP, BLR, MFLR, MTLR = 0x24, 0x60000000, 0x4E800020, 0x7C0802A6, 0x7C0803A6
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
li = lambda t, v: D(14, t, 0, v)
lis = lambda t, v: D(15, t, 0, v)
addi = lambda t, a, v: D(14, t, a, v)
lwz = lambda t, o, a: D(32, t, a, o)
lhz = lambda t, o, a: D(40, t, a, o)
std = lambda t, o, a: D(62, t, a, o)
stdu = lambda t, o, a: D(62, t, a, o | 1)
ld = lambda t, o, a: D(58, t, a, o)
mr = lambda t, a: 31 << 26 | a << 21 | t << 16 | a << 11 | 444 << 1
cmpwi = lambda a, v: D(11, 0, a, v)
hi = lambda v: v + 0x8000 >> 16
BR = {"b": 0x48000000, "bl": 0x48000001, "beq": 0x41820000, "bne": 0x40820000}

GAME = {"pressed_now": 0xDEB10, "pressed": 0xDEB94, "walk_lr": 0x34AE00, "walk_ud": 0x34AEF8, "coop_game": 0x1E8270, "kicking_when_down": 0x343758,
        "same_group": 0x456A30, "object_targettable": 0x3CD19C, "has_task": 0x521EE0, "sight_blocked": 0x468ED8,
        "must_be_broken": 0x46EF7C, "clear_target": 0x46AF94, "set_target": 0x435310, "next_target": 0x47014C,
        "find_tag": 0x46F428, "range_multiplier": 0x620610, "angle_xy": 0x342998, "angle_points": 0x3427A8,
        "limit_angle": 0x342920}
IS_FREE_AIM, IS_PRESSED, IS_RELEASED, MELEE_SEARCH = 0xFA620, 0xDEB94, 0x102220, 0x471440


def compiled():
    """ps2lock.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2lock_"), "ps2lock.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Os", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-c",
                    os.path.join(HERE, "ps2lock.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    checked(o)
    return o


def checked(o):
    """The code is made for 32 bits but runs in 64-bit mode, where rlwimi with a mask that wraps around also copies the
    low word into the high one. Some clang builds write "address + 0x10" that way: the pointer is broken and the game (and
    RPCS3) dies at its first use. Such output is refused; record it with another clang."""
    shoff, = struct.unpack_from(">I", o, 0x20)
    size, num = struct.unpack_from(">HH", o, 0x2E)
    for i in range(num):
        s = struct.unpack_from(">10I", o, shoff + i * size)
        if s[1] == 1 and s[2] & 4:                       # code
            for (w,) in struct.iter_unpack(">I", o[s[4]:s[4] + (s[5] & ~3)]):
                if w >> 26 == 20 and (w >> 6 & 31) > (w >> 1 & 31):
                    raise RuntimeError("this clang wrote a wrapping rlwimi (%08x), which breaks addresses in 64-bit mode" % w)


def link32(o, base, ext):
    """.text and .rodata* of an ELF32 PPC object placed at base, undefined names from ext: (bytes, {function: address})"""
    shoff, = struct.unpack_from(">I", o, 0x20)
    size, num, strndx = struct.unpack_from(">HHH", o, 0x2E)
    secs = [struct.unpack_from(">10I", o, shoff + i * size) for i in range(num)]
    name = lambda off, t: o[t[4] + off:o.index(b"\0", t[4] + off)].decode()
    place, out = {}, bytearray()
    for i, s in enumerate(secs):
        nm = name(s[0], secs[strndx])
        if nm == ".text" or nm.startswith(".rodata"):
            out += bytes(-(base + len(out)) % max(s[8], 4))
            place[i] = base + len(out)
            out += o[s[4]:s[4] + s[5]]
        assert not (nm.startswith((".data", ".bss", ".sdata", ".sbss", ".got", ".toc")) and s[5]), nm
    tab = [s for s in secs if s[1] == 2][0]
    syms = [struct.unpack_from(">IIIBBH", o, tab[4] + k) for k in range(0, tab[5], 16)]
    for s in secs:
        for k in range(0, s[5] if s[1] == 4 and s[7] in place else 0, 12):
            off, info, more = struct.unpack_from(">IIi", o, s[4] + k)
            sy, kind = syms[info >> 8], info & 255
            to = (place[sy[5]] + sy[1] if sy[5] else ext[name(sy[0], secs[tab[6]])]) + more
            p = place[s[7]] + off
            if kind == 10:
                w, = struct.unpack_from(">I", out, p - base)
                struct.pack_into(">I", out, p - base, w & 0xFC000003 | (to - p) & 0x3FFFFFC)
            else:
                struct.pack_into(">H", out, p - base, {4: to, 5: to >> 16, 6: (to + 0x8000) >> 16}[kind] & 0xFFFF)
    return bytes(out), {name(sy[0], secs[tab[6]]): place[sy[5]] + sy[1] for sy in syms if sy[3] & 15 == 2}


def asm(base, items):
    """items: words, "label:" strings or (branch, target) with a label or an address."""
    lab, va, out = {}, base, []
    for it in items:
        if isinstance(it, str):
            lab[it[:-1]] = va
        else:
            va += 4
    va = base
    for it in items:
        if isinstance(it, str):
            continue
        if isinstance(it, tuple):
            to = lab[it[1]] if isinstance(it[1], str) else it[1]
            off, op = to - va, BR[it[0]]
            assert abs(off) < (0x2000000 if op >> 26 == 18 else 0x8000)
            it = op | off & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC)
        out.append(it)
        va += 4
    return struct.pack(">%dI" % len(out), *out), lab


# a game function called from the C code: same registers (none of them mixes numbers and floats)
def stub(name, to, *before):
    return [name + ":", *before, lis(12, hi(to)), addi(12, 12, to), ("b", "call")]


CALL = ["call:", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), 0x7D8903A6, 0x4E800421, NOP, ld(0, 0x80, 1), MTLR, addi(1, 1, 0x90), BLR]


STUBS = CALL + [w for n, a in GAME.items() for w in stub(n, a)]

F, SAVE = 0x160, 0x80                                    # the C code is PPC32: it keeps only the low halves of r14..r31
ENTER = [stdu(1, -F, 1), MFLR, std(0, F + 0x10, 1)] + [std(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
LEAVE = [ld(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)] + [ld(0, F + 0x10, 1), MTLR, addi(1, 1, F)]


def glue(c):
    return [
        # r23 CJ, r24 the task, r30 the weapon's data, r31 the pad; r28 the target is a person
        "lock:", ("bl", IS_FREE_AIM), NOP, cmpwi(3, 0), ("bne", "stock"),
        *ENTER, mr(3, 23), mr(4, 31), mr(5, 30), mr(6, 24), ("bl", c["lock_on"]), *LEAVE, ("b", 0x52B52C),
        "stock:", cmpwi(28, 0), ("b", 0x52B0DC),
        "skip:", *ENTER, ("bl", c["skip_ped"]), *LEAVE, BLR,
        # r3 CJ
        "melee:", stdu(1, -0x90, 1), MFLR, std(0, 0xA0, 1), std(3, 0x70, 1), ("bl", IS_FREE_AIM), NOP, cmpwi(3, 0),
        ("beq", "out"), ld(3, 0x70, 1), ("bl", MELEE_SEARCH), NOP, "out:", ld(0, 0xA0, 1), MTLR, addi(1, 1, 0x90), BLR,
        "sprint:", ("bne", "aim"), lwz(3, 0, 30), cmpwi(3, 0), ("beq", "aim"), ("b", 0x52B73C), "aim:", ("b", 0x52B04C),
        # r27 the camera; fists and blades: aim held -> the aiming part, else -> the part that ends it
        "blades:", lwz(3, 0, 30), cmpwi(3, 0), ("bne", "guns"), ("bl", IS_FREE_AIM), NOP, cmpwi(3, 0), ("bne", "guns"),
        lhz(3, 0x110, 31), cmpwi(3, 0), ("bne", "ends"), li(3, AIM), li(4, 0), ("bl", IS_PRESSED), NOP, cmpwi(3, 0),
        ("beq", "ends"), ("b", 0x52B0CC), "ends:", ("b", 0x52B73C), "guns:", mr(3, 27), ("b", 0x52B090),
        "released:", stdu(1, -0x90, 1), MFLR, std(0, 0xA0, 1), li(3, AIM), li(4, 0), ("bl", IS_PRESSED), NOP, cmpwi(3, 0),
        li(3, 0), ("bne", "out"), li(3, 1), li(4, 0), li(5, -1), ("bl", IS_RELEASED), NOP, ("b", "out")]


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    stubs, at = asm(base, STUBS)
    blob, c = link32(compiled(), base + len(stubs), at)
    blob = stubs + blob
    blob += bytes(-len(blob) % 4)
    code, lab = asm(base + len(blob), glue(c))
    cavelib.commit(d, base, blob + code)
    for va, old, kind, name in ((0x52B0D8, 0x2C1C0000, "b", "lock"),
                                (0x52AFF8, BR["bl"] | (MELEE_SEARCH - 0x52AFF8) & 0x3FFFFFC, "bl", "melee"),
                                (0x52B08C, 0x63630000 | 27 << 21, "b", "blades"), (0x52B048, BR["beq"] | 0x52B73C - 0x52B048, "b", "sprint"),
                                (0x470344, BR["bl"] | (0x456A30 - 0x470344) & 0x3FFFFFC, "bl", "skip"),
                                (0x46E6AC, BR["bl"] | (IS_RELEASED - 0x46E6AC) & 0x3FFFFFC, "bl", "released")):
        off = cavelib.fileoff(d, va)
        have, = struct.unpack_from(">I", d, off)
        assert have == old, "%x: %08x, expected %08x" % (va, have, old)
        struct.pack_into(">I", d, off, BR[kind] | (lab[name] - va) & 0x3FFFFFC)
    open(dst, "wb").write(d)
    print("ps2lock: lock-on targets are chosen, kept, changed and lost as on the PS2 (%#x..%#x)" % (base, base + len(blob + code)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
