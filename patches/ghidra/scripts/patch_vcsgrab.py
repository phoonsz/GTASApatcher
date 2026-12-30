"""The grab of GTA Vice City Stories (2026-12-29). Args: IN.ELF OUT.ELF [GAME.DTZ]. NOT as on the PS2 San Andreas: optional.

With bare hands or brass knuckles and a target (lock-on), Cross grabs the ped in front (1.6 m, melee.dat's range), from behind by the neck.
While held: light attack = quick punches in turn (15), heavy attack = the blow that throws him down (32), Cross = shove (10), stick = turn and walk with him;
from behind (the stick turns the two): light attack = two punches (15 each), heavy attack = knee (20), Cross = breaks his neck. Vice City Stories (SLUS_215.90): the states of
GAME.DTZ, 0x123ba8 (run), 0x1d6800 (the held one's place), 0x1237a0 (walk), 0x32a288 (buttons: Triangle grabs there). The numbers are in vcsgrab.c.
Cross without a target runs as ever. With a target it is the stock game's block: it still is, when nobody can be grabbed.
The buttons are read from the button table (actions 1, 2, 0x62), whose heavy attack is Triangle only with patch_controls.py: that patch is needed.
The hook: 0x529f1c in CTaskSimplePlayerOnFoot::ProcessPlayerWeapon (0x529898), after the attack buttons were read (r23 player, r28 target,
r29 weapon, r31 pad). A grab ends the function (0x52bd38). The rest are two tasks (tables of functions like the game's) that live in the
game's task pool: no memory of our own. The animations are those of vcs_grab.py in ped.ifp; without them nothing is grabbed.
With GAME.DTZ (SA_Patcher gives it) the script first looks whether they are in it."""
import os, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib, vcs_grab
import patch_ps2tabs as tabs
from patch_ps2tabs import TOC, NOP, BLR, BR, MFLR, MTLR, ENTER, LEAVE, addi, asm, cmpwi, ld, li, link32, lwz, mr, std, stdu, stub

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vcsgrab")
GAME = {"anim_block": 0x2B2CD8, "anim_get": 0x2B59D8, "blend": 0x2B55A0, "blend_id": 0x2B5230, "assoc_of": 0x2B75D4, "assoc_id": 0x2B7588,
        "anim_time": 0x2AC140, "task_new": 0x4868A4, "set_task": 0x521B58, "set_second": 0x522134, "active_task": 0x521D84, "sub_task": 0x522324,
        "find_task": 0x521EE0, "ref_add": 0x369C84, "ref_del": 0x369FB4, "ped_state": 0x436D2C, "bone": 0x432654, "to_frame": 0x335498,
        "frame_done": 0x3354DC, "calc_new": 0x280BE8, "calc_del": 0x280C18, "calc_do": 0x281838, "hurt_new": 0x280DC4, "hurt_del": 0x280D64,
        "hurt_affects": 0x281FC8, "event_add": 0x27AD14, "crime": 0x3315B0, "sound": 0x2C6680, "say": 0x445CE0, "ped_pad": 0x4695CC,
        "stick_x": 0x34AE00, "stick_y": 0x34AEF8, "held": 0xDEB94, "tapped": 0xDEB10, "clear_target": 0x46AF94, "is_player": 0x430018, "atan2_": 0x62BFA4}
STUBS = [w for n, a in GAME.items() for w in stub(n, a)] + [
    *stub("line_clear", 0x382EF0, [li(11, 0), std(11, 0x70, 1)]),                  # the ninth argument: not for the camera
    # vcall(r3 object, r4, r5, r6, r7 offset in its table of functions)
    "vcall:", stdu(1, -0x90, 1), MFLR, std(0, 0x80, 1), std(2, 0x28, 1), lwz(11, 0, 3), 0x7D6B382E, lwz(0, 0, 11), 0x7C0903A6, lwz(2, 4, 11),
    0x4E800421, ld(2, 0x28, 1), ld(0, 0x80, 1), MTLR, addi(1, 1, 0x90), BLR]
METHODS = ("dtor", "del", "copy", "none", "one", "type", "nothing", "abort", "nothing", "run", "none")


def compiled():
    """vcsgrab.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="vcsgrab_"), "vcsgrab.o")
    env = dict(os.environ, PATH=tabs.TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(tabs.TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Os", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-Wall", "-Werror", "-c",
                    os.path.join(HERE, "vcsgrab.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    tabs.checked(o)
    return o


def glue(c):
    g = ["hook:", mr(27, 3), cmpwi(28, 0), ("beq", "on"), *ENTER, mr(3, 23), mr(4, 28), mr(5, 29), mr(6, 31), ("bl", c["try_grab"]), cmpwi(3, 0),
         *LEAVE, ("bne", "end"), "on:", ("b", 0x529F20), "end:", ("b", 0x52BD38),
         "none:", li(3, 0), BLR, "one:", li(3, 1), BLR, "type:", li(3, 401), BLR, "nothing:", BLR]
    for who in ("player", "victim"):
        for what in ("run", "abort", "copy"):
            g += ["%s_%s:" % (who, what), *ENTER, ("bl", c["%s_%s" % (who, what)]), *LEAVE, BLR]
        for what, more in (("dtor", []), ("del", [ld(3, 0x70, 1), ("bl", 0x486810), NOP])):
            g += ["%s_%s:" % (who, what), *ENTER, std(3, 0x70, 1), ("bl", c[who + "_gone"]), ld(3, 0x70, 1), ("bl", 0x486A58), NOP, *more, *LEAVE, BLR]
    return g


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    names = [who + "_" + m if m in ("dtor", "del", "copy", "abort", "run") else m for who in ("player", "victim") for m in METHODS]
    kinds = sorted(set(names))
    desc = {n: base + 8 * i for i, n in enumerate(kinds)}
    tables = base + 8 * len(kinds)
    start = tables + 4 * len(names)
    stubs, at = asm(start, STUBS)
    blob, c = link32(compiled(), start + len(stubs), dict(at, vt_player=tables, vt_victim=tables + 4 * len(METHODS)))
    blob += bytes(-len(blob) % 4)
    code, lab = asm(start + len(stubs) + len(blob), glue(c))
    blob = b"".join(struct.pack(">2I", lab[n], TOC) for n in kinds) + struct.pack(">%dI" % len(names), *(desc[n] for n in names)) + stubs + blob + code
    cavelib.commit(d, base, blob)
    off = cavelib.fileoff(d, 0x529F1C)
    word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
    assert word(0x529F1C) == 0x607B0000 and word(0x529F20) == cmpwi(27, 0), "ProcessPlayerWeapon differs"
    struct.pack_into(">I", d, off, BR["b"] | (lab["hook"] - 0x529F1C) & 0x3FFFFFC)
    open(dst, "wb").write(d)
    print("vcsgrab: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **{"g_" + k: v for k, v in lab.items()}).items()})


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] != "-v":
        vcs_grab.check(sys.argv[3])
    main(*sys.argv[1:3])
