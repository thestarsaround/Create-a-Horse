# Moves a hair mesh from one model onto another whose body has the same texture layout.
# Every hair point is carried by the body around it: the nearby body points are matched to the
# same texture spot on the other body, and a best-fit local transform takes the hair point along.
import os, struct, math, array

def load(path):
    b = open(path, 'rb').read(); nv, ni = struct.unpack_from('<II', b)
    return list(struct.unpack_from('<%df' % (nv * 8), b, 8)), list(struct.unpack_from('<%dI' % ni, b, 8 + nv * 32))

def save(path, V, I):
    with open(path, 'wb') as f: f.write(struct.pack('<II', len(V) // 8, len(I))); f.write(struct.pack('<%df' % len(V), *V)); f.write(struct.pack('<%dI' % len(I), *I))

def solve(A, b):  # small dense solve, Gaussian elimination with pivoting
    n = len(A); M = [A[i][:] + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c])); M[c], M[p] = M[p], M[c]
        if abs(M[c][c]) < 1e-12: M[c][c] = 1e-12
        for r in range(n):
            if r != c:
                k = M[r][c] / M[c][c]
                if k: M[r] = [x - k * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]

def graft(dst_bin, dst_parts, src_bin, src_hair, src_body, dst_body, K=48, keep=None, extra=(), same=False):
    """same: both bodies sit in the same place, so the hair is copied as it is."""
    """dst_parts: the model's own parts (without an earlier graft). Returns (start, count, lo, hi)."""
    V, I = load(dst_bin); n0 = sum(p['c'] for p in dst_parts)
    I = I[:n0]; nv0 = max(I) + 1; V = V[:nv0 * 8]            # drop an earlier graft
    SV, SI = load(src_bin)
    sb = sorted(set(SI[src_body['s']:src_body['s'] + src_body['c']]))
    db = sorted(set(I[dst_body['s']:dst_body['s'] + dst_body['c']]))
    # texture-spot lookup on the destination body (grid of uv cells)
    G = 64; grid = {}
    for i in db: grid.setdefault((int(V[i*8+6] * G), int(V[i*8+7] * G)), []).append(i)
    def near_uv(u, v):
        cu, cv = int(u * G), int(v * G); best, bd = None, 1e9
        for r in range(0, 6):
            for du in range(-r, r + 1):
                for dv in range(-r, r + 1):
                    if max(abs(du), abs(dv)) != r: continue
                    for i in grid.get((cu + du, cv + dv), ()):
                        d = (V[i*8+6] - u) ** 2 + (V[i*8+7] - v) ** 2
                        if d < bd: best, bd = i, d
            if best is not None and r >= 1: break
        return best
    pair = {s: near_uv(SV[s*8+6], SV[s*8+7]) for s in sb}
    P = lambda A, i: (A[i*8], A[i*8+1], A[i*8+2])
    tris = [SI[k:k+3] for k in range(src_hair['s'], src_hair['s'] + src_hair['c'], 3)]
    cen = lambda A, t: [sum(A[i*8+a] for i in t) / 3 for a in range(3)]
    if keep: tris = [t for t in tris if keep(cen(SV, t))]
    hv = sorted({i for t in tris for i in t}); remap = {}
    sbp = [(s, P(SV, s)) for s in sb]
    NV = []
    for h in hv:
        x = P(SV, h)
        if same: remap[h] = nv0 + len(NV) // 8; NV += SV[h*8:h*8+8]; continue
        nb = sorted(sbp, key=lambda q: (q[1][0]-x[0])**2 + (q[1][1]-x[1])**2 + (q[1][2]-x[2])**2)[:K]
        d0 = math.dist(nb[0][1], x) + 1e-6
        # weighted least squares for the 3x4 transform y = A [p,1]; then again without the points that
        # disagree with the rest (an ear bent another way would otherwise throw the hair around)
        W = [1.0 / (math.dist(p, x) + d0) ** 2 for s, p in nb]
        for rnd in range(3):
            AtA = [[0.0] * 4 for _ in range(4)]; Atb = [[0.0] * 4 for _ in range(3)]
            for (s, p), w in zip(nb, W):
                q = (*p, 1.0); y = P(V, pair[s])
                for a in range(4):
                    for b in range(4): AtA[a][b] += w * q[a] * q[b]
                    for k in range(3): Atb[k][a] += w * q[a] * y[k]
            for a in range(3): AtA[a][a] += 1e-6
            R = [solve(AtA, Atb[k]) for k in range(3)]
            res = [math.dist([sum(R[k][a] * c for a, c in enumerate((*p, 1.0))) for k in range(3)], P(V, pair[s])) for s, p in nb]
            sg = 1.5 * sorted(res)[len(res) // 2] + 1e-4
            W = [w / (1 + (r / sg) ** 4) for w, r in zip(W, res)]
        y = [sum(R[k][a] * c for a, c in enumerate((*x, 1.0))) for k in range(3)]
        nx = P(SV[3:], h) if False else (SV[h*8+3], SV[h*8+4], SV[h*8+5])
        L = [[R[k][a] for a in range(3)] for k in range(3)]   # normal: inverse transpose of L (cofactor matrix)
        C = [[L[(r+1)%3][(c+1)%3] * L[(r+2)%3][(c+2)%3] - L[(r+1)%3][(c+2)%3] * L[(r+2)%3][(c+1)%3] for c in range(3)] for r in range(3)]
        nn = [sum(C[k][a] * nx[a] for a in range(3)) for k in range(3)]; l = math.sqrt(sum(c * c for c in nn)) or 1
        remap[h] = nv0 + len(NV) // 8; NV += [*y, *(c / l for c in nn), SV[h*8+6], SV[h*8+7]]
    NI = [remap[i] for t in tris for i in t]
    X = []                                   # extra parts: pieces of the model's own parts, copied (same points)
    at = n0 + len(NI)
    for p, k in extra:
        x = [i for j in range(p['s'], p['s'] + p['c'], 3) if k(cen(V, I[j:j+3])) for i in I[j:j+3]]; X.append((at, x)); at += len(x)
    save(dst_bin, V + NV, I + NI + [i for x in X for i in x[1]])
    pts = [V[i*8:i*8+3] for i in range(nv0)] + [NV[i*8:i*8+3] for i in range(len(NV) // 8)]
    return n0, len(NI), [(s, len(x)) for s, x in X], [min(p[k] for p in pts) for k in range(3)], [max(p[k] for p in pts) for k in range(3)]

def tint(src_png, ref_png, out_png):
    """Recolours a hair picture with the colours of another: brightness ranks are matched, then each
    brightness takes the average colour the other picture has at that rank. Transparency is kept."""
    from PIL import Image
    A = Image.open(src_png).convert('RGBA'); R = Image.open(ref_png).convert('RGB')
    lum = lambda c: (c[0] * 299 + c[1] * 587 + c[2] * 114) // 1000
    rp = sorted(R.getdata(), key=lum); n = len(rp)
    lut = []                                   # 256 rank steps of the reference, as average colours
    for k in range(256):
        seg = rp[k * n // 256:max(k * n // 256 + 1, (k + 1) * n // 256)]
        lut.append(tuple(sum(c[a] for c in seg) // len(seg) for a in range(3)))
    px = list(A.getdata()); L = sorted(lum(c) for c in px if c[3] > 8) or [0]; m = len(L)
    rank = [0] * 256; j = 0
    for v in range(256):
        while j < m and L[j] <= v: j += 1
        rank[v] = min(255, j * 256 // (m + 1))
    A.putdata([(*lut[rank[lum(c)]], c[3]) for c in px]); A.save(out_png)

def specks(bin_path,part,texs,most=.05,size=400):
    """Mane pieces nearly all see-through in every given picture (loose sparkles, other-form bits).
    Moves them to the end of the part's range, so they can be a part of their own; returns how many triangles they are."""
    import collections
    from PIL import Image
    V,I=load(bin_path);s,c=part['s'],part['c'];T=[tuple(I[k:k+3]) for k in range(s,s+c,3)]
    key=lambda i:(round(V[i*8],4),round(V[i*8+1],4),round(V[i*8+2],4));par={}
    def f(x):
        while par.setdefault(x,x)!=x:par[x]=par[par[x]];x=par[x]
        return x
    for t in T:
        a=f(key(t[0]))
        for i in t[1:]:par[f(key(i))]=a
    C=collections.defaultdict(list)
    for n,t in enumerate(T):C[f(key(t[0]))].append(n)
    A=[]
    for p in texs:
        im=Image.open(p)
        if 'A' not in im.getbands():return 0
        a=im.getchannel('A');A.append((a.load(),a.size))
    def cover(cc,px,W,H):
        n=k=0
        for t in cc:
            P=[(V[i*8+6],V[i*8+7]) for i in T[t]]
            for x in (0,.25,.5,.75,1):
                for y in (0,.25,.5,.75,1):
                    if x+y>1:continue
                    u=P[0][0]+(P[1][0]-P[0][0])*x+(P[2][0]-P[0][0])*y;v=P[0][1]+(P[1][1]-P[0][1])*x+(P[2][1]-P[0][1])*y
                    n+=1;k+=px[min(W-1,int((u%1)*W)),min(H-1,int((v%1)*H))]>=107
        return k/n
    out=set()
    for cc in C.values():
        if len(cc)<size and all(cover(cc,px,W,H)<most for px,(W,H) in A):out.update(cc)
    if not out or len(out)==len(T):return 0
    keep=[t for n,t in enumerate(T) if n not in out]+[t for n,t in enumerate(T) if n in out]
    I[s:s+c]=array.array('I',[i for t in keep for i in t]);save(bin_path,V,I)
    return 3*len(out)


def carve(bin_path,part,zs,fit=None):
    """the loose pieces of a part whose middle is at these places along the neck, moved to its end: how many corners they have"""
    import collections
    V,I=load(bin_path);s,c=part['s'],part['c'];T=[tuple(I[k:k+3]) for k in range(s,s+c,3)];par={}
    def f(x):
        while par.setdefault(x,x)!=x:par[x]=par[par[x]];x=par[x]
        return x
    for a,b,d in T:par[f(a)]=f(b);par[f(b)]=f(d)
    C=collections.defaultdict(list);[C[f(t[0])].append(n) for n,t in enumerate(T)];L=[]
    for q in C.values():
        z=[V[i*8+2] for n in q for i in T[n]]
        if max(z)-min(z)<.3 and any(a<=(max(z)+min(z))/2<=b for a,b in zs):L+=q
    if not L:return 0
    S=set(L);order=[n for n in range(len(T)) if n not in S]+sorted(L);I[s:s+c]=array.array('I',[i for n in order for i in T[n]]);save(bin_path,V,I)
    if fit and os.path.exists(fit):
        F=array.array('H',open(fit,'rb').read())
        if len(F)>=2*(s+c):F[2*s:2*(s+c)]=array.array('H',[F[2*(s+3*n+j)+q] for n in order for j in range(3) for q in range(2)]);open(fit,'wb').write(F.tobytes())
    return 3*len(L)
def ownknots(cat,out,edits):
    for m in cat['models']:
        for y,zs,who in getattr(edits,'OWNKNOTS',{}).get(m['id'],()):
            if any(p.get('own')==who and p['y']==y for p in m['parts']):continue
            p=next(p for p in m['parts'] if p['k']=='hair' and p['y']==y);n=carve(os.path.join(out,'models',m['id']+'.bin'),p,zs,os.path.join(out,'stencils','fit',m['id']+'.bin'));p['c']-=n
            m['parts'].append(dict(p,s=p['s']+p['c'],c=n,n=p['n']+' (single knots)',own=who));print('single knots',m['id'],p['n'],n//3)
def hide(bin_path,part,texs,tri=False,most=.05,size=400,fit=None):
    """Which pieces of a part each picture leaves (nearly) see-through: islands under `size` triangles with less than `most`
    of them showing, any island with less than 1%, and with tri=True (body parts) single triangles with nothing showing.
    The part's triangles are put in order: shown everywhere first, then one run per set of pictures that hide them.
    Returns [(count, set of picture indexes)] for those runs."""
    import collections
    from PIL import Image
    V,I=load(bin_path);s,c=part['s'],part['c'];T=[tuple(I[k:k+3]) for k in range(s,s+c,3)]
    key=lambda i:(round(V[i*8],4),round(V[i*8+1],4),round(V[i*8+2],4));par={}
    def f(x):
        while par.setdefault(x,x)!=x:par[x]=par[par[x]];x=par[x]
        return x
    for t in T:
        a=f(key(t[0]))
        for i in t[1:]:par[f(key(i))]=a
    C=collections.defaultdict(list)
    for n,t in enumerate(T):C[f(key(t[0]))].append(n)
    G=[(x,y) for x in (0,.125,.25,.375,.5,.625,.75,.875,1) for y in (0,.125,.25,.375,.5,.625,.75,.875,1) if x+y<=1]
    def shown(t,px,W,H):
        P=[(V[i*8+6],V[i*8+7]) for i in T[t]];k=0
        for x,y in G:
            u=P[0][0]+(P[1][0]-P[0][0])*x+(P[2][0]-P[0][0])*y;v=P[0][1]+(P[1][1]-P[0][1])*x+(P[2][1]-P[0][1])*y
            k+=px[min(W-1,int((u%1)*W)),min(H-1,int((v%1)*H))]>=107
        return k
    sig=[set() for _ in T]
    for j,p in enumerate(texs):
        im=Image.open(p)
        if 'A' not in im.getbands():continue
        a=im.getchannel('A');px,(W,H)=a.load(),a.size
        S=[shown(t,px,W,H) for t in range(len(T))]
        for cc in C.values():
            r=sum(S[t] for t in cc)/(len(cc)*len(G))
            if r<.01 or (len(cc)<size and r<most):
                for t in cc:sig[t].add(j)
            elif tri:
                for t in cc:
                    if not S[t]:sig[t].add(j)
    keys=sorted({frozenset(x) for x in sig if x},key=lambda x:sorted(x))
    if not keys:return []
    order=[n for n in range(len(T)) if not sig[n]]
    out=[]
    for kk in keys:
        L=[n for n in range(len(T)) if frozenset(sig[n])==kk];order+=L;out.append((3*len(L),set(kk)))
    I[s:s+c]=array.array('I',[i for n in order for i in T[n]]);save(bin_path,V,I)
    if fit and os.path.exists(fit):           # the stencil fit has a pair of numbers per corner: same order
        F=array.array('H',open(fit,'rb').read())
        if len(F)>=2*(s+c):F[2*s:2*(s+c)]=array.array('H',[F[2*(s+3*n+j)+q] for n in order for j in range(3) for q in range(2)]);open(fit,'wb').write(F.tobytes())
    return out
