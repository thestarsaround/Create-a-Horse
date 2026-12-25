"""Turns the pictures taken out of WalnutHill's Sims 4 painting sets into the app's brushes, stamps and stencils.   python brushes.py <folder with list.json and the pictures>"""
import sys,os,re,json
from PIL import Image
SRC=sys.argv[1];LIB=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','library');L=json.load(open(os.path.join(SRC,'list.json')))
for d in('brushes','stencils'):os.makedirs(os.path.join(LIB,d),exist_ok=True)
# group of each set: first match wins
BR=[('Dapples','Dapple'),('Spots and speckles','Appaloosa|Belton|Spots|MSBrush|Speckle|Fleabitten|Mottling|MoreSpots'),('Pinto and sabino','Pinto|Sabino|Mapping|WhiteMarking'),('Hair and fur','Hair|Curly'),('Shading and shine','Shader|Shine')]
ST=[('Primitive markings','Primitive|PM'),('Appaloosa spots','AppaloosaSpot'),('Bloody shoulder marks','Bloodmark'),('Sharp edges','SharpEdge'),('Rabicano','Rabicano'),('Veins','Vein'),('Scars','Scar'),('Chestnuts','Chestnut'),('Brands','Brand|BelgianWarmbloodStamp')]
SC=[('Leg markings','LegMarking|GrayLegs'),('Dark and light points','BlackPoints|TanPoints|Pangare|Sooty|SealBrown|Donkey|DorsalStripe|DunMarkings'),('Dapples, grey and roan','Dapple|Graying|GrayGoggles|Roan'),('Leopard spots','Leopard'),('Face','Muzzle|Eyes|FaceShader|Skin|EarRim|EarShader|EarTip|EarHair'),('Clips','Clip'),('Shading and detail','.')]
NAME={'BrandenburgerBrand':'Brandenburger','DappleGeneralBrush':'Dapple texture','DappleInbetweenBrush':'Between dapples','DappleInnerBrush':'Dapple centres ','DappleOuterBrush':'Dapple net ','SingularDappleBrush':'Single dapple ','MSBrush':'Spot patch ','PMCobwebbingStamp':'Cobwebbing ','PMDorsalStripeStamp':'Dorsal stripe ','PMZebraStripesStamp':'Zebra stripes ','BelgianWarmbloodStamp':'Belgian Warmblood','JunkAreaShaderStencil':'Underside shading','Muzzle+EyesStencil':'Muzzle and eyes','Muzzle&EyesStencil_v2':'Muzzle and eyes 2','DappleStencil_SSOConversion':'SSO dapples','DappleStencilv2_SSOConversion':'SSO dapples 2','BeltonSpotBrush':'Belton spots ','SpeckleBirdcatcherSpotBrush':'Birdcatcher spots','SpeckleRabicanoStamp':'Rabicano','SpeckleRoanBrush':'Roan speckles ','SpeckleHairBrush':'White hairs','WhiteMarkingBrush':'White marking','PrimitiveStamp':'Stripe ','BloodmarkStamp':'Bloodmark '}
def nice(n,upp):
    n=n.replace('WalnutHill_','').replace('UltimatePaintingPack_','').replace('UPP_','');m=re.match(r'(.*?)(\d*)$',n);k=m[1]
    if n in NAME:return NAME[n].strip()
    if k in NAME:return (NAME[k]+m[2]).strip()
    n=re.sub('Stencil|Stamp|Brush|Brand','',n);n=re.sub(r'(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9])(?=[A-Z])',' ',n).replace('_',' ').strip();return n[:1]+n[1:].lower() if 'Warmblood' not in n and 'Arabian' not in n and 'Belgian' not in n else n
out=dict(by='WalnutHill',tips=[],stencils=[]);used={}
for x in L:
    if x['dup'] or x['ext'][1]==0:continue          # the same picture twice, or an empty divider
    raw=x['name'].replace('WalnutHill_','');sten=x['kind']=='stencil';stamp=not sten and(re.search('Stamp',raw) or x['par'][0]==1);upp='UPP' in raw or 'Ultimate' in raw
    cat=next(c for c,p in(SC if sten else ST if stamp else BR) if re.search(p,raw+' '+(x['file'] if not sten and not stamp else '')))
    if cat=='Brands':continue                      # not wanted in the app
    n=nice(x['name'],upp);i=used[(cat,n)]=used.get((cat,n),0)+1
    if i>1:n+=f' ({i})' if not re.search(r'\d$',n) else 'b' if i==2 else 'c'
    im=Image.open(os.path.join(SRC,f"{x['k']:03}.png"));k=f"{x['k']:03}"
    if not sten and im.width>512:im=im.resize((512,512),Image.LANCZOS)
    im.save(os.path.join(LIB,'stencils' if sten else 'brushes',k+'.png'),optimize=True)
    if sten:out['stencils'].append(dict(k=k,n=n,c=cat));continue
    t=dict(k=k,n=n,c=cat)
    if stamp:t['s']=1
    else:t['d']=.35 if x['par'][3]<1 else .8;t['r']=0 if re.search('Hair|Curly',raw) else 1     # distance between prints, turned at random
    out['tips'].append(t)
key=lambda G:lambda x:(next(i for i,(c,_) in enumerate(G) if c==x['c']),[int(p) if p.isdigit() else p for p in re.split(r'(\d+)',x['n'])])
T=out['tips'];out['tips']=sorted((t for t in T if not t.get('s')),key=key(BR))+sorted((t for t in T if t.get('s')),key=key(ST));out['stencils'].sort(key=key(SC))
json.dump(out,open(os.path.join(LIB,'brushes.json'),'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
for a in('tips','stencils'):
    for c in dict.fromkeys((t['c'],t.get('s')) for t in out[a]):print(a,c,[t['k']+' '+t['n'] for t in out[a] if (t['c'],t.get('s'))==c])
print(len([t for t in T if not t.get('s')]),'brushes',len([t for t in T if t.get('s')]),'stamps',len(out['stencils']),'stencils')
