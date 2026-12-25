"""Turns a texture name into: which horse model it belongs to, body or hair, which coat, and what to call it."""
import re,json,os
KIT=os.path.join(os.path.dirname(__file__),'..','..','..','build files','custom coats kit','custom_coats_studio')
DATA=json.load(open(os.path.join(KIT,'horse_data.json')))
COATS={k.lower():v for k,v in DATA['coats'].items()}
MANES={k.lower():(v[0].lower(),v[1].lower()) for k,v in DATA['manes'].items()}
# model number -> (model name, breed shown under the icon)
BREED={3:'Jorvik Warmblood',4:'Jorvik Pony',8:'Fjord Horse',9:'American Quarter Horse',10:'Mustang',11:'American Paint Horse',12:'Morgan',13:'Shire',14:'Icelandic Horse',15:'English Thoroughbred',
16:'Welsh Pony',17:'Nixie (Jorvik Prehistoric)',18:'Friesian Horse',19:'Friesian Sport Horse',20:'Lipizzaner',21:'Whinfell (Jorvik Prehistoric Shire)',22:'Jorvik Warmblood',23:'Haflinger',24:'Mustang (Spirit)',25:'Arabian',26:'Hanoverian',
27:'Pintabian',28:'Connemara',29:'North Swedish Horse',30:'Lusitano',31:'Jorvik Pony',32:'Trakehner',38:'Jorvik Warmblood',39:'Fjord Horse',40:'Clydesdale',41:'Brinicle',42:'Jorvik Warmblood',43:'Chincoteague Pony',44:'Akhal-Teke',
45:'Barkhart (Jorvik Prehistoric Lusitano)',46:'Andalusian',47:'Curly Horse',49:'Irish Cob',51:'Knabstrupper',52:'Rune Runner',53:'American Quarter Horse',56:'English Thoroughbred',57:'Marwari',58:'Jorvik Wild Horse',60:'Friesian',63:'Gotland Pony',
65:'Finnhorse',66:'Arabian',67:'Percheron',69:'American Paint Horse',71:'Icelandic Horse',73:'Appaloosa',74:'Welsh Pony',76:'Paso Fino',77:'Haflinger',79:'Shire',80:'Belgian Warmblood',84:'Tennessee Walker',85:'Morgan',86:'Lipizzaner',87:'Pintabian',
89:'Mustang',90:'Dartmoor Pony',91:'Dutch Warmblood',92:'Ardennes',93:'Selle Français',94:'American Saddlebred',95:'Friesian',96:'Noriker',97:'Criollo',98:'Hanoverian',99:'Mule',100:'Jorvik Mountain Horse',101:'Andalusian (Pure Spanish)',
102:'Black Forest Horse',103:'Connemara',104:'Swedish Warmblood',105:'Brabant',106:'American Quarter Horse',107:'Westphalian',108:'Norwegian Fjord Horse'}
MAGIC={41:['Brinicle','Brinicle'],48:['Pepita','Woodear'],50:['Fawncy'],54:['Umbra','Ayla'],55:['Kampos','Tellina'],59:['Dorcha','Solas'],61:['Tombhoof'],62:['Heidrun'],64:['Petra','Erinys'],68:['Faramawr','Aldrach'],70:['Songsorrow','Duskgrim'],
72:['Shadowshield','Snowdancer'],75:['Birkir'],78:['Sedna','Proteus'],81:['Hemera','Antheia'],82:['Hanami'],83:['Laverna'],88:['Nemain']}
SAME={42:38,45:30,48:39,50:46,54:46,59:49,61:53,64:40,70:58,72:66,75:57,82:67,87:66}   # 62 (Heidrun) has a model of its own: horns, beard and braids
VARIANT={(77,'magicalwitchvala'):'Audra',(84,'magicalwitchpi'):'Alvirah',(86,'magicalwintergingerbread'):'Lebkuchen',(76,'magiccrystal'):['Ephyra','Calder'],(76,'magicunicorn01'):'Tynan',(76,'magicunicorn02'):'Phoebe',(71,'magicwinter01'):'Kátur',
(76,'magicwinter01'):'Sylvan Unicorn',(89,'magichalloweendc'):'Bolt',(89,'magichalloweenydris'):'Calliope',(98,'magichalloweenfranken'):'Galvatair',(93,'magichalloweenvampire'):'Bixbite',(58,'magicrainbow'):'Tenebri',(73,'magicrainbow'):'Prisma',
(91,'magicrainbowcloudy'):'Serenus',(91,'magicrainbowstormy'):'Bronte',(97,'magicsummersand'):'Perla',(97,'magicsummer'):'Perla',(102,'magicsummerwater'):'Pelagos',(92,'magicwintercaribou'):'Earik',(101,'magicwinterday'):'Sól',(101,'magicwinternight'):'Máni',
(94,'magicwinterdeer'):'Hjortensia',(79,'magicwinterice'):'Vetle',(92,'magicluna'):'Luna',(80,'magicmonarch'):'Monarch',(80,'magicmummy'):'Pharaoh',(95,'friesianmagicmarchengastdragon'):'Fendwurm',(92,'magicmarchengastmoth'):'Nottsoren',
(95,'friesianmagicmedievaldragon'):['Ryume','Keima'],(100,'magicwerehorse'):'Lycan',(105,'magicwinteraurora01'):'Borea',(63,'magicwinteraurora02'):'Aurora',(95,'magickyria'):'Kyria',(95,'sportfriesian'):'Friesian Sporthorse'}
FX=re.compile(r'_(magic_)?(emissive|emissive_greyscale|metallic|metal|mask|specularmap|secondcolor|emission|extra)$|metallicshader|_noice$')
def parse(n):
    """-> dict(num, var, kind, sub, coat, style, magic, fx) or None"""
    n=n.lower().strip()
    m=re.match(r'horse(\d*)body(.*)$',n)
    if m and not re.search(r'foal|calanthe',n):
        num=int(m[1] or 1);r=m[2];fx=bool(re.search('_extra$',r));r=r.replace('_extra','')
        return dict(old=True,num=num,var='',kind='body',coat=r.strip('_'),fx=fx,magic=False,key=n.replace('_extra',''))
    m=re.match(r'horsehair(\d*)(s?)(.*)$',n)
    if m and not re.search(r'foal|calanthe',n):return dict(old=True,num=0,var='',kind='hair',fam=int(m[1] or 1),s=bool(m[2]),coat=m[3].strip('_ '),fx=False,magic=False)
    m=re.match(r'gh(\d+)_?(.*)$',n)
    if not m:return None
    num=int(m[1]);r=m[2];fx=bool(FX.search(n)) and not re.search('hair_06_0\d_extra',n)
    q=re.search(r'(uniquehair|hairunique|hairextra|hair|body|floof|wings|metallicshader|noice|cardinalfeather)(.*)$',r)
    if not q:return None
    var=r[:q.start()].strip('_');k=q[1];t=q[2].strip('_')
    k={'uniquehair':'hairunique','floof':'hair','wings':'hair','metallicshader':'body','noice':'body','cardinalfeather':'feather'}.get(k,k)
    if k=='body' and t.startswith('hair'):k='hair'
    magic=bool(re.search(r'(^|_)(magic|magical)(_|$)',t))
    t=re.sub(r'(^|_)(magic|magical|regular|emissive|greyscale|metallic|metal|mask|specularmap|secondcolor|emission|extra)(?=_|$)','',t).strip('_')
    p=t.split('_') if t else ['01'];coat=p[0];style=None
    if k=='hairextra':
        if len(p)>1:
            a,b=p[0],p[1]
            if num in (97,105):coat,style=b,a
            else:coat,style=a,b
        if var=='sportfriesian' and len(p)>1:style,coat=p[0],p[1]
    elif k=='hair' and re.match(r'(hlw|jwh)$',p[0]):coat='_'.join(p)
    elif k=='body' and re.match(r'(hlw|jwh)$',p[0]):coat='_'.join(p)
    elif k=='hair' and num==95 and 'extra' in n:k='hairextra';style=p[1]
    elif k=='hair' and num==97 and len(p)>1:coat='10'
    return dict(old=False,num=num,var=var,kind='body' if k=='body' else 'hair',sub=k,coat=coat,style=style and int(style),magic=magic,fx=fx)
def title(p):
    """breed or name under the icon"""
    n,c=p['num'],re.sub(r'\D','',p['coat'] or '1') or '1'
    if p.get('old'):return None
    v=VARIANT.get((n,p['var'])) if p['var'] else MAGIC.get(n)
    if v:
        s=v if isinstance(v,str) else v[min(int(c)-1,len(v)-1)]
        return s
    if n==58 and int(c)==11:return 'Embermane'
    s=BREED.get(n,f'Horse {n}')
    if p['coat'].startswith('hlw'):s+=' (Halloween)'
    if p['coat'].startswith('jwh'):s='Lusitano (Jorvik Wild)'
    if p['coat']=='bartok':s+=' (Bartok)'
    if p['coat']=='khaan':s="Khaan"
    if p['coat']=='corrupt':s+=' (corrupt)'
    return s
