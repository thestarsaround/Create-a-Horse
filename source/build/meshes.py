import sys,os,re,struct,array,pickle
sys.path.insert(0,os.path.dirname(__file__))
from pme import read,packs,names
VERS=['2014','2015','2016','2017 (february)','2017 (october)','2018','2019','2020','2021','2023','2025','2026']
def pme(d):
    R=[];i=16
    for m in re.finditer(rb'\x04\x00\x00\x00([\x12\x52])\x01\x00\x00',d):
        a=m.start()
        if a<i:continue
        st=32 if m[1]==b'\x12' else 36
        nv,ni=struct.unpack_from('<II',d,a+8);s=a+16;e=s+2*ni+st*nv
        if not nv or nv>65535 or not ni or ni%3 or e>len(d):continue
        idx=array.array('H',d[s:s+2*ni])
        if max(idx)>=nv:continue
        raw=array.array('f',d[s+2*ni:e]);k=st//4
        # 36-byte vertices carry a colour: find whether it sits before the uv
        if k==9:
            v=array.array('f')
            for q in range(nv):
                r=raw[q*9:q*9+9];v.extend(r[:6]);v.extend(r[7:9])
        else:v=raw
        nn=names(d[max(0,a-420):a]) or ['?']
        R.append(dict(name=nn[-1],v=v,idx=idx,nv=nv,raw=raw if k==9 else None));i=e
    return R
def psmparts(d):
    R=[];lim=0
    for m in re.finditer(rb'[\x12\x52]\x41\x00\x00',d):
        a=m.start()-4
        if a<40 or a<lim:continue
        nm=None
        for L in range(1,90):
            s=a-16-L
            if s>4 and struct.unpack_from('<I',d,s-4)[0]==L and d[s:s+L].isascii():nm=d[s:s+L].decode('latin1');break
        nv,=struct.unpack_from('<I',d,a);nb,=struct.unpack_from('<I',d,a+8)
        if nm is None or nb>400 or nv>65535 or not nv:continue
        st=52 if d[m.start()]==0x12 else 56
        q=a+12+4*nb
        if q+st*nv>len(d)+8:continue
        R.append((nm,nv,q,st));lim=q+st*nv-16
    return R
def load(v,n):
    """parts with their true position (from the .psm when there is one)"""
    P=pme(read(v,n+'.pme'));s=read(v,n+'.psm')
    if not s:return P,0
    S=psmparts(s);k=0
    for j,p in enumerate(P):
        cand=[S[j]] if j<len(S) and S[j][1]==p['nv'] else []
        cand+=[x for x in S if x[1]==p['nv']]
        for nm,nv,q,st in cand:
            off=st-8;hit=None
            for dq in (0,4,-4,8):
                try:
                    if all(abs(struct.unpack_from('<f',s,q+dq+st*i+off+z)[0]-p['v'][i*8+6+z//4])<.002 for i in (0,nv//2,nv-1) for z in (0,4)):hit=q+dq;break
                except struct.error:pass
            if hit is None:continue
            w=array.array('f',p['v'])
            for i in range(nv):w[i*8:i*8+6]=array.array('f',s[hit+st*i:hit+st*i+24])
            p['w']=w;p['pname']=nm;k+=1;break
    body=sorted((p for p in P if 'w' in p),key=lambda p:-('body' in p['name'].lower())*1e6-p['nv'])
    if k and body:
        c=body[0];n=c['nv'];za=sum(c['v'][2::8])/n;zb=sum(c['w'][2::8])/n
        flip=sum((c['v'][i*8+2]-za)*(c['w'][i*8+2]-zb) for i in range(n))<0
        for p in P:
            if 'w' in p:
                w=p['w']
                if flip:
                    for i in range(p['nv']):
                        for z in (0,2,3,5):w[i*8+z]=-w[i*8+z]
                p['v']=w;del p['w']
    return P,k
if __name__=='__main__':
    T=set()
    for v in reversed(VERS):
        for n,e in packs()[v].items():
            if n.endswith('.pme') and re.match(r'gh\d|gh3|ghorse|donkey_k|co\d_k|genericfoal|foaljor|guardian|darkrider\w*(keypose|skinmesh)|headlesshorsemanh|gen(stag|moose|bear)_k|ygo1_k|horse_(g|h|k|s|t|u)\w*.pme|bb_horse_a.p|nihili_m|gh_boun|pizz|bar_horse|mf_sen|meteor.p|starshine.p|tinc',n) and n not in T:
                T.add(n);b=n[:-4]
                try:P,k=load(v,b);
                except Exception as x:print('ERR',v,b,repr(x));continue
                bad=[p['name'] for p in P if 'pname' not in p]
                if k!=len(P) or not P:print(v,b,len(P),'placed',k,'psm' if read(v,b+'.psm') else 'nopsm',bad[:6])
    print(len(T))
