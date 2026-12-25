import struct,pathlib,sys,pickle,re,collections
D=pathlib.Path(__file__).resolve().parents[3]/"done"
def table(h):
    d=h.read_bytes();n=struct.unpack_from('<I',d,0)[0];base=0x10+12*n-8;e=None;out=[]
    def done():
        if e and 0xb1a6e08 in e and 0x1c65a88 in e:
            p=base+e[0x1c65a88];s=struct.unpack_from('<I',d,p)[0]
            out.append((d[p+4:p+3+s].decode('latin1'),e.get(0xb6ef964,0),e[0xb1a6e08]))
    for t,k,v in struct.iter_unpack('<III',d[0x10:0x10+12*n]):
        if k==0: done();e={}
        elif e is not None:e.setdefault(k,v)
    done();return out
R={}
for v in ['2018','2019','2020','2021','2023','2025','2026']:
    T={}
    for h in sorted((D/v/'original'/'PackFiles').glob('*.csaheader')):
        try:
            for n,o,s in table(h): T.setdefault(n.lower(),(n,str(h.with_suffix('.csa')),o,s))
        except Exception as ex: print(v,h.name,repr(ex))
    R[v]=T;print(v,len(T),collections.Counter(k.rsplit('.',1)[-1] for k in T).most_common(9))
for v in ['2014','2015','2016','2017 (february)','2017 (october)']:
    T={}
    for l in open('all.tsv',encoding='utf-8'):
        z,p=l.rstrip('\n').split('\t')
        if p.startswith(v+'/original'): T[p.rsplit('/',1)[-1].lower()]=(p.rsplit('/',1)[-1],str(D/p),0,-1)
    R[v]=T;print(v,len(T))
pickle.dump(R,open('packs.pkl','wb'))
