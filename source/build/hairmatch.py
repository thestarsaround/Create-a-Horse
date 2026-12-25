"""Hairstyles for horses that lack some of their model's styles.
The strands come from the breed's plainest picture for that style; the colours come from the horse's own hair, looked up by place on the 3D model
(along the neck, and from root to tip), so streaks, dark roots and coloured ends land where they are on the horse itself.
Tufts on the chest, belly and chin take the horse's own tufts, else the coat around them. Ribbons, beads and flowers get the horse's accent colours."""
import os,re,json,struct,math,array,hashlib,collections
from PIL import ImageStat,Image,ImageDraw,ImageFilter,ImageChops,ImageMath
_ev=getattr(ImageMath,'unsafe_eval',None) or ImageMath.eval
NS,TT=26,12      # slices used to measure how long the hair is
Q=512
class Lib:
    def __init__(s,cat,out):s.cat=cat;s.out=out;s.mesh={};s.geo={};s.pics={};s.pl={};s.acc={}
    def pic(s,t):return Image.open(os.path.join(s.out,'textures',t+'.png'))
    def small(s,t):
        if t not in s.pics:
            im=s.pic(t);a=im.convert('RGBA').getchannel('A').resize((Q,Q),Image.BOX);s.pics[t]=(im.convert('RGB').resize((Q,Q),Image.BOX),a)
        return s.pics[t]
    def load(s,m):
        if m['id'] not in s.mesh:
            d=open(os.path.join(s.out,'models',m['id']+'.bin'),'rb').read();nv,ni=struct.unpack_from('<II',d);V=array.array('f');V.frombytes(d[8:8+nv*32]);I=array.array('I');I.frombytes(d[8+nv*32:8+nv*32+ni*4])
            lo,hi=m['lo'],m['hi'];ax=0 if hi[0]-lo[0]>hi[2]-lo[2] else 2;sx=2-ax
            B=sorted({i for p in m['parts'] if p['k']=='body' and p['n'].startswith(('HorseBody','Horse','Body')) for i in I[p['s']:p['s']+p['c']]}) or sorted({i for p in m['parts'] if p['k']=='body' for i in I[p['s']:p['s']+p['c']]})
            top=max(B,key=lambda v:V[v*8+1]);head=V[top*8+ax];far=lo[ax] if abs(head-lo[ax])>abs(head-hi[ax]) else hi[ax]
            A=lambda v:(V[v*8+ax]-head)/(far-head)
            cr=[None]*60          # height of the back and crest, per slice
            for v in B:
                if abs(V[v*8+sx])<.05:
                    k=int((A(v)+.2)/1.2*59)
                    if 0<=k<60 and (cr[k] is None or V[v*8+1]>cr[k]):cr[k]=V[v*8+1]
            last=next(c for c in cr if c is not None)
            for k in range(60):
                if cr[k] is None:cr[k]=last
                last=cr[k]
            grid=collections.defaultdict(list)
            for v in B:grid[tuple(int(math.floor(V[v*8+j]/.06)) for j in range(3))].append(v)
            cr=[sorted(cr[max(0,i-2):i+3])[len(cr[max(0,i-2):i+3])//2] for i in range(len(cr))]      # a slice without a point on the ridge would read as a deep dip
            s.mesh[m['id']]=dict(V=V,I=I,A=A,sx=sx,cr=cr,H=hi[1],grid=grid)
        return s.mesh[m['id']]
    def near(s,M,p):
        V=M['V'];c=[int(math.floor(x/.06)) for x in p];best=None
        for r in range(0,9):
            for i in range(-r,r+1):
                for j in range(-r,r+1):
                    for k in range(-r,r+1):
                        if max(abs(i),abs(j),abs(k))!=r:continue
                        for v in M['grid'].get((c[0]+i,c[1]+j,c[2]+k),()):
                            d=(V[v*8]-p[0])**2+(V[v*8+1]-p[1])**2+(V[v*8+2]-p[2])**2
                            if best is None or d<best[0]:best=(d,v)
            if best and best[0]<(r*.06)**2:break
        return best[1] if best else None
    def crest(s,M,a):k=max(0,min(58.99,(a+.2)/1.2*59));i=int(k);f=k-i;return M['cr'][i]*(1-f)+M['cr'][i+1]*f
    def geom(s,m,y):
        """every hair vertex of a style: 'm' mane (along, root-tip), 't' tail (root-tip) or 'f' tuft"""
        k=(m['id'],y)
        if k in s.geo:return s.geo[k]
        M=s.load(m);V,I,A=M['V'],M['I'],M['A'];T=[]
        for p in m['parts']:
            if p['k']=='hair' and str(p.get('y'))==str(y):T+=[tuple(I[i:i+3]) for i in range(p['s'],p['s']+p['c'],3)]
        par={}
        def f(a):
            while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
            return a
        P=lambda v:(round(V[v*8],3),round(V[v*8+1],3),round(V[v*8+2],3))
        for t in T:a,b,c=map(P,t);par[f(a)]=f(b);par[f(b)]=f(c)
        G=collections.defaultdict(set)
        for t in T:
            for v in t:G[f(P(v))].add(v)
        R={}
        for g in G.values():
            n=len(g);a=sum(A(v) for v in g)/n;cx=sum(V[v*8+M['sx']] for v in g)/n;ym=max(V[v*8+1] for v in g)
            r='t' if a>.58 else 'f' if s.crest(M,a)-ym>.12*M['H'] and abs(cx)<.05 and n>60 else 'm'
            for v in g:R[v]=r
        par2={}
        tl=[v for v in R if R[v]=='t']
        if tl:
            q=sorted(tl,key=A)[:max(4,len(tl)//40)];root=[sum(V[v*8+j] for v in q)/len(q) for j in range(3)]
            ds={v:math.dist(root,(V[v*8],V[v*8+1],V[v*8+2])) for v in tl};L=sorted(ds.values())[int(len(ds)*.98)] or 1
            yb=[[] for _ in range(TT)]
            for v in tl:yb[min(TT-1,int(ds[v]/L*TT))].append(V[v*8+1])
            lh=[(sorted(b)[len(b)//20],sorted(b)[-1-len(b)//20]) if len(b)>7 else None for b in yb];lh=grow(lh) or [(0,1)]*TT
            for v in tl:
                q=min(1,ds[v]/L);x=max(0,min(TT-1.001,q*TT-.5));i=int(x);l,h=(lh[i][j]*(1-x+i)+lh[i+1][j]*(x-i) for j in(0,1));par2[v]=(q,max(0,min(1,(V[v*8+1]-l)/max(.02,h-l))))
        mn=[v for v in R if R[v]=='m'];D={}
        if mn:
            bins=[[] for _ in range(NS)]
            for v in mn:
                a=A(v);sv=max(0,min(.999,(a+.12)/.62));d=math.hypot(V[v*8+1]-s.crest(M,a),V[v*8+M['sx']]);sv=sv if sv>.26 else sv+(.3-sv)*max(0,min(1,(d/M['H']-.15)/.08));D[v]=(sv,d)
            for t in T:         # measured all over the hair, not only at its corners: wide pieces have none in between
                if R[t[0]]!='m':continue
                c=[D[v] for v in t]
                for i in range(6):
                    for j in range(6-i):k=5-i-j;bins[min(NS-1,int(sum(x*q[0] for x,q in zip((i,j,k),c))/5*NS))].append(sum(x*q[1] for x,q in zip((i,j,k),c))/5)
            mx=[sorted(b)[int(len(b)*.95)] if len(b)>5 else None for b in bins];ok=[x for x in mx if x] or [.1]
            mx=[x or sum(ok)/len(ok) for x in mx];mx=[max(mx[max(0,i-1):i+2]) for i in range(NS)];mx=[max(.03,(mx[max(0,i-1)]+2*mx[i]+mx[min(NS-1,i+1)])/4) for i in range(NS)]
            for v,(sv,d) in D.items():
                x=max(0,min(NS-1.001,sv*NS-.5));i=int(x);par2[v]=(sv,min(1,d/(mx[i]*(1-x+i)+mx[i+1]*(x-i))))
        s.geo[k]=(T,R,par2);return s.geo[k]
    def mask(s,m,y,size=Q,kinds='mtf'):
        k=('mask',m['id'],y,size,kinds)
        if k not in s.geo:
            T,R,_=s.geom(m,y);V=s.load(m)['V'];o=Image.new('L',(size,size),0);D=ImageDraw.Draw(o)
            for t in T:
                if R[t[0]] in kinds:D.polygon(uvs(V,t,size),fill=255,outline=255)
            s.geo[k]=o
        return s.geo[k]
def uvs(V,t,n):
    fu=math.floor(min(V[v*8+6] for v in t)+1e-4);fv=math.floor(min(V[v*8+7] for v in t)+1e-4);return [((V[v*8+6]-fu)*n,(V[v*8+7]-fv)*n) for v in t]
def ycc(p):r,g,b=p[:3];return (.299*r+.587*g+.114*b,-.1687*r-.3313*g+.5*b+128,.5*r-.4187*g-.0813*b+128)
def mid(L):
    L=sorted(L);n=len(L);q=L[n//4:max(n//4+1,n-n//4)];return tuple(sum(x[i] for x in q)/len(q) for i in range(3))
def grow(row):       # fill empty places from their neighbours
    n=len(row);ok=[i for i in range(n) if row[i]]
    return [row[i] or row[min(ok,key=lambda j:abs(j-i))] for i in range(n)] if ok else None
def iqr(im,mask):
    h=im.histogram(mask);n=sum(h)
    if n<50:return None
    def q(f):
        a=0
        for v,c in enumerate(h):
            a+=c
            if a>=n*f:return v
    return q(.8)-q(.2)
def vivid(im,sat=95,val=60):
    h,sa,va=im.convert('HSV').split();return ImageChops.multiply(sa.point(lambda v:255 if v>sat else 0),va.point(lambda v:255 if v>val else 0))
def lerp(a,b,f):return tuple(x*(1-f)+y*f for x,y in zip(a,b))
def split(U,cs,n,most=24):          # a triangle in pieces of a few pixels, so what it carries runs smoothly
    k=max(1,min(most,int(max(math.dist(U[0],U[1]),math.dist(U[1],U[2]),math.dist(U[0],U[2]))/n)+1));P=lambda a,b:tuple(U[0][x]+(U[1][x]-U[0][x])*a/k+(U[2][x]-U[0][x])*b/k for x in(0,1));V=lambda a,b:tuple(cs[0][x]+(cs[1][x]-cs[0][x])*a/k+(cs[2][x]-cs[0][x])*b/k for x in range(len(cs[0])))
    for a in range(k):
        for b in range(k-a):
            yield (P(a,b),P(a+1,b),P(a,b+1)),V(a+1/3,b+1/3)
            if a+b<k-1:yield (P(a+1,b),P(a+1,b+1),P(a,b+1)),V(a+2/3,b+2/3)
def spread(im,ms,rs):       # carry colours past the edges of every piece, so no seam shows
    av=tuple(int(sum(v*c for v,c in enumerate(b.histogram(ms)))/max(1,sum(ms.histogram()[128:]))) for b in im.split());im=Image.composite(im,Image.new('RGB',im.size,av),ms)
    for r in rs:
        g=ms.filter(ImageFilter.GaussianBlur(r));ok=g.point(lambda v:255 if v>90 else 0);out=[]
        for b in im.split():
            e=_ev('convert(min(float(a)*255/max(float(g),1),255),"L")',a=ImageChops.multiply(b,ms).filter(ImageFilter.GaussianBlur(r)),g=g);out.append(Image.composite(b,Image.composite(e,b,ok),ms))
        im=Image.merge('RGB',out);ms=ImageChops.lighter(ms,ok)
    return im
def places(L,m,y,n):
    """for every pixel of a style's picture: which hair it is (mane 85, tail 170, tuft 255) and where on it"""
    k=('pl',m['id'],y,n)
    if k not in L.geo:
        T,R,P=L.geom(m,y);V=L.load(m)['V'];o=Image.new('RGB',(n,n));D=ImageDraw.Draw(o);ms=Image.new('L',(n,n));E=ImageDraw.Draw(ms);kind=Image.new('L',(n,n));F=ImageDraw.Draw(kind)
        for t in T:
            U=uvs(V,t,n);r=R[t[0]];F.polygon(U,fill={'m':85,'t':170,'f':255}[r],outline={'m':85,'t':170,'f':255}[r])
            for u,c in split(U,[(P[v][0]*255,P[v][1]*255) if r!='f' else (0,0) for v in t],n/256,90):c=(int(c[0]+.5),int(c[1]+.5),0);D.polygon(u,fill=c,outline=c);E.polygon(u,fill=255,outline=255)
        # blend the little pieces into one smooth slope, each hair piece by itself
        g=ms.filter(ImageFilter.GaussianBlur(n/280));z=Image.new('L',(n,n));bl=[Image.composite(_ev('convert(min(float(a)*255/max(float(g),1)+.5,255),"L")',a=Image.composite(b,z,ms).filter(ImageFilter.GaussianBlur(n/280)),g=g),b,ms) for b in o.split()];o=Image.merge('RGB',bl)
        kind=kind.filter(ImageFilter.MaxFilter(5));L.geo[k]=(spread(o,ms,(1.5,4)),kind)
    return L.geo[k]
def flow(L,m,y,im,g=256):
    """the way the painted strands run, on a g x g grid: for every spot of the hair a step towards its ends"""
    n=1024;q=n//16;Y=im.convert('L').resize((n,n),Image.LANCZOS);pl,kd=places(L,m,y,n);mk=kd.point(lambda v:255 if v in(85,170) else 0);o=lambda i,x,z:ImageChops.offset(i,x,z)
    gx=_ev('float(a)-float(b)',a=o(Y,-2,0),b=o(Y,2,0));gy=_ev('float(a)-float(b)',a=o(Y,0,-2),b=o(Y,0,2));w=mk.filter(ImageFilter.MinFilter(7));arr=lambda i:array.array('f',i.tobytes())
    J=[arr(_ev('a*b*float(w)/255',a=a,b=b,w=w).resize((q,q),Image.BOX)) for a,b in((gx,gx),(gy,gy),(gx,gy))]
    B=Image.composite(pl.getchannel(0),pl.getchannel(1),kd.point(lambda v:255 if v==170 else 0));W=arr(_ev('float(a)/255',a=mk).resize((q,q),Image.BOX));B=[a/b if b>.02 else None for a,b in zip(arr(_ev('float(a)*float(w)/255',a=B,w=mk).resize((q,q),Image.BOX)),W)]
    V=[None]*(q*q)                    # coarse: one direction for every 16 pixels, in double angles so that opposite ones agree
    for i in range(q*q):
        if B[i] is None:continue
        x,z=i%q,i//q;at=lambda a,b:B[min(q-1,max(0,b))*q+min(q-1,max(0,a))];S=[0,0]
        for a in(-2,-1,1,2):
            for b in(-1,0,1):
                u,v=at(x+a,z+b),at(x+b,z+a)
                if u is not None:S[0]+=(u-B[i])*a
                if v is not None:S[1]+=(v-B[i])*a
        a,b,c=J[0][i],J[1][i],J[2][i];V[i]=(S[0],S[1],b-a,-2*c,a+b)
    for i in range(q*q):               # at the very crest hair of both sides meets: it goes on the way it runs right below
        if V[i] and B[i]<34:V[i]=None
    P=[[0.]*(q*q),[0.]*(q*q)]
    for i in range(q*q):
        if not V[i]:continue
        near=[V[k] for a in(-1,0,1) for b in(-1,0,1) for k in[i+a*q+b] if 0<=k<q*q and V[k]];bx,bz=sum(v[0] for v in near),sum(v[1] for v in near);h=math.hypot(bx,bz);t=2*math.atan2(bz,bx) if h>1e-6 else 0
        c,e,f=(sum(v[k] for v in near)+2*V[i][k] for k in(2,3,4));co=math.hypot(c,e)/max(1e-3,f);hh=math.hypot(c,e) or 1;wd=max(0,.5-co)*1.5
        c,e=c/hh+wd*math.cos(t),e/hh+wd*math.sin(t);th=.5*math.atan2(e,c);dx,dz=math.cos(th),math.sin(th)
        if dx*bx+dz*bz<0:dx,dz=-dx,-dz
        P[0][i],P[1][i]=dx,dz
    # neighbours that point the other way are turned round, then the field is made smooth
    for _ in range(3):
        for i in range(q*q):
            if V[i]:
                a=b=0
                for k in(i-1,i+1,i-q,i+q,i-q-1,i-q+1,i+q-1,i+q+1):
                    if 0<=k<q*q and V[k]:a+=P[0][k];b+=P[1][k]
                if a*P[0][i]+b*P[1][i]<0:P[0][i]=-P[0][i];P[1][i]=-P[1][i]
    late=[i for i in range(q*q) if not V[i]];done={i for i in range(q*q) if V[i]}
    for _ in range(8):               # past the edge of every piece
        N={}
        for i in late:
            k=[j for j in(i-1,i+1,i-q,i+q) if j in done]
            if k and i not in done:N[i]=(sum(P[0][j] for j in k)/len(k),sum(P[1][j] for j in k)/len(k))
        for i,(a,b) in N.items():P[0][i],P[1][i]=a,b;done.add(i)
    up=lambda l:arr(Image.frombytes('F',(q,q),array.array('f',l).tobytes()).resize((g,g),Image.BICUBIC));X,Z=up(P[0]),up(P[1]);K=mk.resize((g,g),Image.NEAREST).tobytes();D=[None]*(g*g)
    for i in range(g*g):
        if K[i]:h=math.hypot(X[i],Z[i]);D[i]=(X[i]/h,Z[i]/h) if h>1e-4 else (1.,0.)
    return D
def trace(D,g,start,stop,way,most=1100):
    """follows a strand from a spot (way 1: to its end, -1: to its root) until stop(cell); gives the last spot"""
    x,z=start;s=.7*way
    for _ in range(most):
        i=int(z)*g+int(x);d=D[i] if 0<=i<len(D) else None
        if d is None:return x,z
        if stop and stop(i):return x,z
        a,b=x+d[0]*s,z+d[1]*s
        if not(0<=a<g and 0<=b<g) or D[int(b)*g+int(a)] is None:return x,z
        x,z=a,b
    return x,z
def whole(L,m,y,im,vals,g=1024,far=55):
    """pictures of the mane evened out along the strands, so a strand has one value from root to tip"""
    n=im.size[0];D=flow(L,m,y,im,g);E=[v.resize((g,g),Image.BILINEAR).tobytes() for v in vals];K=places(L,m,y,g)[1].tobytes();o=[bytearray(g*g) for _ in vals];ms=Image.new('L',(g,g));M=ms.load();two=len(E)==2;E0,E1=E[0],E[-1]
    for i in range(g*g):
        if K[i]!=85 or not D[i]:continue
        t=u=c=0
        for way in(2.4,-2.4):
            x,z=i%g+.5,i//g+.5
            for _ in range(far):
                q=int(z)*g+int(x);d=D[q]
                if d is None or K[q]!=85:break
                t+=E0[q];u+=E1[q];c+=1;x+=d[0]*way;z+=d[1]*way
                if not(0<=x<g and 0<=z<g):break
        c=max(1,c);o[0][i]=t//c;M[i%g,i//g]=255
        if two:o[1][i]=u//c
    return [spread(Image.frombytes('L',(g,g),bytes(q)).convert('RGB'),ms,(1.5,3)).getchannel(0).resize((n,n),Image.BICUBIC) for q in o]
def rel(Y,mk,n,R=45):
    """painted light and shade alone: 100 = as bright as the hair around it"""
    w=mk.filter(ImageFilter.GaussianBlur(n/R));b=_ev('float(a)*255/max(float(w),1)',a=ImageChops.multiply(Y,mk).filter(ImageFilter.GaussianBlur(n/R)),w=w);return _ev('convert(min(max(float(a)/max(b,5)*100,0),255),"L")',a=Y,b=b)
def tint(col,D,k):return Image.merge('RGB',[_ev('convert(min(max(float(c)*(1+(float(d)-100)/100*k),0),255),"L")',c=c,d=D,k=k) for c in col.split()])
def whole_bits(k,mk,n,g=512,least=.12,thin=33):
    """no patches: stray bits of one colour inside the other are dropped, only the real bands stay"""
    a=k.resize((g,g),Image.BOX).tobytes();m=mk.resize((g,g),Image.NEAREST).tobytes();seen=bytearray(g*g);P=[]
    for i in range(g*g):
        if seen[i] or not m[i]:continue
        c=a[i]>127;st=[i];seen[i]=1;q=[]
        while st:
            j=st.pop();q.append(j);x=j%g
            for b in((j-1,x>0),(j+1,x<g-1),(j-g,j>=g),(j+g,j<g*g-g)):
                if b[1] and not seen[b[0]] and m[b[0]] and (a[b[0]]>127)==c:seen[b[0]]=1;st.append(b[0])
        P.append((c,q))
    big={c:max([len(q) for d,q in P if d==c] or [0]) for c in(True,False)};on=bytearray(g*g);off=bytearray(g*g)
    for c,q in P:
        if len(q)<least*big[c]:
            if len(q)>(.09 if c else .03)*big[c] and any(not m[j+d] for j in q for d in(-1,1,-g,g) if 0<=j+d<g*g):continue      # a real end of the hair, not a stray bit
            touch=any(m[j+d] and (a[j+d]>127)!=c for j in q for d in(-1,1,-g,g) if 0<=j+d<g*g)
            if touch:
                for j in q:(off if c else on)[j]=255
    f=lambda b:Image.frombytes('L',(g,g),bytes(b)).filter(ImageFilter.MaxFilter(5)).resize((n,n),Image.BILINEAR)
    lone=f(off);hole=f(on);k=ImageChops.lighter(ImageChops.multiply(k,ImageChops.invert(lone)),hole)
    F=ImageFilter;q=spread(k.resize((1024,1024),Image.BOX).convert('RGB'),mk.resize((1024,1024),Image.NEAREST),(1.5,4,10,24)).getchannel(0);q=q.filter(F.MaxFilter(21)).filter(F.MinFilter(21));q=q.filter(F.MinFilter(thin)).filter(F.MaxFilter(thin)).filter(F.GaussianBlur(5)).point(lambda v:255 if v>127 else 0);return q.resize((n,n),Image.BICUBIC).filter(F.GaussianBlur(n/900)).point(lambda v:max(0,min(255,(v-128)*3+128)))
def knots(L,m,y,zs,n):
    """a mane in braids or knots: the ones whose middle is at these places along the neck are light, all others dark"""
    T,R,_=L.geom(m,y);V=L.load(m)['V'];par={}
    def f(a):
        while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
        return a
    T=[t for t in T if R[t[0]]=='m']
    for a,b,c in T:par[f(a)]=f(b);par[f(b)]=f(c)
    G=collections.defaultdict(list);[G[f(t[0])].append(t) for t in T];k=Image.new('L',(n,n));D=ImageDraw.Draw(k)
    for q in G.values():
        z=[V[v*8+2] for t in q for v in t];c=(min(z)+max(z))/2
        if any(a<=c<=b for a,b in zs) and max(z)-min(z)<.3:[D.polygon(uvs(V,t,n),fill=255,outline=255) for t in q]
    return k.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1))
def braids(L,m,y,bands,n,light=None):
    """a mane in braids or knots: every one of them has one colour from top to bottom, the one that grows where it hangs"""
    T,R,P=L.geom(m,y);V=L.load(m)['V'];T=[t for t in T if R[t[0]]=='m']
    def f(a):
        while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
        return a
    par={}
    for t in T:
        par[f(t[0])]=f(t[1]);par[f(t[1])]=f(t[2])
    G=collections.defaultdict(list);[G[f(t[0])].append(t) for t in T]
    if len(G)<8 or max(map(len,G.values()))>.35*len(T):return None
    root=sorted((V[v*8+2],P[v][0]*255) for v in {v for t in T for v in t} if P[v][1]<.22) or [(V[v*8+2],P[v][0]*255) for v in {v for t in T for v in t}];k=Image.new('L',(n,n));D=ImageDraw.Draw(k)
    for q in G.values():
        z=[V[v*8+2] for t in q for v in t];h=max(V[v*8+1] for t in q for v in t);own=light and light[0]<min(z) and max(z)<light[1] and h<light[2];z=(min(z)+max(z))/2;a=min(root,key=lambda r:abs(r[0]-z))[1];c=255 if own or any(l-1<=a<g+1 for l,g in bands) else 0       # own: the loose end under a hairband goes with its lock
        if c:[D.polygon(uvs(V,t,n),fill=255,outline=255) for t in q]
    return k.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(1))
def inside(p,g):
    x,y=p;o=False
    for (a,b),(c,d) in zip(g,g[1:]+g[:1]):
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:o=not o
    return o
def region(L,m,y,polys,n):
    """the hair inside an outline drawn on the side view of the horse (z, height), all the way round the strands"""
    T,R,_=L.geom(m,y);V=L.load(m)['V'];k=Image.new('L',(n,n));D=ImageDraw.Draw(k)
    for t in T:
        if R[t[0]]!='m':continue
        q=[(V[v*8+2],V[v*8+1]) for v in t]
        for g in polys:
            if max(a for a,_ in q)<min(a for a,_ in g) or min(a for a,_ in q)>max(a for a,_ in g):continue
            for u,c in split(uvs(V,t,n),q,n/500,60):
                if inside(c,list(g)):D.polygon(u,fill=255,outline=255)
    return k.filter(ImageFilter.MaxFilter(3))
def marked(L,m,y,names,n):
    """the hair inside outlines the user drew on the right side (edits.MARKS), on both sides and over the top; its edge runs along the painted strands"""
    T,R,_=L.geom(m,y);V=L.load(m)['V'];k=Image.new('L',(n,n));al=Image.new('L',(n,n));D=ImageDraw.Draw(k);A=ImageDraw.Draw(al)
    for t in T:
        if R[t[0]]!='m':continue
        A.polygon(uvs(V,t,n),fill=255,outline=255);P=[(abs(V[v*8]),V[v*8+1],V[v*8+2]) for v in t]
        for nm in names:
            (s,c,d,q,e),g=edits_().MARKS[nm];W=[(-s*z+c*x+d,-s*h+q*x+e) for x,h,z in P];xs=[a for a,_ in g];ys=[b for _,b in g]
            if max(a for a,_ in W)<min(xs) or min(a for a,_ in W)>max(xs) or max(b for _,b in W)<min(ys) or min(b for _,b in W)>max(ys):continue
            for u,w in split(uvs(V,t,n),W,n/500,60):
                if inside(w,list(g)):D.polygon(u,fill=255,outline=255)
    return spread(k.convert('RGB'),al,(1.5,4)).getchannel(0)
def pieces(L,m,y,k,names,n,exact=False):
    """the small loose pieces of the mane (sides and undersides of the locks) lie by themselves in the picture: each gets exactly the colour of the area it hangs in"""
    T,R,_=L.geom(m,y);V=L.load(m)['V'];T=[t for t in T if R[t[0]]=='m'];par={}
    def f(a):
        while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
        return a
    for a,b,c in T:par[f(a)]=f(b);par[f(b)]=f(c)
    G=collections.defaultdict(list);[G[f(t[0])].append(t) for t in T];k=k.copy();D=ImageDraw.Draw(k);Z=[V[v*8+2] for t in T for v in t];sp=max(Z)-min(Z);P=[]
    def ins(t,o=0):
        x,h,z=[sum((abs(V[v*8]),V[v*8+1],V[v*8+2])[i] for v in t)/3 for i in range(3)];z+=o
        for nm in names:
            (s,c,d,q,e),g=edits_().MARKS[nm]
            if inside((-s*z+c*x+d,-s*h+q*x+e),list(g)):return 1
        return 0
    for q in G.values():
        z=[V[v*8+2] for t in q for v in t]
        if max(z)-min(z)>.25*sp:
            if exact:       # the big sheets too, except right at the border
                for t in q:
                    a=[ins(t,o) for o in(-.03,0,.03)]
                    if a[0]==a[1]==a[2]:c=255*a[0];D.polygon(uvs(V,t,n),fill=c,outline=c)
            continue
        r=sum(map(ins,q))/len(q)
        if .2<r<.8:
            if exact:       # the gap between the last light and the first dark lock: each of its sides belongs to the lock it is on
                for t in q:h,z=[sum(V[v*8+i] for v in t)/3 for i in(1,2)];P.append((255 if z>exact[0]-(exact[1]-h)*exact[2] else 0,[uvs(V,t,n)]))
            continue
        P.append((255 if r>.5 else 0,[uvs(V,t,n) for t in q]))
    for c,q in P:[D.line(p+p[:1],fill=c,width=max(3,n//512)) for p in q]
    for c,q in P:[D.polygon(p,fill=c,outline=c) for p in q]      # after all the edges: no piece runs over the next one
    return k
def along(L,m,y,k,im,n):      # the edge of an area moved onto the nearest painted strand
    a=whole(L,m,y,im,[k,k])[0];return Image.blend(a,k,.35).filter(ImageFilter.GaussianBlur(n/500)).point(lambda v:max(0,min(255,(v-128)*6+128)))
def edits_():import edits;return edits
def whiten(L,m,y,im,polys,hair):
    """dark hair next to the light band becomes light too, with its own strands"""
    n=im.size[0];rgb=im.convert('RGB');mk=places(L,m,y,n)[1].point(lambda v:255 if v==85 else 0);Y=rgb.convert('L');k=marked(L,m,y,polys,n).filter(ImageFilter.GaussianBlur(n/300)).point(lambda v:max(0,min(255,(v-128)*4+128)));near=ImageChops.multiply(ImageChops.multiply(k.resize((512,512)).filter(ImageFilter.MaxFilter(61)).resize((n,n)),mk),Y.filter(ImageFilter.GaussianBlur(n/200)).point(lambda v:255 if v>95 else 0))
    c=tuple(int(v) for v in ImageStat.Stat(rgb,near).mean);D=rel(Y,mk,n);km=ImageChops.multiply(k,mk);E=rel(L.pic(named(m,hair)).convert('L').resize((n,n),Image.LANCZOS),mk,n);sd=lambda D,q:ImageStat.Stat(D,q).stddev[0] or 1;t=tint(Image.new('RGB',(n,n),c),E,min(1.2,sd(D,near)/sd(E,km)))      # the strands of the breed's own picture, as in clean()
    rim=ImageChops.multiply(ImageChops.multiply(km.filter(ImageFilter.MaxFilter(21)),near.filter(ImageFilter.MaxFilter(9))),Y.point(lambda v:255 if v<120 else 0));k=ImageChops.lighter(k,rim).filter(ImageFilter.GaussianBlur(n/500)).point(lambda v:max(0,min(255,(v-128)*2+128)));return Image.composite(t,rgb,k)
def path_d(L,m,y,line,n):
    """how far every place of the mane is from a line hanging down the neck, seen from the side: 128 is on it, 1 step = 1.5 mm"""
    T,R,_=L.geom(m,y);V=L.load(m)['V'];k=Image.new('L',(n,n),255);D=ImageDraw.Draw(k);(z0,y0),(z1,y1)=line
    for t in T:
        if R[t[0]]!='m':continue
        for u,(z,h) in split(uvs(V,t,n),[(V[v*8+2],V[v*8+1]) for v in t],n/256,60):f=max(-.4,min(1.4,(h-y0)/(y1-y0)));c=max(0,min(255,int(128+(z-z0-(z1-z0)*f)/.0015)));D.polygon(u,fill=c,outline=c)
    return k
def strand(L,m,y,line,hw,im,n):
    """one whole strand of the mane, root to tip along the painted hair, that hangs where the line runs down the neck (hw: half its width in m)"""
    g=1024;d=path_d(L,m,y,line,g).tobytes();z0,h0=line[0];T,R,_=L.geom(m,y);V=L.load(m)['V'];H=Image.new('L',(g,g));D=ImageDraw.Draw(H);X=Image.new('L',(g,g));DX=ImageDraw.Draw(X);cx=lambda x:max(0,min(255,int(128+x/.002)))
    for t in T:
        if R[t[0]]!='m':continue
        for u,(h,x) in split(uvs(V,t,g),[(V[v*8+1],V[v*8]) for v in t],4,60):DX.polygon(u,fill=cx(x),outline=cx(x));D.polygon(u,fill=max(1,min(255,int(128+(h-h0)/.005))),outline=max(1,min(255,int(128+(h-h0)/.005))))
    H=H.filter(ImageFilter.GaussianBlur(2)).tobytes();X=X.tobytes();K=places(L,m,y,g)[1].tobytes();F=flow(L,m,y,im,g);on=[i for i in range(g*g) if K[i]==85 and abs(d[i]-128)<=2];sides=[];k=Image.new('L',(g,g));D=ImageDraw.Draw(k)
    for i in on:                       # the hair of both sides can lie apart, or meet at the crest
        for q in sides:
            if (X[i]>=128)==(X[q[0]]>=128) and any((i%g-j%g)**2+(i//g-j//g)**2<200 for j in q[-60:]):q.append(i);break
        else:sides.append([i])
    tops=[]
    for q in sides:
        if len(q)<60:continue
        hs=sorted(H[i] for i in q);top=hs[-1];mid=(hs[0]+top)/2;lo=min(q,key=lambda i:i//g);x0=[i for i in q if abs(H[i]-mid)<=4]
        G=[]                           # two seeds when both sides hang on one piece
        for i in x0:
            for c in G:
                if abs(i%g-c[0]%g)+abs(i//g-c[0]//g)<40:c.append(i);break
            else:G.append([i])
        for c in G:
            if len(c)<3:continue
            x=sum(i%g for i in c)/len(c)+.5;z=sum(i//g for i in c)/len(c)+.5;w=[[(x,z)],[(x,z)]]
            for e,s_ in((0,-1),(1,1)):
                a,b=x,z;dx=dz=0;best=H[int(b)*g+int(a)]
                for _ in range(700):
                    f=F[int(b)*g+int(a)] if 0<=a<g and 0<=b<g else None
                    if f is None:break
                    u,v=f[0]*s_,f[1]*s_
                    if (dx or dz) and u*dx+v*dz<0:break
                    dx,dz=dx*.9+u*.1 if (dx or dz) else u,dz*.9+v*.1 if (dx or dz) else v;a+=dx;b+=dz;w[e].append((a,b));h=H[int(b)*g+int(a)] if 0<=a<g and 0<=b<g else 0
                    if s_<0 and h and abs(X[int(b)*g+int(a)]-128)<10 and len(w[0])>12:break      # at the crest
            for e in(0,1):             # on to the edge of the piece
                if len(w[e])>8:
                    (a,b),(u,v)=w[e][-8],w[e][-1];met=any(len(o)>=60 and (X[o[0]]>=128)!=(X[c[0]]>=128) and any((j%g-u)**2+(j//g-v)**2<900 for j in o) and any(abs(H[j]-128)<60 and (j%g-u)**2+(j//g-v)**2>3600 for j in o) for o in sides)
                    for r in range(1,45 if e==0 else 25):
                        o=(u+(u-a)*r/7,v+(v-b)*r/7);i=int(o[1])*g+int(o[0]) if 0<=o[0]<g and 0<=o[1]<g else None
                        if e==0 and met and i is not None and K[i]==85 and (X[i]>=128)!=(X[c[0]]>=128):break
                        w[e].append(o)
            P=w[0][::-1]+w[1][1:];wide=sum(1 for i in range(0,g*g) if K[i]==85 and abs(d[i]-128)<hw/.0015)/max(1,sum(len(q)>=60 for q in sides))/max(1,len(G)*len(P))/2;wide=max(8,min(13,wide*1.4))
            L_,Rr=[],[]
            for r,(a,b) in enumerate(P):
                (u,v),(u2,v2)=P[max(0,r-6)],P[min(len(P)-1,r+6)];l=math.hypot(u2-u,v2-v) or 1;t=r/len(P);o=wide*(1 if t<.5 else 1-.75*(t-.5)/.5);L_.append((a-(v2-v)/l*o,b+(u2-u)/l*o));Rr.append((a+(v2-v)/l*o,b-(u2-u)/l*o))
            D.polygon(L_+Rr[::-1],fill=255);tops.append((P[0],wide))
    for a in range(len(tops)):
        for b in range(a):
            if math.dist(tops[a][0],tops[b][0])<70:D.line([tops[a][0],tops[b][0]],fill=255,width=int(tops[a][1]*2))
    return k.filter(ImageFilter.GaussianBlur(.8)).resize((n,n),Image.BICUBIC)
def under(L,m,y,res,n):
    """a small loose piece on top of the tail gets just the colours of the tail below it"""
    T,R,_=L.geom(m,y);V=L.load(m)['V'];par={}
    def f(a):
        while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
        return a
    T=[t for t in T if R[t[0]]=='t']
    for a,b,c in T:par[f(a)]=f(b);par[f(b)]=f(c)
    G=collections.defaultdict(list);[G[f(t[0])].append(t) for t in T];main=max(G.values(),key=len);P=lambda q:[(V[v*8],V[v*8+1],V[v*8+2],V[v*8+6]%1,V[v*8+7]%1) for v in q];S=collections.defaultdict(list);w=.02;res=res.copy();px=res.load();D=ImageDraw.Draw(res)
    for q in G.values():
        if len(q)>.2*len(main):continue
        lo=[min(V[v*8+i] for t in q for v in t)-.05 for i in(0,1,2)];hi=[max(V[v*8+i] for t in q for v in t)+.05 for i in(0,1,2)]
        if not S:
            for t in main:
                if any(max(V[v*8+i] for v in t)<lo[i] or min(V[v*8+i] for v in t)>hi[i] for i in(0,1,2)):continue
                for _,c in split(uvs(V,t,n),P(t),2,60):S[tuple(int(v//w) for v in c[:3])].append(c)
        for t in q:
            for u,c in split(uvs(V,t,n),P(t),2,60):
                b=None;i,j,l=(int(v//w) for v in c[:3])
                for g in(1,2,4):
                    N=[s for a in range(-g,g+1) for e in range(-g,g+1) for d in range(-g,g+1) for s in S.get((i+a,j+e,l+d),())]
                    if N:b=min(N,key=lambda s:(s[0]-c[0])**2+(s[1]-c[1])**2+(s[2]-c[2])**2);break
                if b:x=px[min(n-1,int(b[3]*n)),min(n-1,int(b[4]*n))];D.polygon(u,fill=x,outline=x)
    return res
def arch(cat,out,edits,log=print):
    """the Jorvik Wild Horse pictures that lack the standing mane of Extra style 3 (black in the game's file) get it, in the horse's own mane colours and with the breed's light and shade"""
    m=next((m for m in cat['models'] if m['id']=='gh58'),None);names=getattr(edits,'ARCH',())
    if not m or not names:return
    L=Lib(cat,out);y=3
    for e in [e for e in m['hair'] if e['n'] in names]:
        im0=L.pic(e['t']);im=im0.convert('RGB');n=im.size[0];pl,kd=places(L,m,y,n);src=L.pic(named(m,'GH58_HairExtra_07')).convert('L').resize((n,n),Image.LANCZOS)
        mk=ImageChops.multiply(ImageChops.multiply(kd.point(lambda v:255 if v==85 else 0),im.convert('L').point(lambda v:255 if v<7 else 0)),src.point(lambda v:255 if v>30 else 0)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5));mk=ImageChops.multiply(mk,kd.point(lambda v:255 if v==85 else 0));mk.paste(0,(int(.45*n),0,n,n))
        if sum(mk.histogram()[128:])<.01*n*n:continue      # done already
        C=Shades(L,m,{1:e['t']},None,());ab=pl.tobytes();kb=kd.tobytes();F=byplace(C.mane,2,15,ab,kb,85,n,None,5);D=rel(src,mk,n,22);h=ImageStat.Stat(F.convert('L'),mk).mean[0]
        t=tint(F,D,max(.8,min(1.2,1.35-h/255*.6)));k=mk.filter(ImageFilter.MaxFilter(3));t=spread(t,mk,(2,5));res=Image.composite(t,im,k)
        if 'A' in im0.mode:res.putalpha(im0.getchannel('A'))
        res.save(os.path.join(out,'textures',e['t']+'.png'));log('mane of Extra style 3 painted:',e['n'])
def onelock(L,m,y,k,n):
    """a loose lock is one piece of the 3D mane: it has one colour, the one most of it has"""
    T,R,_=L.geom(m,y);V=L.load(m)['V'];T=[t for t in T if R[t[0]]=='m'];par={}
    def f(a):
        while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
        return a
    for a,b,c in T:par[f(a)]=f(b);par[f(b)]=f(c)
    G=collections.defaultdict(list);[G[f(t[0])].append(t) for t in T];ar=lambda U:abs((U[1][0]-U[0][0])*(U[2][1]-U[0][1])-(U[2][0]-U[0][0])*(U[1][1]-U[0][1]))/2;S={g:sum(ar(uvs(V,t,n)) for t in q) for g,q in G.items()};al=sum(S.values());k=k.copy();D=ImageDraw.Draw(k)
    main=max(G.values(),key=len);zz=[V[v*8+2] for t in main for v in t];yy=[V[v*8+1] for t in main for v in t];z0=min(zz)-.02;y0=min(yy)-.02;span=max(zz)-min(zz);N=640;f2=N/(span+.04);px=k.resize((1024,1024),Image.BOX).load()
    sd=1 if sum(V[v*8] for t in main for v in t)>0 else -1;o=Image.new('L',(N,N));W=Image.new('L',(N,N));Do=ImageDraw.Draw(o);Dw=ImageDraw.Draw(W)
    for t in sorted(main,key=lambda t:sd*sum(V[v*8] for v in t)):
        for u,(a,b) in split([((V[v*8+2]-z0)*f2,(V[v*8+1]-y0)*f2) for v in t],[(V[v*8+6]%1,V[v*8+7]%1) for v in t],3):c=px[min(1023,int(a*1024)),min(1023,int(b*1024))];Do.polygon(u,fill=c,outline=c);Dw.polygon(u,fill=255,outline=255)
    o=spread(o.convert('RGB'),W,(1.5,4,10,24)).getchannel(0).load();near=lambda b,h:255 if o[max(0,min(N-1,int((b-z0)*f2))),max(0,min(N-1,int((h-y0)*f2)))]>127 else 0
    for g,q in G.items():
        if q is main:continue
        if max(V[v*8+2] for t in q for v in t)-min(V[v*8+2] for t in q for v in t)>.5*span:       # the undersides of the locks: the colour goes all the way round
            for t in q:
                for u,(b,h) in split(uvs(V,t,n),[(V[v*8+2],V[v*8+1]) for v in t],n/400):c=near(b,h);D.polygon(u,fill=c,outline=c)
            continue
        if S[g]>.16*al:continue
        z=Image.new('L',(n,n));E=ImageDraw.Draw(z);[E.polygon(uvs(V,t,n),fill=255,outline=255) for t in q];b=z.getbbox();h=ImageStat.Stat(k.crop(b),z.crop(b)).mean[0]
        if 6<h<249:k.paste(255 if h>127 else 0,(0,0),z.filter(ImageFilter.MaxFilter(9)))
    F=ImageFilter;al=Image.new('L',(n,n));E=ImageDraw.Draw(al);[E.polygon(uvs(V,t,n),fill=255,outline=255) for t in T];q=spread(k.resize((1024,1024),Image.BOX).convert('RGB'),al.resize((1024,1024),Image.NEAREST),(1.5,4,10,24,40)).getchannel(0)
    for a in(F.MaxFilter,F.MinFilter,F.MinFilter,F.MaxFilter):q=q.filter(a(13))
    return q.filter(F.GaussianBlur(5)).resize((n,n),Image.BICUBIC).point(lambda v:max(0,min(255,(v-128)*7+128)))
def twotone(L,m,y,C,opt,n,im,rk,mk,ab,kb):
    """two colours of hair side by side, painted like the game does: every strand has one of them, some thin ones cross over at the border, and each keeps the light and shade of the breed's own picture"""
    pics=opt.get('pics') or (None,None);D=[rel((L.pic(named(m,q)).convert('RGB').resize((n,n),Image.LANCZOS) if q else im).convert('L'),mk,n) for q in pics]
    is85=mk if False else Image.frombytes('L',(n,n),bytes(255 if k==85 else 0 for k in kb))
    D[1]=D[1].point(lambda v:v if v<=100 else int(100+min(26,(v-100)*.55)))      # black hair has a faint shine only
    def flat(T,lo,hi):       # the colour of each kind of hair by place, without its strands
        A=[T[q] for q in range(lo,hi)];z=[tuple(sum(t[i][c] for t in A)/len(A) for c in range(3)) for i in range(65536)];o=Image.new('RGB',(256,256));o.putdata([tuple(int(v+.5) for v in c) for c in z]);z=o.filter(ImageFilter.GaussianBlur(9)).tobytes();o=bytearray(n*n*3)
        for i,k in enumerate(kb):
            if k==85:p=i*3;q=(ab[p+1]*256+ab[p])*3;o[p:p+3]=z[q:q+3]
        return Image.frombytes('RGB',(n,n),bytes(o))
    ed=Image.frombytes('L',(n,n),bytes(C.edge[ab[i*3+1]*256+ab[i*3]] if k==85 else 0 for i,k in enumerate(kb)));ed=spread(ed.convert('RGB'),is85,(2,5)).getchannel(0).filter(ImageFilter.GaussianBlur(n/90));e2,st=whole(L,m,y,rk,[ed,rk])
    v=_ev('convert(min(max(float(e)*.75+32+(float(j)-128)*q,0),255),"L")',e=e2,j=st,q=opt.get('mix',.3));want=sum(ed.histogram(is85)[128:]);h=v.histogram(is85);t=255;c=0      # as much light hair as the horse has there
    while t>1 and c<want:c+=h[t];t-=1
    k=whole_bits(v.point(lambda x:max(0,min(255,(x-t)*22+128))),is85,n,thin=33 if opt.get('even') else 9,least=.12 if opt.get('even') else .03)
    if opt.get('bands'):      # clear stripes across the neck, where the horse's own mane has them
        on=bytes(255 if any(a<=v<b for a,b in opt['bands']) else 0 for v in range(256));z=Image.frombytes('L',(n,n),bytes(on[ab[i*3]] if q==85 else 0 for i,q in enumerate(kb)));z=spread(z.convert('RGB'),is85,(2,5)).getchannel(0);z=(z if y in opt.get('direct',()) else whole(L,m,y,rk,[z,rk])[0]).filter(ImageFilter.GaussianBlur(n/500));k=z.point(lambda v:max(0,min(255,(v-128)*6+128)))
    if y in opt.get('marks',{}):k=along(L,m,y,marked(L,m,y,opt['marks'][y],n),im,n)      # exactly what the user outlined
    k=(y in opt.get('knots',{}) and knots(L,m,y,opt['knots'][y],n)) or (opt.get('bands') and y not in opt.get('marks',{}) and braids(L,m,y,opt['bands'],n,opt.get('light',{}).get(y))) or (k if y in opt.get('direct',()) else onelock(L,m,y,k,n))
    if y in opt.get('marks',{}):k=pieces(L,m,y,k,opt['marks'][y],n,opt.get('exact',{}).get(y))
    def evened(i):       # one colour of dark hair all over
        c=[]
        for b in i.split():
            h=b.histogram(is85);a=0;t=sum(h)/2
            for v,x in enumerate(h):
                a+=x
                if a>=t:break
            c.append(v)
        return Image.new('RGB',i.size,tuple(c))
    def tipped(c):       # one dark colour, the other only at the very ends
        g=Image.frombytes('L',(n,n),ab[1::3]);h=g.histogram(is85);t=sum(h);q=lambda f:next(v for v in range(256) if sum(h[:v+1])>=t*f);a,b=q(.6),q(.97);k=spread(g.point(lambda v:max(0,min(255,int((v-a)/max(1,b-a)*255)))).convert('RGB'),is85,(2,5)).getchannel(0).filter(ImageFilter.GaussianBlur(n/200));return Image.composite(Image.new('RGB',(n,n),c[1]),Image.new('RGB',(n,n),c[0]),k)
    kl,kd=opt.get('depth',(1.25,1.1));return Image.composite(tint(flat(C.light,6,14),D[0],kl),tint(tipped(opt['black'][y]) if y in opt.get('black',{}) else evened(flat(C.mane,2,9)) if opt.get('even') else flat(C.mane,2,9),D[1],kd),k),is85
NQ=16;MA,MB,TA,TB=64,12,22,7      # shades per place; places on the mane (along x root-tip) and tail (root-tip x height)
class Shades:
    """the horse's own hair: at every place all its shades from the darkest strand to the lightest"""
    def __init__(s,L,m,src,skip,polys,only=None,sharp=False):
        mn=[[[] for _ in range(MA)] for _ in range(MB)];tl=[[[] for _ in range(TA)] for _ in range(TB)]
        for y,t in src.items():
            im,al=L.small(t);pl,kd=places(L,m,y,Q);sk=skip(im,L.mask(m,y)) if skip else None;sk=sk or Image.new('L',(Q,Q),0)
            for g in polys:ImageDraw.Draw(sk).polygon([(a*Q,b*Q) for a,b in g],fill=255)
            mk=L.mask(m,y).filter(ImageFilter.MinFilter(3)).tobytes();ok=None;st=1
            if only:        # the mane's colours come from this part of the picture alone, which stands for the whole length
                ok=Image.new('L',(Q,Q),0);ImageDraw.Draw(ok).polygon([(a*Q,b*Q) for a,b in only[0]],fill=255);ok=ok.tobytes();st=only[1]
            big=L.pic(t).convert('RGB').resize((Q,Q),Image.NEAREST)      # single pixels, not averages: thin light strands count
            for i,((r,g,b),(a,c,_),k,x,h,z) in enumerate(zip(zip(*[iter(big.tobytes())]*3),zip(*[iter(pl.tobytes())]*3),kd.tobytes(),sk.tobytes(),al.tobytes(),mk)):
                if not z or x>100 or h<128:continue
                if k==85 and ok:
                    if not ok[i]:continue
                    c=min(255,int(c/st))
                if k==85:mn[c*MB>>8][a*MA>>8].append((r*77+g*150+b*29,r,g,b))
                elif k==170:tl[c*TB>>8][a*TA>>8].append((r*77+g*150+b*29,r,g,b))
        s.n=sum(len(c) for r in mn for c in r);s.tn=sum(len(c) for r in tl for c in r)
        s.edge=None
        if sharp and s.n>900:       # two colours of hair side by side: kept apart, with a map of where the light one grows
            v=sorted(p[0] for r in mn for c in r for p in c);th=(v[len(v)//10]+v[-1-len(v)//50])//2
            fr=[]
            for q in range(MB):       # the band may lean: every height looks at the rows around it
                w=1 if sharp=='root' else MB;col=[[p[0]>=th for r in mn[max(0,q-w):q+w+1] for p in r[a]] for a in range(MA)];col=grow([max(1e-6,sum(c)/len(c)) if len(c)>=NQ else None for c in col]);fr.append(col or [0]*MA)
            if sharp=='root':fr=[[max(0,min(1,(v-.5)*2.2+.5)) for v in r] for r in fr]
            e=Image.new('L',(MA,MB));e.putdata([int(255*v) for r in fr for v in r]);s.edge=e.resize((256,256),Image.BICUBIC).tobytes()
            s.light=s.table([[[p for p in c if p[0]>=th] for c in r] for r in mn],MA,MB);mn=[[[p for p in c if p[0]<th] for c in r] for r in mn]
        a=s.table(mn,MA,MB) if s.n>900 else None;b=s.table(tl,TA,TB) if s.tn>900 else None
        if a is None and b:         # no mane of its own: like the tail, root to tip
            al=[[[p for r in tl for p in r[min(TA-1,int((q+.5)/MB*TA))]] for _ in range(1)]*MA for q in range(MB)];a=s.table(al,MA,MB)
        if b is None and a:
            al=[[[p for q in range(MA//2,MA) for p in mn[min(MB-1,int((x+.5)/TA*MB))][q]] for x in range(TA)]]*TB;b=s.table(al,TA,TB)
        s.mane,s.tail=a,b
    def table(s,G,A,B):
        f=lambda c:[tuple(sum(p[i] for p in c[max(0,int(len(c)*q/NQ)):max(int(len(c)*q/NQ)+1,int(len(c)*(q+1)/NQ))])/max(1,max(int(len(c)*q/NQ)+1,int(len(c)*(q+1)/NQ))-int(len(c)*q/NQ)) for i in(1,2,3)) for q in range(NQ)]
        rows=[grow([f(sorted(c)) if len(c)>=NQ else None for c in r]) for r in G];rows=grow(rows)
        if not rows:return None
        out=[]
        for q in range(NQ):
            im=Image.new('RGB',(A,B));im.putdata([tuple(int(x+.5) for x in rows[b][a][q]) for b in range(B) for a in range(A)]);out.append(list(im.resize((256,256),Image.BILINEAR).getdata()))
        return out
def ranks(im,mk):
    """how light every strand is among its neighbours: 0-255, evenly spread"""
    n=im.size[0];Y=im.convert('L');hp=ImageChops.subtract(Y,Y.filter(ImageFilter.GaussianBlur(n/50)),1,128);dv=hp.point(lambda v:abs(v-128)).filter(ImageFilter.GaussianBlur(n/40))
    z=_ev('convert(min(max(128+(float(a)-128)*48/(float(d)+1.5),0),255),"L")',a=hp,d=dv).filter(ImageFilter.GaussianBlur(n/1600));h=z.histogram(mk);t=sum(h) or 1;a=0;lut=[]
    for c in h:lut.append(int((a+c/2)/t*255));a+=c
    return z.point(lut)
def coatfield(L,m,w,y):
    """the coat around every hair piece, laid out on the style's picture"""
    k=('coat',m['id'],w['b'],y)
    if k not in L.geo:
        T,R,P=L.geom(m,y);M=L.load(m);V=M['V'];im=Image.new('RGB',(Q,Q));ms=Image.new('L',(Q,Q),0);D=ImageDraw.Draw(im);E=ImageDraw.Draw(ms);bd=L.small(w['b'])[0].filter(ImageFilter.GaussianBlur(1.6)).load();vc={}
        def col(v):
            if v not in vc:b=L.near(M,(V[v*8],V[v*8+1],V[v*8+2]));vc[v]=bd[int(V[b*8+6]*Q)%Q,int(V[b*8+7]*Q)%Q] if b is not None else (90,80,75)
            return vc[v]
        for t in T:
            for u,c in split(uvs(V,t,Q),[col(v) for v in t],5):c=tuple(int(x+.5) for x in c);D.polygon(u,fill=c,outline=c);E.polygon(u,fill=255,outline=255)
        L.geo[k]=spread(im,ms,(2,4,8)).filter(ImageFilter.GaussianBlur(1))
    return L.geo[k]
def fur(col,rk,amt=1.,up=1.):      # strands on the coat's colour (up: how far the light ones may rise above it)
    if up!=1:rk=rk.point(lambda v:v if v<=124 else int(124+(v-124)*up))
    return Image.merge('RGB',[_ev('convert(min(max(float(c)*(1+(float(r)-120)/255*.62*k)+(float(r)-128)/255*22*k,0),255),"L")',c=c,r=rk,k=amt) for c in col.split()])
def plain(L,m,y,cands):
    """the breed's picture with the clearest strands and the most even hair, so its own patches do not show through"""
    mk=L.mask(m,y,kinds='mt');best=None
    for e in cands:
        Y=L.small(e['t'])[0].convert('L');q=iqr(Y.filter(ImageFilter.GaussianBlur(Q/40)),mk)
        if q is None:continue
        d=iqr(ImageChops.subtract(Y,Y.filter(ImageFilter.GaussianBlur(Q/64)),1,128),mk) or 1;v=(q+12)/(d+2)
        if best is None or v<best[0]:best=(v,e)
    return best[1] if best else cands[0]
def acc_mask(L,m,y,cands,W,H,pick=None):
    """the ribbons, beads and flowers of a style: strongly coloured on the breed's greyest-haired picture"""
    k=('acc',m['id'],y,W,H)
    if k not in L.geo:
        mk=L.mask(m,y);best=None
        for e in cands:
            h=L.small(e['t'])[0].convert('HSV').getchannel('S').histogram(mk);n=sum(h) or 1;a=0
            for v,c in enumerate(h):
                a+=c
                if a>n*.5:break
            if best is None or v<best[0]:best=(v,e['t'])
        r=(None,None)
        if pick:best=next(((40,e['t']) for e in m['hair'] if e['n']==pick),best)
        if best and best[0]<75:
            im=L.pic(best[1]).convert('RGB').resize((W,H));a=vivid(im,max(100,best[0]+45),75).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(5));a=ImageChops.multiply(a,mk.resize((W,H)))
            if sum(a.histogram()[128:])>W*H*.0004:r=(a,im)
        L.geo[k]=r
    return L.geo[k]
def hexc(h):h=h.lstrip('#');return tuple(int(h[i:i+2],16) for i in(0,2,4))
def named(m,n):return next(e['t'] for e in m['hair'] if e['n']==n)
def make(L,m,w,y,cands,C,opt,accent):
    y=int(y);st=opt.get('strands',{}).get(y);e=st and next((c for c in cands if c['n']==st),None) or plain(L,m,y,cands);im0=L.pic(e['t']);al=im0.getchannel('A') if 'A' in im0.mode else None;W,H=im0.size;n=max(512,min(2048 if opt.get('fine') else 1024,W));im=im0.convert('RGB').resize((n,n),Image.LANCZOS)
    pl,kd=places(L,m,y,n);mk=kd.point(lambda v:255 if v else 0);rk=ranks(spread(im,mk,(2,5)),mk);M,T,G=C.mane,C.tail,C.edge and C.light
    kb,ab,rb=kd.tobytes(),pl.tobytes(),rk.tobytes();fr=Image.frombytes('L',(n,n),bytes((r*15)%255 if r<255 else 255 for r in rb))
    def lay(m_,up):
        out=bytearray(n*n*3)
        for i,k in enumerate(kb):
            if k:
                p=i*3;q=rb[i]*15//255+up;out[p:p+3]=bytes((T if k==170 else m_)[q if q<15 else 15][ab[p+1]*256+ab[p]])
        return Image.frombytes('RGB',(n,n),bytes(out))
    def shade(m_):
        lo,hi=lay(m_,0),lay(m_,1);f=fr.point(lambda v:v);return Image.composite(hi,lo,f)
    res=shade(M);A,B,_=pl.split()
    if C.edge and opt.get('sharp')=='root':t2,is85=twotone(L,m,y,C,opt,n,im,rk,mk,ab,kb);res=Image.composite(t2,res,is85)
    elif C.edge:
        is85=kd.point(lambda v:255 if v==85 else 0);ed=Image.frombytes('L',(n,n),bytes(C.edge[ab[i*3]] if k==85 else 0 for i,k in enumerate(kb)));ed=spread(ed.convert('RGB'),is85,(2,5)).getchannel(0);ed=ed.filter(ImageFilter.GaussianBlur(n/500))
        j=rk.filter(ImageFilter.GaussianBlur(n/opt.get('grain',150)));k=_ev('convert(min(max((float(e)-128+(float(j)-128)*q)*u+128,0),255),"L")',e=ed,j=j,q=opt.get('mix',.5),u=9)      # whole strands go to one colour or the other
        res=Image.composite(shade(G),res,ImageChops.multiply(k,is85))
    if opt.get('lift'):res=res.point(lambda v:min(255,int(v*opt['lift'])))
    is_=lambda q:kd.point(lambda v:255 if v==q else 0)
    if opt.get('roots'):        # streaks of another colour that run out from the roots
        c,dp,tl=opt['roots'];k=_ev('convert(min(max((float(r)-118-float(b)/255/d*125)*5,0),235),"L")',r=rk,b=B,d=dp);k2=_ev('convert(min(max((float(r)-118-float(a)/255/d*125)*5,0),235),"L")',r=rk,a=A,d=tl)
        k=Image.composite(k2,ImageChops.multiply(k,is_(85)),is_(170));res=Image.composite(fur(Image.new('RGB',(n,n),hexc(c)),rk,.6),res,k)
    if y in opt.get('areas',{}):        # locks of another colour, whole and all the way round
        is85=is_(85);D=rel(im.convert('L'),mk,n);g=opt['areas'][y];k=marked(L,m,y,g,n) if isinstance(g[0],str) else knots(L,m,y,g,n)
        if isinstance(g[0],str):k=pieces(L,m,y,onelock(L,m,y,k if y in opt.get('whole',()) else along(L,m,y,k,im,n),n),g,n)
        res=Image.composite(tint(Image.new('RGB',(n,n),hexc(opt['areacol'])),D,1.2),res,ImageChops.multiply(k,is85))
    tufts=is_(255);dock=opt.get('dock',0)
    if tufts.getbbox() or dock or opt.get('wild'):
        coat=coatfield(L,m,w,y).resize((n,n),Image.BICUBIC);f1=tint(coat,rel(im.convert('L'),mk,n,30),1) if opt.get('wild') else fur(coat,rk,.6)
        if tufts.getbbox():res=Image.composite(f1,res,tufts.filter(ImageFilter.GaussianBlur(1)))
        if dock:res=Image.composite(f1,res,ImageChops.multiply(is_(170),_ev('convert(min(max(255*(1.25-float(a)/255/d)+(float(r)-128)*.5,0),255),"L")',a=A,r=rk,d=dock)))
        if opt.get('wild') and y in(1,2,3):
            res=wild(L,m,w,y,opt,res,coat,C,kd,ab,kb,n)
            if y>1:res=under(L,m,y,res,n)
    a,ai=(None,None) if opt.get('wild') and y in(1,2,3) else acc_mask(L,m,y,cands,n,n,opt.get('acc'))      # the wild horses' extra styles have none; their tail stripe is no ribbon
    if a is not None and opt.get('keepacc'):res.paste(ai,(0,0),a.filter(ImageFilter.GaussianBlur(.8)))
    elif a is not None and accent:
        h,sa,va=ai.convert('HSV').split();c1,c2=accent[0],accent[-1];q=sum(va.histogram(a)) or 1;mv=sum(i*c for i,c in enumerate(va.histogram(a)))/q
        ex=opt.get('dye',1)
        def dye(c):return Image.merge('RGB',[va.point(lambda v,x=x:max(0,min(255,int(x*(.35+.65*v/mv)+max(0,v-mv*1.25)*.45)*ex))) for x in c])
        p=dye(c1)
        if c1!=c2:p=Image.composite(dye(c2),p,h.point(lambda v:255 if v>=opt.get('split',162) else 0).filter(ImageFilter.GaussianBlur(.7)))
        res.paste(p,(0,0),a.filter(ImageFilter.GaussianBlur(.8)))
    if opt.get('wear',{}).get(y):res=wear(L,m,res,*opt['wear'][y])
    res=spread(res,mk,(2,5,10)).resize((W,H),Image.LANCZOS)
    if al:res.putalpha(al)
    return res,e
def wear(L,m,res,pic,bare):
    """beads, chains and feathers painted in one of the breed's pictures, laid over the horse's own hair (bare: the same picture without them, or None: dark hair)"""
    n=res.size[0];p=L.pic(named(m,pic)).convert('RGB').resize((n,n),Image.LANCZOS)
    if bare=='green':           # leaves and vines
        r,g,b=p.filter(ImageFilter.GaussianBlur(n/900)).split();F=ImageFilter;k=_ev('convert(min(max((float(g)-max(float(r),float(b))+0)*60,0),255),"L")',r=r,g=g,b=b)
        k=k.filter(F.MaxFilter(7)).filter(F.MinFilter(7));k=ImageChops.darker(k,k.filter(F.GaussianBlur(n/110)).point(lambda v:255 if v>34 else 0).filter(F.MaxFilter(5)))      # holes closed, lone specks dropped
        z=Image.new('L',(n,n),0);D=ImageDraw.Draw(z);[D.rectangle((x0*n,y0*n,x1*n,y1*n),fill=255) for x0,y0,x1,y1 in((.1,.02,.44,.35),(.83,.04,1,.21),(0,.1,.03,.24),(.49,.32,.935,.92))];k=ImageChops.multiply(k,z)
        k=k.filter(F.GaussianBlur(1.6)).point(lambda v:max(0,min(255,int((v-105)*4))));q=ImageChops.multiply(k,p.convert('L').point(lambda v:255));p=Image.composite(p.point(lambda v:min(255,int(v*1.12))),p,q)
    elif bare:
        q=L.pic(named(m,bare)).convert('RGB').resize((n,n),Image.LANCZOS);d=ImageChops.difference(p,q).split();k=ImageChops.lighter(ImageChops.lighter(d[0],d[1]),d[2]).point(lambda v:max(0,min(255,(v-26)*9)))
        k=k.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    else:
        r,g,b=p.split();k=ImageChops.lighter(ImageChops.subtract(r,b).point(lambda v:max(0,min(255,(v-34)*9))),p.convert('L').point(lambda v:max(0,min(255,(v-92)*7))));k=k.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5))
        z=Image.new('L',(n,n),0);D=ImageDraw.Draw(z)
        for x0,y0,x1,y1 in((.13,.1,.22,.26),(.21,.08,.33,.19),(.24,.22,.35,.335),(.55,.39,.93,.86)):D.rectangle((x0*n,y0*n,x1*n,y1*n),fill=255)
        k=ImageChops.multiply(k,z)
    res=res.copy();res.paste(p,(0,0),k.filter(ImageFilter.GaussianBlur(.6)));return res
def clean(L,m,t,o):
    """a horse's own picture with the scales and feathers on top painted over with hair: every strand goes on in the colour it has right below them, with the strands of the breed's own picture"""
    im=L.pic(t).convert('RGB');n=im.size[0];g=512;y=o['y'];ms=Image.new('L',(n,n),0);D=ImageDraw.Draw(ms);[D.polygon([(a*n,b*n) for a,b in q],fill=255) for q in o['fill']];core=ms;grow_=lambda i,k:i.resize((n//4,n//4),Image.BOX).point(lambda v:255 if v else 0).filter(ImageFilter.MaxFilter(k)).resize((n,n),Image.BILINEAR).point(lambda v:255 if v>127 else 0);ms=grow_(core,15)
    st=L.pic(named(m,o['hair'])).convert('RGB').resize((n,n),Image.LANCZOS);Y=st.convert('L');hair=places(L,m,y,n)[1];mk=hair.point(lambda v:255 if v else 0)
    # light or dark hair, and the smooth colour of each, just outside the covered part
    ok=ImageChops.multiply(ImageChops.invert(ms.filter(ImageFilter.MaxFilter(5))),mk.filter(ImageFilter.MinFilter(3)));lt=im.convert('L').filter(ImageFilter.GaussianBlur(n/340)).point(lambda v:255 if v>=o.get('th',72) else 0)
    def smooth(k):
        k=ImageChops.multiply(k,ok);w=k.filter(ImageFilter.GaussianBlur(n/55));return [array.array('f',_ev('float(a)*255/max(float(w),1)',a=ImageChops.multiply(b,k).filter(ImageFilter.GaussianBlur(n/55)),w=w).resize((g,g),Image.BILINEAR).tobytes()) for b in im.split()],w.resize((g,g)).tobytes()
    (cd,wd),(cl,wl)=smooth(ImageChops.invert(lt).filter(ImageFilter.MinFilter(5))),smooth(lt.filter(ImageFilter.MinFilter(5)))
    F=flow(L,m,y,st,g);cov=ms.filter(ImageFilter.MaxFilter(9)).resize((g,g),Image.NEAREST).tobytes();lg=lt.resize((g,g),Image.BOX).tobytes();cls=Image.new('L',(g,g));tn=[Image.new('RGB',(g,g)),Image.new('RGB',(g,g))];kn=[Image.new('L',(g,g)),Image.new('L',(g,g))];C=cls.load();T=[q.load() for q in tn];K=[q.load() for q in kn];dark=o['dark']
    for i in range(g*g):
        if not cov[i]:continue
        x,z=i%g,i//g;p=None
        if F[i]:
            a,b=trace(F,g,(x+.5,z+.5),lambda i:not cov[i],1);q=int(b)*g+int(a)
            if not cov[q]:
                v=lg[q]>127;w,c=(wl,cl) if v else (wd,cd)
                if w[q]>3:p=tuple(int(c[k][q]+.5) for k in range(3));C[x,z]=255 if v else 0
        if p:v=C[x,z]>127;T[v][x,z]=p;K[v][x,z]=255
    tn=[spread(q,k,(2,5,10,20)).filter(ImageFilter.GaussianBlur(3)) if k.getbbox() else Image.new('RGB',(g,g),dark) for q,k in zip(tn,kn)]
    up=lambda q:q.resize((n,n),Image.BICUBIC);cl2=up(cls.filter(ImageFilter.MedianFilter(9)).filter(ImageFilter.GaussianBlur(1.3)));cl2=cl2.point(lambda v:max(0,min(255,int((v-128)*2.4+128))));T1=Image.composite(up(tn[1]),up(tn[0]),cl2)
    # the colours of light and dark strands stay apart; both then get the painted light and shade
    lm=Y.filter(ImageFilter.GaussianBlur(n/45));sd=lambda i,k:(lambda h:(lambda c,u:math.sqrt(sum(q*(v-u)**2 for v,q in enumerate(h))/c))(sum(h) or 1,sum(v*q for v,q in enumerate(h))/(sum(h) or 1)))(i.histogram(k))
    rel=lambda i:_ev('convert(min(max(float(a)/max(float(b),4)*100,0),255),"L")',a=i,b=i.filter(ImageFilter.GaussianBlur(n/45)))
    ring=ImageChops.multiply(ms.filter(ImageFilter.MaxFilter(61)),ok);D0=rel(Y);D1=rel(im.convert('L'));s0=sd(D0,ring) or 1;kd=sd(D1,ImageChops.multiply(ring,ImageChops.invert(lt.filter(ImageFilter.MaxFilter(9)))))/s0;kl=sd(D1,ImageChops.multiply(ring,lt.filter(ImageFilter.MinFilter(9))))/s0
    kk=cl2.point(lambda v:int(100*(kd+(kl-kd)*v/255)));res=Image.merge('RGB',[_ev('convert(min(max(float(c)*(1+(float(d)-100)/100*float(k)/100),0),255),"L")',c=c,d=D0,k=kk) for c in T1.split()])
    return Image.composite(res,im,ImageChops.lighter(core.filter(ImageFilter.GaussianBlur(n/300)),grow_(core,7).filter(ImageFilter.GaussianBlur(n/85))))
def byplace(T,lo,hi,ab,kb,kind,n,way=None,soft=9):
    """the plain colour of the horse's hair at every place, without strands"""
    A=T[lo:hi];o=Image.new('RGB',(256,256));o.putdata([tuple(int(sum(t[i][c] for t in A)/len(A)+.5) for c in range(3)) for i in range(65536)]);
    if way=='tip':o=o.crop((0,110,256,256)).resize((256,1),Image.BOX).resize((256,256))
    if way=='length':o=o.resize((256,1),Image.BOX).resize((256,256))
    z=o.filter(ImageFilter.GaussianBlur(soft)).tobytes();o=bytearray(n*n*3)
    for i,k in enumerate(kb):
        if k==kind:p=i*3;q=(ab[p+1]*256+ab[p])*3;o[p:p+3]=z[q:q+3]
    return Image.frombytes('RGB',(n,n),bytes(o))
def bodycol(L,m,w,test):
    M=L.load(m);V=M['V'];px=L.small(w['b'])[0].filter(ImageFilter.GaussianBlur(1.5)).load();X=sorted((sum(c),c) for q in M['grid'].values() for v in q if test(M,V,v) for c in[px[int(V[v*8+6]*Q)%Q,int(V[v*8+7]*Q)%Q]]);X=X[len(X)//4:-(len(X)//4) or None];return tuple(int(sum(x[1][i] for x in X)/len(X)) for i in range(3)) if X else None
def seam(L,m,y,n):
    """the skinny tail of the wild horses is two pieces: how near every place is to where they meet, all the way round (255 = on it)"""
    k=('seam',y,n)
    if k not in L.geo:
        T,R,_=L.geom(m,y);V=L.load(m)['V'];E=[v for v in R if R[v]=='t' and .665<V[v*8+6]<.72 and .5<V[v*8+7]<.515];c=[sum(V[v*8+i] for v in E)/len(E) for i in range(3)]
        F=[v for v in R if R[v]=='t' and .665<V[v*8+6]<.72 and .44<V[v*8+7]<.47];b=[sum(V[v*8+i] for v in F)/len(F) for i in range(3)];pos=lambda v:(round(V[v*8],4),round(V[v*8+1],4),round(V[v*8+2],4));par={};G=collections.defaultdict(list);N=collections.defaultdict(set)
        def f(a):
            while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
            return a
        T=[t for t in T if R[t[0]]=='t']
        for t in T:par[f(t[0])]=f(t[1]);par[f(t[1])]=f(t[2])
        for t in T:G[f(t[0])]+=t
        up={g:sum(sum((V[v*8+i]-c[i])*(c[i]-b[i]) for i in range(3)) for v in q)<0 for g,q in G.items()}      # every painted piece belongs to the skinny part or to the tuft
        for t in T:
            q=[pos(v) for v in t]
            for a,z in((0,1),(1,2),(2,0)):N[frozenset((q[a],q[z]))].add(up[f(t[0])])
        W=[tuple(q) for q,z in N.items() if len(z)==2 and len(q)==2 and all(math.dist(x,c)<.12 for x in q)]      # the ring where the two meet
        W=[tuple(a[i]+(b[i]-a[i])*z/4 for i in range(3)) for a,b in W for z in range(5)];L.geo['ring']=W;mid=[sum(q[i] for q in W)/len(W) for i in range(3)];hi,lo=max(W,key=lambda q:q[1]),min(W,key=lambda q:q[1]);upv=[hi[i]-lo[i] for i in range(3)];l=math.sqrt(sum(q*q for q in upv));upv=[q/l for q in upv];rad=l/2;st=Image.new('L',(n,n));S=ImageDraw.Draw(st)      # st: the stripe on top, the same on both pieces
        o=Image.new('L',(n,n));D=ImageDraw.Draw(o);ms=Image.new('L',(n,n));E2=ImageDraw.Draw(ms)
        for t in T:
            if R[t[0]]!='t':continue
            P=[tuple(V[v*8+i] for i in range(3)) for v in t]
            if min(math.dist(p,c) for p in P)>.25:E2.polygon(uvs(V,t,n),fill=255,outline=255);continue
            for u,p in split(uvs(V,t,n),P,n/500,60):
                d=min(math.dist(p,w) for w in W);h=max(0,min(1,(sum((p[i]-mid[i])*upv[i] for i in range(3))/rad+.1)/.4));h=int(255*h*h*(3-2*h));S.polygon(u,fill=h,outline=h)
                f=max(0,min(1,(.045-d)/.037));q=int(255*f*f*(3-2*f));D.polygon(u,fill=q,outline=q);E2.polygon(u,fill=255,outline=255)
        L.geo[k]=(spread(o.convert('RGB'),ms,(1.5,4)).getchannel(0),spread(st.convert('RGB'),ms,(1.5,4)).getchannel(0))
    return L.geo[k]
def wild(L,m,w,y,opt,F,coat,C,kd,ab,kb,n):
    """Jorvik Wild Horse: the light and shade are the game's own (from the breed's white horse), only the colours are the horse's; the breed's chestnut horse shows where which colour goes"""
    is_=lambda q:kd.point(lambda v:255 if v==q else 0);big=lambda x:x.resize((n,n),Image.BICUBIC);mk=kd.point(lambda v:255 if v else 0);bl=lambda i,k:i.filter(ImageFilter.GaussianBlur(k));Y=L.pic(named(m,'GH58_HairExtra_07')).convert('L').resize((n,n),Image.LANCZOS)
    D=rel(Y,mk,n,22);D=_ev('convert(min(max(float(a)*.6+float(b)*.4,0),255),"L")',a=D,b=rel(Y,mk,n,60))
    own=lambda T,k,way=None:Image.blend(byplace(T,3,14,ab,kb,k,n,way),F,.22) if not way else byplace(T,3,14,ab,kb,k,n,way)
    coat=bl(coat,n/70);mane=own(C.mane,85);tail=own(C.tail,170,'length' if y==1 else None);
    if y==1:       # one colour and one light where the two pieces of the tail meet
        sm,stripe=seam(L,m,y,n);c=tuple(int(v) for v in ImageStat.Stat(tail,ImageChops.multiply(sm.point(lambda v:255 if v>235 else 0),is_(170))).mean);tail=Image.composite(Image.new('RGB',(n,n),c),tail,sm);D=Image.composite(Image.new('L',(n,n),100),D,ImageChops.multiply(sm,is_(170)))
    res=Image.composite(tail,mane,is_(170));res=Image.composite(coat,res,is_(255))
    cr=bl(L.pic(named(m,'GH58_HairExtra_02')).convert('YCbCr').getchannel('Cr').resize((n,n),Image.LANCZOS),1).point(lambda v:max(0,min(255,(v-142)*16)))
    if y==1:
        g=L.geom(m,y);a0=min(L.load(m)['A'](v) for v in g[1] if g[1][v]=='t');c=bodycol(L,m,w,lambda M,V,v:a0-.12<M['A'](v)<a0-.005 and abs(V[v*8+M['sx']])<.022 and V[v*8+1]>L.crest(M,M['A'](v))-.05) or (60,50,45)
        k=ImageChops.multiply(cr,is_(170));e=(int(.655*n),int(.494*n),int(.728*n),int(.535*n));row=k.crop((e[0],e[1]-n//150,e[2],e[1])).resize((e[2]-e[0],1),Image.BOX).resize((e[2]-e[0],e[3]-e[1]));k.paste(row,e[:2]);k=Image.blend(k,bl(k,n/170),.6)      # it runs on past the end of the skinny part, so no pale rim there
        q=4096;z=Image.new('L',(q,q));o=Image.new('L',(q,q));px=lambda P:[((.78+a*.0002)*q,(.38+b*.0002)*q) for a,b in P];ImageDraw.Draw(o).polygon(px(((170,90),(335,90),(335,360),(170,360))),fill=255)      # where the stripe runs into the tuft the game's picture has a blurred square: here it ends in strands
        ImageDraw.Draw(z).polygon(px(((203,90),(202,165),(203,200),(204,240),(215,215),(224,275),(234,235),(248,310),(262,235),(275,280),(284,215),(299,245),(302,200),(303,165),(303,90))),fill=255);z,o=[bl(i,b).resize((n,n),Image.LANCZOS) for i,b in((z,6),(o,3))];k=Image.composite(z,k,o);k=Image.composite(stripe,k,sm);res=Image.composite(Image.new('RGB',(n,n),c),res,ImageChops.multiply(k,is_(170).filter(ImageFilter.MaxFilter(5))))
    if y==2:
        poly=lambda P:(lambda z:(ImageDraw.Draw(z).polygon([(a*n,b*n) for a,b in P],fill=255),z)[1])(Image.new('L',(n,n),0))
        fl=ImageChops.multiply(is_(85),poly(((.5,.38),(1,.38),(1,1),(.4,1),(.4,.7),(.44,.58),(.492,.56))));top=poly(((.45,.36),(.8,.36),(.8,.6),(.45,.63)))
        under=opt.get('bib') and hexc(opt['bib']) or bodycol(L,m,w,lambda M,V,v:.22<M['A'](v)<.5 and abs(V[v*8+M['sx']])<.05 and V[v*8+1]<.62*M['H'] and V[v*8+1]>.42*M['H']) or (120,110,100)
        light=ImageChops.multiply(ImageChops.invert(cr).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9)),fl);bib=ImageChops.multiply(light,top);tips=ImageChops.multiply(light,ImageChops.invert(top));soft=lambda k,a:Image.blend(k,bl(k,n/40),a)
        f=coat;band=ImageChops.multiply(bl(tips,n/12).point(lambda v:min(255,int(v*2.1))),fl);t=opt.get('band');t=hexc(t) if t else None
        deep=Image.new('RGB',(n,n),t) if t else Image.blend(tint(coat,Image.new('L',(n,n),62),1),mane,.18)
        f=Image.composite(deep,f,band.point(lambda v:int(v*.5)));f=Image.composite(Image.new('RGB',(n,n),under),f,soft(bib,.55).point(lambda v:int(v*.9)));f=Image.composite(own(C.mane,85,'tip'),f,soft(tips,.16));res=Image.composite(f,res,fl)
    h=ImageStat.Stat(res.convert('L'),mk).mean[0];res=tint(res,D,opt.get('deep',max(.72,min(1.1,1.32-h/255*.85))))
    core=mk.filter(ImageFilter.MinFilter(5));q=spread(res,core,(1.5,3,6));d=ImageChops.difference(res,q).convert('L').point(lambda v:255 if v>14 else 0);return Image.composite(q,res,ImageChops.multiply(ImageChops.multiply(d,ImageChops.invert(core)),ImageChops.multiply(mk,core.filter(ImageFilter.MaxFilter(7)))))      # no stray pixels along the edges of the pieces
def tummy(L,m,w,y,t):
    """a horse's own picture with the tufts in the colours of the coat around them"""
    im=L.pic(t);r=im.convert('RGB');n=r.size[0];pl,kd=places(L,m,y,n);mk=kd.point(lambda v:255 if v==255 else 0);o=Image.composite(tint(coatfield(L,m,w,y).resize(r.size,Image.BICUBIC),rel(r.convert('L'),kd.point(lambda v:255 if v else 0),n,30),1),r,mk.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1)))
    if 'A' in im.mode:o.putalpha(im.getchannel('A'))
    return o
def accent_of(L,m,w,src):
    """the strongest colour of the horse's own hair decorations, else of its coat (eyes, markings)"""
    for pics in ([(t,L.mask(m,y)) for y,t in src.items()],[(w['b'],None)]):
        best=None
        for t,mk in pics:
            im=L.small(t)[0];a=vivid(im,120,80)
            if mk:a=ImageChops.multiply(a,mk)
            h=im.convert('HSV').getchannel('H').histogram(a)
            if sum(h)<40:continue
            if mk and sum(h)>.35*sum(mk.histogram()[128:]):continue      # that is the hair itself
            i=max(range(32),key=lambda i:sum(h[(i*8+j)%256] for j in range(-8,16)));hh=im.convert('HSV').getchannel('H').point(lambda v,i=i:255 if min((v-i*8-4)%256,(i*8+4-v)%256)<13 else 0);a=ImageChops.multiply(a,hh);n=sum(a.histogram()[128:])
            if n>30 and (not best or n>best[0]):best=(n,tuple(int(sum(v*c for v,c in enumerate(b.histogram(a)))/n) for b in im.split()))
        if best:return (best[1],)
    return None
SKIP=re.compile('_Magic|Wings|Floof|_Mask|Emissive',re.I)
def wrong(cat,edits):
    """styles whose picture was drawn for another style (edits.HAIRFOR): the right set of the breed, or none (then it is filled in)"""
    n=0
    for m in cat['models']:
        for y in getattr(edits,'NOSTYLE',{}).get(m['id'],()):
            for w in m['whole']:
                w['h'].pop(str(y),None);w['h'].pop(y,None);w['no']=sorted(set(w.get('no') or [])|{y})
                if w.get('s')==y and w['h']:w['s']=min(int(k) for k in w['h'])
        for rx,ys,to in getattr(edits,'HAIRFOR',{}).get(m['id'],()):
            H={e['t']:e for e in m['hair']};N={e['n']:e for e in m['hair']}
            for w in m['whole']:
                for k,t in list(w['h'].items()):
                    if t in H and re.match(rx,H[t]['n']) and int(k) in ys:
                        x=to and N.get(re.sub(rx,to,H[t]['n']))
                        if to is False:del w['h'][k];w['no']=sorted(set(w.get('no') or [])|{int(k)})
                        elif x:w['h'][k]=x['t'];x['s']=sorted(set(x.get('s') or [])|{int(k)})
                        elif len(w['h'])>1:del w['h'][k]
                        n+=1
                if str(w.get('s')) not in {str(k) for k in w['h']} and w['h']:w['s']=min(int(k) for k in w['h'])
            for e in m['hair']:
                if re.match(rx,e['n']) and e.get('s'):e['s']=[y for y in e['s'] if y not in ys]
    return n
def apply(cat,out,edits,only=None,log=print):
    """cleans up, then shares the breeds out over a few processes (this file run as a program)"""
    import subprocess,sys,tempfile
    for m in cat['models']:
        hid={e['t'] for e in m['hair'] if e.get('hide')}
        if only:B={e['t']:e for e in m['body']};hid={t for w in m['whole'] if (B[w['b']].get('nm') or B[w['b']]['n']) in only for t in w['h'].values() if t in hid}
        if hid:
            hidden=[e for e in m['hair'] if e['t'] in hid];m['hair']=[e for e in m['hair'] if e['t'] not in hid]
            of={e['t']:e['of'] for e in hidden if e.get('of')};[w['h'].__setitem__(k,of[t]) for w in m['whole'] for k,t in list(w['h'].items()) if t in of and t in hid]
            for w in m['whole']:w['h']={k:t for k,t in w['h'].items() if t not in hid}
    log('hair pictures moved to the right style:',wrong(cat,edits));arch(cat,out,edits,log)
    todo=sorted([m for m in cat['models'] if m.get('gen') in getattr(edits,'FILLHAIR',()) and len(m['styles'])>1],key=lambda m:-len(m['styles'])*len(m['whole']))
    if only:todo=[m for m in todo if any((e.get('nm') or e['n']) in only for e in m['body'])]
    # breeds with many horses are cut in pieces of three, and the pieces shared out by size
    J=[];filled=[];d=tempfile.mkdtemp()
    for m in todo:
        B={e['t']:e for e in m['body']};N=len(m['styles']);c=[k for k,w in enumerate(m['whole']) if len(w['h'])<N and not B[w['b']].get('magic') and (not only or (B[w['b']].get('nm') or B[w['b']]['n']) in only)];J+=[(len(c[k:k+3])*N,m,c[k:k+3]) for k in range(0,len(c),3)]
    n=min(6,len(J)) or 1;Q_=[[0,[]] for _ in range(n)]
    for x in sorted(J,key=lambda x:-x[0]):q=min(Q_,key=lambda q:q[0]);q[0]+=x[0];q[1].append(x[1:])
    lend=lambda m:next((x['hair'] for x in cat['models'] if x['id']==getattr(edits,'HAIRFROM',{}).get(m['id'],[0])[0]),[])
    P=[]
    for i,(_,js) in enumerate(Q_):
        a=os.path.join(d,'%d.json'%i);json.dump(dict(cat=dict(models=[dict(m,cards=c,lend=lend(m)) for m,c in js],tex=cat['tex']),out=out,only=sorted(only) if only else None),open(a,'w',encoding='utf8'));P.append((a,subprocess.Popen([sys.executable,'-B',os.path.abspath(__file__),a],env=dict(os.environ,PYTHONIOENCODING='utf8'))))
    for a,q in P:
        if q.wait():raise SystemExit('hairmatch failed')
        r=json.load(open(a,encoding='utf8'));filled+=r['filled'];cat['tex'].update(r['tex'])
        for m in r['models']:
            o=next(x for x in cat['models'] if x['id']==m['id']);had={e['t'] for e in o['hair']};o['hair']+=[e for e in m['hair'] if e['t'] not in had]
            for k in m['cards']:o['whole'][k]=m['whole'][k]
        for l in r['log']:log(l)
        os.remove(a)
    os.rmdir(d);return filled
def fill(cat,out,edits,only,log):
    L=Lib(cat,out);filled=[]
    for m in cat['models']:
        if m.get('gen') not in getattr(edits,'FILLHAIR',()):continue
        B={e['t']:e for e in m['body']};H={e['t']:e for e in m['hair']};ok=[e for e in m['hair'] if not e.get('hide') and not SKIP.search(e['n'])]
        for wi,w in enumerate(m['whole']):
            if 'cards' in m and wi not in m['cards']:continue
            b=B[w['b']];nm=b.get('nm') or b['n']
            if b.get('magic') or re.search(r'_Magic(al)?$',b['n'],re.I) or not w['h']:continue
            I=any(isinstance(k,int) for k in w['h']);have={int(k) for k in w['h']};miss=[y for y in range(len(m['styles'])) if y not in have and y not in (w.get('no') or [])]
            if not miss or (only and nm not in only):continue
            src={int(k):t for k,t in w['h'].items()};opt={k:v for q in(m['id'],nm,m['id']+':'+nm) for k,v in getattr(edits,'HAIRLOOK',{}).get(q,{}).items()};num={x.group(1) for t in src.values() for x in [re.match(r'GH\d+_Hair(?:Extra|Unique)?_(\d+)$',H[t]['n'],re.I)] if x and H[t]['n'].split('_')[0]==m['id'].upper()}
            C=None;acc=None;add={}
            for y,what in [(opt.get('tummy'),'tummy')]+[(y,'wear') for y in opt.get('wear',{})]:          # asked for: these styles of its own, with other tufts or with their accessories
                if y not in src:continue
                t0=src[y];t=hashlib.md5(('hairmatch-t4'+t0+w['b']+str(opt.get(what))).encode()).hexdigest()[:15];im=tummy(L,m,w,y,t0) if what=='tummy' else wear(L,m,L.pic(t0),*opt['wear'][y])
                im.save(os.path.join(out,'textures',t+'.png'));cat['tex'][t]=list(cat['tex'][t0])[:2]+[1];m['hair'].append({**{k:v for k,v in H[t0].items() if k not in('i','ids','np','nid')},'t':t,'n':nm+' hair, '+m['styles'][y],'hide':1,'of':t0});w['h'][y if I else str(y)]=t
            if opt.get('clean') and opt['clean'][0] in miss:      # one style has the shape of its own: the same picture, without what is painted on top. The other styles go by that picture
                y,t0=opt['clean'][0],src[0];t=hashlib.md5(('hairmatch-c1'+t0+str(opt['clean'])).encode()).hexdigest()[:15];clean(L,m,t0,opt['clean'][1]).save(os.path.join(out,'textures',t+'.png'))
                cat['tex'][t]=list(cat['tex'][t0])[:2]+[1];m['hair'].append({**{k:v for k,v in H[t0].items() if k not in('i','ids','np','nid')},'t':t,'n':nm+' hair, '+m['styles'][y],'hide':1});w['h'][y if I else str(y)]=t;add[y]='its own, cleaned';miss.remove(y);src={y:t}
            for y in miss:
                hs=getattr(edits,'HAIRSET',{}).get(m['id']);c=[e for e in ok if re.match(hs[1],e['n'])] if hs and y in hs[0] else [e for e in ok if y in (e.get('s') or [])];c=[e for e in c if not re.match(r'(DarkRider|GH(?!%s_))'%m['id'][2:],e['n'])] or c
                fr=getattr(edits,'HAIRFROM',{}).get(m['id'])
                if not c and fr and y in fr[1]:c=[{**e,'s':[y]} for e in m.get('lend',()) if fr[1][y] in (e.get('s') or []) and not e.get('hide') and not SKIP.search(e['n'])]      # the same hair on another horse of the breed
                if not c:continue
                same=[e for e in c if len(num)==1 and re.search(r'_%s(_0\d)?$'%next(iter(num)),e['n'])]
                if same and not opt.get('always'):w['h'][y if I else str(y)]=same[0]['t'];add[y]=same[0]['n']+' (its own set)';continue
                if C is None:
                    sk=lambda im,mk:vivid(im,130,90) if sum(ImageChops.multiply(vivid(im,130,90),mk).histogram()[128:])<.3*sum(mk.histogram()[128:]) else None
                    if opt.get('nohue'):sk=lambda im,mk:(lambda h,q:ImageChops.multiply(h[0].point(lambda v:255 if q[0]<v<q[1] else 0),h[1].point(lambda v:255 if v>q[2] else 0)).filter(ImageFilter.MaxFilter(7)))(im.convert('HSV').split(),opt['nohue'])
                    C=Shades(L,m,src,None if opt.get('sharp') else sk,opt.get('skip',()),opt.get('only'),opt.get('sharp'))
                    if opt.get('tail')=='mane' and C.mane:C.tail=[[tuple(sum(q[i][c] for i in range(0,65536,97))/676 for c in range(3))]*65536 for q in C.mane];C.tail=[[tuple(int(v+.5) for v in q[0])]*65536 for q in C.tail]
                    if not C.mane:log('no hair to go by:',m['id'],nm);break
                    acc=[hexc(x) for x in opt['accent']] if opt.get('accent') else accent_of(L,m,w,src)
                im,e=make(L,m,w,y,c,C,opt,acc);t=hashlib.md5(('hairmatch-v6'+e['t']+w['b']+str(y)).encode()).hexdigest()[:15];im.save(os.path.join(out,'textures',t+'.png'))
                old=cat['tex'].pop(t,None);cat['tex'][t]=list(cat['tex'][e['t']])[:2]+[1];m['hair'].append({**{k:v for k,v in e.items() if k not in('i','ids','np','nid')},'t':t,'n':nm+' hair, '+m['styles'][y],'hide':1});w['h'][y if I else str(y)]=t;add[y]=e['n']
            for i,p in enumerate(m['parts']):          # knots with a part and a colour of their own (edits.OWNKNOTS)
                if p.get('own')!=nm or p['y'] not in add:continue
                y=p['y'];t0=w['h'][y if I else str(y)];im=L.pic(t0);W=im.size[0];k=Image.new('L',(W,W));q=L.load(m);[ImageDraw.Draw(k).polygon(uvs(q['V'],q['I'][j:j+3],W),fill=255,outline=255) for j in range(p['s'],p['s']+p['c'],3)];rgb=im.convert('RGB');al=im.getchannel('A') if 'A' in im.mode else None
                rgb=Image.composite(tint(Image.new('RGB',(W,W),hexc(opt['areacol'])),rel(rgb.convert('L'),k,W),1.2),rgb,k.filter(ImageFilter.MaxFilter(7)))
                if al:rgb.putalpha(al)
                t=hashlib.md5(('hairmatch-k1'+t0+opt['areacol']).encode()).hexdigest()[:15];rgb.save(os.path.join(out,'textures',t+'.png'));cat['tex'][t]=list(cat['tex'][t0])[:2]+[1];m['hair'].append({**{k_:v for k_,v in H[t0].items() if k_ not in('i','ids','np','nid')},'t':t,'n':nm+' hair, '+m['styles'][y]+' (single knots)','hide':1} if t0 in H else {**next(e for e in m['hair'] if e['t']==t0),'t':t,'n':nm+' hair, '+m['styles'][y]+' (single knots)'});w['o']={**w.get('o',{}),str(i):t}
            for y,g in opt.get('marks',{}).items():      # the painted-over copy of its own mane
                if opt.get('clean') and y==opt['clean'][0] and y in add:t=w['h'][y if I else str(y)];im=whiten(L,m,y,L.pic(t),g,opt['clean'][1]['hair']);im.save(os.path.join(out,'textures',t+'.png'))
            if add:filled.append((m['gen'],m['name'],b.get('nm') or '',b['n'],add));log('hair filled',m['id'],nm,add,'accent',acc)
    return filled
if __name__=='__main__':
    import sys,edits
    a=sys.argv[1];q=json.load(open(a,encoding='utf8'));c=q['cat'];old=set(c['tex']);lg=[];F=fill(c,q['out'],edits,q['only'],lambda *x:lg.append(' '.join(map(str,x))))
    json.dump(dict(models=c['models'],tex={e['t']:c['tex'][e['t']] for m in c['models'] for e in m['hair'] if e.get('hide')},filled=F,log=lg),open(a,'w',encoding='utf8'))
