"""dates.py: the lines of the girlfriends that were recorded and are in the game's own voice tables, but that no script asks for.
edit(text) changes the exported text of the streamed script GFDATE (gf_date). No original command moves: a 7-byte command
becomes a jump to new code behind the script's end. New use of the script's variables: 33@ (bits: 0 meal place said, 1 club said,
2 dance offered) and 35@ (her next line); nothing else in the script touches them.

  line (global speech context)              where
  274 GFRIEND_LIKE_MEAL_DEST   + GF_0063    meal date: near a place of a kind she likes (the game's own test, bits 2, 3, 5)
  275 GFRIEND_LIKE_CLUB_DEST                dance date: near a club
  276 GFRIEND_OFFER_DANCE      + GF_0064    dance date: inside the club
  297 GFRIEND_LEFT_BEHIND                   the player leaves her on the way (the game's help GF_H017 stays)
  143/142/141 MEET_GFRIEND_AGAIN_YES/NO/MAYBE   CJ's answer to her 292 MEET_AGAIN, asked with the game's own TALK_1 help
  295 GFRIEND_GOODBYE_HAPPY, 299 GFRIEND_GOODBYE  her goodbye after the answer; 299 too after CJ says no to going in
  308 GFRIEND_REJECT_DATE                   she turns the date down (after 316 / 317), not Millie: she has no such recording
Left out on purpose: every line and scene of a sexual kind. Left for later, place not certain: 304/305 radio, 307 fight,
261/262 + CJ's 9 (asking for a date on the phone)."""

import re

# the game's own map marks of this script (sub L18228) and the kind of place at each one's door (entrances of the map files)
DINER = [(2862.0, -1439.0), (384.6615, -1819.5294), (-1699.0, 1380.0), (-2524.0, 1216.0), (1376.892, 2327.792), (2368.058, 1983.185),
         (292.865, -195.47), (681.544, -473.494), (-1941.5165, 2379.6719), (-53.867, 1189.297)]
BAR = [(2317.0, -1645.0), (1837.0, -1682.0), (-2241.0, -88.0), (-2551.115, 193.657), (2441.145, 2065.145), (-85.2583, 1378.9913)]
REST = [(415.3947, -1431.0171), (-2463.0, 132.0), (-1885.0, 747.0), (1693.0, 2208.0), (2490.666, 2065.145), (-857.14, 1537.2772)]
CLUB = [(1837.0, -1682.0), (-2551.115, 193.657), (2507.44, 1242.31)]
NEAR = 30.0


def near(places):
    # AND_OR: 8 conditions at most; n conditions joined by OR = 20 + n - 1
    assert len(places) <= 8
    return "00D6: %d\n" % (0 if len(places) == 1 else 19 + len(places)) + "".join(
        "00EC: $12 %s %s %s %s 0\n" % (x, y, NEAR, NEAR) for x, y in places)


def likes(bit, places, name, after):
    parts = [places[i:i + 8] for i in range(0, len(places), 8)]
    t = "00D6: 0\n08B4: $1504[$1552*6i] %d\n004D: @%s\n" % (bit, after)
    for i, p in enumerate(parts):
        miss = after if i == len(parts) - 1 else "%s_%d" % (name, i + 1)
        t += near(p) + "004D: @%s\n0002: @likes_place\n" % miss
        if miss != after:
            t += "\n:%s\n" % miss
    return t


def raw(s):
    """command names are only for reading: the exported text has numbers alone"""
    return re.sub(r"(?m)^([0-9A-F]{4}):\w+", r"\1:", s)


def once(t, old, new):
    old, new = raw(old), raw(new)
    assert t.count(old) == 1, (t.count(old), old)
    return t.replace(old, new)


def edit(t):
    # every frame of the date: her lines about the place
    t = once(t, ":L233\n0050:GOSUB @L30897\n", ":L233\n0050: @each_frame\n")
    # left behind
    t = once(t, "08BD:SET_LOCAL_VAR_BIT_CONST 3@ 7\n00BE:CLEAR_PRINTS\n03E6:CLEAR_HELP\n03E5:PRINT_HELP 'GF_H017'\n0050:GOSUB @L32959\n",
             "08BD:SET_LOCAL_VAR_BIT_CONST 3@ 7\n00BE:CLEAR_PRINTS\n03E6:CLEAR_HELP\n03E5:PRINT_HELP 'GF_H017'\n0050: @left_behind\n")
    # the club
    a = "08BA:SET_GLOBAL_VAR_BIT_CONST $26720 31\n000A:ADD_VAL_TO_INT_LVAR 2@ 1\n0002:GOTO @L15654\n"
    t = once(t, a, a.replace("0002:GOTO @L15654", "0002: @offer_dance"))
    # the goodbye: five more steps in the table of state 3, in places that were empty
    i = t.index("\n:L6227\n"); j = t.index("\n:L6355\n"); s = t[i:j]
    s = once(s, "0871:SWITCH_START 2@ 8 0 ", "0871:SWITCH_START 2@ 13 0 ")
    for n, l in ((8, "ask"), (9, "answer"), (10, "goodbye"), (11, "last_words"), (12, "reject")):
        assert " -1 @L7397" in s
        s = s.replace(" -1 @L7397", " %d @%s" % (n, l), 1)
    t = t[:i] + s + t[j:]
    a = "04AE:SET_VAR_INT_TO_CONSTANT $5032 292\n04AE:SET_VAR_INT_TO_CONSTANT $5036 241\n0006:SET_LVAR_INT 41@ 0\n"
    t = once(t, a, a.replace("0006:SET_LVAR_INT 41@ 0", "0002: @meet_again"))
    a = "04AE:SET_VAR_INT_TO_CONSTANT $5036 47\n0006:SET_LVAR_INT 41@ 0\n"
    t = once(t, a, a.replace("0006:SET_LVAR_INT 41@ 0", "0002: @coffee_no"))
    t = once(t, ":L6793\n0006:SET_LVAR_INT 41@ 0\n", ":L6793\n0002: @turned_down\n")
    assert t.rstrip().endswith("004E:") and "33@" not in t and "35@" not in t
    return t.rstrip("\n") + "\n" + NEW


QUIET = "0038: $5032 -1\n0038: $5036 -1\n0038: $5028 0\n"      # nobody has a line waiting
SILENT = QUIET + "894D: 0@\n894D: $12\n"                        # and nobody is speaking

NEW = """
:each_frame
00D6: 7
88B7: 3@ 1
88B7: 3@ 2
88B7: 3@ 7
88B4: $1556 22
06EE: 0@ $44
%s004D: @L30897
00D6: 1
08B4: $1556 11
88B7: 33@ 0
004D: @club_near
""" % QUIET + likes(2, DINER, "diner", "bars") + "\n:bars\n" + likes(3, BAR, "bar", "restaurants") + \
"\n:restaurants\n" + likes(5, REST, "rest", "L30897") + """
:likes_place
08BD: 33@ 0
04AE: $5032 274
00BC: 'GF_0063' 5000 1
0002: @L30897

:club_near
00D6: 1
08B4: $1556 13
88B7: 33@ 1
004D: @L30897
""" + near(CLUB) + """004D: @L30897
08BD: 33@ 1
04AE: $5032 275
0002: @L30897

:offer_dance
00D6: 0
88B7: 33@ 2
004D: @L15654
08BD: 33@ 2
04AE: $5032 276
00BC: 'GF_0064' 5000 1
0002: @L15654

:left_behind
00D6: 0
8118: 0@
004D: @L32959
09D5: 0@ 297 0 1 0 $5040
0002: @L32959

:meet_again
0004: $5036 -1
0006: 41@ 0
0006: 2@ 8
0002: @L6996

:ask
00D6: 5
0029: 41@ 1000
""" + SILENT + """004D: @ask_late
0002: @ask_now

:ask_late
00D6: 0
0029: 41@ 8000
004D: @L7397

:ask_now
0A78: 'TALK_1' 0
0A79: 'TALK_1X' 0
0006: 41@ 0
0006: 2@ 9
0002: @L7397

:answer
0A52: 105
00D6: 0
0A52: 110
004D: @answer_no
04AE: $5036 143
0006: 35@ 295
0002: @answered

:answer_no
00D6: 0
0A52: 111
004D: @answer_none
04AE: $5036 142
0006: 35@ 299
0002: @answered

:answer_none
00D6: 0
0029: 41@ 8000
004D: @L7397
04AE: $5036 141
0006: 35@ 299

:answered
00BE:
03E6:
0004: $5032 -2
0006: 41@ 0
0006: 2@ 10
0002: @L7397

:coffee_no
0006: 35@ 299
0006: 41@ 0
0006: 2@ 10
0002: @L7290

:goodbye
00D6: 5
0029: 41@ 1000
""" + SILENT + """004D: @goodbye_late
0002: @goodbye_now

:goodbye_late
00D6: 0
0029: 41@ 8000
004D: @L7397

:goodbye_now
008A: $5032 35@
04AE: $5036 241
0006: 41@ 0
0006: 2@ 11
0002: @L7397

:last_words
00D6: 5
0029: 41@ 1000
""" + SILENT + """004D: @last_late
0002: @date_over

:last_late
00D6: 0
0029: 41@ 9000
004D: @L7397

:date_over
0006: 25@ 0
0006: 41@ 0
0006: 2@ 6
0002: @L7397

:turned_down
0006: 41@ 0
00D6: 2
08B7: 3@ 16
8038: $1432[$1552*6i] -100
8038: $1552 5
004D: @turned_down_as_before
0006: 2@ 12
0002: @L7070

:turned_down_as_before
0006: 25@ 5000
0006: 2@ 6
0002: @L7070

:reject
00D6: 5
0029: 41@ 1000
""" + SILENT + """004D: @reject_late
0002: @reject_now

:reject_late
00D6: 0
0029: 41@ 8000
004D: @L7397

:reject_now
04AE: $5032 308
0006: 41@ 0
0006: 2@ 11
0002: @L7397
"""
