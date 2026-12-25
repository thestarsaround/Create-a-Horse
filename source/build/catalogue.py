"""Matches every curated texture to its model and writes library/catalogue.json + library/textures/
   python catalogue.py <scratch dir> [--nocopy]"""
import graft,hashlib,sys,os,re,json,zlib,pickle,shutil,collections,struct
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import names
from names import parse,title,COATS,MANES,BREED,SAME,MAGIC,VARIANT
from concurrent.futures import ThreadPoolExecutor
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.abspath(os.path.join(HERE,'..','..'))
DONE=os.path.abspath(os.path.join(ROOT,'..','..','All SSO Data Files'));OUT=os.path.join(ROOT,'library');SCR=sys.argv[1]
M=json.load(open(os.path.join(SCR,'models.json'),encoding='utf8'));px=pickle.load(open(os.path.join(SCR,'px.pkl'),'rb'))
VER=['Starshine Legacy 1','Starshine Legacy 2','Starshine Legacy 3','Starshine Legacy 4','Season Riders 1','Season Riders 2','Season Riders 3','Season Riders 4',
     '2014','2015','2016','2017 (february)','2017 (october)','2018','2019','2020','2021','2023','2025','2026']
VI={v:i for i,v in enumerate(VER)}

# ---------- unique pictures: name -> {hash: versions, newest copy}
T={}
for p,x in px.items():
    n=os.path.basename(p)[:-4];v=VI[p.split('/')[0]]
    t=T.setdefault(n.strip().lower(),{}).setdefault(f'{x[2][:12]}{x[0][0]:x}',dict(v=set(),p=None,last=-1,w=x[0][0],h=x[0][1],a=x[4],name=n.strip()))
    t['v'].add(v)
    if v>t['last']:t.update(last=v,p=p,name=n.strip())

# ---------- styles (= groups of hair parts with the same name) of every model
def label(id,n):
    l=n.lower()
    if 'unique' in l:return 'Signature style'
    m=re.search(r'extra_(\d+)(_\d+)?$',l)
    if m:return f'Extra style {int(m[1])}'+('b' if m[2] else '')
    m=re.match(r'horsehair(\d*)$',l)
    if m:
        if not m[1]:return 'Style 1'
        if int(m[1])<5:return f'Style {m[1]}'
        return 'Signature style' if int(re.sub(r'\D','',id) or 0)<33 else f'Style {m[1]}'
    if re.match(r'gh(\d+)_hair_01$',l):return 'Signature style'
    if 'mane' in l:return 'Mane'
    return 'Hair'
BODYPART=re.compile(r'(?i)body|^bear1$|gen_(donkey|stag|moose|bear)|animal_cow|horsestatue$|^plastichorse$|^bb_horse|sentinelstag|deertexture|-0$|furioso$|trotter_0|_eye|feather')
for id,m in M.items():
    st=[]
    for p in m['parts']:
        n=p['name'];body=bool(BODYPART.search(n)) and not re.search(r'(?i)hair',n)
        if id=='yulegoat':body=n!='WV_YuleGoat_Pine'
        p['kind']='body' if body else 'hair'
        if not body and n not in [s['part'] for s in st]:st.append(dict(part=n,label=label(id,n)))
    def rank(s):
        l=s['part'].lower();u=s['label']
        return (0 if u=='Signature style' else 1 if 'extra' in l else 2,l)
    o=sorted(st,key=rank);ix={s['part']:i for i,s in enumerate(o)}
    for p in m['parts']:
        if p['kind']=='hair':p['style']=ix[p['name']]
    seen=collections.Counter()
    for s in o:
        seen[s['label']]+=1
        if seen[s['label']]>1:s['label']+=f" {seen[s['label']]}"
    m['styles']=o
    # 'all': every hair part is worn at once (old games, animals, magic horses) instead of one style at a time
    m['all']=not re.match(r'gh(\d|orse)',id) or len(o)<2 or '_' in id
# which hair picture each numbered extra style uses (measured by comparing outlines, see README)
EXTRA={71:{1:'01',2:'02'},91:{1:'01',2:'02',3:'03'},92:{1:'01',2:'02'},95:{1:'00',2:'00',3:'03'},97:{1:'01',2:'02'},98:{1:'01',2:'02',3:'01',4:'04',5:'01'},
 100:{1:'01',2:'02',3:'02'},101:{1:'01',2:'02',3:'03',4:'01',5:'03',6:'03',7:'07'},102:{1:'01',2:'02',3:'u',4:'01',5:'01',6:'02',7:'u'},
 104:{1:'02',2:'u',3:'01',4:'u',5:'01',6:'u',7:'02'},105:{1:'02',2:'02',3:'03',4:'04'},106:{1:'01',2:'01',3:'01',4:'03'},86:{1:'00'}}
have=collections.defaultdict(set)
for n in T:
    q=parse(n)
    if q and not q['old'] and q['kind']=='hair' and not q['var']:have[q['num']].add(q['sub'])
def sty(id,pat):return [i for i,s in enumerate(M[id]['styles']) if re.search(pat,s['part'],re.I)]

# ---------- first generation: shared manes
FAM={5:['ghorse5','ghorse2'],6:['gh4'],7:['ghorse6'],8:['ghorse6'],9:['ghorse6'],10:['ghorse7'],11:['gh8'],12:['gh8'],13:['gh8'],14:['gh8'],15:['gh9','gh11'],16:['gh10'],17:['gh12'],18:['gh13'],19:['gh14'],
     20:['gh15'],21:['gh16'],22:['gh17','gh17old'],23:['gh18'],24:['gh19'],25:['gh20'],26:['gh21'],27:['gh23'],28:['gh24'],29:['gh25'],30:['gh26'],31:['gh27'],32:['gh28'],33:['gh29'],34:['gh29'],35:['gh30'],36:['gh31'],37:['gh32']}
WB=['gh3','gh22']                     # warmblood gen 1 and gen 1.5
for i in(1,2,3,4):FAM[i]=WB
wears=collections.defaultdict(list)
for b,(t,p) in MANES.items():wears[t].append((b,p))
def oldbody(n,q):
    k=q['num'];c=q['coat']
    if k==1:return WB
    if k==2:return ['ghorse2'] if re.search(r'black|friesian\d',c) else ['ghorse5']
    if k==17:return ['gh17','gh17old']
    return [{4:'gh4',6:'ghorse6',7:'ghorse7'}.get(k,f'gh{k}')]
def oldbreed(n,q):
    k,c=q['num'],q['coat']
    if k==1:return 'Jorvik Warmblood'
    if k==2:return 'Andalusian' if 'andal' in c else 'Friesian Horse' if re.search(r'black|friesian\d',c) else 'Friesian Sport Horse'
    if k==4:return 'Chincoteague Pony' if int(re.sub(r'\D','',c) or 1)>13 else 'Jorvik Pony'
    if k==6:return 'Arabian'
    if k==7:return 'North Swedish Horse' if 'ns' in c else 'Irish Cob'
    return BREED.get(k,f'Horse {k}')

import edits
# ---------- everything that isn't a numbered horse: pattern -> (model, body/hair, name shown, style pattern)
MANN={1:'gh31',2:'gh57',3:'gh60',4:'gh58old',5:'gh66',6:'gh71',7:'gh73',8:'gh74',9:'gh80',10:'gh84',11:'gh86',12:'gh85',13:'gh97',14:'gh93'}
def S(pat,id,kind,breed,style='.'):return (re.compile(pat),id,kind,breed,style)
SPECIAL=[S(rf'gen_mannequin_horsebody_{k:02d}',v,'body','Shop mannequin') for k,v in MANN.items()]+[
 S('gen_mannequin_horsehair_01','gh30','hair','Shop mannequin','horsehair35'),
 S('horsebody_calanthe_01','gh38','body','Calanthe'),S('horsehair_calanthe_01','gh38','hair','Calanthe'),
 S('druid_nix_body_01','gh29','body','Nix'),S('crazynightdust','gh16','body','Nightdust (crazy)'),
 S('gh_noretrofitstandardhorse_body_01','gh93','body','Test horse'),S('gh_noretrofitstandardhorse_uniquehair_01','gh93','hair','Test horse','unique'),
 S('guardianhorseconcorde_foal_body_01','foal','body','Concorde (foal)'),S('guardianhorseconcorde_foal_hair_01','foal','hair','Concorde (foal)'),
 S('foal58_body_.*','foalwild','body','Jorvik Wild Foal'),S('foal.*body.*|horsebodyfoal.*','foal','body','Foal'),S('foal.*hair.*|horsehairfoal.*','foal','hair','Foal'),S('butterfly_body02','sr_furioso','body','Butterfly'),S('tennessewalkinghorse_body','sr_azteca','body','Tennessee Walking Horse'),S('tennessewalkinghorse_hair','sr_azteca','hair','Tennessee Walking Horse'),S('gh100_cardinalfeather_01','feather','body','Cardinal feather'),
 S('gen_donkey_0.','donkey','body','Donkey'),S('animal_cow_3_.*','cow3','body','Cow'),S('animal_cow_4_.*','cow4','body','Cow'),S('cow_longhorn_01','cow4','body','Longhorn cow'),
 S('gen_stag_01','stag','body','Stag'),S('gen_fawn_01','stag','body','Fawn'),S('mf_sentinelstag_01','stag','body','Sentinel Stag'),S('mf_sentinelstag_horns_01','stagantlers','body','Sentinel Stag antlers'),
 S('gen_moose_01','moose','body','Moose'),S('gen_moose_eye_01','moose','body','Moose eyes','eye'),S('gen_bear_01','genbear','body','Bear'),S('bear1','bear','body','Bear'),S('deertexture.*','reindeer','body','Deer'),
 S('wv_yulegoat_01|ygo1_texture_01','yulegoat','body','Yule Goat'),S('wv_yulegoat_.*','yulegoat','hair','Yule Goat tail'),
 S('meteor_body','sl_meteor','body','Meteor'),S('starshinebody','sl_starshine','body','Starshine'),S('tincan_body','sl_tincan','body','Tin-Can'),S('khaan_body','sl_khaan','body','Khaan'),
 S('concorde','sl_concorde','body','Concorde'),S('annehorse','sl_concorde','body','Anne’s horse'),
 S('tincan_body3','tincan3','body','Tin-Can'),S('tincan_hair','tincan3','hair','Tin-Can'),S('msmorsehorse','tincan3','body','Ms Morse’s horse'),S('msmorsehorsehair','tincan3','hair','Ms Morse’s horse'),
 S('guardianhorsemeteor_body_01','gmeteor','body','Meteor'),S('guardianhorsemeteor_hair_01','gmeteor','hair','Meteor'),
 S('guardianhorsestarshine_body_01','gstarshine','body','Starshine'),S('guardianhorsestarshine_hair_01','gstarshine','hair','Starshine'),
 S('guardianhorsetincan_body_01','gtincan','body','Tin-Can'),S('guardianhorsetincan_hair_01','gtincan','hair','Tin-Can'),
 S('guardianhorseconcorde_body_02','gconcorde','body','Concorde'),S('guardianhorseconcorde_hair_02','gconcorde','hair','Concorde'),
 S('nihili_body','nihili','body','Nihili'),S('nihili_hair','nihili','hair','Nihili'),S('darkrider_nihili_body_magic','nihili2','body','Nihili'),S('darkridernihili_hair_normal','nihili2','hair','Nihili','normal'),
 S('darkriderhorseacerbus_body_01','acerbus','body','Acerbus'),S('darkriderhorseacerbus_hair_01','acerbus','hair','Acerbus'),S('darkriderhorsemortifa_body','mortifa','body','Mortifa'),S('darkriderhorsemortifa_hair','mortifa','hair','Mortifa'),
 S('gh60_body_khaan(_magical)?','khaan60','body','Khaan'),S('gh60_hairextra_khaan(_magical)?','khaan60','hair','Khaan'),
 S('hh_horsebody','headless','body','Headless Horseman’s horse'),S('hh_horsehair','headless','hair','Headless Horseman’s horse'),S('ghbouncyhorse_body_.*','bouncy','body','Bouncy horse'),
 S('bb_horse_01','mechhorse','body','Mechanical horse','BB_Horse_01'),S('bb_horse_gear_01','mechhorse','body','Mechanical horse: gears','BB_Horse_Gear_01'),S('bb_horse_pipes_01','mechhorse','body','Mechanical horse: pipes','BB_Horse_Pipes_01'),
 S('bb_horse_cylinders_01','mechhorse','body','Mechanical horse: cylinders','BB_Horse_Cylinders_01'),S('bb_horse_eyes_01','mechhorse','body','Mechanical horse: eyes','BB_Horse_Eyes_01'),
 S('bar_horsestatue_01_body','statue','body','Racetrack statue'),S('bar_horsestatue_01_hair','statue','hair','Racetrack statue'),
 S('oldtownsquarehorsestatue','otsstatue','body','Old Town Square statue'),S('plastichorse','plastic','body','Shop display horse'),S('plastichorse_hair','plastic','hair','Shop display horse')]

# ---------- Season Riders: shape and breed from the old games' own model files
OLD=pickle.load(open(os.path.join(SCR,'old.pkl'),'rb'));SR={}
FAMH={1367:'sr_irish',1378:'sr_danish',1343:'sr_furioso',1530:'sr_waler',1573:'sr_azteca',1434:'sr_appaloosa',1471:'sr_parade'}
SPLIT=lambda s:re.sub(r'(?<=[a-z])(?=[A-Z])',' ',s).replace('_',' ')
NICE={'AkhalTeke':'Akhal-Teke','AngloArab':'Anglo-Arab','Azteka':'Azteca','PREAndalucian':'PRE Andalusian','Arab':'Arabian','CanadianWamblood':'Canadian Warmblood','DutchWamblood':'Dutch Warmblood','SelleFrancais':'Selle Français',
 'Finnish':'Finnhorse','FinnishHorse':'Finnhorse','Hannoverian':'Hanoverian','IrishDraft':'Irish Draught','Lippizzaner':'Lipizzaner','PaintHorsePinto':'Paint Horse (Pinto)','Budenny':'Budyonny','MangalargaMarchado':'Mangalarga Marchador'}
for p,r in sorted(OLD.items()):
    if isinstance(r,str) or not p.startswith('Season'):continue
    b=re.sub(r'(?i)^horse_','',os.path.basename(p)[:-4])
    if re.search(r'(?i)test|^horse\d?$|sadle|khaan|statue|skin|^horsesho',b):continue
    for n,mats,t,nv,hh,bb in r:
        if nv not in FAMH:continue
        bt=t[0].rsplit('.',1)[0].lower().strip()
        if 'irish_drought' in bt and b!='IrishDraft' or 'australian_warm' in bt and b!='AustralianWarmblood':continue
        if nv==1471 and not bt.startswith('missouri'):continue
        hs=[({'westphalianmane':'walermane','westphalianhair':'australian_warmbloodhair'}.get(a.lower(),a),c[0].rsplit('.',1)[0].lower().strip()) for a,mm,c,v2,h2,b2 in r if c and re.search('(?i)hair|mane',a)]
        if nv==1471:hs=[('Missouri Fox Trotter_1','missouri_fox_trotterhair')]
        e=SR.setdefault(bt,dict(fam={},breed='Missouri Fox Trotter' if nv==1471 else NICE.get(b,SPLIT(b))))
        e['fam'].setdefault('sr_bashkir' if n.lower().startswith('bashkir') else FAMH[nv],{a.lower():c for a,c in hs})
SR.setdefault('mangalargabody-1',dict(fam=SR['mangalargabody']['fam'],breed=SR['mangalargabody']['breed']))
srh=collections.defaultdict(list)
for b,d in SR.items():
    for f,hs in d['fam'].items():
        for a,c in hs.items():
            for i,s in enumerate(M[f]['styles']):
                if s['part'].lower()==a and c not in SR and c!=b:srh[c].append((f,i,d['breed']))

# ---------- assignment
B=collections.defaultdict(dict);H=collections.defaultdict(dict);W=collections.defaultdict(list);LOST=[]
hairid={}
for b,c in COATS.items():hairid.setdefault(c[5].lower(),c[0])
def variants(n,id):
    """the pictures of that name that belong on this version of the model"""
    L=list(T[n].items())
    if id=='gh58old':L=[(h,t) for h,t in L if min(t['v'])<VI['2026']]
    if id=='gh58':L=[(h,t) for h,t in L if max(t['v'])>=VI['2026']]
    if id=='gh17old':L=[(h,t) for h,t in L if min(t['v'])<VI['2019']]
    if id=='gh17':L=[(h,t) for h,t in L if max(t['v'])>=VI['2019']]
    return L
def add(id,kind,n,breed,hid=None,styles=None,fx=False,magic=False,key=None,only=None):
    D=B if kind=='body' else H;ok=False
    for h,t in variants(n,id):
        e=D[id].get(h)
        if e:
            if t['name'].lower() not in [x.lower() for x in e['names']]:e['names'].append(t['name'])
            if t['last']>e['last']:e.update(name=t['name'],last=t['last'])
            e['v']|=t['v'];e['keys'].add(key)
            if styles:e['styles']=sorted(set(e['styles'] or [])|set(styles))
        else:D[id][h]=dict(t=h,name=t['name'],names=[t['name']],breed=breed,id=hid,styles=styles,fx=fx,magic=magic,v=set(t['v']),last=t['last'],keys={key},only=only)
        ok=True
    return ok
def num2model(q):
    n=q['num'];id=f"gh{n}_{q['var']}" if q['var'] else None
    if id in M:return [id]
    if n==97 and q['var']=='magicsummer':return ['gh97_magicsummersand']
    k=SAME.get(n,n);return ['gh58old','gh58'] if k==58 else [f'gh{k}']
def hairstyles(n,q,id):
    num,s,m=q['num'],q['sub'],M[id];allst=list(range(len(m['styles'])))
    if '_' in id:
        if 'floof' in n:return sty(id,'floof')
        if 'wings' in n:return sty(id,'wings')
        return [i for i in allst if not re.search('(?i)floof|wings',m['styles'][i]['part'])]
    if s=='feather':return []
    if num==54:return sty(id,'gh46_hair_01' if q['coat']=='01' else 'extra')
    if num==64:return sty(id,'^horsehair4$')
    if num in(59,62):return sty(id,'unique')
    if num==95 and q['var']=='magickyria':return sty(id,'extra_02')
    if n.startswith('gh95_hair_06_0'):return sty(id,'extra_01' if '02_extra' in n else 'extra_03')
    if q['var']=='magicrainbow':return sty(id,'extra_01' if num==58 else 'extra_03')
    if num==31:return sty(id,'horsehair36' if s=='hairunique' else r'^horsehair\d?$')
    x=EXTRA.get(num,{})
    if s=='hairunique':
        st=sty(id,'unique') or sty(id,r'gh\d+_hair_01')
        st+=[i for e,k in x.items() if k=='u' for i in sty(id,rf'extra_{e:02d}$')]
        if 'hairextra' not in have[num]:st+=sty(id,'extra')
        return st
    if s=='hairextra':
        if q['var']=='sportfriesian':return sty(id,'extra_0[12]' if (q['style'] or 1)<3 else 'extra_03')
        if num==86:return sty(id,'extra_01_02$' if q['style'] else 'extra_01$')
        if x:
            k=f"{q['style']:02d}" if q['style'] else '00'
            st=[i for e,y in x.items() if y==k for i in sty(id,rf'extra_{e:02d}$')]
            return st or sty(id,rf"extra_{q['style'] or 1:02d}$") or sty(id,'extra')
        return sty(id,'extra')
    st=sty(id,r'^horsehair\d*$')+sty(id,r'^gh\d+_hair_01$')
    if 'hairextra' not in have[num] and 'hairunique' not in have[num]:st+=sty(id,'extra')
    return st
DEFB={'gh3':'Jorvik Warmblood','gh22':'Jorvik Warmblood','gh4':'Jorvik Pony','ghorse5':'Andalusian','ghorse2':'Friesian Horse','ghorse6':'Arabian','ghorse7':'Irish Cob'}
for n in sorted(T):
    q=parse(n);done=False
    sp=next((s for s in SPECIAL if s[0].fullmatch(n)),None)
    if sp:
        r,id,kind,breed,st=sp;key=breed+(re.search(r'_\d+$',n) or [''])[0]
        if kind=='body':done=add(id,'body',n,breed,key=key,only=None if st=='.' else [i for i,p in enumerate(M[id]['parts']) if re.search(st+'$' if st!='eye' else 'eye',p['name'],re.I)])
        else:done=add(id,'hair',n,breed,styles=sty(id,st),key=key)
    elif n in SR:
        for f in SR[n]['fam']:done=add(f,'body',n,SR[n]['breed'],key=n)
    elif n in srh:
        for f in {x[0] for x in srh[n]}:
            X=[x for x in srh[n] if x[0]==f];done=add(f,'hair',n,X[0][2],styles=sorted({x[1] for x in X}),key=n)
    elif q and q['old'] and q['kind']=='body':
        for id in oldbody(n,q):
            if id in M:done=add(id,'body',n,oldbreed(n,q),(COATS.get(n) or [None])[0],fx=q['fx'],key=n) or done
    elif q and q['old']:
        f=q['fam'];ids=list(FAM.get(f,[]))
        if f==15 and n in wears:ids=sorted({'gh9' if b.startswith('horse9') else 'gh11' for b,p in wears[n]})
        if f==5 and n in wears:ids=sorted({oldbody(b,parse(b))[0] for b,p in wears[n]})
        for id in ids:
            own=sty(id,'horsehair[789]' if f in(7,8,9) else 'horsehair1[1-4]' if 11<=f<=14 else 'horsehair3[34]' if f in(33,34) else rf'^horsehair{f}$') if f>4 else []
            br=oldbreed(wears[n][0][0],parse(wears[n][0][0])) if n in wears else DEFB.get(id) or BREED.get(int(re.sub(r'\D','',id)),'')
            done=add(id,'hair',n,br,hairid.get(n),styles=sorted(set(own+sty(id,r'^horsehair[1-4]?$'))),key=n) or done
    elif q:
        for id in num2model(q):
            if id not in M:continue
            key=(q['num'],q['var'],q['coat'],q['magic']);ttl=title(q)
            if q['kind']=='body':done=add(id,'body',n,ttl,(COATS.get(n) or [None])[0],fx=q['fx'],magic=q['magic'],key=key) or done;continue
            st=hairstyles(n,q,id)
            if q['sub']!='feather' and not st:st=list(range(len(M[id]['styles'])));print('  any style:',n,id)
            done=add(id,'hair',n,ttl,hairid.get(n),styles=sorted(set(st)),fx=q['fx'] or q['sub']=='feather',magic=q['magic'],key=key) or done
    if not done:LOST.append(n)
# the wild foals wear the manes of the grown Jorvik Wild Horse
for k in('01','03','04','09'):add('foalwild','hair','gh58_hairextra_'+k,'Jorvik Wild Foal',styles=[0],key='Jorvik Wild Foal_'+k)
print('not placed:',len(LOST),LOST)
for b,h in edits.MANE.items():assert b in T and h in T,('a mane that does not exist',b,h)

# ---------- pictures that only cover some hairstyles: start with the style they really fit
import struct,array
from PIL import Image
import edits
CF=os.path.join(SCR,'cover.pkl');COVER=pickle.load(open(CF,'rb')) if os.path.exists(CF) else {}
PATH={h:t['p'] for d in T.values() for h,t in d.items()}
def cover(a):
    id,h=a;k=(id,h,M[id]['nv'])
    if k in COVER:return k,COVER[k]
    with Image.open(os.path.join(DONE,PATH[h])) as im:al=im.convert('RGBA').getchannel('A').resize((256,256),Image.BOX).load()
    b=open(os.path.join(OUT,'models',id+'.bin'),'rb').read();nv,ni=struct.unpack_from('<II',b);V=array.array('f',b[8:8+nv*32]);I=array.array('I',b[8+nv*32:]);r={}
    for p in M[id]['parts']:
        if p['kind']!='hair':continue
        n=o=0
        for t in range(p['start'],p['start']+p['count'],3):
            u=sum(V[i*8+6] for i in I[t:t+3])/3%1;v=sum(V[i*8+7] for i in I[t:t+3])/3%1;n+=1;o+=al[min(255,int(u*256)),min(255,int(v*256))]>100
        x=r.setdefault(p['style'],[0,0]);x[0]+=o;x[1]+=n
    return k,{s:o/n for s,(o,n) in r.items()}
ALPHA={h:t['a'] for d in T.values() for h,t in d.items()}
todo=[(id,h) for id,m in M.items() if not m['all'] for h,e in H[id].items() if e['styles'] and len(e['styles'])>1 and ALPHA[h] and ALPHA[h][0]<100]
with ThreadPoolExecutor(8) as ex:
    for k,r in ex.map(cover,todo):COVER[k]=r
pickle.dump(COVER,open(CF,'wb'))
for id,h in todo:
    e=H[id][h];r=COVER[(id,h,M[id]['nv'])];best_=max(e['styles'],key=lambda s:r[s])
    if r[min(e['styles'])]<.35 and r[best_]>r[min(e['styles'])]+.15:e['first']=best_;print('  starts with another style:',id,e['name'],{s:round(x,2) for s,x in r.items()})

# ---------- whole horses
def best(cands,v):
    """newest hair picture that existed together with this coat"""
    L=[e for e in cands if v in e['v']] or sorted(cands,key=lambda e:min(abs(x-v) for x in e['v']))[:1]
    return max(L,key=lambda e:e['last']) if L else None
digits=lambda s:int(re.sub(r'\D','',s) or 0)
GUESS=[];SOLD=[]
WEARS=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'horses.json')))['wears']   # coat -> the manes the 2026 game sells it with: picture, style
for id,m in M.items():
    hk=collections.defaultdict(list);byname=collections.defaultdict(list)
    for e in H[id].values():
        for n in e['names']:byname[n.lower()].append(e)
        if not e['fx']:
            for k in e['keys']:hk[k].append(e)
    good=[e for e in H[id].values() if not e['fx'] and e['styles']];seen=set()
    for h,e in B[id].items():
        if e['fx'] or e['only']:continue
        v=max(e['v']);h2={};pref=None
        def put(x):
            for i in x['styles'] or []:h2.setdefault(i,x['t'])
        for n in [x.lower() for x in e['names']]:
            q=parse(n)
            if n in SR and id in SR[n]['fam']:
                for a,c in SR[n]['fam'][id].items():
                    for i,s in enumerate(m['styles']):
                        if s['part'].lower()==a:
                            b=best(byname.get(c,[]),v);h2[i]=b['t'] if b else h
                for i,s in enumerate(m['styles']):h2.setdefault(i,h)
                continue
            if n not in MANES and n in COATS and byname.get(COATS[n][5].lower()):put(best(byname[COATS[n][5].lower()],v))
            if n in MANES and byname.get(MANES[n][0]):
                put(best(byname[MANES[n][0]],v))
                k=[i for i,s in enumerate(m['styles']) if s['part'].lower()==MANES[n][1]]
                if k and pref is None:pref=k[0]
            for k in e['keys']:
                g=collections.defaultdict(list)
                for x in hk.get(k,[]):
                    for i in x['styles'] or []:g[i].append(x)
                for i,L in g.items():h2.setdefault(i,best(L,v)['t'])
            if not h2 and q and good:
                # no table entry: take the mane with the same number, then the nearest one
                if q['old']:
                    s='bodys' in n;L=[x for x in good if any(('hairs' in y.lower())==s for y in x['names'])] or good
                    L=sorted(L,key=lambda x:(min(abs(digits(re.sub(r'^horsehair\d*','',y.lower()))-digits(re.sub(r'^horse\d*body','',n))) for y in x['names']),-x['last']))
                else:
                    L=[x for x in good if any(isinstance(k,tuple) and k[0]==q['num'] and k[1]==q['var'] and k[3]==q['magic'] for k in x['keys'])] or [x for x in good if any(isinstance(k,tuple) and k[0]==q['num'] and k[1]==q['var'] for k in x['keys'])] or [x for x in good if any(isinstance(k,tuple) and k[0]==q['num'] for k in x['keys'])] or good
                    L=sorted(L,key=lambda x:(min(abs(digits(k[2])-digits(q['coat'])) for k in x['keys'] if isinstance(k,tuple)) if any(isinstance(k,tuple) for k in x['keys']) else 99,-x['last']))
                put(L[0]);GUESS.append((id,n,L[0]['name']))
        if not h2 and good:
            x=max(good,key=lambda y:len(y['v']));put(x);GUESS.append((id,e['name'],x['name']))
        # a horse sold with its breed's own mane starts in exactly that colour and style
        for n in e['names']:
            if byname.get(edits.MANE.get(n.lower())):
                x=edits.MANE[n.lower()];h2={};put(best(byname[x],v))
                pref=next((i for i,s in enumerate(m['styles']) if s['part'].lower()==x.split('_')[0] and not re.fullmatch('horsehair[1-4]?',x.split('_')[0])),None)   # and the style that mane was drawn for
        want=[(x,y) for n in e['names'] for x,y in WEARS.get(n.lower(),[]) if re.match(r'gh\d+_hair',x) and byname.get(x)];start=None
        if want:
            now={n.lower() for x in h2.values() if x in H[id] for n in H[id][x]['names']}
            x,y=next((q for q in want if q[0] in now),want[0])
            if x not in now:
                col=re.compile(re.sub('hair(extra|unique)?','hair(extra|unique)?',x)+r'(_\d+)?$');h2={};SOLD.append((id,e['name'],x))
                for n in sorted(byname):
                    if col.match(n):put(best(byname[n],v))
            b=best(byname[x],v);can=b['styles'] or []
            start=next((i for i in can if m['styles'][i]['part'].lower()==y),min(can) if can and 'hairunique' in x else None)
            if start is not None:h2[start]=b['t']
        sig=(h,tuple(sorted(h2.items())))
        if sig in seen:continue
        s=start if start in h2 else pref if pref in h2 else min(h2) if h2 else None
        if s is not None and 'first' in H[id].get(h2[s],{}):
            f=H[id][h2[s]]['first'];s=f if h2.get(f)==h2[s] else s
        seen.add(sig);W[id].append(dict(b=h,h=h2,s=s))

# ---------- write
files={}
used={h for D in(B,H) for L in D.values() for h in L}
for d in T.values():
    for h,t in d.items():
        if h in used and (h not in files or t['last']>files[h]['last']):files[h]=t
TX=os.path.join(OUT,'textures');os.makedirs(TX,exist_ok=True)
def cp(x):
    h,t=x;q=os.path.join(TX,h+'.png');s=os.path.join(DONE,t['p'])
    if not os.path.exists(q) or os.path.getsize(q)!=os.path.getsize(s):shutil.copyfile(s,q)
_AWAY0=os.path.join(os.path.dirname(ROOT),'build files','Unused library files')   # files the last build moved out: back in while building (some are colour references)
for _dp,_,_F in os.walk(_AWAY0):
    for _f in _F:
        _rel=os.path.relpath(os.path.join(_dp,_f),_AWAY0);_to=os.path.join(OUT,_rel)
        if not os.path.exists(_to):os.makedirs(os.path.dirname(_to),exist_ok=True);os.replace(os.path.join(_dp,_f),_to)
if '--nocopy' not in sys.argv:
    with ThreadPoolExecutor(6) as ex:list(ex.map(cp,files.items()))
# the owner wants the two 2017 versions shown as one: SHOWN = the versions people see, at(i) = where version i is in it
SHOWN=list(dict.fromkeys(re.sub(r' \(.*\)$','',x) for x in VER))
at=lambda i:SHOWN.index(re.sub(r' \(.*\)$','',VER[i]))
def span(v):
    a,b=SHOWN[at(min(v))],SHOWN[at(max(v))]
    return a if a==b else f'{a} – {b}'
def nat(s):return [(0,int(x),'') if x.isdigit() else (1,0,x) for x in re.split(r'(\d+)',s.lower()) if x]
import edits;EDITED=set()
# ---------- what the sort and filter menus need (build/horses.json: for-sale numbers and NPC horses read out of the 2026 game)
HORSES=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'horses.json')))
# the 3.5 ones are called GEN3_5 by the game itself; characters and animals have no generation
GEN={**{k:'1' for k in('gh3','gh4','gh8','ghorse2','ghorse5','ghorse6','ghorse7')},'gh22':'1.5'}
def gen(m):
    n=re.match(r'gh(\d+)',m['id'])
    if m['id'] in edits.GEN:return edits.GEN[m['id']]
    if m['game'] in edits.GAMEGEN:return edits.GAMEGEN[m['game']]
    if m['id'] in GEN:return GEN[m['id']]
    if not n or not m['game'].startswith('SSO') or 'characters' in m['game'] or 'animals' in m['game']:return None
    k=int(n[1]);return '2' if k<28 else '3.5' if k in(95,98,103,106,108) else '3'
PLAIN={'Friesian Horse':'Friesian','Friesian Sporthorse':'Friesian Sport Horse','Tennessee Walking Horse':'Tennessee Walker','Mustang (Spirit)':'Mustang','Kiger Mustang':'Mustang','Norwegian Fjord Horse':'Fjord Horse','Andalusian (Pure Spanish)':'Andalusian','PRE Andalusian':'Andalusian',
 'Dutch Warmblood (Bartok)':'Dutch Warmblood','Jorvik Warmblood (Halloween)':'Jorvik Warmblood','Lusitano (Jorvik Wild)':'Lusitano','American Saddle Bred':'American Saddlebred','Bashkir Curly':'Curly Horse','Concorde (foal)':'Foal','Jorvik Wild Foal':'Foal','Nightdust (crazy)':'Welsh Pony','Nix':'North Swedish Horse',
 'Calanthe':'Jorvik Warmblood','Embermane':'Jorvik Wild Horse','Moose eyes':'Moose','Sentinel Stag antlers':'Stag','Sentinel Stag':'Stag','Fawn':'Deer',**{f'Mechanical horse: {x}':'Mechanical horse' for x in('cylinders','eyes','gears','pipes')}}
# the first warmblood model was sold under many breed names
SOLDAS=[(re.compile(a),b) for a,b in(('JorvikWarmblood','Jorvik Warmblood'),('AmericanPaintHorse','American Paint Horse'),('Morab','Morab'),('Morgan','Morgan'),('DutchWarmblood','Dutch Warmblood'),('DanishWarmblood','Danish Warmblood'),('EnglishThoroughbred','English Thoroughbred'),('Appaloosa','Appaloosa'),('Lipizzaner','Lipizzaner'),('SelleFrancais','Selle Français'),('AkhalTeke','Akhal-Teke'),('Oldenburg','Oldenburg'),('Westphalian','Westphalian'))]
MAGICAL={b for v in [*MAGIC.values(),*VARIANT.values()] for b in ([v] if isinstance(v,str) else v)}|{'Zony','Vega (Zony)'}-{'Friesian Sporthorse'}
def facts(m,e,kind):
    N=[x.lower() for x in e['names']+[e['name']]];N+=[y for x in N for z in [re.sub(r'(_(magic|emissive|emission|metallic|metal|extra|mask|specularmap|greyscale|secondcolor))+$','',x)] if z!=x for y in(z,z+'_regular')]+['gh41_body_01' for x in N if x=='gh41_body_02'];f={}
    sold=[] if m['id'][:3] in('sl_','sr_') else sorted({(i,n) for x in N for i,n in HORSES['sale' if kind=='body' else 'mane'].get(x,[])})
    ids=sorted({i for i,n in sold});e['id']=ids[0] if ids else None   # only what the 2026 game says
    if len(ids)>1:f['ids']=ids
    b=PLAIN.get(e['breed'],e['breed']);B=[b]
    if m['id'] in('gh3','gh22') and kind=='body':B=sorted({y for i,n in sold for p,y in SOLDAS if p.match(n)},key=lambda y:(y!=b,y)) or [b]
    if B!=[e['breed']]:f['d']=B
    if m['id'] in('gh3','gh22'):   # every breed it is sold as, in the order of the sale IDs
        B=list(dict.fromkeys(y for i,n in sold for p,y in SOLDAS if p.match(n))) or [b];e['breed']=', '.join(B);f.pop('d',None)
        if len(B)>1:f['d']=B;f['per']={y:sorted({i for i,n in sold if next((z for p,z in SOLDAS if p.match(n)),None)==y}) for y in B}
    if 'magic horses' in m['game'] or e['breed'] in MAGICAL or re.search('Prehistoric',e['breed']):f['mg']=1
    if 'characters' in m['game'] and m['id'] not in('bouncy','feather','plastic','mechhorse','statue','otsstatue') or m['game']=='Starshine Legacy' or e['breed']=='Concorde (foal)' or kind=='body' and any(x in HORSES['npc'] for x in N):f['np']=1
    f['z']=sum(1<<i for i in {at(i) for i in e['v']});return f
def ent(e,m,kind):
    if e['name'].lower() in('horse31body_07','horse31body_09'):e['breed']='Zony' if e['name'].endswith('07') else 'Vega (Zony)'
    x=facts(m,e,kind);r=dict(t=e['t'],n=e['name'],b=e['breed'],v=span(e['v']),y=at(max(e['v'])))
    if e['id']:r['i']=e['id']
    al=[x for x in e['names'] if x.lower()!=e['name'].lower()]
    if al:r['a']=al
    if e['styles'] is not None:r['s']=e['styles']
    if 'first' in e:r['f']=e['first']
    for k in('fx','magic'):
        if e[k]:r[k]=1
    if e['only']:r['o']=e['only']
    r.update(x);return r
cat=dict(versions=SHOWN,models=[],tex={h:[t['w'],t['h'],1 if t['a'] and t['a'][0]<255 else 0] for h,t in files.items()});tot=[0,0,0]
GAMES=['Starshine Legacy','Season Riders','SSO · first horses','SSO · second generation','SSO · newer horses','SSO · magic horses','SSO · characters & special horses','SSO · foals & other animals']
# quarter turns that make every model face the same way
TURN={'sr_irish':1,'sr_waler':1,'statue':3,'plastic':3,'otsstatue':.5,'feather':1,**{k:2 for k in('sl_khaan','sl_concorde','sl_meteor','sl_tincan','sr_danish','sr_furioso','sr_bashkir','sr_parade','sr_azteca','sr_appaloosa')}}
def okey(m):
    n=re.match(r'gh(\d+)',m['id']);o={'gh3':2,'gh22':2.5,'ghorse5':5,'ghorse2':4.5,'ghorse6':6,'ghorse7':7,'gh58old':57.5,'gh17old':16.5}
    return (GAMES.index(m['game']),o.get(m['id']) or (int(n[1]) if n else 0))
for m in sorted(M.values(),key=okey):
    id=m['id'];b=sorted((ent(e,m,'body') for e in B[id].values()),key=lambda e:(nat(e['n']),e['y']));h=sorted((ent(e,m,'hair') for e in H[id].values()),key=lambda e:(nat(e['n']),e['y']))
    o={e['t']:i for i,e in enumerate(b)};w=sorted(W[id],key=lambda x:o[x['b']])
    if id in edits.LEFTOUT:
        no=edits.LEFTOUT[id];assert no<={e['t'] for e in b},('left out but not there',id)
        was={t for x in w for t in x['h'].values()};b=[e for e in b if e['t'] not in no];w=[x for x in w if x['b'] not in no];gone=was-{t for x in w for t in x['h'].values()};h=[e for e in h if e['t'] not in gone]
    if id in edits.BREEDCARDS:
        assert edits.BARE<={x['b'] for x in w}
        w=[dict(b=x['b'],h={},s=None,bare=1) if x['b'] in edits.BARE else x for x in w]
    b=edits.apply(id,b,EDITED);w=[x for x in w if any(e['t']==x['b'] for e in b)];worn={t for x in w for t in x['h'].values()};h=edits.apply(id,h,EDITED,worn)
    if id in edits.RULES:assert worn<={e['t'] for e in b+h},('a kept horse lost its mane',id)
    if not b and not h:print('EMPTY MODEL',id,m['name']);continue
    for i,x in enumerate((w,b,h)):tot[i]+=len(x)
    # parts with a picture of their own (eyes, gears, pipes ...)
    own={}
    for e in b:
        for i in e.get('o',[]):own.setdefault(str(i),e['t'])
    if own and not w:w=[dict(b=b[0]['t'],h={},s=None)]
    for x in w:
        if own:x['o']=own
        x['k']=f"{x['b'][:12]}_{zlib.crc32(repr(sorted(x['h'].items())).encode()):08x}"
    # a hair that only an NPC's horse wears is an NPC hair
    P={e['t'] for e in b if e.get('np')};wear={}
    for x in w:
        for t in x['h'].values():wear.setdefault(t,set()).add(x['b'])
    for e in h:
        if not e.get('i') and wear.get(e['t'],{0})<=P:e['np']=1
    cat['models'].append(dict(id=id,name=edits.NAMES.get(id,m['name']),game=m['game'],gen=gen(m),all=m['all'],lo=m['lo'],hi=m['hi'],styles=[s['label'] for s in m['styles']],parts=[dict(s=p['start'],c=p['count'],k=p['kind'],y=p.get('style'),n=p['name'],**({'g':1} if 'Wings' in p['name'] else {}),**({'a':1} if 'Feather' in p['name'] else {})) for p in m['parts']],body=b,hair=h,whole=w,turn=TURN.get(id,0)))
miss=edits.fill(cat['models'],HORSES['sale'],MAGICAL)
if miss:print('no breed found for',miss)
# a coat sold as several breeds: one card for each, with the sale IDs of that breed; an older copy of the coat stays under the first one only
for m in cat['models']:
    if m['id'] not in edits.BREEDCARDS:continue
    cards={}
    for k in('body','hair'):
        top={};L=[]
        for e in m[k]:top[e['n']]=max(top.get(e['n'],-1),e['y'])
        for e in m[k]:
            per=e.pop('per',None)
            if not per:L.append(e);continue
            e.pop('d',None);e.pop('ids',None);new=[]
            for b in list(per) if e['y']==top[e['n']] else list(per)[:1]:
                if (e['t'],b) in edits.LEFTCARDS:continue
                x=dict(e,b=b,i=per[b][0]);new.append(x)
                if len(per[b])>1:x['ids']=per[b]
            L+=new
            if k=='body':cards[e['t']]=new
        m[k]=L
    m['whole']=[y for w in m['whole'] for y in([dict(w,br=e['b'],k=w['k']+(f'_{i}' if i else ''),p=w['k']) for i,e in enumerate(cards[w['b']])] if w['b'] in cards else [w])]
lost=[(m,k) for m,d in edits.EDITS.items() for k in d if (m,k) not in EDITED];assert not lost,('edits that match no picture',lost)
# the game's special shaders (fx.py): settings per texture, their extra pictures into library/fx
for _to,_fr,_t,_like,_ch,_h in edits.BORROW:          # a coat of one model also worn by another (edits.BORROW)
    _M={m['id']:m for m in cat['models']};_T,_F=_M[_to],_M[_fr]
    _nt=_ch.get('t',_t)
    if any(e['t']==_nt for e in _T['body']):continue
    if _nt!=_t:shutil.copyfile(os.path.join(HERE,'fixed',_nt+'.png'),os.path.join(OUT,'textures',_nt+'.png'));cat['tex'][_nt]=cat['tex'][_t]
    _e=dict(next(e for e in _F['body'] if e['t']==_t));[_e.pop(k,None) for k in('np','nid','d')];_e.update(_ch);_T['body'].append(_e)
    _w=next(w for w in _T['whole'] if w['b']==_like);_T['whole'].append({**_w,'b':_nt,'k':_nt[:12]+'_'+_like[:8],**({'h':{p:_h for p in _w['h']}} if _h else {})})
    if _h and not any(e['t']==_h for e in _T['hair']):
        _x={**next(e for e in _F['hair'] if e['t']==_h),**{k:v for k,v in _ch.items() if k!='t'}};[_x.pop(k,None) for k in('np','nid','d')];_x['s']=next(e['s'] for e in _T['hair'] if e['t']==next(iter(_w['h'].values())));_T['hair'].append(_x)
from PIL import Image as _PI
for _mid,(_bid,_bn) in edits.REGHAIR.items():      # regular manes the game puts on the breed's own mane mesh (its item list pairs them): copied in as a part of their own
    _m=next((m for m in cat['models'] if m['id']==_mid),None);_B=next((m for m in cat['models'] if m['id']==_bid),None)
    if not _m or not _B:continue
    _big=lambda M:max((p for p in M['parts'] if p['k']=='body'),key=lambda p:p['c'])
    _bp=next(p for p in _B['parts'] if p['n']==_bn)
    _s,_c,_X,_lo,_hi=graft.graft(os.path.join(OUT,'models',_m['id']+'.bin'),_m['parts'],os.path.join(OUT,'models',_B['id']+'.bin'),_bp,_big(_B),_big(_m),same=True)
    _y=max(p['y'] for p in _m['parts'] if p['k']=='hair')+1;_m['styles'].append(_m['name']);_m['parts'].append(dict(s=_s,c=_c,k='hair',y=_y,n=_bn));_m['lo'],_m['hi']=_lo,_hi;_np=str(len(_m['parts'])-1)
    _H={e['t']:e for e in _m['hair']}
    for w in _m['whole']:
        _reg=not re.search('_Magic$',next(e['n'] for e in _m['body'] if e['t']==w['b']))
        if not _reg:w['o']={**w.get('o',{}),_np:None};continue
        _o=dict(w.get('o',{}))
        for _i,_p in enumerate(_m['parts'][:-1]):
            if _p['k']!='hair':continue
            _t=w['h'].get(_p['y'],w['h'].get(str(_p['y'])))
            if _t and re.search(r'Hair_01$',_H[_t]['n']):w['h'][_y]=_t;_H[_t]['s']=sorted(set(_H[_t].get('s') or [])|{_y});_o[str(_i)]=None
        w['o']=_o
    print('regular mane of',_mid,'on',_bid,_bn,_c//3)
for _mid,(_bid,_bn) in edits.TOBREED.items():     # regular forms that go on the breed's own body and mane (edits.TOBREED)
    _m=next(m for m in cat['models'] if m['id']==_mid);_B=next(m for m in cat['models'] if m['id']==_bid)
    _y=next(p['y'] for p in _B['parts'] if p['n']==_bn);_H={e['t']:e for e in _m['hair']}
    for w in [w for w in _m['whole'] if not re.search('_Magic$',next(e['n'] for e in _m['body'] if e['t']==w['b']))]:
        _e=dict(next(e for e in _m['body'] if e['t']==w['b']));[_e.pop(k,None) for k in('np','d','o','cut')];_B['body'].append(_e)
        _ht=next(t for t in w['h'].values() if t in _H and not re.search('_Magic$',_H[t]['n']))
        if not any(e['t']==_ht for e in _B['hair']):_x=dict(_H[_ht]);[_x.pop(k,None) for k in('np','d','f')];_x['s']=[_y];_B['hair'].append(_x)
        _B['whole'].append(dict(b=w['b'],h={str(_y):_ht},s=_y,k=w['b'][:12]+'_'+_bid))
        _m['whole'].remove(w);_m['body']=[e for e in _m['body'] if e['t']!=w['b']]
        if not any(_ht in x['h'].values() for x in _m['whole']):_m['hair']=[e for e in _m['hair'] if e['t']!=_ht]
        print('regular form of',_mid,'on',_bid,_bn)
for _m in [m for m in cat['models'] if m['id'] in edits.SEETHROUGH]:   # magic manes the game draws see-through: bright strands show, the dark roots let the background through
    for _p in _m['parts']:
        if _p['k']=='hair' and re.search(edits.SEETHROUGH[_m['id']],_p['n']):_p['tr']=1
for _m in [m for m in cat['models'] if 'magic horses' in m['game']]:   # regular forms on the magic mesh: as in the game, the coat's see-through parts hide the magic pieces
    _rt=set()
    for e in _m['body']:
        if re.search(r'Body(_0\d)?(_Regular|_Magic)?$',e['n'],re.I) and cat['tex'][e['t']][2]:   # both forms hide the other form's pieces with clean on/off masks
            with _PI.open(os.path.join(OUT,'textures',e['t']+'.png')) as _im:_hh=_im.getchannel('A').histogram()
            _lo,_mid=sum(_hh[:128]),sum(_hh[128:250])
            if sum(_hh)*.5>_lo>sum(_hh)*.003 and _mid<_lo*.15:e['cut']=1
        if re.search(r'Body(_0\d)?(_Regular)?$',e['n']):_rt.add(e['t'])
    _H={e['t']:e['n'] for e in _m['hair']}
    for w in _m['whole']:
        if w['b'] in _rt:                     # no magic wings or floof on the regular form
            w['h']={y:t for y,t in w['h'].items() if not re.search('wings|floof',_H.get(t,''),re.I)}
            _off={str(i):None for i,p in enumerate(_m['parts']) if p['k']=='hair' and re.search('wings|floof',p['n'],re.I)}
            if _off:w['o']={**w.get('o',{}),**_off}
    _big=max((i for i,p in enumerate(_m['parts']) if p['k']=='body'),key=lambda i:_m['parts'][i]['c'])
    for _pi,_p in list(enumerate(_m['parts'])):          # pieces a coat leaves (nearly) see-through: a part of their own, hidden on the cards with that coat
        if _p['k']=='body' and _pi!=_big:_p['cut']=1       # small body pieces (whiskers, the other form's eyes) follow the coat's see-through parts
        _tex=lambda w:w['o'][str(_pi)] if str(_pi) in w.get('o',{}) else (w['b'] if _p['k']=='body' else w['h'].get(_p['y'],w['h'].get(str(_p['y']))))
        _ws=[w for w in _m['whole'] if _tex(w)]
        _tx=sorted({_tex(w) for w in _ws if _p['k']=='hair' or _p.get('cut') or next((e for e in _m['body'] if e['t']==_tex(w)),{}).get('cut')})
        if not _tx:continue
        _R=graft.hide(os.path.join(OUT,'models',_m['id']+'.bin'),_p,[os.path.join(OUT,'textures',t+'.png') for t in _tx],tri=_p['k']=='body',fit=os.path.join(OUT,'stencils','fit',_m['id']+'.bin'))
        _p['c']-=sum(n for n,_ in _R);_at=_p['s']+_p['c']
        for _n,_J in _R:
            _hid={_tx[j] for j in _J}
            if not _p['c']:_p['c']=_n;_k=str(_pi)        # nothing of the part shows on every coat: it keeps the first run
            else:_m['parts'].append(dict(_p,s=_at,c=_n,n=_p['n']+' (see-through bits)'));_k=str(len(_m['parts'])-1)
            _at+=_n
            for w in _ws:
                if _tex(w) in _hid:w['o']={**w.get('o',{}),_k:None}
            print('see-through bits',_m['id'],_p['n'],_n//3,'hidden with',len(_hid),'of',len(_tx),'coats')
import deco
DECOFX={}
for _bt,(_y,_hn) in edits.NPCHAIR.items():          # NPC cards wearing the mane their scene gives them (edits.NPCHAIR)
    for _m in cat['models']:
        for w in _m['whole']:
            if w['b']==_bt:
                w['h']={str(_y):next(e['t'] for e in _m['hair'] if e['n']==_hn)};w['s']=_y;w['k']=_bt[:12]+'_'+hashlib.md5(_hn.encode()).hexdigest()[:8]
for _mid,_bt,_scene,_want,_pn in edits.DECOR:       # hair decorations from an NPC's scene: a part of their own, shown on that card only (edits.DECOR)
    _m=next(m for m in cat['models'] if m['id']==_mid);_bin=os.path.join(OUT,'models',_mid+'.bin')
    _V,_I=graft.load(_bin);_n0=max(p['s']+p['c'] for p in _m['parts']);_I=_I[:_n0];_V=_V[:(max(_I)+1)*8]   # drop the pieces of an earlier build
    for _tn,(_dv,_di) in deco.build(_scene,'gh58_keypose.psm' if _mid=='gh58' else _mid+'_keypose.psm',_want,flip=True).items():
        _src=os.path.join(DONE,'2026','extracted',_tn+'.png');_t=hashlib.md5(_tn.encode()).hexdigest()[:12]
        with _PI.open(_src) as _im:
            _im=_im.convert('RGBA');_w,_h=_im.size;_t+={256:'100',512:'200',1024:'400',2048:'800'}.get(_w,'400')
            _glow='emissive' in _tn.lower()
            if _glow:_im.save(os.path.join(HERE,'fx',_tn+'.png'));_im.convert('RGB').save(os.path.join(OUT,'textures',_t+'.png'))
            else:_im.save(os.path.join(OUT,'textures',_t+'.png'))
            cat['tex'][_t]=[_w,_h,0 if _glow else 1]
        _base=len(_V)//8;_s=len(_I);_V.extend(_dv);_I.extend(_base+i for i in _di);_pi=len(_m['parts'])
        _m['parts'].append(dict(s=_s,c=len(_di),k='body',y=None,n=_pn,**({} if _glow else {'cut':1})))
        _e={k:v for k,v in _m['body'][0].items() if k not in('i','ids','nm','nms','nid','np','mg','hand','d','s','f','cut')};_e.update(t=_t,n=_tn,o=[_pi],nid=1);_m['body'].append(_e)
        if _glow:DECOFX[_t]={'k':'glow','x':_tn,'D':[1.,1.,1.,1.],'A':[1.,1.,1.,1.],'S':[0.,0.,0.,1.],'E':[1.,1.,1.,1.]}
        for w in _m['whole']:w['o']={**w.get('o',{}),str(_pi):(_t if w['b']==_bt else None)}
        print('decoration',_mid,_pn,_tn,len(_di)//3,'triangles')
    graft.save(_bin,_V,_I);_lo=[min(_V[k::8]) for k in range(3)];_hi=[max(_V[k::8]) for k in range(3)];_m['lo']=[min(a,b) for a,b in zip(_m['lo'],_lo)];_m['hi']=[max(a,b) for a,b in zip(_m['hi'],_hi)]
    _f=os.path.join(OUT,'stencils','fit',_mid+'.bin')
    if os.path.exists(_f):
        _F=open(_f,'rb').read();_n=len(_I)*4
        if len(_F)!=_n:open(_f,'wb').write(_F[:_n]+bytes(max(0,_n-len(_F))))
for _G in edits.TINT:                               # a card's hair recoloured like another picture (edits.TINT, fixed by graft.tint)
    _T=next(m for m in cat['models'] if m['id']==_G['model']);_w=next(w for w in _T['whole'] if w['b']==_G['card']);_H={e['t']:e for e in _T['hair']}
    _new={}
    for _st,_ht in list(_w['h'].items()):
        if _ht not in _new:
            _he=_H[_ht];_nn=_he['n']+'_'+_G['label'];_nt=hashlib.md5(_nn.encode()).hexdigest()[:12]+_ht[12:]
            graft.tint(os.path.join(OUT,'textures',_ht+'.png'),os.path.join(OUT,'textures',_G['ref']+'.png'),os.path.join(OUT,'textures',_nt+'.png'));cat['tex'][_nt]=cat['tex'][_ht]
            _T['hair'].append({**{k:v for k,v in _he.items() if k not in('i','ids','np','d')},'t':_nt,'n':_nn,'nid':1});_new[_ht]=_nt
        _w['h'][_st]=_new[_ht]
    _w['s']=_G['style']
# magic horses' regular coats go to their breed model (the magic body has extra pieces the regular coat does not fit);
# the horse's own mane and tail come along as a hair style named after it (graft.py carries it across)
_REG=lambda n,w:re.fullmatch(r'(Unique|Extra)?(_0\d)?(_Regular)?(_Magic)?',re.split(w,n,1,flags=re.I)[-1]) if re.search(w,n,re.I) else None
for _m in [m for m in cat['models'] if 'magic horses' in m['game'] and edits.MAGICTOBREED]:
    _bid=re.match(r'(gh\d+)_',_m['id']);_B=next((m for m in cat['models'] if _bid and m['id']==_bid.group(1)),None)
    if not _B or _m['id'] in edits.MAGICKEEP:continue
    _rb=[e for e in _m['body'] if _REG(e['n'],'Body') and not e['n'].lower().endswith('_magic')]
    _rc=[w for w in _m['whole'] if any(e['t']==w['b'] for e in _rb)]
    if not _rc:continue
    _H={e['t']:e for e in _m['hair']};_big=lambda M:max((p for p in M['parts'] if p['k']=='body'),key=lambda p:p['c'])
    _ys=sorted({int(y) for w in _rc for y,t in w['h'].items() if t in _H and _REG(_H[t]['n'],'Hair') and not _H[t]['n'].lower().endswith('_magic')})
    _new={}
    for _yy in _ys:
        _hp=next(p for p in _m['parts'] if p['k']=='hair' and p['y']==_yy)
        _s,_c,_X,_lo,_hi=graft.graft(os.path.join(OUT,'models',_B['id']+'.bin'),_B['parts'],os.path.join(OUT,'models',_m['id']+'.bin'),_hp,_big(_m),_big(_B),same=_m['id'] not in edits.MAGICMOVED)
        _y=len(_B['styles']);_B['styles'].append(_m['name']+(' '+str(len(_new)+1) if len(_ys)>1 else ''));_B['parts'].append(dict(s=_s,c=_c,k='hair',y=_y,n=_hp['n']));_B['lo'],_B['hi']=_lo,_hi;_new[_yy]=_y
    _done=set()
    for w in _rc:
        _e=dict(next(e for e in _m['body'] if e['t']==w['b']));[_e.pop(k,None) for k in('np','d')]
        if not any(e['t']==_e['t'] for e in _B['body']):_B['body'].append(_e)
        _h={}
        for y,t in w['h'].items():
            if int(y) in _new and t in _H:
                _h[_new[int(y)]]=t
                if t not in _done:_x=dict(_H[t]);[_x.pop(k,None) for k in('np','d','f')];_x['s']=[_new[int(y)]];_B['hair'].append(_x);_done.add(t)
        _B['whole'].append(dict(b=w['b'],h=_h,s=min(_h) if _h else None,k=w['k'],**({'bare':1} if not _h else {})))
    _rt={e['t'] for e in _rb};_m['body']=[e for e in _m['body'] if e['t'] not in _rt];_m['whole']=[w for w in _m['whole'] if w['b'] not in _rt]
    _m['hair']=[e for e in _m['hair'] if e['t'] not in _done]
    print('  regular coats of',_m['id'],'->',_B['id'],len(_rc),'cards, styles',list(_new.values()))
cat['models']=[m for m in cat['models'] if m['id'] not in edits.DROP]
for _m in [m for m in cat['models'] if 'magic horses' in m['game']]:   # a stencil fit has a pair of numbers for each corner: new corners get none
    _f=os.path.join(OUT,'stencils','fit',_m['id']+'.bin')
    if os.path.exists(_f):
        _F=open(_f,'rb').read();_n=struct.unpack_from('<II',open(os.path.join(OUT,'models',_m['id']+'.bin'),'rb').read(8))[1]*4
        if len(_F)!=_n:open(_f,'wb').write(_F[:_n]+bytes(max(0,_n-len(_F))))
from PIL import Image as _I
for _mid,_k,_n,_src,_f in edits.ADD:                 # pictures the game keeps outside the horse folders (edits.ADD)
    _m=next(m for m in cat['models'] if m['id']==_mid);_p=os.path.join(DONE,_src)
    with _I.open(_p) as _im:_w,_h=_im.size;_al=_im.mode in('RGBA','LA') and _im.getchannel('A').getextrema()[0]<250
    _t=hashlib.md5(_n.encode()).hexdigest()[:12]+{256:'100',512:'200',1024:'400',2048:'800'}.get(_w,'400')
    if not any(e['t']==_t for e in _m[_k]):
        shutil.copyfile(_p,os.path.join(OUT,'textures',_t+'.png'));cat['tex'][_t]=[_w,_h,1 if _al else 0]
        _e={**_m[_k if _m[_k] else 'body'][0],'t':_t,'n':_n,**_f};[_e.pop(x,None) for x in(('s','f') if _k=='body' else ('o',))];_e.update(_f);_m[_k].append(_e)
for _mid,(_which,_set) in edits.CARDS.items():      # cards changed by hand (edits.CARDS): textures named by their file name
    _m=next((m for m in cat['models'] if m['id']==_mid),None)
    if not _m:continue
    _T={e['n']:e['t'] for k in('body','hair') for e in _m[k]}
    for _w in _m['whole']:
        if _which and next(e['n'] for e in _m['body'] if e['t']==_w['b'])!=_which:continue
        for _key,_v in _set.items():_w[_key]={p:(_T[x] if x else None) for p,x in _v.items()}
for _mid,_which,_set in edits.NEWCARDS:              # new cards copied from an existing one (edits.NEWCARDS)
    _m=next(m for m in cat['models'] if m['id']==_mid);_T={e['n']:e['t'] for k in('body','hair') for e in _m[k]}
    _w=dict(next(w for w in _m['whole'] if not _which or next(e['n'] for e in _m['body'] if e['t']==w['b'])==_which))
    for _key,_v in _set.items():_w[_key]={p:(_T[x] if x else None) for p,x in _v.items()} if isinstance(_v,dict) else _v
    _w['k']=_w['b'][:12]+'_'+hashlib.md5(json.dumps(_set,sort_keys=True).encode()).hexdigest()[:8];_m['whole'].append(_w)
    _w['new']=1
for _m in cat['models']:
    if _m['id'] in edits.ONLYNEW:_m['whole']=[w for w in _m['whole'] if w.get('new')]
    for _w in _m['whole']:_w.pop('new',None)
for _mid,(_to,_set) in edits.MOVE.items():           # models put into another model's category (edits.MOVE)
    _m=next(m for m in cat['models'] if m['id']==_mid);_d=next(m for m in cat['models'] if m['id']==_to)
    _m.update(name=_d['name'],game=_d['game'],gen=_d['gen'],**_set)
for m in cat['models']:
    for e in m['body']:
        if e['t'] in edits.IDS:e['i']=edits.IDS[e['t']];e.pop('nid',None)
for m in cat['models']:
    if m['id'] in edits.BREEDOF:
        for k in('body','hair'):
            for e in m[k]:
                if e.get('b'):e['b']=edits.BREEDOF[m['id']];e.pop('d',None)
    for k in('body','hair'):
        for e in m[k]:
            if e.get('b') in edits.BREEDREN.get(m['id'],{}):e['b']=edits.BREEDREN[m['id']][e['b']];e.pop('d',None)
        for e in m[k]:
            if e['t'] in edits.TEDIT:edits.change(e,edits.TEDIT[e['t']])
FXD=json.load(open(os.path.join(HERE,'fx.json'))) if os.path.exists(os.path.join(HERE,'fx.json')) else {}
cat['fx']={e['t']:FXD[e['n'].lower()] for m in cat['models'] for k in('body','hair') for e in m[k] if e['n'].lower() in FXD};cat['fx'].update(DECOFX)
FD=os.path.join(OUT,'fx');shutil.rmtree(FD,ignore_errors=True);os.makedirs(FD)
for x in {v['x'] for v in cat['fx'].values() if v.get('x')}:shutil.copyfile(os.path.join(HERE,'fx',x+'.png'),os.path.join(FD,x+'.png'))
# the Magic filter (edits.MAGICONLY): exactly the named horses, regular and magic coats
if getattr(edits,'MAGICONLY',None):
    for _m in cat['models']:
        _mgb=set()
        for _e in _m['body']:
            if {x.lower() for x in [_e.get('nm') or '',*(_e.get('nms') or [])]}&edits.MAGICONLY:_e['mg']=1;_mgb.add(_e['t'])
            else:_e.pop('mg',None)
        _use=collections.defaultdict(set)
        for _w in _m['whole']:
            for _t in _w['h'].values():_use[_t].add(_w['b'] in _mgb)
        for _e in _m['hair']:
            if _use.get(_e['t'])=={True}:_e['mg']=1
            else:_e.pop('mg',None)
# missing hairstyles (edits.FILLHAIR): regular coats that lack some of their model's styles get them, in the horse's own colours (hairmatch.py)
import hairmatch
graft.ownknots(cat,OUT,edits)
FILLED=hairmatch.apply(cat,OUT,edits)
json.dump(FILLED,open(os.path.join(SCR,'filled.json'),'w',encoding='utf8'),ensure_ascii=False);print('hairstyles added:',len(FILLED),'horses',sum(len(f[4]) for f in FILLED),'styles')
from PIL import ImageFilter as _IF,ImageDraw as _ID
for _t,(_red,_beige,_c) in getattr(edits,'MOUTHFIX',{}).items():   # mouth pieces under the lips (edits.MOUTHFIX); finds nothing the second time
    _p=os.path.join(OUT,'textures',_t+'.png');_im=_PI.open(_p).convert('RGBA');_W,_H=_im.size;_px=_im.load()
    _k=_PI.new('L',_im.size,0);_d=_ID.Draw(_k);_d.rectangle((int(_W*.35),int(_H*.24),int(_W*.54),int(_H*.37)),255);_d.rectangle((int(_W*.84),0,_W,_H),255);_kp=_k.load()
    _M={'red':_PI.new('L',_im.size,0),'beige':_PI.new('L',_im.size,0)};_rp,_bp=_M['red'].load(),_M['beige'].load();_n=0
    for _y in range(_H):
        for _x in range(_W):
            if not _kp[_x,_y]:continue
            _R,_G,_B,_A=_px[_x,_y]
            if not _A:continue
            if _R>_G+25 and _R>_B+8:_rp[_x,_y]=255;_n+=1
            elif _R>_B+14 and _R>=_G and _R>60:_bp[_x,_y]=255;_n+=1
    if not _n:continue
    _a=_im.getchannel('A');_out=_im
    for _w,_how in (('red',_red),('beige',_beige)):
        _m=_M[_w].filter(_IF.MaxFilter(9))
        if _how=='dark':_out=_PI.composite(_PI.new('RGBA',_im.size,_c+(255,)),_out,_m)
        else:_a=_PI.composite(_PI.new('L',_im.size,0),_a,_m)
    _out.putalpha(_a);_out.save(_p);print('mouth fixed on',_t,_n)
cat['models']=[m for m in cat['models'] if m['whole']]   # a model whose cards all went elsewhere (edits.TOBREED)
import split;split.apply(cat,OUT)       # the oldest horses' manes and tails become parts of their own (split.py)
import tidy;tidy.apply(cat,OUT)         # manes as sold, magic horses with one hairstyle, one Warmblood of generation 1 (tidy.py)
# only what the cards use stays in the library (and so in the zip); the rest moves beside the app folder, nothing is deleted
_tok=set(re.findall(r'"([^"]+)"',json.dumps([cat['models'],cat['old'],cat['fx']],ensure_ascii=False)))|set(cat['fx'])
cat['tex']={k:v for k,v in cat['tex'].items() if k in _tok}
_MI={m['id']:m for m in cat['models']+cat['old']};_AWAY=os.path.join(os.path.dirname(ROOT),'build files','Unused library files');_moved=0
def _keep(rel):
    r=rel.split(os.sep);st=os.path.splitext(r[-1])[0]
    if r[0] in('textures','fx'):return st in _tok
    if r[0]=='models' or r[:2]==['stencils','fit']:return st in _MI
    if r[0]=='thumbs':
        m=_MI.get(r[2]) if len(r)>3 else None
        if not m:return False
        return st in {'w':{'blank','blank-GEN_Stag_01'}|{w.get('p') or w['k'] for w in m['whole']},'b':{e['t'] for e in m['body']},'h':{e['t'] for e in m['hair']}}[r[1]]
    return True
for _d in('textures','fx','models','thumbs',os.path.join('stencils','fit')):
    for _dp,_,_F in os.walk(os.path.join(OUT,_d)):
        for _f in _F:
            _rel=os.path.relpath(os.path.join(_dp,_f),OUT)
            if not _keep(_rel):
                _to=os.path.join(_AWAY,_rel);os.makedirs(os.path.dirname(_to),exist_ok=True);os.replace(os.path.join(OUT,_rel),_to);_moved+=1
print('moved out of the library:',_moved,'files, to',_AWAY)
json.dump(cat,open(os.path.join(OUT,'catalogue.json'),'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print('models',len(cat['models']),'whole/body/hair',tot,'| pictures used',len(files),'of',len({h for d in T.values() for h in d}))
print('given the mane 2026 sells them with',len(SOLD),SOLD);print('guessed pairs',len(GUESS));[print('  ',*g) for g in GUESS[:400]]
print('bodies without any hair:',[(m['id'],len(m['whole'])) for m in cat['models'] if m['styles'] and any(not w['h'] for w in m['whole'])])
