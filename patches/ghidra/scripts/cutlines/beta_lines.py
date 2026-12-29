"""Recorded mission lines that no script plays, back in the missions where their place is certain.

usage: GTASATOOL=... beta_lines.py MAINPS3.SCM SCRIPTPS3.IMG OUT.SCM OUT.IMG STOCK.SCM [EARLIER.SCM ...]          (after ps2scenes.py; missions are laid back its way)

PICK: the game draws or says one line at a moment; the cut ones of the same letter group, the same speaker and the same moment are now
drawn too (equal chance, the original line stays one of them). The other parts put a line where its number says it belongs: between two
lines of one talk, or in a place the makers left empty in the table of the talk. DRIVE (13) and WEIGHT (29) are talks whose trigger is
ours: Sweet complains when his car takes damage; CJ and Big Smoke talk on the bike while the train is far.
Left out: lines whose moment is gone, and everything sexual. BETA-LINES.md has the list."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ps2scenes as p
import extra
once = p.once
# mission: "group line:cut lines ..."  the sound number of a cut line = the line's number + the distance given in NUM
PICK = {
    13: "SWE1 AS:AT,AU AV:AW,AX BA:BB,BC BE:BD,BF BH:BJ BX:BR", 14: "SWE1 ZC:ZA,ZB ZF:ZE YK:YL", 15: "SWE2 CC:CB",
    16: "SWE3 BG:BJ,BK DA:DB DC:DE DG:DF", 11: "INT1 CA:CB,CC FG:FH,FI", 19: "LOWR AK:AL", 22: "CRA1 BA:BF BB:BG BC:BH BD:BJ BE:BK",
    25: "RYD3 BG:BF HM:HL", 26: "RYD2 AA:AB MA:MB MD:MF", 29: "SMO3 CA:CB,CC",
    30: "SMO4 BL:BH BP:BQ,BR DA:DB,DE,DF DG:DC EB:EA EG:EE EK:EM EO:EN,EP FG:FH HS:HQ,HR HT:HU JP:JO",
    37: "FIN1 GG:GH KP:KQ KX:KY LD:LC LI:LM LP:LO LQ:LS", 41: "CAT1 HC:HB", 54: "FAR4 AE:AF", 64: "SYN5 GH:GY GX:GN",
    66: "FAR3 KD:KA,KB,KC", 69: "STL4 HA:HB", 81: "DES8 BA:BC CA:CD DC:DA,DB,DD ED:EA,EB,EC EE:EF",
    85: "CAS2 AA:AO AB:AN AC:AH AJ:AG AK:AM AL:AI", 109: "ROT2 EA:EC EM:EL EH:ER EF:EP", 110: "ROT4 CA:CB,CC",
    112: "ROT4 EB:EC KJ:KH KB:KC NE:NF NL:NK NA:NC TA:TL TC:TD,TE RA:RC RD:RE GB:GA MB:LA"}
NUM = dict(q.split("=") for q in """CAS2_AA=7400 CAS2_AB=7401 CAS2_AC=7402 CAS2_AG=7406 CAS2_AH=7407 CAS2_AI=7408 CAS2_AJ=7409 CAS2_AK=7410 CAS2_AL=7411 CAS2_AM=7412 CAS2_AN=7413
CAS2_AO=7414 CAT1_HB=8831 CAT1_HC=8832 CRA1_BA=10610 CRA1_BB=10611 CRA1_BC=10612 CRA1_BD=10613 CRA1_BE=10614 CRA1_BF=10615 CRA1_BG=10616 CRA1_BH=10617
CRA1_BJ=10618 CRA1_BK=10619 DES8_BA=13601 DES8_BC=13603 DES8_CA=13605 DES8_CD=13608 DES8_DA=13609 DES8_DB=13610 DES8_DC=13611 DES8_DD=13612
DES8_EA=13613 DES8_EB=13614 DES8_EC=13615 DES8_ED=13616 DES8_EE=13617 DES8_EF=13618 FAR3_KA=15235 FAR3_KB=15236 FAR3_KC=15237 FAR3_KD=15238
FAR4_AE=15404 FAR4_AF=15405 FIN1_GE=15830 FIN1_GF=15831 FIN1_GG=15832 FIN1_GH=15833 FIN1_KP=15889 FIN1_KQ=15890 FIN1_KX=15897 FIN1_KY=15898
FIN1_LC=15901 FIN1_LD=15902 FIN1_LI=15907 FIN1_LM=15911 FIN1_LO=15913 FIN1_LP=15914 FIN1_LQ=15915 FIN1_LS=15917 INT1_BD=20020 INT1_CA=20028
INT1_CB=20029 INT1_CC=20030 INT1_DA=20031 INT1_DB=20032 INT1_DC=20033 INT1_DD=20034 INT1_DE=20035 INT1_DF=20036 INT1_DG=20037 INT1_DH=20038
INT1_DI=20039 INT1_EA=20040 INT1_EB=20041 INT1_EC=20042 INT1_ED=20043 INT1_EE=20044 INT1_EF=20045 INT1_EG=20046 INT1_EH=20047 INT1_EI=20048
INT1_EJ=20049 INT1_FG=20056 INT1_FH=20057 INT1_FI=20058 LOC4_AD=22203 LOC4_AE=22204 LOWR_AK=22806 LOWR_AL=22807 ROT2_DF=33029 ROT2_DH=33030
ROT2_EA=33035 ROT2_EC=33037 ROT2_EF=33040 ROT2_EH=33042 ROT2_EL=33045 ROT2_EM=33046 ROT2_EP=33049 ROT2_ER=33051 ROT4_BC=33205 ROT4_BD=33206
ROT4_BE=33207 ROT4_CA=33212 ROT4_CB=33213 ROT4_CC=33214 ROT4_EB=33218 ROT4_EC=33219 ROT4_GA=33225 ROT4_GB=33226 ROT4_KB=33234 ROT4_KC=33235
ROT4_KH=33240 ROT4_KJ=33241 ROT4_LA=33242 ROT4_MB=33245 ROT4_NA=33249 ROT4_NC=33251 ROT4_NE=33253 ROT4_NF=33254 ROT4_NK=33258 ROT4_NL=33259
ROT4_RA=33279 ROT4_RC=33281 ROT4_RD=33282 ROT4_RE=33283 ROT4_TA=33286 ROT4_TC=33288 ROT4_TD=33289 ROT4_TE=33290 ROT4_TL=33296 RYD2_AA=33800
RYD2_AB=33801 RYD2_MA=33842 RYD2_MB=33843 RYD2_MD=33845 RYD2_MF=33847 RYD2_TD=33879 RYD3_BF=34010 RYD3_BG=34011 RYD3_HL=34037 RYD3_HM=34038
SMO3_CA=35420 SMO3_CB=35421 SMO3_CC=35422 SMO3_DA=35423 SMO3_DB=35424 SMO3_DC=35425 SMO3_DD=35426 SMO3_DE=35427 SMO4_BH=35621 SMO4_BL=35624
SMO4_BP=35628 SMO4_BQ=35629 SMO4_BR=35630 SMO4_DA=35637 SMO4_DB=35638 SMO4_DC=35639 SMO4_DE=35640 SMO4_DF=35641 SMO4_DG=35642 SMO4_EA=35645
SMO4_EB=35646 SMO4_EE=35649 SMO4_EG=35651 SMO4_EK=35654 SMO4_EM=35656 SMO4_EN=35657 SMO4_EO=35658 SMO4_EP=35659 SMO4_FG=35669 SMO4_FH=35670
SMO4_HQ=35703 SMO4_HR=35704 SMO4_HS=35705 SMO4_HT=35706 SMO4_HU=35707 SMO4_JO=35722 SMO4_JP=35723 STL4_HA=37018 STL4_HB=37019 STL4_LD=37028
STL4_LE=37029 SWE1_AF=37405 SWE1_AS=37417 SWE1_AT=37418 SWE1_AU=37419 SWE1_AV=37420 SWE1_AW=37421 SWE1_AX=37422 SWE1_BA=37423 SWE1_BB=37424
SWE1_BC=37425 SWE1_BD=37426 SWE1_BE=37427 SWE1_BF=37428 SWE1_BH=37430 SWE1_BJ=37431 SWE1_BR=37439 SWE1_BX=37443 SWE1_YK=37474 SWE1_YL=37475
SWE1_ZA=37489 SWE1_ZB=37490 SWE1_ZC=37491 SWE1_ZE=37493 SWE1_ZF=37494 SWE2_CB=37614 SWE2_CC=37615 SWE3_BG=37815 SWE3_BJ=37817 SWE3_BK=37818
SWE3_DA=37829 SWE3_DB=37830 SWE3_DC=37831 SWE3_DE=37833 SWE3_DF=37834 SWE3_DG=37835 SYN5_GB=39632 SYN5_GF=39636 SYN5_GG=39637 SYN5_GH=39638
SYN5_GN=39643 SYN5_GX=39646 SYN5_GY=39647 SYN5_GZ=39648 WUZ4_OA=44244 WUZ4_OB=44245 WUZ4_ZA=44247""".split())
NUM = {k: int(v) for k, v in NUM.items()}
VAR = 940                                       # free variables of the missions from here


def chain(var, old, new, tag, last):
    """old when var is 0, new[k] when it is k + 1. last: old only sets something, so it may run before"""
    out = list(old) if last else []
    for k, cmds in enumerate(new, 1):
        out += ["00D6: 0", "0039: %d@ %d" % (var, k), "004D: @%s_%d" % (tag, k), *cmds]
        out += ([] if last else ["0002: @%s_e" % tag]) + ["", ":%s_%d" % (tag, k)]
    return out if last else out + list(old) + ["", ":%s_e" % tag]


def pick(t, name, cut, var):
    """draw between the line and the cut ones, wherever the mission sets, loads, shows or takes away the line"""
    L, num, out, i, n = t.split("\n"), NUM[name], [], 0, 0
    tag = "x" + name.lower()
    here = lambda l: "'%s'" % name in l
    sound = lambda l: re.match(r"(04A[EF]|03CF): .* %d$|(04A[EF]|03CF): \S+ %d$" % (num, num), l)
    loads = any(l.startswith("03CF") and sound(l) for l in L)
    alt = lambda l, k: l.replace("'%s'" % name, "'%s'" % k) if here(l) else re.sub(r"%d$" % num, str(NUM[k]), l)
    drawn = said = heard = False
    while i < len(L):
        l = L[i]
        if l.startswith(":"):
            drawn = drawn and loads
        if not (here(l) or sound(l)):
            out.append(l); i += 1
            continue
        g = [l]
        while l[:3] in ("05A", "04A") and i + len(g) < len(L) and L[i + len(g)][:3] in ("05A", "04A") and (here(L[i + len(g)]) or sound(L[i + len(g)])):
            g.append(L[i + len(g)])
        i += len(g)
        if not drawn and (not loads or l.startswith("03CF")):
            out.append("0209: 0 %d %d@" % (len(cut) + 1, var)); drawn = True
        said |= any(map(here, g)); heard |= any(map(sound, g)); n += 1
        out += chain(var, g, [[alt(x, k) for x in g] for k in cut], "%s%d" % (tag, n), l[:3] in ("05A", "04A"))
    assert said and heard, "%s: not found" % name
    return "\n".join(out)


def insert(t, at, line, num, snd, txt, var, index, back, play, clear, after=None):
    """a line of its own before the block's commands from `at`; the talk's index goes back one, so the block comes again after it.
    clear: the sound line of the talk before, which makes var 0"""
    t = once(t, clear, "0006: %d@ 0\n%s" % (var, clear))
    new = "00D6: 0\n0039: %d@ 0\n004D: @y%d\n0006: %d@ 1\n0006: %s %d\n04AF: %s %d\n05AA: %s '%s'\n%s\n0002: @y%de\n\n:y%d\n" % (
        var, var, var, index, back, snd, num, txt, line, play, var, var)
    return once(t, at, new + at + "\n\n:y%de" % var)


def bikes(t):
    """11: the friends on the bikes. A to C, D to F, G to I are one speaker each: on foot (fallen) CJ hears the lines about the fall.
    Rockstar's slip: with the recording INT1_DB stood the words of INT1_BD"""
    t = once(t, "00BC: 'INT1_BD' 3000 1", "00BC: 'INT1_DB' 3000 1")
    foot = "0006: %d@ 0\n00D6: 0\n80DF: $12\n004D: @z%d\n0209: 1 4 %d@\n\n:z%d"
    for lab, on in (("L20657", (960, 961)), ("L21352", (962,))):
        t = once(t, ":%s\n040D: 2" % lab, ":%s\n040D: 2\n" % lab + "\n".join(foot % (v, v, v, v) for v in on))
    for var, lines, fell in ((960, "DB EA EB EC", "DA DB DC"), (961, "EH EG EI FG", "DG DH DI"), (962, "EJ ED EE EF", "DD DE DF")):
        fell = ["INT1_" + x for x in fell.split()]
        for j, x in enumerate(lines.split()):
            x = "INT1_" + x
            for c, new in (("03CF: 2 %d" % NUM[x], ["03CF: 2 %d" % NUM[f] for f in fell]), ("00BC: '%s' 3000 1" % x, ["00BC: '%s' 3000 1" % f for f in fell])):
                t = once(t, c, "\n".join(chain(var, [c], [[n] for n in new], "w%d%d%s" % (var, j, c[:4]), False)))
    return t


def drive(t):
    """13: Sweet about CJ's driving, in the order of the recordings, each time his car has lost 30 of its health"""
    loop = "00DB: $12 $540\n004D: @%s\n00D6: 0\n0039: 42@ 0"
    for lab in ("L3412", "L8076"):
        t = once(t, loop % lab, "00DB: $12 $540\n004D: @%s\n0050: @drive\n00D6: 0\n0039: 42@ 0" % lab)
    t = once(t, "00BC: 'SWE1_A' 7000 1", "00BC: 'SWE1_A' 7000 1\n0006: 960@ 0\n0006: 961@ 0\n0006: 962@ 0")
    say = "".join("00D6: 0\n0039: 961@ %d\n004D: @dr%d\n00BC: 'SWE1_%s' 4000 1\n\n:dr%d\n" % (k, k, x, k) for k, x in enumerate("AF AG AH AJ AK AL AM AN AO".split()))
    return t.rstrip("\n") + """

:drive
00D6: 0
0019: 961@ 8
004D: @drv0
0051:

:drv0
00D6: 0
0039: 962@ 0
004D: @drv2
0227: $540 963@
0085: 964@ 963@
000A: 964@ 30
00D6: 0
001D: 963@ 960@
004D: @drv1
0085: 960@ 963@

:drv1
00D6: 0
001D: 960@ 964@
004D: @drv9
0085: 960@ 963@
0085: 965@ 961@
000A: 965@ %d
040D: 3
03CF: 3 965@
0006: 962@ 1
0051:

:drv2
00D6: 0
0039: 962@ 1
004D: @drv3
00D6: 0
03D0: 3
004D: @drv9
03D1: 3
%s0006: 962@ 2
0051:

:drv3
00D6: 0
03D2: 3
004D: @drv9
000A: 961@ 1
0006: 962@ 0

:drv9
0051:
""" % (NUM["SWE1_AF"], say)


def weight(t):
    """29: the talk about the weight on the bike, after the last line of the ride there, while the train is not reached (88@ is not 3)"""
    q = re.search(r"\n02E2: \$516 85\n\n:L\d+\n0050: @(L\d+)\n\n:(L\d+)\n00D6: 0\n0039: 88@ 3\n", t)
    out, behind, new = q[1], q[2], ""
    for k, x in enumerate(("SMO3_DA", "SMO3_DB", "SMO3_DC", "SMO3_DD", "SMO3_DE")):
        new += """00D6: 1
0039: 118@ %d
0039: 119@ 0
004D: @kg%d
00D6: 0
8039: 88@ 3
004D: @kg%d
%s04AF: 136@ %d
05AA: 137@s '%s'
0050: @%s

:kg%d
""" % (7 + k, k, k, "00D6: 0\n0019: 41@ 18000\n004D: @kg0\n" if not k else "", NUM[x], x, out, k)
    return once(t, "0050: @%s\n\n:%s" % (out, behind), "0050: @%s\n\n:kg\n%s\n:%s" % (out, new, behind))


def more(m, t):
    if m == 11:
        t = extra.intro1(t)                     # first: it counts lines
        return bikes(t)
    if m == 13:
        return drive(t)
    if m == 26:                                 # Ryder pays: a turn more in the talk
        q = re.search(r"\n0871: 57@ 4 0 @(L\d+) 0 @(L\d+) 1 @(L\d+) 2 @(L\d+) 3 @(L\d+)( -1 @\1){3}\n", t)
        end, last = q[1], q[5]
        t = once(t, q[0].strip("\n"), "0871: 57@ 5 0 @%s 0 @%s 1 @%s 2 @%s 3 @pays 4 @%s -1 @%s -1 @%s" % (end, *q.groups()[1:4], last, end, end))
        said = re.search(r"\n(05A9: s\$4164 'RYD2_TC'\n04AE: \$4172 33878\n(004F: \S+) \$524 0 1 1 1)\n", t)
        t = once(t, said[1], said[1] + "\n040D: 2\n03CF: 2 %d" % NUM["RYD2_TD"])
        t = once(t, ":" + last, ":pays\n05A9: s$4164 'RYD2_TD'\n04AE: $4172 %d\n%s $524 0 1 2 1\n000A: 57@ 1\n0006: 62@ 0\n0002: @%s\n\n:%s" % (NUM["RYD2_TD"], said[2], end, last))
        return once(t, "0019: 57@ 3", "0019: 57@ 4")
    if m == 29:
        return weight(t)
    if m == 33:
        return extra.strap3(t)
    if m == 34:                                 # "Steady, here they come!" goes before "Dump on them fools!": there was a place too many
        t = extra.music5(t)
        t = once(t, "05AA: 123@s 'LOC4_AE'", "05AA: 123@s 'LOC4_AD'\n05AA: 125@s 'LOC4_AE'")
        t = once(t, "04AF: 138@ 22204", "04AF: 138@ 22203\n04AF: 139@ 22204")
        return once(t, "0006: 115@ 2\n0006: 116@ 4", "0006: 115@ 2\n0006: 116@ 5")
    if m == 37:
        return insert(t, "04AF: 114@ 15832\n05AA: 115@s 'FIN1_GG'\n0050: @L66604", "FIN1_GF", 15831, "114@", "115@s", 966, "186@", 4,
                      "0050: @L66604", "04AF: 114@ 15830\n05AA: 115@s 'FIN1_GE'")
    if m == 57:
        t = once(t, "05AA: 125@s 'WUZ4_OA'\n05AA: 127@s 'WUZ4_ZA'\n04AF: 137@ 44244\n04AF: 138@ 44247\n0006: 143@ 2",
                 "05AA: 125@s 'WUZ4_OA'\n05AA: 127@s 'WUZ4_OB'\n05AA: 129@s 'WUZ4_ZA'\n04AF: 137@ 44244\n04AF: 138@ 44245\n04AF: 139@ 44247\n0006: 143@ 3")
        return t
    if m == 64:                                 # the empty places of the talk on the roof
        t = once(t, "05AA: 144@s 'SYN5_GZ'", "05AA: 144@s 'SYN5_GZ'\n05AA: 146@s 'SYN5_GB'\n05AA: 154@s 'SYN5_GF'\n05AA: 156@s 'SYN5_GG'")
        t = once(t, "04AF: 176@ 39648", "04AF: 176@ 39648\n04AF: 177@ 39632\n04AF: 181@ 39636\n04AF: 182@ 39637")
        t = once(t, "0006: 140@ 7\n0006: 142@ 0\n0006: 143@ 1", "0006: 140@ 7\n0006: 142@ 0\n0006: 143@ 2")
        return once(t, "0006: 140@ 7\n0006: 142@ 3\n0006: 143@ 5", "0006: 140@ 7\n0006: 142@ 3\n0006: 143@ 7")
    if m == 69:                                 # Cesar's last word of the talk in the car, both times
        for k, first in enumerate(("L33866", "L34415")):
            q = re.search(r"\n0871: 163@ 4 1 @(%s) 0 @(\w+) 1 @(\w+) 2 @(\w+) 3 @(\w+) -1 @(\w+) -1 @\w+ -1 @\w+\n" % first, t)
            end = q[6]
            t = t.replace(q[0], "\n0871: 163@ 5 1 @%s 0 @%s 1 @%s 2 @%s 3 @%s 4 @cops%d -1 @%s -1 @%s\n" % (*q.groups()[:5], k, end, end), 1)
            i = t.index("\n:%s\n" % q[5]); body = t[i:t.index("\n\n", i)]
            assert "'STL4_LD'" in body and "37028" in body
            t = t[:i] + body.replace(":" + q[5], ":cops%d" % k).replace("STL4_LD", "STL4_LE").replace("37028", "37029") + "\n" + t[i:]
        return t
    if m == 108:
        return extra.riot1(t)
    if m == 109:                                # places 6 and 7 of the table were empty
        t = once(t, "05AA: 207@s 'ROT2_DF'", "05AA: 207@s 'ROT2_DF'\n05AA: 209@s 'ROT2_DH'")
        t = once(t, "04AF: 246@ 33029", "04AF: 246@ 33029\n04AF: 247@ 33030")
        return once(t, "0006: 193@ 4\n0006: 194@ 5\n0006: 196@ 6", "0006: 193@ 4\n0006: 194@ 5\n0006: 196@ 7")
    if m == 110:
        return insert(t, "04AF: 133@ 33207\n05AA: 134@s 'ROT4_BE'\n0050: @L31501", "ROT4_BD", 33206, "133@", "134@s", 966, "201@", 5,
                      "0050: @L31501", "04AF: 133@ 33205\n05AA: 134@s 'ROT4_BC'")
    return t


def part(m):
    def f(t):
        t = more(m, t)
        for k, (g, x) in enumerate((PICK[m].split()[0], x) for x in PICK[m].split()[1:]) if m in PICK else ():
            a, cut = x.split(":")
            t = pick(t, g + "_" + a, [g + "_" + c for c in cut.split(",")], VAR + k)
        return t
    return f


PARTS = {m: part(m) for m in sorted({*PICK, 11, 13, 26, 29, 33, 34, 37, 57, 64, 69, 108, 109, 110})}


def fill(n):
    """n bytes of harmless commands the exporter can read, in place of a run of empty ones (not p.MARK: that one is ten bytes)"""
    return bytes.fromhex("d6000406") * ((n - 2) // 4) + bytes.fromhex("e603") * (1 + (n - 2) % 4 // 2)


def main(scm, img, scm_out, img_out, *earlier):
    """earlier: the PS3's own mainPS3.scm and every version between it and SCM: where a mission once began, the one before it ends"""
    d, tmp = bytearray(open(scm, "rb").read()), scm_out + ".tmp"
    size, tab, at = p.table(d)
    old = [p.table(open(f, "rb").read()) for f in earlier]
    assert old and all(x[0] == size for x in old)
    starts = sorted({len(d), *at, *(a for x in old for a in x[2])})
    c, new, runs = bytearray(d[:min(at)]), [], set()        # a copy without the old bodies of moved missions, only to work on
    for m, a in enumerate(at):
        b = bytes(d[a:min(x for x in starts if x > a)])
        for q in re.finditer(rb"(?<=\xdc\x00\x04\x00)\x00{12,}(?=\xd6\x00\x04)", b) if m in PARTS else ():
            n = q.end() - q.start()             # longer runs than ps2scenes.py knows: commands another patch emptied
            assert n % 2 == 0 and fill(n) not in d
            runs.add(n)
            b = b[:q.start()] + fill(n) + b[q.end():]
        new.append(len(c))
        c += b
    p.struct.pack_into("<%dI" % len(new), c, tab, *new)
    open(tmp, "wb").write(c)
    p.PARTS, p.values = PARTS, lambda: ()
    p.main(tmp, img, tmp + "2", img_out)
    c, big = open(tmp + "2", "rb").read(), 0
    for m in PARTS:                             # into the file as it was: the changed missions at the end, nothing else moves
        b = p.body(c, m)
        for n in runs:
            b = b.replace(fill(n), bytes(n))
        p.struct.pack_into("<I", d, tab + 4 * m, len(d))
        d += b
        big = max(big, len(b))
    os.remove(tmp), os.remove(tmp + "2")
    head = tab - 12                             # the largest mission, before the number of missions
    assert p.u("<I", d, head)[0] == 68454 or p.u("<I", d, head)[0] >= 60000, "header"
    if big > p.u("<I", d, head)[0]:
        p.struct.pack_into("<I", d, head, big)
    print("largest changed mission", big, "header", p.u("<I", d, head)[0])
    open(scm_out, "wb").write(d)


if __name__ == "__main__":
    main(*sys.argv[1:])
