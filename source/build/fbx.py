import struct,zlib,array
def parse(d):
    ver=struct.unpack_from('<I',d,23)[0];big=ver>=7500
    def node(p):
        if big: end,n,pl=struct.unpack_from('<QQQ',d,p);p+=24
        else: end,n,pl=struct.unpack_from('<III',d,p);p+=12
        L=d[p];p+=1
        if end==0:return None,p
        name=d[p:p+L].decode('latin1');p+=L;props=[];q=p
        for _ in range(n):
            t=chr(d[q]);q+=1
            if t in 'YCIFDL':
                f={'Y':'h','C':'b','I':'i','F':'f','D':'d','L':'q'}[t];z=struct.calcsize(f);props.append(struct.unpack_from('<'+f,d,q)[0]);q+=z
            elif t in 'SR':
                z=struct.unpack_from('<I',d,q)[0];props.append(d[q+4:q+4+z]);q+=4+z
            else:
                c,e,z=struct.unpack_from('<III',d,q);b=d[q+12:q+12+z];q+=12+z
                if e:b=zlib.decompress(b)
                props.append(array.array({'f':'f','d':'d','l':'q','i':'i','b':'b'}[t],b))
        p+=pl;kids=[]
        while p<end:
            k,p=node(p)
            if k is None:break
            kids.append(k)
        return (name,props,kids),end
    p=27;out=[]
    while p<len(d)-200:
        k,p=node(p)
        if k is None:break
        out.append(k)
    return ver,out
def kid(n,name): return next((k for k in n[2] if k[0]==name),None)
def load(path):
    ver,t=parse(open(path,'rb').read()); top={n[0]:n for n in t}
    ob=top['Objects'][2]; con=[c[1] for c in top['Connections'][2] if c[0]=='C']
    byid={o[1][0]:o for o in ob}; nm=lambda o:o[1][1].split(b'\0')[0].decode('latin1')
    kids={}; par={}
    for c in con: kids.setdefault(c[2],[]).append(c[1]);par.setdefault(c[1],[]).append(c[2])
    R=[]
    for o in ob:
        if o[0]!='Geometry' or not kid(o,'Vertices'):continue
        P=kid(o,'Vertices')[1][0];I=kid(o,'PolygonVertexIndex')[1][0]
        uvl=kid(o,'LayerElementUV');nl=kid(o,'LayerElementNormal')
        def layer(l,a,b):
            if not l:return None
            V=kid(l,a)[1][0];ix=kid(l,b);return V,(ix[1][0] if ix else None),kid(l,'MappingInformationType')[1][0].decode()
        UV=layer(uvl,'UV','UVIndex');N=layer(nl,'Normals','NormalsIndex')
        mid=[m for m in par.get(o[1][0],[]) if byid.get(m,[0])[0]=='Model'];mats=[];tex=[];props={}
        for m in mid:
            for pr in (kid(byid[m],'Properties70') or (0,0,[]))[2]:
                props[pr[1][0].decode()]=pr[1][4:]
            for c in kids.get(m,[]):
                if byid.get(c,[0])[0]=='Material':
                    mats.append(nm(byid[c]))
                    for x in kids.get(c,[]):
                        if byid.get(x,[0])[0]=='Texture':
                            f=kid(byid[x],'RelativeFilename') or kid(byid[x],'FileName');tex.append(f[1][0].decode('latin1') if f else nm(byid[x]))
        # unify corners
        m={};v=array.array('f');idx=[];poly=[]
        for k,i in enumerate(I):
            e=i<0
            if e:i=-i-1
            g=lambda L,w:(L[0][(j:=(L[1][k if 'Polygon' in L[2] else i] if L[1] is not None else (k if 'Polygon' in L[2] else i)))*w:j*w+w] if L else [0]*w)
            uv=tuple(g(UV,2));no=tuple(g(N,3));key=(i,uv,no)
            if key not in m:
                m[key]=len(m);v.extend([*P[i*3:i*3+3],*no,*uv])
            poly.append(m[key])
            if e:
                for q in range(1,len(poly)-1):idx+=[poly[0],poly[q],poly[q+1]]
                poly=[]
        R.append(dict(name=nm(byid[mid[0]]) if mid else nm(o),mats=mats,tex=tex,v=v,idx=array.array('I',idx),nv=len(m),props=props))
    return R
