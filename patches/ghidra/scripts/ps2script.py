"""The PS2's own numbers in the PS3's missions: health, times, speeds, laps, distances that the mobile version made easier.

usage: ps2script.py PS3_MAINPS3.SCM PS3_SCRIPTPS3.IMG PS2_FOLDER OUT.SCM OUT.IMG [--groups missions,side,races,gifts]

PS2_FOLDER: the PS2 game (it holds DATA/SCRIPT/MAIN.SCM and SCRIPT.IMG), v1.03 or the edition of 2005.
No number of the PS2 is in this file: a line of PLACES says where a number stands in the PS3's script, what the PS3 has there, and
where the PS2's script has the same number; the number itself is read from the user's PS2 game. Nothing changes its length, so
jumps, tables, saved games and mission checkpoints stay right.
Groups: missions; side (dates, shooting range, stadium, BMX, vigilante time ...); races (laps, number of cars, their speeds); gifts: help that only the
PS3's script gives (armour, health, slow motion, the driving skill asked at the Blood Ring), taken out by a jump over it.
first: what Rockstar itself changed after v1.03 (more enemies' accuracy, smaller areas); not in the usual set.
Runs before or after the other script steps: it looks missions up in the table and leaves the missions of ps2missions.py alone."""
import argparse, os, struct, sys, zlib

u = struct.unpack_from
SIZE = {1: 4, 2: 2, 3: 2, 4: 1, 5: 2, 6: 4, 7: 6, 8: 6, 9: 8, 10: 2, 11: 2, 12: 6, 13: 6, 15: 16, 16: 2, 17: 2, 18: 6, 19: 6}
NUMBER = {1: "<i", 4: "<b", 5: "<h", 6: "<f"}
USUAL = "missions,side,races,gifts"
# script, then the sum (CRC-32) of it in the PS2's v1.03 and in the edition of 2005
PS2_CRC = """
0 8426bbc2 37db455e
11 30aff69a eccbf49d
15 0e277e38 9742c956
17 b1e537ed 88660f3e
18 6b8fbd40 92c5c4ba
20 d61745e3 d8ba0e18
22 2c425e0f 1350f4ee
26 59e13fa4 b157a6ec
29 0a0e5264 d31f9fd8
35 728f49b7 28745e6c
46 fde18d9e d3364e0d
52 57a6eff5 f45b1c54
59 e810235d fd0105da
63 fdab6b30 783512a8
67 ce9706c2 16f0d690
72 783e233d f6877be9
73 ee0ade42 b22cfdc1
79 2ead7b0b 1574d57a
84 2c3a694c f9b9a8ad
91 8fcd950e 9a02a905
92 d410bba3 99e50b79
97 0809318d a8a1fe1b
113 95e745e8 1fe04d4e
118 7e4bb7f5 be45a349
124 055e748a 53a8d8a9
125 0bfea0f3 f96574f9
128 e85e0fb9 bd001a5b
129 21b5d3cc 763f1351
133 bd6eeac2 3fbd05a1
basketb 10fff48e bd41de04
gf_date 781f9ea2 96f71bac
strip_ambience 674b24bc 48ad2d94
"""
# group, script (number of the mission or name), place of the command in it, command, which value, the PS3's number,
# place in the PS2's v1.03, in the edition of 2005 [, another command there, which value]
PLACES = """
missions 0 56885 213 1 15 56868 56888
missions 11 8126 4ba 1 10.0 8027 8073
missions 11 12318 4ba 1 10.0 12227 12273
missions 15 5862 224 1 2700 5730 5730
missions 17 3266 224 1 1800 3242 3242
missions 17 13114 224 1 1800 12922 12922
missions 18 3173 004 1 110 3284 3284
missions 18 3180 209 0 4500 3291 3291
missions 20 1282 004 1 270000 1282 1282
missions 22 16577 32b 2 25 16494 16494
missions 22 20895 32b 2 25 20812 20812
missions 22 20973 32b 2 25 20890 20890
missions 26 14464 224 1 2750 14285 14333
missions 29 7579 8af 1 350 7557 7557
missions 29 7587 8af 1 350 7565 7565
missions 29 7595 8af 1 350 7573 7573
missions 29 7603 223 1 350 7581 7581
missions 29 7611 223 1 350 7589 7589
missions 29 7619 223 1 350 7597 7597
missions 29 7645 8af 1 336 7623 7623
missions 29 7653 8af 1 315 7631 7631
missions 29 7669 223 1 336 7647 7647
missions 29 7677 223 1 315 7655 7655
missions 29 7711 8af 1 315 7689 7689
missions 29 7719 8af 1 315 7697 7697
missions 29 7727 8af 1 315 7705 7705
missions 29 7735 223 1 315 7713 7713
missions 29 7743 223 1 315 7721 7721
missions 29 7751 223 1 315 7729 7729
missions 29 7777 8af 1 245 7755 7755
missions 29 7785 8af 1 245 7763 7763
missions 29 7793 8af 1 245 7771 7771
missions 29 7801 223 1 245 7779 7779
missions 29 7809 223 1 245 7787 7787
missions 29 7817 223 1 245 7795 7795
missions 29 7843 8af 1 210 7821 7821
missions 29 7851 8af 1 210 7829 7829
missions 29 7859 8af 1 210 7837 7837
missions 29 7867 223 1 210 7845 7845
missions 29 7875 223 1 210 7853 7853
missions 29 7883 223 1 210 7861 7861
missions 29 8743 8af 1 350 8721 8721
missions 29 8751 8af 1 350 8729 8729
missions 29 8759 8af 1 350 8737 8737
missions 29 8767 223 1 350 8745 8745
missions 29 8775 223 1 350 8753 8753
missions 29 8783 223 1 350 8761 8761
missions 29 8809 8af 1 336 8787 8787
missions 29 8817 8af 1 315 8795 8795
missions 29 8833 223 1 336 8811 8811
missions 29 8841 223 1 315 8819 8819
missions 29 8875 8af 1 315 8853 8853
missions 29 8883 8af 1 315 8861 8861
missions 29 8891 8af 1 315 8869 8869
missions 29 8899 223 1 315 8877 8877
missions 29 8907 223 1 315 8885 8885
missions 29 8915 223 1 315 8893 8893
missions 29 8941 8af 1 245 8919 8919
missions 29 8949 8af 1 245 8927 8927
missions 29 8957 8af 1 245 8935 8935
missions 29 8965 223 1 245 8943 8943
missions 29 8973 223 1 245 8951 8951
missions 29 8981 223 1 245 8959 8959
missions 29 9007 8af 1 210 8985 8985
missions 29 9015 8af 1 210 8993 8993
missions 29 9023 8af 1 210 9001 9001
missions 29 9031 223 1 210 9009 9009
missions 29 9039 223 1 210 9017 9017
missions 29 9047 223 1 210 9025 9025
missions 46 1386 224 1 4000 1386 1386
missions 46 3689 224 1 10350 3689 3689
missions 52 5950 00a 1 4000 5946 5946
missions 59 15995 5d2 2 30.0 15882 15882
missions 59 23161 5d2 2 42.0 22972 23008
missions 59 23582 5d2 2 42.0 23393 23429
missions 67 679 005 1 30.0 679 679
missions 67 4243 022 0 30.0 4235 4235
missions 67 4281 020 1 24.0 4273 4273
missions 72 692 006 1 40 644 692
missions 72 699 006 1 40 651 699
missions 72 706 006 1 40 658 706
missions 72 713 006 1 40 665 713
missions 73 6248 5d2 2 10.0 6045 6521
missions 79 4288 021 1 60.0 4276 4276
missions 79 4543 021 1 61.0 4531 4531
missions 84 258 223 1 600 258 258
missions 91 1338 6d5 7 10.0 1324 1324
missions 91 1485 100 4 20.0 1471 1471
missions 91 1485 100 5 20.0 1471 1471
missions 91 1485 100 6 20.0 1471 1471
missions 91 11882 4ba 1 28.0 11387 11387
missions 92 7135 223 1 500 7096 7096
missions 92 12752 223 1 50 12713 12713
missions 97 3639 7e7 5 1 3639 3639
missions 97 3657 5d1 8 1 3657 3657
missions 97 3690 5d1 8 1 3690 3690
missions 97 3723 5d1 8 1 3723 3723
missions 97 3756 5d1 8 1 3756 3756
missions 97 4505 7e7 5 1 4509 4509
missions 97 4523 5d1 8 1 4527 4527
missions 97 4556 5d1 8 1 4560 4560
missions 97 4589 5d1 8 1 4593 4593
missions 97 4622 5d1 8 1 4626 4626
missions 97 15986 7e7 5 1 15981 15999
missions 118 9364 20c 3 10 9368 9368
missions 118 22673 107 1 664.0 22675 22675
missions 118 22673 107 2 847.0 22675 22675
side 113 3300 2e2 1 85 3258 3262
side 113 5192 2e2 1 75 5117 5123
side 113 5215 2e2 1 75 5140 5146
side 113 11632 2e2 1 80 11313 11347
side 113 12677 2e2 1 80 12358 12392
side 129 137 004 1 360000 137 137
side 129 236 006 1 1 236 236
side 129 280 006 1 1 280 280
side 129 324 006 1 2 324 324
side 129 368 006 1 2 368 368
side 129 676 006 1 1 676 676
side 129 808 006 1 1 808 808
side 129 1600 006 1 2 1600 1600
side 129 3938 028 1 480000 3927 3927
side 133 324 008 1 1500 324 353
side 133 450 004 1 16000 450 562
side 133 580 004 1 16000 580 562
side 133 1115 008 1 15000 1115 1097
side 133 1123 1e5 1 15 1123 1105
side gf_date 3390 021 1 5.0 2967 2989
side gf_date 3400 023 0 42.0 2977 2999
side gf_date 3452 033 0 5.0 3029 3051
side gf_date 15492 028 1 2500 14740 15080
side strip_ambience 1102 102 4 2.0 1096 1096
side strip_ambience 1102 102 5 2.0 1096 1096
side strip_ambience 1102 102 6 2.0 1096 1096
side strip_ambience 1383 102 4 2.0 1379 1379
side strip_ambience 1383 102 5 2.0 1379 1379
side strip_ambience 1383 102 6 2.0 1379 1379
side basketb 9852 013 1 0.42 9213 9560
side 124 52 006 1 36000 5690 5690 8 1
races 35 1191 2db 1 42.0 1016 1063
races 35 1389 0ad 1 42.0 1214 1261
races 35 11701 008 1 1500 11444 11583
races 35 14499 0ad 1 15.0 14235 14434
races 35 14516 0ad 1 42.0 14301 14500
races 35 14609 0ad 1 35.0 14394 14593
races 35 18190 5d1 5 35.0 17975 18174
races 35 18282 5d1 5 35.0 18067 18266
races 35 44771 006 1 6 45267 45466
races 35 44778 006 1 8 45274 45473
races 35 45500 006 1 4 45996 46195
races 35 45507 006 1 8 46003 46202
first 73 1171 224 1 1100 1134 1141
first 73 1669 2e2 1 60 1607 1614
first 73 1748 2e2 1 60 1686 1693
first 125 400 007 1 -2102.53955 400 400
first 125 484 007 1 1439.34656 484 484
first 125 3887 0fe 4 20.0 3868 3868
first 125 3887 0fe 5 20.0 3868 3868
first 125 3930 1af 4 20.0 3911 3911
first 125 3930 1af 5 20.0 3911 3911
first 128 16804 209 0 8000 17544 17504
first 128 16804 209 1 16000 17544 17504
first 63 12854 019 1 4500 12686 12686
first 59 19399 019 1 2000 19236 19268
first basketb 19421 023 0 3.5 18432 19093
"""
# script, place, its first command, how many bytes go
GIFTS = """
2 9119 652 7
37 19179 652 7
37 22896 652 7
37 31935 652 7
57 16043 652 7
17 298 223 8
17 451 223 8
17 611 223 8
22 452 213 24
35 11338 224 12
79 4182 224 8
92 7031 35f 7
84 6254 008 7
27 6234 2e2 7
15 7189 15d 7
MAIN 86471 652 27
"""


def missions(m):
    a = 0
    for _ in range(2):
        a = u("<i", m, a + 3)[0]
    main, _, n = u("<IIH", m, a + 8)
    return main, u("<%dI" % n, m, m.index(struct.pack("<I", main), a + 12))


class Game:
    """a main script and its archive of small ones"""
    def __init__(self, scm, img, check=False):
        self.scm, self.img = bytearray(open(scm, "rb").read()), bytearray(open(img, "rb").read())
        assert self.scm[:3] == b"\x02\0\x01" and self.scm[7:8] == b"s", scm + ": not a main script"
        assert self.img[:4] == b"VER2", img + ": not an archive"
        self.main, self.at = missions(self.scm)
        self.small = {}
        for i in range(u("<I", self.img, 4)[0]):
            o, n, _ = u("<IHH", self.img, 8 + 32 * i)
            self.small[self.img[16 + 32 * i:40 + 32 * i].split(b"\0")[0].decode("latin1").lower()] = (o * 2048, n * 2048)

    def script(self, name):
        """(file, first byte, end)"""
        if name == "MAIN":
            return self.scm, 0, self.main
        if name.isdigit():
            a = self.at[int(name)]
            return self.scm, a, min(x for x in self.at + (len(self.scm),) if x > a)
        o, room = self.small[name + ".scm"]
        row = -1
        while True:                                     # its line in the main script's table: name (20 letters), place, size
            row = self.scm.index(name.upper().encode() + b"\0", row + 1)
            if self.scm[row:row + 20].rstrip(b"\0") == name.upper().encode() and 0 < u("<I", self.scm, row + 24)[0] <= room:
                return self.img, o, o + u("<I", self.scm, row + 24)[0]


def value(d, o, op, n):
    """(place, kind, number) of value n of the command at o, or None when another command stands there"""
    if u("<H", d, o)[0] != op:
        return None
    p = o + 2
    for _ in range(n):
        if d[p] == 14: p += 2 + d[p + 1]
        elif d[p] in SIZE: p += 1 + SIZE[d[p]]
        else: return None
    return (p + 1, d[p], u(NUMBER[d[p]], d, p + 1)[0]) if d[p] in NUMBER else None


def same(a, b):
    return abs(a - b) <= 2e-5 * max(1, abs(a))


def run(ours, theirs, groups):
    sums = {n: (int(a, 16), int(b, 16)) for n, a, b in (l.split() for l in PS2_CRC.split("\n") if l)}
    done, before, kept, problems, writes, edition = 0, 0, 0, [], [], set()
    for line in filter(None, PLACES.split("\n")):
        group, name, o3, op, n, old, first, later, *other = line.split()
        if group not in groups:
            continue
        q, a, end = theirs.script(name)
        k = sums[name].index(zlib.crc32(q[a:end])) if zlib.crc32(q[a:end]) in sums[name] else None
        if k is None:
            problems.append("%s: not a script of the PS2 v1.03 or 2005" % name)
            continue
        if sums[name][0] != sums[name][1]: edition.add(k)
        new = value(q, a + int((first, later)[k]), int(other[0] if other else op, 16), int(other[1] if other else n))
        d, b, stop = ours.script(name)
        now = value(d, b + int(o3), int(op, 16), int(n)) if b + int(o3) + 2 < stop else None
        if not new or not now or (new[1] == 6) != (now[1] == 6):
            problems.append("%s at %s: another command" % (name, o3))
        elif new[1] == now[1] and new[2] == now[2] or new[1] != 6 and new[2] == now[2]:
            if same(now[2], float(old)): kept += 1      # this edition of the PS2 has what the PS3 has
            else: before += 1
        elif not same(now[2], float(old)):
            problems.append("%s at %s: %s, not %s" % (name, o3, now[2], old))
        elif now[1] != 6 and not -(1 << 8 * SIZE[now[1]] - 1) <= new[2] < 1 << 8 * SIZE[now[1]] - 1:
            problems.append("%s at %s: %s does not fit" % (name, o3, new[2]))
        else:
            writes.append((d, now[0], struct.pack(NUMBER[now[1]], new[2])))
            done += 1
    if len(edition) > 1:
        problems.append("the PS2's scripts are of two editions")
    out = gone = 0
    for line in filter(None, GIFTS.split("\n")) if "gifts" in groups else ():
        name, o, op, size = line.split()
        o, size = int(o), int(size)
        d, b, stop = ours.script(name)
        to = b + o + size if name == "MAIN" else -(o + size)            # missions count from their own start, below 0
        jump = b"\x02\0\x01" + struct.pack("<i", to) if size % 2 else b""
        new = jump + bytes(size - len(jump))                            # the rest: command 0, which does nothing
        have = d[b + o:b + o + size]
        if have == new:
            gone += 1
        elif b + o + size > stop or u("<H", have)[0] != int(op, 16):
            problems.append("%s at %d: another command" % (name, o))
        else:
            writes.append((d, b + o, new))
            out += 1
    if problems:
        raise SystemExit("nothing written:\n  " + "\n  ".join(problems))
    for d, p, new in writes:
        d[p:p + len(new)] = new
    print("PS2 numbers in the missions: %d changed, %d already there, %d the same in this PS2 edition; %d gifts out, %d already out" %
          (done, before, kept, out, gone))


def find(folder):
    """MAIN.SCM and SCRIPT.IMG in a PS2 game's folder, in any spelling"""
    for part in ("DATA", "SCRIPT"):
        folder = next((os.path.join(folder, n) for n in os.listdir(folder) if n.upper() == part), folder)
    names = {n.upper(): os.path.join(folder, n) for n in os.listdir(folder)}
    if not {"MAIN.SCM", "SCRIPT.IMG"} <= set(names):
        raise SystemExit("no MAIN.SCM and SCRIPT.IMG in " + folder)
    return names["MAIN.SCM"], names["SCRIPT.IMG"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ("scm", "img", "ps2", "out_scm", "out_img"):
        p.add_argument(n)
    p.add_argument("--groups", default=USUAL)
    a = p.parse_args()
    groups = set(a.groups.split(","))
    if not groups <= set(USUAL.split(",")) | {"first"}:
        p.error("groups: %s,first" % USUAL)
    same_file = lambda x, y: os.path.exists(y) and os.path.samefile(x, y)
    if any(same_file(x, y) for x in (a.scm, a.img) for y in (a.out_scm, a.out_img)):
        p.error("the input stays as it is: give other names for the output")
    ours, theirs = Game(a.scm, a.img), Game(*find(a.ps2))
    run(ours, theirs, groups)
    open(a.out_scm, "wb").write(ours.scm)
    open(a.out_img, "wb").write(ours.img)


if __name__ == "__main__":
    main()
