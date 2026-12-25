import struct,re,array,pickle,os
_R=None
def packs():
    global _R
    if _R is None:_R=pickle.load(open(os.path.join(os.environ.get('CAH_SCRATCH','.'),'packs.pkl'),'rb'))
    return _R
def read(v,n):
    e=packs()[v].get(n.lower())
    if not e:return None
    with open(e[1],'rb') as f:
        if e[3]<0:return f.read()
        f.seek(e[2]);return f.read(e[3])
def names(b):
    out=[]
    for m in re.finditer(rb'[A-Za-z0-9_(][A-Za-z0-9_ .()&\\-]{2,}',b):
        for L in range(len(m.group()),2,-1):
            if m.start()>=4 and struct.unpack_from('<I',b,m.start()-4)[0]==L:out.append(m.group()[:L].decode());break
    return out
SIG=bytes([4,0,0,0,0x12,1,0,0])
def pme(d):
    R=[];i=16
    while True:
        i=d.find(SIG,i)
        if i<0 or i+16>len(d):break
        nv,ni=struct.unpack_from('<II',d,i+8);a=i+16;e=a+2*ni+32*nv
        if not nv or nv>65535 or not ni or ni>900000 or e>len(d):i+=1;continue
        idx=array.array('H',d[a:a+2*ni])
        if max(idx)>=nv:i+=1;continue
        v=array.array('f',d[a+2*ni:e])
        nn=names(d[max(0,i-420):i]) or ['?']
        R.append(dict(name=nn[-1],ctx=nn,v=v,idx=idx,nv=nv));i=e
    return R
