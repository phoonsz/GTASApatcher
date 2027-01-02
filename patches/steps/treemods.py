"""The pictures of the far trees (patch_fartrees.py), made from the models and textures of the player's own game: 113 trees from the side, 64 x 128 points
each (the rare and small ones 32 x 64), in one picture of 1024 x 2048: in the
light of day, below that in the light of night, below that the same shapes in white, for the fog. Each point has the light that the game gives the model there.
All colours are multiplied by alpha: patch_fartrees.py blends them with ONE, 1 - alpha. Nothing but Python: a small painter with depth, 3 x 3 samples a point."""
import math, os, re, struct

W_, H_, SS = 64, 128, 3
WIDE = "vbg_fir_copse sm_veg_tree7vbig elmtreegrn2_hi sm_veg_tree4_vbig veg_bevtree1 sm_vegvbbig sm_vegvbbigbrn elmsparse_hi".split()      # 128 x 128 points, in the last quarter of the picture: as in patch_fartrees.py
FULL = 47                # so many lines of trees.txt have a whole cell, the others a quarter: as in patch_fartrees.py


def chunks(b,a,e):
    while a+12<=e:
        t,n,_=struct.unpack_from("<III",b,a); yield t,a+12,n
        if t==0: return
        a+=12+n
def read(b):
    """[(texture, triangles)] : corner = (x,y,z,u,v,(r,g,b,a),(night))"""
    def find(t,a,e): return next(((x,n) for k,x,n in chunks(b,a,e) if k==t),None)
    a,n=find(0x10,0,len(b)); gl,gn=find(0x1a,a,a+n); out=[]
    for k,g,n in chunks(b,gl,gl+gn):
        if k!=0xf: continue
        flags,tris,verts=struct.unpack_from("<I2I",b,g+12); m,mn=find(8,g,g+n); mats=[]
        for t,x,c in chunks(b,m,m+mn):
            if t==7:
                tx=find(6,x,x+c); name=""
                if tx:
                    s=find(2,tx[0],tx[0]+tx[1]); name=b[s[0]:s[0]+s[1]].split(b"\0")[0].decode().lower()
                col=struct.unpack_from("<4B",b,x+12+4); mats.append((name,col,struct.unpack_from("<f",b,x+12+16)[0]))
        ex=[(x,c) for t,x,c in chunks(b,g,g+n) if t==3][-1]; bm=find(0x50e,*ex[:1],ex[0]+ex[1]); nat=b.index(struct.pack("<I",0x510),ex[0])+12
        cnt,=struct.unpack_from("<I",b,nat); at=nat+4+24*cnt; night=cnt>3
        V=[]
        for i in range(verts):
            o=at+24*i; x,y,z,u,v=struct.unpack_from("<3f2h",b,o); V.append((x,y,z,u/512,v/512,struct.unpack_from("<4B",b,o+16),struct.unpack_from("<4B",b,o+20)))
        strip,nm,tot=struct.unpack_from("<3I",b,bm[0]); o=bm[0]+12; wide=4 if bm[1]>=12+8*nm+4*tot else 2
        for _ in range(nm):
            c,mi=struct.unpack_from("<2I",b,o); o+=8; I=struct.unpack_from("<%d%s"%(c,"IH"[wide==2]),b,o); o+=c*wide
            T=[(I[j],I[j+1],I[j+2]) for j in (range(c-2) if strip else range(0,c,3))]
            out.append((mats[mi],[tuple(V[q] for q in t) for t in T if len(set(t))==3]))
    return out

def raster(mesh,tex,box,W_=W_,H_=H_):
    """supersampled: mesh [(mat,tris)], tex name->(w,h,rgba); box (R,z0,z1). Two passes as the game: solid texels (alpha>=.5) with depth; then the soft ones on top, far first"""
    R,z0,z1=box; w,h=W_*SS,H_*SS; sx,sz=w/(2*R),h/(z1-z0); N=w*h; dep=[1e9]*N; col=[None]*N; soft={}
    for (name,mc,_),tris in mesh:
        t=tex.get(name)
        if not t: continue
        tw,th,px=t
        for tri in tris:
            p=[((v[0]+R)*sx,(z1-v[2])*sz,v[1],v[3],v[4],*v[5][:3],*v[6][:3]) for v in tri]
            (x0,y0,*a),(x1,y1,*b),(x2,y2,*c)=p; ar=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
            if abs(ar)<1e-6: continue
            ia=1/ar; lo=max(0,math.ceil(min(y0,y1,y2)-.5)); hi=min(h-1,math.floor(max(y0,y1,y2)-.5)); xl=max(0,math.ceil(min(x0,x1,x2)-.5)); xh=min(w-1,math.floor(max(x0,x1,x2)-.5))
            for y in range(lo,hi+1):
                Y=y+.5; row=y*w                            # edge functions, linear in x
                e0=((x1)*(y2-Y)-(x2)*(y1-Y))*ia; d0=((y1-Y)-(y2-Y))*ia
                e1=((x2)*(y0-Y)-(x0)*(y2-Y))*ia; d1=((y2-Y)-(y0-Y))*ia
                l,r=xl,xh
                for e,g in((e0,d0),(e1,d1),(1-e0-e1,-d0-d1)):
                    if g>1e-12: l=max(l,math.ceil(-e/g-.5))
                    elif g<-1e-12: r=min(r,math.floor(-e/g-.5))
                    elif e<0: r=-1
                for x in range(l,r+1):
                    X=x+.5; q0=e0+d0*X; q1=e1+d1*X; q2=1-q0-q1
                    z=a[0]*q0+b[0]*q1+c[0]*q2; i=row+x
                    if z>=dep[i]: continue
                    u=int((a[1]*q0+b[1]*q1+c[1]*q2)*tw)%tw; v=int((a[2]*q0+b[2]*q1+c[2]*q2)*th)%th; k=(v*tw+u)*4; al=px[k+3]
                    if al<26: continue
                    s=[a[j]*q0+b[j]*q1+c[j]*q2 for j in range(3,9)]
                    if al>=128: dep[i]=z; col[i]=(px[k]*mc[0]/255,px[k+1]*mc[1]/255,px[k+2]*mc[2]/255,s)
                    else: soft.setdefault(i,[]).append((z,al/255,px[k],px[k+1],px[k+2],s))
    return dep,col,soft
def lit(mesh,tex,box,W_=W_,H_=H_):
    """[by day, by night], each a point's (r, g, b, alpha): colour x alpha in the light of the game's buildings, min(255, vertex colour x 0.50235 + ambient) / 128 (docs/PS2-BUILDING-LIGHTING.md)"""
    dep,col,soft=raster(mesh,tex,box,W_,H_); w=W_*SS; both=[]
    for o,amb in((0,10),(3,21)):
        L=lambda v:min(255.,max(0.,v*.50235+amb))/128; out=[]
        for Y in range(H_):
            for X in range(W_):
                r=g=b=al=0.
                for j in range(SS):
                    for i in range(SS):
                        k=(Y*SS+j)*w+X*SS+i; c=col[k]; cr=cg=cb=ca=0.
                        if c: q=c[3]; cr,cg,cb,ca=c[0]*L(q[o]),c[1]*L(q[o+1]),c[2]*L(q[o+2]),1.
                        for z,sa,pr,pg,pb,q in sorted(soft.get(k,()),key=lambda x:-x[0]):
                            if z<dep[k]: cr+=(pr*L(q[o])-cr)*sa; cg+=(pg*L(q[o+1])-cg)*sa; cb+=(pb*L(q[o+2])-cb)*sa; ca+=(1-ca)*sa
                        r+=cr; g+=cg; b+=cb; al+=ca
                out.append((r/SS/SS,g/SS/SS,b/SS/SS,al*255/SS/SS))
        both.append(out)
    return both
def light(mesh,tex,box,W_=W_,H_=H_):
    """for trees.txt: how bright the two pictures are (1/255 of what is painted), and the mean of the vertex colours that are seen"""
    both=lit(mesh,tex,box,W_,H_); _,col,_=raster(mesh,tex,box,W_,H_); out=[]
    for pic in both:
        v=sorted(max(p[:3]) for p in pic if p[3]>8); out.append(max(8,min(255,math.ceil(v[int(len(v)*.995)] if v else 8))))
    for o in(0,3):
        n=d=0.
        for c in col:
            if c: k=c[0]+c[1]+c[2]+1; n+=k*min(255,sum(c[3][o:o+3])/3); d+=k
        out.append(max(1,min(255,round(n/max(d,1)))))
    return out
def cell(mesh,tex,box,gain,W_=W_,H_=H_):
    """RGBA by day and by night, stretched to the full range: patch_fartrees.py draws them with that brightness"""
    return [bytes(min(255,int(v*(255/gain[o] if k<3 else 1)+.5)) for p in pic for k,v in enumerate(p)) for o,pic in enumerate(lit(mesh,tex,box,W_,H_))]


def names(scripts):
    """[(model, half the width, low, top, brightness by day, by night)] in the order of the cells"""
    rows = [l.split() for l in open(os.path.join(scripts, "fartrees", "trees.txt")) if not l.startswith("#")]
    return [(r[0], *map(float, r[1:6])) for r in rows]


def size(i, name):
    """points of the picture of line i of trees.txt"""
    return (2 * W_, H_) if name in WIDE else (W_, H_) if i < FULL else (W_ // 2, H_ // 2)


def models(z, scripts):
    """{model: its meshes} out of an open gta3.img"""
    want = {n[0] + ".dff" for n in names(scripts)}
    count = struct.unpack("<4sI", z.read(8))[1]; table = z.read(32 * count); at = []
    for i in range(count):
        n = table[32 * i + 8:32 * i + 32].split(b"\0")[0].decode("latin1").lower()
        if n in want: at.append((*struct.unpack_from("<IH", table, 32 * i), n[:-4]))
    out = {}
    for pos, size, n in sorted(at):
        z.seek(pos * 2048); out[n] = read(z.read(size * 2048))
    return out


def half(b):
    """1024 x 2048 to 512 x 1024: near enough to need more points, a tree is the game's own model"""
    out = bytearray(512 * 1024 * 4)
    for y in range(1024):
        a, c, o = b[y * 8192:y * 8192 + 4096], b[y * 8192 + 4096:y * 8192 + 8192], y * 2048
        for k in range(4): out[o + k:o + 2048:4] = bytes(p + q + r + s + 2 >> 2 for p, q, r, s in zip(a[k::8], a[k + 4::8], c[k::8], c[k + 4::8]))
    return bytes(out)


def picture(meshes, textures, scripts, tick=lambda n: None):
    """RGBA of 512 x 1024 (cells of 32 x 64), painted twice as large: the trees by day, by night, their shapes in white, and a quarter with the widest trees"""
    sheets, last = [bytearray(1024 * 512 * 4) for _ in range(2)], bytearray(1024 * 512 * 4)
    for i, (n, *v) in enumerate(names(scripts)):
        if n not in meshes: raise RuntimeError("the game has no model " + n)
        w, h = size(i, n)
        if n in WIDE:
            q = WIDE.index(n); both = cell(meshes[n], textures, v[:3], v[3:5], w, h); white = bytearray(both[0])
            for k in range(3): white[k::4] = both[0][3::4]
            for p, c in enumerate((*both, white)):
                for y in range(h):
                    o = ((q // 2 * 128 + y) * 1024 + q % 2 * 384 + p * 128) * 4; last[o:o + w * 4] = c[y * w * 4:(y + 1) * w * 4]
            tick(i + 1); continue
        k = i - FULL; at = i if k < 0 else FULL + k // 4
        left, top = at % 16 * W_ + (k % 2 * w if k >= 0 else 0), at // 16 * H_ + (k % 4 // 2 * h if k >= 0 else 0)
        for sheet, c in zip(sheets, cell(meshes[n], textures, v[:3], v[3:5], w, h)):
            for y in range(h):
                o = ((top + y) * 1024 + left) * 4; sheet[o:o + w * 4] = c[y * w * 4:(y + 1) * w * 4]
        tick(i + 1)
    white = bytearray(1024 * 512 * 4)
    for k in range(4): white[k::4] = sheets[0][3::4]
    return half(sheets[0] + sheets[1] + white + last)
