"""How long each help box stays, as in the PS2's scripts, for the PS3's scripts (patch ps2hud).

usage: help_scripts.py PS3_SCRIPTPS3.IMG OUT.IMG PS3_MAINPS3.SCM OUT.SCM

A script shows a help box with one of two commands: PRINT_HELP (it goes by itself after 3 seconds and one more for each line) and
PRINT_HELP_FOREVER (it stays until the script takes it away with CLEAR_HELP or shows another one). The mobile version's own HUD
let every box go after 9 seconds, whatever the command was; so its makers wrote "forever" (PRINT_HELP_FOREVER_CONDITIONAL_*) at
222 places where the PS2's script has the plain command, and nothing takes those boxes away. patch_ps2hud.py obeys the
command, as the PS2 does: these boxes stayed for minutes, or for good.
Here every place gets the command that the PS2's script has at the same place (the scripts of both games compared command by command):
    T   goes by itself: FOREVER_CONDITIONAL_HID 0xA79 -> CONDITIONAL_HID 0xA83, _JOYPAD 0xA7C -> 0xA86, 0xA6D -> 0xA81, 0x512 -> 0x3E5
    F   stays: the other way round, and without the PS3's "until the player did it" value
    X   a box that only the PS3 has, shown over the PS2's one in the same picture: becomes the one for touch screens (never shown)
Boxes that only the PS3 has go by themselves. The commands keep their size, so nothing moves.
CLEARS: places where the PS2 takes a box away and the PS3's script has lost the command. The mission goes to the end of the file
(as ps2missions.py does) with a small tail; the place jumps there: CLEAR_HELP, the commands that were there, and back.
SUBTITLES: places where the PS2 shows no box but a subtitle that goes by itself: mission 56 (one second, again and again while the
player stands there), the passenger train (20 s) and what the trainers say in the fights of the three gyms (4 s).
HOSPITAL: the first time CJ comes out of a hospital the PS2 shows three texts, 8 s each, and takes the box away. The PS3 shows two,
3 s each, and never takes the second one away. Both hospitals of the start get the PS2's order: they share one copy of it, in the
place of the second one's, because the main script has no room to grow.
Mission 98, HEI2HID: the PS2 takes this box away in the next picture (its CLEAR_HELP is gone on the PS3): here it goes by itself.
A script that ps2missions.py or another step has put in place of the PS3's has the PS2's commands already and is left alone."""
import re, struct, sys

u = struct.unpack_from
FOREVER = {0xA6D: 0xA81, 0xA79: 0xA83, 0xA7C: 0xA86, 0x512: 0x3E5}
TIMED = {b: a for a, b in FOREVER.items()}
TOUCH = 0xA78
EDITS = {
    "basketb": """4991:BBHID2:T 5100:BBHID3:T""",
    "camera": """2284:CAMHID1:T""",
    "carmod1": """14312:NITRHID:T""",
    "crane1": """1473:CR_3X:T""",
    "crane2": """574:CR_6X:T""",
    "dealer": """3041:TALK_1X:T""",
    "gf_date": """24418:GF_HID:T 24487:GFHID21:T""",
    "gymtread": """1731:GYM1_42:T 1800:GYM1_46:T 1882:GYM143X:T""",
    "m002": """9611:HLP_JOY:T 10314:HELP21X:T""",
    "m003": """3471:DUALHID:T""",
    "m004": """4349:NONEHID:T""",
    "m005": """983:SHTRHID:T""",
    "m006": """2584:GRAVHID:T""",
    "m007": """3926:XSELEC2:T""",
    "m008": """55485:PL_HID:T""",
    "m009": """10799:WAGRHID:T""",
    "m010": """1364:ZER2HID:T""",
    "m011": """8827:INTRHID:T 8898:INTRO2D:T""",
    "m012": """6808:FUDHLP3:T""",
    "m013": """4956:SWE1_D:F 5211:SWE1_D:F 5542:SWE1_D:F 6832:SWE1_D:T 9610:SWE1_I:T 10708:JMPHID:T 10839:JMPHID:T 10933:JMPHID:T
11090:JMPHID2:T""",
    "m014": """2430:CALLHID:T 3817:CALLHID:T 4356:MELHLPX:T 8361:MELHLPX:T 13036:MELHLPX:T""",
    "m016": """4344:HODHID:F 4699:HODHID:F 9207:HO2FCLS:F 11382:HO2FCLS:F 17837:HELP53:T""",
    "m017": """11443:SWE4_13:T 11679:SWE4_15:T""",
    "m018": """4333:SW5HID:T""",
    "m019": """16622:S641HID:T""",
    "m020": """8851:TWARHID:T 9640:TWARHID:F 19531:T661HID:T 19602:T662:T 30093:TWAR801:T""",
    "m022": """2338:MOLOTOV:T 8224:FIRE_EX:T""",
    "m023": """11225:CSH3_10:T 11413:CSH3_52:T""",
    "m024": """12842:RYD1_92:F 12953:RYD_HID:F 13146:RYD1_94:F 13465:RYD1_95:F 26755:RYD1_30:F""",
    "m026": """15247:RY2_68X:T 15267:RY2_71:T 22427:RY2_72X:T""",
    "m030": """19006:DGS1_HD:T""",
    "m031": """3245:TALK_1X:T 4475:TALK_1X:T 4801:TALK_1X:T""",
    "m032": """2220:STP2HID:T 2308:STPHID2:T""",
    "m033": """13837:STPHID3:T 13965:STP3HID:T""",
    "m037": """39610:LAF1HID:T""",
    "m039": """3845:BCR1HID:T""",
    "m043": """5945:CAT3_12:T""",
    "m044": """9255:CAT4HID:T 9486:CATHID2:T""",
    "m047": """9152:SYN323X:T 9222:SYN322X:T""",
    "m049": """20344:GAR123X:T""",
    "m065": """5671:DRV3_3X:T 5731:DRV3_3X:T""",
    "m068": """12979:STE203X:T""",
    "m069": """14670:ST4H09X:T""",
    "m071": """3011:DS1_60X:T 4274:DS1_88X:T 5997:DSTART:T 6160:DSTART:T 7422:DSTART:T 7585:DSTART:T 9062:DSTART:T 9225:DSTART:T
11092:DSTART:T 11255:DSTART:T 12770:DSTART:T 12933:DSTART:T 14332:DSTART:T 14495:DSTART:T 16284:DSTART:T
16447:DSTART:T 17887:DSREVE:T 17898:DS1_28:T 18032:DSREVE:T 19402:DSTART:T 19565:DSTART:T 21152:DSTART:T
21178:DS1_33:T 21351:DSTART:T 21377:DS1_33:T 23867:DSTART:T 24055:DSTART:T""",
    "m073": """3352:ZERHID1:T 5403:ZER2HID:T 6724:ZERHID1:T 7740:ZER2HID:T""",
    "m074": """10176:Z4_H13X:T 10341:Z4_H13X:T 10473:Z4_H13X:T 10551:Z4_H14X:T 10793:Z4_H17:T 10827:Z4_H18:T 10874:Z4HID1:T
10921:Z4HID2:T 10955:Z4_H21:T""",
    "m080": """11903:DESHID2:T""",
    "m081": """13558:DST8HID:T 27065:DST8_27:T 27217:DST8_27:T""",
    "m083": """3561:DES5FIX:T 4205:DES5HID:T 4375:DES5HID:T 4439:DES5_1P:T 4573:DES5_1R:T 5075:DES5_1K:T 5158:DES5_1H:T
6211:DES5_2B:T 6329:DES5_2I:T 6471:DES5_2M:T 7354:DES5HID:T 7524:DES5HID:T 8037:DES5_DE:T 8083:DES5_BE:T
9019:DES5HID:T 9189:DES5HID:T 10964:DES5_7A:T 11147:DES5_7A:T 11351:DES5_7C:T 11403:DES5_7D:T 11570:DES5_7M:T
11609:DES5_7G:T 11648:DES5_7H:T 11687:DES5_7I:T 12943:DES5_8D:T 12995:DES5_8E:T 13060:DES5_8F:T 14261:DES59BX:T
16329:DESHID1:T 16642:DESHID1:T 16668:DES5_AB:T 16821:DES5_AG:T 18144:DESHID1:T 18457:DESHID1:T 18483:DES5_DT:T
18638:DES5_BM:T 20330:DES5_CC:T 20402:DES5_CG:T 20445:DES5_CE:T 28452:DES5HLX:T""",
    "m091": """2133:CAS9XXX:T""",
    "m092": """4848:CM10HID:T""",
    "m097": """22511:HEI3_95:F""",
    "m098": """4663:HEI2HID:T 10507:HEI2_2X:T 11386:HEI2_2X:T 13598:HEI2_6X:T""",
    "m100": """6692:HM5HID1:T 6745:HM5_JET:T 6981:HM5HID2:T 8623:WINCHVX:T""",
    "m101": """11096:HM9_49X:T 40427:HM9_HD:T""",
    "m103": """14006:MAN297B:X 21210:MAN2_XB:T""",
    "m111": """2661:RM4HID:T""",
    "m112": """16333:RM4HID1:T""",
    "m118": """21583:QUAR_H5:T""",
    "m119": """3000:BOATHID:T 3194:BOAT_A5:T 3470:BOATH2X:T 4644:BTHID1:T 4950:BOATH2X:T 7132:BOATH2X:T 11631:BOATH2X:T
13515:BOATH2X:T""",
    "m120": """2071:BS_AXX:T 3916:BS_B_1:T 3987:BS_B_1:T 5333:BS_C_E:T 5392:BS_C_D:T 5476:BS_C_E:T 5535:BS_C_D:T 7211:BS_D_1:T
7295:BS_D_1:T""",
    "m123": """3662:SPRAY_1:T 3761:SIREN1X:T""",
    "m131": """5136:BCOUHID:T""",
    "main": """22458:TUTHID1:T 22736:TUTHID7:T 23010:TUTHID3:T 23271:TUTHID4:T 23685:TUTHID5:T 24081:TUTHID2:T 24396:TUTHID6:T
39280:CHATHID:T 39454:WZI2A5X:T 39990:CLSC_2F:T 40243:HLP21BX:T 40287:HELP44:T 40381:CLSC_2F:T 40526:HELP5_A:T
40557:HP27HIJ:T 40715:RAD_HID:T 40746:HELP56X:T 75643:IEHID:T 142531:ANSHID0:T 142566:ANSHID1:T 142601:ANSHID2:T
142636:ANSHID3:T 142671:ANSHID4:T 142706:ANSHID5:T 142741:ANSHID0:T 142776:ANSHID1:T 142811:ANSHID2:T 142846:ANSHID3:T
142881:ANSHID4:T 142916:ANSHID5:T 142951:ANSHID:T 143149:ANSHID0:F 143184:ANSHID1:F 143219:ANSHID2:F 143254:ANSHID3:F
143289:ANSHID4:F 143324:ANSHID5:F 143359:ANSHID0:F 143394:ANSHID1:F 143429:ANSHID2:F 143464:ANSHID3:F 143499:ANSHID4:F
143534:ANSHID0:F 143569:ANSHID:F 145342:CELHID:T""",
}
CLEARS = {"m019": [(19227, 7)], "m020": [(10208, 18), (10498, 8), (19666, 32), (21130, 11)]}      # (place, bytes that move to the tail)
GOTO, CLEAR = b"\x02\0\x01", b"\xe6\x03"
TEXT = lambda key: b"\x09" + key.encode().ljust(8, b"\0")
MS = lambda n: b"\x05" + struct.pack("<H", n)
BOXES = lambda touch, pad: b"\x78\x0a" + TEXT(touch) + b"\x04\0\x79\x0a" + TEXT(pad) + b"\x04\0"     # the box for touch screens and the pad's
NOW = lambda key, ms: b"\xbc\0" + TEXT(key) + MS(ms) + b"\x04\x01"
SUBTITLES = [("m056", 7972, BOXES("WZI2_30", "WZI2HID"), NOW("WZI2HID", 1000)), ("trains", 158, BOXES("TRAINS", "TRANHID"), NOW("TRANHID", 20000))] + [
    (m, at, BOXES(touch, pad), NOW(pad, 4000)) for m, first, second in (("m114", 4485, 5322), ("m115", 3972, 4809), ("m116", 3778, 4648))
    for at, touch, pad in ((first, "GYM1_94", "GYMHID3"), (second, "GYM1_96", "GYMHID4"))]
HOSPITAL = 38768, 38942, 38802, 39005           # places in the main script: the texts of both hospitals, what follows the first, the end of the second
STAY = lambda key, ms: b"\x12\x05" + TEXT(key) + b"\x01\0" + MS(ms)


def missions(m):
    """(place of the table, places of the missions)"""
    a = 0
    for _ in range(2):
        a = u("<i", m, a + 3)[0]
    main, _, n = u("<IIH", m, a + 8)
    at = m.index(struct.pack("<I", main), a + 12)
    return at, list(u("<%dI" % n, m, at))


def scripts(d):
    """name -> (place, room) of the streamed scripts"""
    return {d[16 + 32 * i:40 + 32 * i].split(b"\0")[0].lower().decode("latin1").rsplit(".", 1)[0]:
            (u("<I", d, 8 + 32 * i)[0] * 2048, u("<H", d, 12 + 32 * i)[0] * 2048) for i in range(u("<I", d, 4)[0])}


def command(b, a, key):
    """the number of the help command at a, None when it is not this text's"""
    return u("<H", b, a)[0] if b[a + 2] == 9 and bytes(b[a + 3:a + 11]).split(b"\0")[0] == key.encode() else None


def new_command(op, kind):
    if kind == "X":
        return TOUCH
    return (FOREVER if kind == "T" else TIMED).get(op, op)


def edit(b, a, room, text, name):
    """-> (changed, right already, not there)"""
    done = [0, 0, 0]
    wanted = [(int(o), k, kind) for o, k, kind in (e.split(":") for e in text.split())]
    for key in dict.fromkeys(k for _, k, _ in wanted):
        mine = [(a + o, kind) for o, k, kind in wanted if k == key]
        known = (*FOREVER, *TIMED, TOUCH)
        if any(command(b, p, key) not in known for p, _ in mine):          # moved by another step: the same commands in the same order
            old = [a + i.start() - 2 for i in re.finditer(b"\x09" + re.escape(key.encode()), bytes(b[a:a + room]))]
            old = [o for o in old if command(b, o, key) in known]
            if len(old) != len(mine):
                done[2] += len(mine)
                continue
            mine = [(p, kind) for p, (_, kind) in zip(old, mine)]
        for p, kind in mine:
            op = command(b, p, key)
            new = new_command(op, kind)
            flag = 0 if op in (0x512, 0x3E5) else {4: 1, 5: 2}[b[p + 11]]     # the PS3's condition: an 8 or a 16 bit number
            same = new == op and (kind != "F" or not any(b[p + 12:p + 12 + flag]))
            struct.pack_into("<H", b, p, new)
            if kind == "F":
                b[p + 12:p + 12 + flag] = bytes(flag)
            done[same] += 1
    if done[2] and done[2] != len(wanted):
        print("  %s: %d of %d boxes are not there" % (name, done[2], len(wanted)))
    return done


def clears(m, table, i, places, name):
    ours = missions(m)[1]
    a = ours[i]
    room = min(x for x in ours + [len(m)] if x > a) - a
    if m[a + places[0][0]:a + places[0][0] + 3] == GOTO and m[a - u("<i", m, a + places[0][0] + 3)[0]:][:2] == CLEAR:
        return "already done"
    body = bytearray(m[a:a + room])
    for at, n in places:
        old = bytes(body[at:at + n])
        body += CLEAR + old + GOTO + struct.pack("<i", -(at + n))
        body[at:at + n] = (GOTO + struct.pack("<i", -(len(body) - n - 9))).ljust(n, b"\0")
    assert len(body) <= 69000, len(body)
    struct.pack_into("<I", m, table + 4 * i, len(m))
    m += body
    return "%d boxes taken away as on the PS2" % len(places)


def subtitle(b, a, old, new):
    """-> changed (1) or right already (0)"""
    if b[a:a + len(old)] == old:
        b[a:a + len(old)] = new.ljust(len(old), b"\0")
        return 1
    assert b[a:a + len(new)] == new, "a subtitle: other bytes at %d" % a
    return 0


def hospital(m, a):
    """a: the first command of the main script"""
    one, two, after, end = HOSPITAL
    go = lambda to: GOTO + struct.pack("<i", a + to)
    new = CLEAR + STAY("HOSP_1", 8000) + STAY("HOSP_2", 8000) + STAY("HOSP_3", 8000) + CLEAR + go(after)
    assert len(new) <= end - two
    if m[a + one:a + one + 7] == go(two) and m[a + two:a + two + len(new)] == new:
        return "right already"
    old = CLEAR + STAY("HOSP_1", 3000) + STAY("HOSP_2", 3000)
    assert m[a + one:a + after] == old and m[a + two:a + two + len(old)] == old, "the texts of the hospital"
    m[a + one:a + after] = go(two).ljust(after - one, b"\0")
    m[a + two:a + end] = new.ljust(end - two, b"\0")
    return "three texts, then the box goes"


def main(img, img_out, scm, scm_out):
    d, m = bytearray(open(img, "rb").read()), bytearray(open(scm, "rb").read())
    table, ours = missions(m)
    own, total, gone = scripts(d), [0, 0, 0], []
    for name, text in EDITS.items():
        if name == "main":
            b, a = m, 0
            while m[a:a + 3] == GOTO and u("<i", m, a + 3)[0] > a:
                a = u("<i", m, a + 3)[0]                    # over the tables, to the first command
            room = ours[0] - a
        elif re.match(r"m\d\d\d$", name):
            b, a = m, ours[int(name[1:])]
            room = min(x for x in ours + [len(m)] if x > a) - a
        else:
            b, (a, room) = d, own[name]
        n = edit(b, a, room, text, name)
        total = [x + y for x, y in zip(total, n)]
        if n[2] == sum(n):
            gone.append(name)
    print("help boxes: %d changed, %d right already, %d in scripts that are the PS2's (%s)" % (*total, " ".join(gone) or "none"))
    n = [subtitle(m, ours[int(name[1:])] + at, old, new) if name[0] == "m" else subtitle(d, own[name][0] + at, old, new)
         for name, at, old, new in SUBTITLES]
    print("subtitles in place of a box: %d changed, %d right already" % (sum(n), len(n) - sum(n)))
    a = 0
    while m[a:a + 3] == GOTO and u("<i", m, a + 3)[0] > a:
        a = u("<i", m, a + 3)[0]
    print("hospital:", hospital(m, a))
    for name, places in CLEARS.items():
        if name not in gone:
            print("mission %s: %s" % (name[1:], clears(m, table, int(name[1:]), places, name)))
    open(img_out, "wb").write(d)
    open(scm_out, "wb").write(m)


if __name__ == "__main__":
    main(*sys.argv[1:5])
