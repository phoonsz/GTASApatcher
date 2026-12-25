"""The PS2's script menus: clothes, barber, tattoos, weapons, food, garage, gym, and the casino's wager window.
Args: IN.ELF OUT.ELF.

PS2 (SLUS-20946) CMenuSystem: black windows with the title on the edge, columns with names, prices on the right, the line of the
cursor light blue, what CJ has on grey, what he bought before green; the box of the thing that is tried on and "Purchased".
PS3: the mobile game's list with pictures (CWidgetListShop) and a column of cells for the wager; the two boxes are gone.
ps2menus/ps2menus.c is the PS2's code; notes in ghidra/PS2HUD.md.
 1. CWidgetListShop::Draw 0x1104d0 and Update 0x1116d0 go to ours. The scripts keep making the list and reading its cursor.
 2. The two boxes: before the last widgets are drawn (call of CTouchInterface::DrawAll at 0x3a3a50).
 3. CWidgetWager::Draw 0x125978 goes to ours.
 4. So do the other widgets with a screen of their own (DRAWS): race, results, horses, pool, roulette, schools, scores, car colours;
    the dance's ring and the "saving" box draw nothing.
 5. The scripts' own drawing (texts, windows, pictures: 0x3a2b78, 0x3a39e4, 0x3a0bd8, 0x21c874, 0x234374, 0x2346ac, 0x3a0b40) has the PS2's
    colours and sizes, and black sides where a script covers the PS2's whole 4:3 picture.
 6. The pad's buttons inside texts (~x~, ~t~, ~<~ ...: 0x5d4e98, width 0x5d5cd0), which the PS3's font leaves out.
 7. "~widget_...~" inside a text no longer turns the rest white (0x5d440c).
 8. IS_BUTTON_PRESSED (0x21b54c, 0x21b5b8): button 64 + n is the game's action n on whatever button the player has it; 46 and 47
    are L2 and R2, which are axes on the PS3 (0x16a10).
 9. GET_POSITION_OF_ANALOGUE_STICKS (0x494; 0x24de20): the right stick reaches the script while the player is held still, as on the PS2
    (0x3322f8). Without it nobody can strike the ball in the pool game.
The C code is PPC32 (clang), linked as in patch_ps2hud.py."""
import os, shutil, struct, subprocess, sys, tempfile
import cavelib
import patch_ps2hud as hud

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2menus")
GAME = {n: hud.GAME[n] for n in ("font_flush", "font_back", "font_centre", "font_rjwrap", "font_orient", "font_prop", "font_style",
                                 "font_edge", "font_dropcolour", "font_colour", "font_wrap", "font_shadow", "font_justify",
                                 "gamma_set", "render_state", "draw_rect", "draw_sprite", "sound", "font_width", "text_")}
GAME.update(widget_enable=0x103BB0, widget_update=0x104BE8, widget_alpha=0x103DD0,
            pressed=0xDEB10, held=0xDEB94, pad_state=0x249EE4, pad_axis=0x16A10, stick_down=0xDEDA8, stick_up=0xDEE2C, script_lines=0x3A0AE0,
            script_boxes=0x21C708, draw_part=0x601AE4, db_texture=0x81EF0)
STUBS = [w for n, a in GAME.items() for w in hud.stub(n, a)] + hud.stub("font_print", 0x5D66F0, [hud.mr(5, 3)])

# the Draw functions of the PS3's other screens, and ours
DRAWS = {"info_draw": (0x10D890, 0xF821FE01), "horses_draw": (0x10C6B0, 0xF821F931), "pool_draw": (0x115570, 0xF821FEB1),
         "results_draw": (0x116188, 0xF821FB91), "race_draw": (0x116DE8, 0xF821FDD1), "spin_draw": (0x121B90, 0xF821FC51),
         "grid_draw": (0x3A7038, 0xF821FED1)}


def compiled():
    """ps2menus.c as an object file (SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2menus_"), "ps2menus.o")
    env = dict(os.environ, PATH=hud.TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(hud.TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-Oz", "-fno-inline-functions", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=off", "-fno-pic",
                    "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize", "-c",
                    os.path.join(HERE, "ps2menus.c"), "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    hud.checked(o)
    return o


FMR = lambda d, b: 0xFC000090 | d << 21 | b << 11


def glue(c):
    out = []
    for n in ("shop_draw", "shop_update", "wager_draw", *DRAWS):
        out += ["g_%s:" % n, *hud.ENTER, ("bl", c[n]), *hud.LEAVE, hud.BLR]
    out += ["g_script_draw:", *hud.ENTER, ("bl", c["script_draw"]), *hud.LEAVE, hud.BLR,
            "g_script_scale:", *hud.ENTER, hud.mr(4, 28), hud.mr(3, 4), ("bl", c["script_scale"]), *hud.LEAVE, hud.BLR,
            "g_script_window:", *hud.ENTER, hud.mr(3, 4), hud.mr(4, 5), ("bl", c["script_window"]), *hud.LEAVE, hud.BLR,
            "g_script_pad:", *hud.ENTER, ("bl", c["script_pad"]), *hud.LEAVE, hud.BLR,
            "g_script_stick:", *hud.ENTER, ("bl", c["script_stick"]), *hud.LEAVE, hud.BLR,
            "g_script_width:", *hud.ENTER, ("bl", c["script_width"]), *hud.LEAVE, hud.BLR,
            "g_script_pictures:", *hud.ENTER, ("bl", c["script_pictures"]), *hud.LEAVE, hud.BLR,
            # in the loop over the letters (0x5D4880): r3 = the button, f31, f30 = the place
            "g_button:", *hud.ENTER, FMR(1, 31), FMR(2, 30), ("bl", c["font_button"]), *hud.LEAVE, FMR(31, 1),
            0xA075002C, ("b", 0x5D4E9C),                                    # lhz r3, 0x2c(r21): what the branch replaced
            # in the width of a text (0x5D5A28): r3 = the letter after "~"; f31 the width, r25 + 8 the height of the letters
            # "~w~" makes a text white; so did the PS3's "~widget_...~" (0x5D440C; r29 = the letter, r5 as the test there wants it)
            "g_white:", 0xA07D0002, 0x2C03007E, ("bne", "w_name"), 0x2C050000, ("b", 0x5D4410), "w_name:", ("b", 0x5D47DC),
            "g_button_width:", 0x2C03006D, ("beq", "w_widget"), 0x60640020]   # ori r4, r3, 0x20: small letters
    for wide, keys in ((34, "kjv"), (22, "ac"), (17, "xoqtud<>")):          # as the PS2 (0x2a78a0)
        for k in keys:
            out += [0x2C040000 | ord(k), ("beq", "w_%d" % wide)]
    out += [("b", 0x5D5CE4)]
    for wide in (34, 22, 17):
        n, = struct.unpack(">I", struct.pack(">f", wide))
        out += ["w_%d:" % wide, 0x3C800000 | n >> 16, ("b", "w_button")]     # lis r4, the number's upper half
    out += ["w_button:", 0x9081FFF8, 0xC001FFF8, 0xC0390008,                # f0 = the number; lfs f1, 8(r25)
            hud.addi(29, 0, 1), 0xEFE1F83A, ("b", 0x5D5CE4),                 # fmadds f31, f1, f0, f31
            "w_widget:", ("b", 0x5D5CD8)]
    # DrawAll gets its argument (r3 = 1) and returns to the caller
    return out + ["g_boxes:", *hud.ENTER, ("bl", c["boxes"]), *hud.LEAVE, hud.addi(3, 0, 1), ("b", 0x100318)]


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d)
    stubs, at = hud.asm(base, STUBS)
    blob, c = hud.link32(compiled(), base + len(stubs), at)
    blob += bytes(-len(blob) % 4)
    code, lab = hud.asm(base + len(stubs) + len(blob), glue(c))
    blob = stubs + blob + code
    cavelib.commit(d, base, blob)

    def word(va, old, new):
        off = cavelib.fileoff(d, va)
        assert struct.unpack_from(">I", d, off)[0] == old, "%#x %08x" % (va, struct.unpack_from(">I", d, off)[0])
        struct.pack_into(">I", d, off, new)

    def put(va, old, kind, to):
        word(va, old, hud.BR[kind] | (to - va) & 0x3FFFFFC)
    put(0x1104D0, 0xF821F9C1, "b", lab["g_shop_draw"])
    put(0x1116D0, 0xF821FF81, "b", lab["g_shop_update"])
    put(0x125978, 0xF821F731, "b", lab["g_wager_draw"])
    for n, (va, old) in DRAWS.items():
        put(va, old, "b", lab["g_" + n])
    word(0x11C848, 0xF821FF51, 0x4E800020)          # the dance's ring (the script's own bar draws it)
    word(0x121F28, 0xF821FF21, 0x4E800020)          # "saving": the PS2 has its menu for that
    word(0x10DCE4, 0xEC2100B2, 0x60000000)          # info frame: a time stays in thousandths
    put(0x3A3A50, 0x4BD5C8C9, "bl", lab["g_boxes"])
    call = lambda va, to: hud.BR["bl"] | (to - va) & 0x3FFFFFC
    for va, to, n in ((0x3A2B78, 0x3A0AE0, "draw"), (0x3A39E4, 0x3A0AE0, "draw"), (0x3A0BD8, 0x5D6A60, "scale"),
                      (0x21B54C, 0x249EE4, "pad"), (0x21B5B8, 0x249EE4, "pad"), (0x21C874, 0x392EE0, "window"), (0x234374, 0x5D5A28, "width"),
                      (0x2346AC, 0x5D5A28, "width"), (0x24DE20, 0x34E790, "stick")):
        put(va, call(va, to), "bl", lab["g_script_" + n])
    put(0x3A0B40, call(0x3A0B40, 0x21C708), "bl", lab["g_script_pictures"])
    put(0x5D4E98, 0xA075002C, "b", lab["g_button"])
    put(0x5D440C, 0x2C050000, "b", lab["g_white"])
    put(0x5D5CD0, 0x2C03006D, "b", lab["g_button_width"])
    open(dst, "wb").write(d)
    print("ps2menus: %d bytes at %#x" % (len(blob), base))
    if "-v" in sys.argv:
        print({k: hex(v) for k, v in dict(at, **c, **lab).items()})


if __name__ == "__main__":
    main(*sys.argv[1:3])
