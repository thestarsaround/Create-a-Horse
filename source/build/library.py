"""Builds the app's library: models, de-duplicated textures and presets.   python library.py <scratch dir>"""
import sys,os,re,json,struct,array,pickle,shutil,collections,math
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import names
from names import parse,title,COATS,MANES,BREED,SAME
from meshes import load,VERS
from pme import packs,read
import fbx
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.abspath(os.path.join(HERE,'..','..'));DONE=os.path.abspath(os.path.join(ROOT,'..','..','All SSO Data Files'))
OUT=os.path.join(ROOT,'library');SCR=sys.argv[1] if len(sys.argv)>1 else '.'
SSO=[v for v in VERS]
ORDER=['Starshine Legacy 1','Starshine Legacy 2','Starshine Legacy 3','Starshine Legacy 4','Star Academy 1','Star Academy 2','Star Academy 3','Star Academy 4','Season Riders 1','Season Riders 2','Season Riders 3','Season Riders 4']+SSO
GEAR=re.compile(r'(?i)gh_(?!hair)|harness|reins|saddle|blanket|decoration|eyegloss|^gen_h|deertexture|halter|bridle|glow|torch|stable')
def newest(pat,vers=None,bad=None):
    for v in reversed(vers or SSO):
        L=[n[:-4] for n in packs()[v] if n.endswith('.pme') and re.fullmatch(pat,n[:-4]) and not(bad and re.search(bad,n))]
        if L:return v,sorted(L,key=lambda n:(len(n),n))[0]
MODELS=collections.OrderedDict()
def model(id,name,game,mesh,kind=None,**k):
    MODELS[id]=dict(id=id,name=name,game=game,mesh=mesh,**k)
# ---- Star Stable Online, the numbered horses
G1,G2,G3,G4='SSO · first horses','SSO · second generation','SSO · newer horses','SSO · magic horses'
model('gh3','Jorvik Warmblood (gen 1)',G1,newest('gh3_keypose'))
model('gh22','Jorvik Warmblood (gen 1.5)',G1,newest('gh22_keypose'))
model('gh4','Jorvik Pony & Chincoteague (gen 1)',G1,newest('gh4_keypose'))
model('ghorse5','Andalusian & Friesian Sport Horse (gen 1)',G1,newest('ghorse5_keypose'))
model('ghorse2','Friesian (gen 1)',G1,newest('ghorse2_keypose3'))
model('ghorse6','Arabian (gen 1)',G1,newest('ghorse6_keypose'))
model('ghorse7','Irish Cob & North Swedish Horse (gen 1)',G1,newest(r'ghorse7_keypose1a'))
nums=[n for n in BREED if n not in(3,4,22) and n not in SAME]+[48,50,54,55,59,61,62,64,68,70,72,75,78,81,82,83,88]
for n in sorted(set(nums)):
    if n in SAME:continue
    m=newest(rf'gh{n}_(?!.*magicwinter|.*magicsummer|.*magicrainbow|.*magichall|.*magicalhall|.*magicalwitch|.*magicluna|.*magicmo|.*magicmu|.*magicmarch|.*magicmed|.*magicwere|.*premium|.*cardinal|.*magicwin).*',bad='vignette|prop|feather')
    if n==58:m=newest('gh58_jorvikwildhorse')
    if n==16:m=newest('gh16_keypose2')
    if not m:print('NO MESH',n);continue
    nm=BREED.get(n) or ' & '.join(dict.fromkeys(names.MAGIC[n]))
    g=G4 if n in names.MAGIC else G1 if n<33 else G2 if n<60 else G3
    model(f'gh{n}',nm,g,m)
model('gh58old','Jorvik Wild Horse (2020–2025 model)',G2,newest('gh58_keypose',[v for v in SSO if v<'2026']))
model('gh17old','Nixie (2016–2018 model)',G1,newest('gh17_keypose',[v for v in SSO if v<'2019']))
for (n,var),t in names.VARIANT.items():
    if var in('sportfriesian','magicsummer'):continue
    core=re.sub(r'^friesian','',var);alt=core.replace('magichalloween','magicalhalloween').replace('magicalwinter','magicwinter')
    bare=core.replace('magicrainbow','').replace('magic','',1)
    m=newest(rf'gh{n}_.*({core}|{alt}).*') or newest(rf'gh{n}_.*({core}|{alt}).*')
    if m:model(f'gh{n}_{var}',' & '.join(t) if isinstance(t,list) else t,G4,m)
    elif __name__=='__main__':print('variant without own mesh',n,var,t)
# group names shared by several generations get a number so they can be told apart
by=collections.defaultdict(list)
for m in MODELS.values():by[m['name']].append(m)
for k,L in by.items():
    if len(L)>1:
        for i,m in enumerate(L):m['name']=f'{k} (model {i+1})'
# ---- characters, foals and other animals
NPC,ANI='SSO · characters & special horses','SSO · foals & other animals'
for id,nm,g,pat in (('foal','Foal',ANI,'genericfoal_keypose'),('foalwild','Jorvik Wild Foal',ANI,'foaljorvikwild_keypose'),('donkey','Donkey',ANI,'donkey_keypose'),('cow3','Cow (horned)',ANI,'co3_keypose'),('cow4','Cow',ANI,'co4_keypose'),
  ('stag','Stag, fawn & Sentinel Stag',ANI,'genstag_keypose'),('moose','Moose',ANI,'genmoose_keypose'),('genbear','Bear (2020)',ANI,'genbear_keypose'),('bear','Bear (2014)',ANI,'bearv2_keypose'),('reindeer','Deer (2014)',ANI,'reindeer'),
  ('yulegoat','Yule Goat',ANI,'yulegoatchest_keypose'),('stagantlers','Sentinel Stag antlers',ANI,'mf_sentinelstag_horns_01'),('feather','Cardinal feather (Jorvik Mountain Horse)',NPC,'gh100_jorvikmountainhorse_cardinalfeather_01'),
  ('sl_starshine','Starshine','Starshine Legacy','starshine'),('tincan3','Tin-Can & Ms Morse’s horse',NPC,'tincab_keypose1'),
  ('gmeteor','Meteor (2019)',NPC,'guardianhorsemeteor_keypose'),('gstarshine','Starshine (2019)',NPC,'guardianhorsestarshine_keypose'),('gtincan','Tin-Can (2019)',NPC,'guardianhorsetincan_keypose'),('gconcorde','Concorde (2025)',NPC,'guardianhorseconcorde_keypose'),
  ('nihili','Nihili (2016)',NPC,'nihili_model'),('nihili2','Nihili (2025)',NPC,'darkridernihilihorse_nihilihorse_skinmesh'),('acerbus','Acerbus',NPC,'darkriderhorseacerbus_keypose'),('mortifa','Mortifa',NPC,'darkriderhorsemortifa_mortifa_skinmesh'),
  ('khaan60','Khaan (2023)',NPC,'darkriderhorsekhaan_khaan_skinmesh'),('headless','Headless Horseman’s horse',NPC,'headlesshorsemanhorse_keypose'),('bouncy','Bouncy horse',NPC,'gh_bouncyhorse_bouncyhorse_skinmesh'),
  ('mechhorse','Mechanical horse',NPC,'bb_horse_a'),('statue','Baroness racetrack statue',NPC,'bar_horsestatue_a'),('otsstatue','Old Town Square statue',NPC,'oldtownsquare_statues'),('plastic','Shop display horse',NPC,'gf_storefronthorsegear')):
    m=newest(pat)
    if m:model(id,nm,g,m)
    else:print('NO MESH',id,pat)
# ---- Season Riders and Starshine Legacy (binary FBX)
SR='Season Riders';SL='Starshine Legacy'
SRD='Season Riders 4/';
FAM=[('sr_irish','Draught & classic build','Season Riders 4','Horse_IrishDraft'),('sr_danish','Warmblood & Arab build','Season Riders 4','Horse_DanishWarmblood'),('sr_furioso','Furioso build','Season Riders 4','Horse_Furioso'),('sr_waler','Waler build','Season Riders 4','Horse_Waler'),
 ('sr_bashkir','Curly & pony build','Season Riders 4','Horse_BashkirCurly'),('sr_azteca','Azteca build','Season Riders 4','Horse_Azteka'),('sr_appaloosa','Appaloosa build','Season Riders 4','Horse_Appaloosa'),('sr_parade','Fox Trotter (parade)','Season Riders 4','HorseParade'),('sl_khaan','Khaan','Season Riders 4','Khaan'),
 ('sl_concorde','Concorde','Starshine Legacy 4','Concorde'),('sl_meteor','Meteor','Starshine Legacy 4','Meteor'),('sl_tincan','Tin-Can','Starshine Legacy 4','Tincan')]
for id,nm,v,f in FAM:model(id,nm,SR if id[:2]=='sr' else SL,(v,f),fbx=True)

OLD=pickle.load(open(os.path.join(SCR,'old.pkl'),'rb'))
def fbxpath(v,f):
    L=[p for p in OLD if p.startswith(v+'/') and os.path.basename(p).lower()==f.lower()+'.fbx']
    return L[0] if L else None
ONLY={'statue':'BAR_HorseStatue.*','otsstatue':'OldTownSquareHorseStatue','plastic':'PlasticHorse.*','reindeer':'DeerTexture','mortifa':'.*(Body|Hair)','gtincan':'.*(Body|Hair)_01',
 'nihili2':'.*(Body|Hair).*|.*Eye.*','sl_concorde':'Concorde-0','sl_meteor':'Meteor-0','sl_tincan':'Tincan-0','bear':'Bear1','gh58':'(?!GEN_).*','gh58old':'(?!GEN_).*'}
def getmesh(m):
    v,f=m['mesh']
    if m.get('fbx'):
        P=fbx.load(os.path.join(DONE,fbxpath(v,f)));R=[]
        for p in P:
            t=os.path.splitext(os.path.basename((p['tex'] or ['?'])[0].replace('\\','/')))[0]
            w=array.array('f',p['v'])
            for k in range(7,len(w),8):w[k]=1-w[k]          # FBX counts the picture from the bottom, the games from the top
            R.append(dict(name=p['name'],tex=t,v=w,idx=p['idx'],nv=p['nv'],props=p['props']))
        return R
    P,k=load(v,f)
    for p in P:
        if p['name']=='Reference' and p.get('pname'):p['name']=p['pname']
    return P
def build_mesh(id):
    """-> parts description; writes library/models/<id>.bin"""
    m=MODELS[id];parts=[];V=array.array('f');I=array.array('I')
    for p in getmesh(m):
        n=p['name'];t=p.get('tex','')
        if not m.get('fbx') and GEAR.search(n) and id not in('reindeer',) and not(id=='nihili2' and 'eye' in n.lower()):continue
        if m.get('fbx') and (re.search(r'(?i)saddle|blanket|halter|reins|belt|socks|sadle',t) or t in('?','')):continue
        if len(p['idx'])<3:continue
        if id=='yulegoat' and p['nv']==16:continue          # a loose holly leaf the game parks on the ground
        if id in ONLY and not re.fullmatch(ONLY[id],n,re.I) or n.endswith('_Store'):continue
        if id.startswith('sr_') and not sr_keep(id,n,t,p['nv']):continue
        v=p['v'];remap={};idx=array.array('I');out=array.array('f')
        for a in range(0,len(p['idx'])-2,3):
            T=p['idx'][a:a+3]
            if id=='otsstatue' and not all(-12.5<v[i*8]<-10.6 and 7.7<v[i*8+2]<9.7 for i in T):continue          # eight copies around the square: keep one
            us=[v[i*8+6] for i in T];vs=[v[i*8+7] for i in T]
            su,sv=math.floor(sum(us)/3),math.floor(sum(vs)/3)
            if max(us)-min(us)==0 and max(vs)-min(vs)==0 and 0:continue
            for i in T:
                k=(i,su,sv)
                if k not in remap:
                    remap[k]=len(remap);o=i*8;out.extend(v[o:o+6]);out.append(v[o+6]-su);out.append(v[o+7]-sv)
                idx.append(remap[k])
        base=len(V)//8;V.extend(out);st=len(I);I.extend(base+i for i in idx)
        parts.append(dict(name=n,tex=t,start=st,count=len(idx),nv=len(remap)))
    if m.get('fbx'):pass
    lo=[min(V[k::8]) for k in range(3)];hi=[max(V[k::8]) for k in range(3)]
    os.makedirs(os.path.join(OUT,'models'),exist_ok=True)
    with open(os.path.join(OUT,'models',id+'.bin'),'wb') as f:f.write(struct.pack('<II',len(V)//8,len(I)));f.write(V.tobytes());f.write(I.tobytes())
    return id,dict(parts=parts,lo=lo,hi=hi,nv=len(V)//8)
def sr_keep(id,n,t,nv):
    """the Season Riders files carry leftovers of other horses: keep only this horse's own parts"""
    want={'sr_irish':{('irish_drought_body',1367),('irish_drought_hair',409)},'sr_danish':{('danish_warmbloodbody',1378),('danish_warmbloodhair',141),('danish_warmbloodmane',249)},'sr_furioso':{('furioso',1343),('furioso_hairoo',390)},
     'sr_waler':{('australian_warmbloodbody',1530),('australian_warmbloodhair',141),('walermane',268)},'sr_bashkir':{('bashkir(pony)_body',1367),('bashkir(pony)_hair',409)},'sr_azteca':{('aztecabody',1573),('aztecahair',141)},'sr_appaloosa':{('appaloosabody',1434),('appaloosahair',397)}}
    if id=='sr_parade':return n in('Missouri Fox Trotter_0','Missouri Fox Trotter_1')
    return (n.lower(),nv) in want[id]
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True);M={}
    with ProcessPoolExecutor(6) as ex:
        for id,r in ex.map(build_mesh,list(MODELS)):M[id]=r
    for id,r in M.items():
        MODELS[id].update(r);print(id,'|',MODELS[id]['name'],'|',*MODELS[id]['mesh'],'|',' '.join(f"{p['name']}:{p['nv']}" for p in r['parts']),'|',[round(b-a,2) for a,b in zip(r['lo'],r['hi'])])
    json.dump(MODELS,open(os.path.join(SCR,'models.json'),'w'),indent=1)
