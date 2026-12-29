"""Unused lines whose place is certain: a gap or an end in a conversation the mission already plays.
No original instruction moves: one 7-byte command becomes a 7-byte jump to new commands behind the mission's end."""
def one(t,a,b,after=None):
    i=t.index(after) if after else 0; j=t.index(a,i); assert after or t.count(a)==1,(t.count(a),a); return t[:j]+b+t[j+len(a):]
def line(t,start,*want):
    """the first line after `start` that is one of the mission's own commands"""
    i=t.index(start); j=t.index(want[0],i); assert j-i<1500,(start,want); return j
def cmd(t,label,code):
    """replace the command `code` (no name) inside the block of `label`; gives the text"""
    L=t.split('\n'); i=L.index(':'+label); 
    for k in range(i+1,len(L)):
        if L[k].startswith(':'): raise SystemExit('not in the block: '+code)
        op,_,rest=L[k].partition(':'); args=rest.split(' ',1)[1] if ' ' in rest else ''
        if op+' '+args==code: return L,k
def jump(t,label,code,name,new):
    L,k=cmd(t,label,code); L[k]='0002: @'+name; return '\n'.join(L).rstrip('\n')+'\n\n:'+name+'\n'+new.strip()+'\n'
def intro1(t):       # Smokes's and Ryder's taunts on the bikes: I, (J), K
    t=jump(t,'L854','0002 @L912','x_int1bj','''
05A9: s$31380 'INT1_BJ'
05A9: s$31388 'INT1_BK'
04AF: 102@ 20026
04AF: 103@ 20027
0006: 71@ 2
0002: @L912''')
    L=t.split('\n')
    for i in (2017,2976):                       # "both lines spoken" is now "all three spoken"
        assert L[i].endswith(' 94@ 1') and L[i].startswith('0019:'),L[i]; L[i]=L[i][:-1]+'2'
    return '\n'.join(L)
def strap3(t):       # Madd Dogg's manager begging in the sinking car: B to L, (M)
    return jump(t,'L24951','0006 228@ 10','x_loc3em','''
05AA: 206@s 'LOC3_EM'
04AF: 224@ 22023
0006: 228@ 11
0002: @L25196''')
def music5(t):       # after the party: A to E, (F), G
    return jump(t,'L17952','0006 144@ 6','x_loc4bf','''
05AA: 127@s 'LOC4_BF'
05AA: 129@s 'LOC4_BG'
04AF: 140@ 22213
04AF: 141@ 22214
0006: 144@ 7
0002: @L18109''')
def riot1(t):        # Sweet back in Grove Street: (A, B), C to F
    return jump(t,'L5300','0006 97@ 4','x_rot1ha','''
05AA: 52@s 'ROT1_HA'
05AA: 54@s 'ROT1_HB'
05AA: 56@s 'ROT1_HC'
05AA: 58@s 'ROT1_HD'
05AA: 60@s 'ROT1_HE'
05AA: 62@s 'ROT1_HF'
04AF: 82@ 32842
04AF: 83@ 32843
04AF: 84@ 32844
04AF: 85@ 32845
04AF: 86@ 32846
04AF: 87@ 32847
0006: 97@ 6
0002: @L5421''')
ALL={11:intro1,33:strap3,34:music5,108:riot1}
