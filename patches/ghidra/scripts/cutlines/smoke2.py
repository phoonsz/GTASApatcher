"""Running Dog (mission 28): the unused lines of CJ and Big Smoke. Our own code; the sounds and subtitles are the game's."""
import re
TEXT,SOUND=400,430                       # locals nothing in the mission uses: 13 texts of 2 each, 13 sounds
def table(lines):
    o=[]
    for i,(k,s) in enumerate(lines):
        o+=["05AA: %d@s 'SMO2_%s'"%(TEXT+2*i,k),"04AF: %d@ %d"%(SOUND+i,s)]
    return o+["0006: 167@ %d"%len(lines),"0002: @L10523"]
seq=lambda ks,first:[(k,first+i) for i,k in enumerate(ks.split())]
DRIVE=seq('AA AB BA BB BC BD BE BF BG BH BJ BK BL',35201)
HOME=seq('GA GB GC GD GE GF GG GH GJ GK GL',35225)
BYE=seq('HA HB HC HD HE',35236)
def edit(t):
    def rep(a,b,n=1):
        nonlocal t
        assert t.count(a)==n,(t.count(a),a); t=t.replace(a,b)
    used={int(x) for x in re.findall(r'(?<![\w$])(\d+)@',t)}; assert not used&(set(range(300,310))|set(range(TEXT,TEXT+26))|set(range(SOUND,SOUND+13))),sorted(used)[-9:]
    # the conversation being played reads the longer table
    i=t.index(':L9988\n'); j=t.index(':L10286\n'); part=t[i:j].replace('138@s','%d@s'%TEXT).replace('156@','%d@'%SOUND); t=t[:i]+part+t[j:]
    i=t.index(':L10286\n'); j=t.index(':L10516\n'); t=t[:i]+':L10286\n'+'\n'.join(table(DRIVE))+'\n\n:home\n'+'\n'.join(table(HOME))+'\n\n:bye\n'+'\n'.join(table(BYE))+'\n\n'+t[j:]
    rep('0871: 169@ 3 1 @L10516 0 @L9988 1 @L10137 2 @L10286 -1 @L10523 -1 @L10523 -1 @L10523 -1 @L10523','0871: 169@ 5 1 @L10516 0 @L9988 1 @L10137 2 @L10286 3 @home 4 @bye -1 @L10523 -1 @L10523')
    rep('156@[166@*9i]','%d@[166@*13i]'%SOUND); rep('138@[166@*9s]','%d@[166@*13s]'%TEXT)
    # the dealer is dead: Smoke wants to go home
    rep(':L5073\n0002: @L11384\n',':L5073\n0002: @ride\n')
    t=t.rstrip()+'''

:ride
0110: $8
0164: 193@
00D6: 0
8118: 43@
004D: @L11384
0006: 303@ 0 ; 1: Smoke's car is there again: the scene in the park deletes it
0006: 300@ 0 ; 1: both in the car, on the way
0006: 301@ 0 ; 1: Smoke was told to get in
0006: 302@ 0 ; 1: they are talking
0187: 43@ 191@
07E0: 191@ 1
00BC: 'SMK2_3' 5000 0

:ride_loop
0001: 0
00D6: 0
8118: 43@
004D: @L11384 ; without Smoke or his car the mission passes as it always did
00D6: 0
0039: 303@ 0
004D: @ride_car
00D6: 0
00F2: $12 43@ 100.0 100.0 0
004D: @ride_loop
0395: 2453.7 -1408.14 23.68 6.0 0
0674: 466 "_A2TMFK_"
00A5: 466 2453.7 -1408.14 23.68 42@
0175: 42@ 0.0
0229: 42@ 98 14
0006: 303@ 1
0164: 191@
0186: 42@ 191@
07E0: 191@ 1
0002: @ride_loop

:ride_car
00D6: 0
8119: 42@
004D: @L11384

:ride_alive
00D6: 2
0039: 301@ 0
80DB: 43@ 42@
00F2: $12 43@ 30.0 30.0 0
004D: @ride_seats
05CA: 43@ 42@ -2 0
0006: 301@ 1

:ride_seats
00D6: 1
00DB: $12 42@
00DB: 43@ 42@
004D: @ride_out
00D6: 0
0039: 300@ 0
004D: @ride_talk
0164: 191@
018A: 44@ 45@ 46@ 192@
0006: 300@ 1
00D6: 0
0039: 302@ 0
004D: @ride_talk
0006: 302@ 1
0006: 169@ 3
0050: @L9925
0A09: 43@ 1

:ride_talk
00D6: 0
001D: 167@ 166@
004D: @ride_there
0050: @L10552

:ride_there
00D6: 0
0100: $12 44@ 45@ 46@ 4.0 4.0 2.0 1
004D: @ride_loop
0002: @farewell

:ride_out
00D6: 1
0039: 300@ 1
80DB: $12 42@
004D: @ride_loop
0164: 192@
0186: 42@ 191@
07E0: 191@ 1
00BC: 'SMK2_3' 5000 0
0006: 300@ 0
0002: @ride_loop

:farewell
01B4: $8 0
0164: 192@
0006: 169@ 4
0050: @L9925

:farewell_loop
0001: 0
00D6: 21
0118: 43@
0119: 42@
004D: @farewell_alive
01B4: $8 1
0002: @L11384

:farewell_alive
00D6: 0
001D: 167@ 166@
004D: @farewell_end
0050: @L10552
0002: @farewell_loop

:farewell_end
0A09: 43@ 0
05CD: 43@ 42@
01B4: $8 1
0006: 40@ 0

:getting_out
0001: 0
00D6: 21
0118: 43@
0119: 42@
004D: @still_out
0002: @L11384

:still_out
00D6: 21
80DB: 43@ 42@
0019: 40@ 6000
004D: @getting_out
0001: 300
00D6: 0
8118: 43@
004D: @L11384
05D3: 43@ 2070.87 -1703.01 12.55 4 12000 ; the path in front of his house
0006: 40@ 0

:to_the_path
0001: 0
00D6: 21
0118: 43@
80F2: $12 43@ 60.0 60.0 0
004D: @walks_on
0002: @L11384 ; the mission's end takes him away: only when he is at his door or nobody is near

:walks_on
00D6: 21
00FE: 43@ 2070.87 -1703.01 12.55 1.5 1.5 3.0 0
0019: 40@ 12000
004D: @to_the_path
05D3: 43@ 2065.4 -1703.4 13.1 4 10000 ; his door, where the game sends CJ when he visits
0006: 40@ 0

:to_the_door
0001: 0
00D6: 22
0118: 43@
80F2: $12 43@ 60.0 60.0 0
00FE: 43@ 2065.4 -1703.4 13.1 1.0 1.0 3.0 0
004D: @not_yet
0002: @L11384

:not_yet
00D6: 0
0019: 40@ 10000
004D: @to_the_door
0002: @L11384
'''
    return t
