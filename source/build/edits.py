"""The owner's own sorting, done by hand. Applied last, so it wins over everything worked out automatically.
GEN: model -> generation.  EDITS: model -> {(texture name, where it was found): None to leave it out, or what to change}
  name = the horse's name, or a list when it has several, breed, game = the game shown on the card, id = None for "No ID", 'NPC' for a horse that only belongs to a character
NAMES: model -> the name it is listed under; models with the same name share one group
RULES: the same kind of change for a whole model at once (keep = which versions stay, then game, id and breed names; 'breeds' = exceptions for one breed)
MANE: coat -> the mane it has to wear """
JW='Jorvik Warmblood';SL='Starshine Legacy';SR='Season Riders';SSO='Star Stable Online'
def own(name,game):return dict(name=name,breed=JW,game=game,id='NPC' if game==SSO else None)
def pair(body,hair,old,new,name):return {(n,v):x for n in(body,hair) for v,x in((old,None),(new,own(name,SSO)))}
GEN={'sl_concorde':'0','sl_khaan':'0','sl_meteor':'0','sl_starshine':'0','sl_tincan':'0','tincan3':'0','nihili':'0'}
GAMEGEN={'Season Riders':'1'}   # every model of a game
NAMES={'tincan3':'Tin-Can','gh22':'Warmblood','sl_khaan':'Dark Horse','nihili':'Dark Horse',
 # generation 1
 'sr_furioso':'Classic','sr_danish':'Standard','ghorse5':'Andalusian','sr_appaloosa':'Roman','ghorse6':'Arabian Thoroughbred',
 'sr_azteca':'Warmblood','sr_parade':'Warmblood','sr_waler':'Warmblood','gh3':'Warmblood','sr_bashkir':'Stock','sr_irish':'Draft','gh8':'Norwegian Fjord Horse',
 'ghorse2':'Friesian','ghorse7':'Irish Cob','gh4':'Pony',
 # no years in names
 'gh17old':'Nixie (older model)','gh58old':'Jorvik Wild Horse (older model)','genbear':'Bear (newer model)','bear':'Bear (older model)','reindeer':'Deer',
 'gmeteor':'Meteor (newer model)','gstarshine':'Starshine (newer model)','gtincan':'Tin-Can (newer model)','gconcorde':'Concorde (newer model)','nihili2':'Nihili (newer model)','khaan60':'Khaan (newer model)'}
OLD=lambda v:v.startswith('Season Riders')          # the Season Riders version
NEW=lambda v:v.endswith('2026')                     # the version the game uses now
ALL=lambda v:True
NO16=lambda v:v!='2016 – 2017'
SRID=dict(game=SR,id=None)
RULES={
 'sr_bashkir':dict(keep=OLD,**SRID,breeds={'American Standard Bred':dict(breed='American Standardbred'),'American Saddle Bred':dict(breed='American Saddlebred'),'Bashkir Curly':dict(breed='Curly Horse'),'Kiger Mustang':dict(breed='Kiger Mustang')}),
 'sr_appaloosa':dict(keep=OLD,**SRID),
 'sr_furioso':dict(keep=OLD,**SRID,breeds={'PRE Andalusian':dict(breed='Andalusian'),'Don':dict(breed='Russian Don'),'Furioso':dict(breed='Furioso-North Star'),
  'Butterfly':dict(keep=NEW,name='Butterfly',breed='Trakehner',game=SSO,id='NPC')}),
 'sr_irish':dict(keep=OLD,**SRID,breeds={'Alter Real':dict(breed='Alter-Real'),'Anglo-Arab':dict(breed='French Anglo-Arab'),'Sardinian':dict(breed='Sardinian Anglo-Arab')}),
 'sr_danish':dict(keep=OLD,**SRID,breeds={'Arabian':dict(breed='Arabian Thoroughbred'),'Shagya Arab':dict(keep=NEW,breed='Shagya-Arabian')}),
 'gh8':dict(keep=NEW,game=SSO,breed='Norwegian Fjord Horse',ids={92:NO16}),
 'ghorse6':dict(keep=NEW,game=SSO,breed='Arabian Thoroughbred'),
 **{m:dict(keep=NEW,game=SSO) for m in('ghorse5','ghorse7','gh4')},
 'ghorse2':dict(keep=NEW,game=SSO,breed='Friesian'),
}
MANE={'butterfly_body02':'ukrainianridinghorsehair',   # from the game's own scene fo_qc239
 # the Halloween coats have manes of their own
 'horsebodys_h_01':'horsehairs_h_01','horsebodys_h_02':'horsehairs_h_02','horsebodys_h_03':'horsehairs_h_03',
 # characters' horses, as the game's scenes dress them
 'druid_nix_body_01':'horsehair33_variation2','gh58_body_15':'gh58_hairunique_07','horse29body_07':'horsehair34_variation5','horse29body_08':'horsehair34_variation7','horse31body_08':'horsehair36_variation9','gh60_body_khaan_magical':'gh60_hairextra_khaan_magical',
 # foals: the mane with the same name, else the one the game's scenes use
 **{f'foal{a}_body_{b}':f'foal{a}_hair_{b}' for a,b in(x.split('_') for x in('29_10','39_07','43_07','47_07','49_07','51_07','63_07','67_05','69_02','79_06','85_07','87_05','90_02','101_04'))},
 **{f'horsebodyfoal_{b}':f'horsehairfoal_{b}' for b in('01','02','03','04','07','08','09')},'horsebodyfoal_05':'horsehairfoal_08','horsebodyfoal_06':'horsehairfoal_02',
 'foal23body_01':'foalhair27_variation4','foal23body_04':'foalhair27_variation4','foal23body_05':'foalhair27_variation4','foal29body':'horsehairfoal_03',
 **{f'foal58_body_{b}':f'gh58_hairextra_{b}' for b in('01','03','04','09')},
 # never used in the game, so no pairing exists: the unused mane of the fitting colour and number
 'horsebody_variation26':'horsehair3_variation20','horsebody_variation29':'horsehair3_variation23'}
EDITS={
 'sr_azteca':{('TennesseWalkingHorse_body','Season Riders 4'):dict(breed='Tennessee Walker'),('TennesseWalkingHorse_hair','Season Riders 4'):dict(breed='Tennessee Walker')},
 'sl_concorde':{('AnneHorse','Starshine Legacy 1'):own('Concorde',SL),('AnneHorse','Starshine Legacy 3 – Starshine Legacy 4'):None,('Concorde','Starshine Legacy 3 – Starshine Legacy 4'):None},
 'sl_khaan':{('Khaan_body','Starshine Legacy 1'):own(['Khaan','Stalker'],SL),('Khaan_body','Starshine Legacy 2 – Starshine Legacy 4'):None,('Khaan_body','Season Riders 1 – Season Riders 4'):own('Khaan',SR)},
 'sl_meteor':{('Meteor_body','Starshine Legacy 1'):own('Meteor',SL),('Meteor_body','Starshine Legacy 2 – Starshine Legacy 4'):None,('Meteor_body','2014 – 2017'):None,('Meteor_body','2018 – 2019'):own('Meteor',SSO)},
 'sl_starshine':{('StarshineBody','Starshine Legacy 1'):own('Starshine',SL),('StarshineBody','Starshine Legacy 2 – Starshine Legacy 4'):None,('StarshineBody','2014 – 2017'):None,('StarshineBody','2018 – 2019'):own('Starshine',SSO)},
 'sl_tincan':{('Tincan_body','Starshine Legacy 4'):own('Tin-Can',SL),('Tincan_body','2014 – 2015'):None,('Tincan_body','2018'):None},
 'tincan3':{**pair('Tincan_Body3','TinCan_Hair','2014 – 2017','2018 – 2026','Tin-Can'),**pair('MsMorseHorse','MsMorseHorsehair','2014 – 2017','2018 – 2026',"Ms. Morse's Horse")},
 'sr_bashkir':{('Bashkir(pony)_hair','Season Riders 4'):dict(breed='Curly Horse')},
 'sr_furioso':{('UkrainianRidingHorseHair','2018 – 2026'):dict(name='Butterfly',breed='Trakehner',game=SSO,id='NPC')},
 'nihili':pair('Nihili_Body','Nihili_Hair','2016 – 2017','2018 – 2026','Nihili'),
}
# nearly the same coat several times: the owner chose which ones stay (Generation 1 Warmblood, 20 Dec 2026). model -> the body pictures left out; a mane only they wore goes too
LEFTOUT={
 'gh71_magicwinter01':{'2424202e0b80800','068f7680851a800'},   # Kátur: the 2023 – 2025 coats were painted for an older model
 'gh3':{
  'c5c42636d7c2100','e7d2c23d527c200','d6e4ca7d536a100','c27c4b78fe98200',   # Dutch Warmblood, the older copies
  'cb342b18b6a3200','a3cfb7d5bb37200',   # Jorvik Warmblood, row 6 and 7
  '259a224ff8e2100','e447cc918a0e100',   # Lipizzaner, Morgan
  'b5faa26aefd7100','3b5916e25182400','55f038a2b743400','334c0e57a26d400',   # Jorvik Warmblood, the second copies of the magic and Halloween coats
  '5193bf2e9be8100','376906282f34200',   # Westphalian
  'c3ee142b8fd1100','a4db242212f8200',   # Akhal-Teke, row 1
  '820afa389c8d100','c08d99d4b089200',   # Akhal-Teke, row 2
  '8ba14cb8370b100','0f7e96ff60aa200',   # American Paint Horse, row 1
  'c3e78cb691a8100','95bd21c31e91200',   # American Paint Horse, row 2
  '675d0ed2ec85100','7436bcacbd64200',   # American Paint Horse, row 3
  '029556a09d96100','7ca215dfe362200',   # American Paint Horse, row 4
  '57591653cf9e100','908c6c8b6ed1200',   # American Paint Horse, row 5
  '3e20d7e9e7f0100','9540850983f8200',   # American Paint Horse, row 6
  '38b4c39f92cd100','379afe676e4a200',   # American Paint Horse, row 7
  'ed6174ece8f5100','7ff79c39b999200',   # Appaloosa, row 1
  '2fd6f89ea716100','b0cf1085e6ca200',   # Appaloosa, row 2
  'd7c71f3292c3100','a579a55cd2d2200',   # Danish Warmblood, row 1
  '7df287d72a49100','d29dfbc78587200',   # English Thoroughbred, row 1
  '8f6267f920b8100','5f22cbadaac4200',   # English Thoroughbred, row 2
  '5cead8183e26100','6caed3a9e335200',   # Jorvik Warmblood, row 1
  '111f9bd8055c100','125660fe8f71200',   # Jorvik Warmblood, row 2
  'b100a6b86a1c100','245188305e2a200',   # Jorvik Warmblood, row 3
  'a6ea8795c454100','074716f48d0b200',   # Jorvik Warmblood, row 4
  '14f7740698e8100','e850776b442e200',   # Jorvik Warmblood, row 5
  '15bdb894707c100','747c2fdb141b200',   # Jorvik Warmblood, row 6
  '85cf5dd4ca6d100','9475bdc584df200',   # Jorvik Warmblood, row 7
  '29f9bc896855100','620208158e76200',   # Jorvik Warmblood, row 8
  '6d60691bf967100','b5ce7a14dedd200',   # Jorvik Warmblood, row 9
  'd7abcf51fbde100',   # Jorvik Warmblood, row 10
  '17ba4ffc049b100','f4377a216f4c200',   # Jorvik Warmblood, row 11
  'ca153135f76f100','a9b1b98a14f4200',   # Morab, row 1
  '82f64ee7a225100','027254cb98df200',   # Morab, row 2
  'a23294238e1b100','ee6760a8a121200',   # Morab, row 3
  '2e25afb36427400','7034a4d7197d200',   # Morgan, row 2
  'f387f9465932100','3bb8319d7a36200',   # Morgan, row 3
  'dfc0306e6e68100','a347cc6f2048200',   # Morgan, row 4
  '029e69a6daee100','a71dc5461850200',   # Oldenburg, row 1
  '9dfe2ae58d48100','f6f4dc57cc44200',   # Oldenburg, row 2
  '9e8d9bc730e2100','06c5c9056fe0200',   # Selle Français, row 1
  'dbda54f2fb13100','b1fc09619fee200',   # Selle Français, row 2
 },
 'sr_parade':{'6056b4510ad2100'},   # Missouri Fox Trotter, the Star Stable Online one
 'sr_azteca':{
  '82f64ee7a225100',   # Azteca, the Star Stable Online one
  '1ee915f352a3200','5cead8183e26100',   # Choctaw Horse, row 1
 },
 'sr_waler':{
  '85336fcb4369100',   # Swedish Warmblood, the Star Stable Online one
  '450b1239a91d200','2ddc143fc0b5100',   # Czech Warmblood, row 1
 },
}
LEFTCARDS={('a3fce8fd0496200','Lipizzaner')}                 # this coat stays, but only as a Selle Français
BARE={'e13e12cfba4c200','d126a81dff28200'}   # gh3 and gh22: coats without a matching mane, they wear none
LEFTOUT['gh22']=LEFTOUT['gh3']
LEFTOUT['sr_azteca']=LEFTOUT.get('sr_azteca',set())|{'a11d3e364951200'}   # the Season Riders Morgan
LEFTOUT['sr_waler']=LEFTOUT.get('sr_waler',set())|{'3f2b1b9c0940200'}   # the Season Riders Westphalian
# generation 2: the copies left out as asked (20 Dec 2026)
LEFTOUT['gh10']=LEFTOUT.get('gh10',set())|{'1a9953ea9bd5400', '7925d1690a1f400', '793eb89614f1400', 'ad279ca69336400', '4b6162bdc1f2400', 'ad3291050cd4400', 'f18fbd47c273400', '8a336f817d5c400', 'c4cc6641b8bf400', 'ced5a58595cb400', 'b9ee51158a9d400', '918cd0ecf511400', '80c12176f038400', '8ebd77cf3cab400', '39f35e7ed5de400', '6eb26e8c87ae400', 'bacdf189b9a5400', 'f7e1665d5e3e200', 'c73149f39bd0400'}
LEFTOUT['gh11']=LEFTOUT.get('gh11',set())|{'38ebfca39299400', '4f2fe5d4f753400', 'ca3ce545113d400', 'd9380d759a4a200', 'f0140c12107a400', '075f13a6a7b5400', 'ce1d1931983a400', 'd86d9e2e0fa5200', '8d1bbd182537200', 'dd6b613c0a8b200', 'd4c4b5fb62f8200', 'c9334fbcd318200', '0de71a6ce030400'}
LEFTOUT['gh12']=LEFTOUT.get('gh12',set())|{'417b53f244e4200', '1ffae67d1da2400', 'd7ad2b190b98200', 'c1dda8456c9a400', '534685435d25400', '42cd4622fb6a400', '79372a9dab6c400', 'a5be4893ed38400', '817dbb168329400', 'f0be3317175f400', 'f262ac3eee04400', 'dca85fa35e82200', 'd44e11955d59200', '16a85c59e31a400', 'be9350a11aa0200', '84edbaf12c42400', 'f77ec91843c2400', '68e3cefc3224200'}
LEFTOUT['gh13']=LEFTOUT.get('gh13',set())|{'90449827288e400', 'd0e7d06a66bc400', 'a9725a918fbc200', 'b2d2f6dc81b7400', '217f2ace7c2a400', '24ca869d6825400', 'ef0677d345fe400', 'c91575e1cf9a400', '5a9fba112af4400', '7bfa2b69f670400'}
LEFTOUT['gh14']=LEFTOUT.get('gh14',set())|{'141b8f878aff400', '8051043125fd400', 'bcaeb35aa340400', '64138ebae6e5400', 'dbcc849a5799200', '7c8871e5f86d400', '952e34a94b46400', '4c8e3b00b2ee400', 'ab06d980f98a400', '1602f5cbddba400', 'f0c7de3d6556400'}
LEFTOUT['gh15']=LEFTOUT.get('gh15',set())|{'6a36da9f5993400', '5f43fc5d785e400', 'f32b1f8cfa8f400', '47965e6cf672400', 'bc3d9d657ed7400', '46978ed7db75400', '096a0318c683400'}
LEFTOUT['gh18']=LEFTOUT.get('gh18',set())|{'923b1357839b400', '1809c4c0bc1f400', 'ba341d16f0f9400', '991d167ee9b1400', '41fb20c4b094400'}
LEFTOUT['gh19']=LEFTOUT.get('gh19',set())|{'2c96439ad561400', 'f9b2e6381207400', '494719f7b39f400', '63138c138ff6400', '15bad793760e400', 'e5ed38128957400', '6cd584dda4d6400'}
LEFTOUT['gh20']=LEFTOUT.get('gh20',set())|{'437260b3cb76400', 'e189308d56fe400', '8c6f67713d97400', '791b54417cb1400', '599cfbdd2512400', 'f0df9b13dcc9400', '35775208d969400', '3eaccf7e9d05400', '64ca17840a92400', '8073270b648b400', '0e3c6c0c1d84400', '30e21947850b400', '5d70a6e401d4400'}
LEFTOUT['gh23']=LEFTOUT.get('gh23',set())|{'e19f3f546db0400', 'eb1ba83651b5400', '7d01e6745553400', 'f64b88cc3ed7400', '68e5b95b2d51400', '13ac1c1cf28a400', '829986d11311400', '2e91bd3cdff8400', '1ee3f55ad934400', 'b8ca100ec14a400', 'ee4e5fc70606400', 'ecc828350197400', '8ab53c57df43400', '4700c239ef9d400'}
LEFTOUT['gh24']=LEFTOUT.get('gh24',set())|{'a63c7dcc1e19200'}
LEFTOUT['gh25']=LEFTOUT.get('gh25',set())|{'4c49c062bb36400', '4287a388b9e2400', '400827cd0465400', 'af1c9009040e400', 'cc22f7808c4f400', 'ab440ca9fe1f400'}
LEFTOUT['gh26']=LEFTOUT.get('gh26',set())|{'6084238a0fac400', 'b20e32d3b24c400', '36ce5ca743cf400', 'f34d174ac30d400', '7c0e91017564400', 'ebb7a848824f400', '9b0909b43662400'}
LEFTOUT['gh27']=LEFTOUT.get('gh27',set())|{'77f2d689c869400', 'db320a48fc20400', '7d0ac8dfcc31400', '1da715267dbb400', 'f6d84f4b50cd400', '102f454d096e400'}
LEFTOUT['gh9']=LEFTOUT.get('gh9',set())|{'103ff84e458c200', '777365d47a7a400', 'c5b5a6b32101400', '1a9e17ae486c200', '40b0b2b64cc6200', 'e03451dd3965400', '698915fcd761400', '934654112c98200', 'd0e7dc82f77d400', 'a5b3f132eb9a200', '09bcc9cbd3f7400', '25bcb93ad037400', '0e34411e77ae200'}
NAMES.update({'gh9': 'American Quarter Horse', 'gh11': 'American Quarter Horse', 'gh25': 'Arabian Thoroughbred', 'gh27': 'Arabian Thoroughbred', 'gh15': 'English Thoroughbred', 'gh18': 'Friesian', 'gh23': 'Haflinger', 'gh26': 'Hanoverian', 'gh14': 'Icelandic', 'gh20': 'Lipizzaner', 'gh12': 'Morgan', 'gh10': 'Mustang', 'gh24': 'Mustang', 'gh13': 'Shire'})   # generation 2 groups; models with the same name share one group   # Generation 1.5 has the same coats and gets the same treatment
# 21 Dec 2026: more copies left out as asked
LEFTOUT['gh8']=LEFTOUT.get('gh8',set())|{'717da883c95d200'}   # Norwegian Fjord Horse, row 1 middle (2015)
LEFTOUT['sr_waler']=LEFTOUT['sr_waler']|{'46dbe4ed1fd1200'}   # the Season Riders Dutch Warmblood
LEFTOUT['gh17old']=LEFTOUT.get('gh17old',set())|{'26f743da0dad400'}   # Icelandic, the 2017 copy
LEFTOUT['gh20']=LEFTOUT['gh20']|{'c0bcf52f76e7400','20ec4f05ba56400'}   # Lipizzaner, the 2018 copies
BREEDCARDS=('gh3','gh22')         # models sold as several breeds: every breed gets a card of its own
def change(e,x):
    e['hand']=1
    if 'name' in x:
        L=[x['name']] if isinstance(x['name'],str) else x['name'];e['nm']=', '.join(L)
        if len(L)>1:e['nms']=L
    if 'breed' in x:e['b']=x['breed'];e.pop('d',None)
    if 'game' in x:e['g']=x['game']
    if 'id' in x:
        e.pop('i',None);e.pop('ids',None)
        if x['id'] in(None,'NPC'):e['nid']=x['id'] or 1
        else:e['i']=x['id'];e.pop('nid',None)
def apply(model,L,done,worn=()):
    """L = the model's list of pictures; returns it without the ones left out. done collects the edits that found their picture.
    worn = hair pictures a horse that stays needs, so a rule never takes them away"""
    out=[];R=RULES.get(model)
    for e in L:
        if R:
            x={**R,**R.get('breeds',{}).get(e['b'],{})};keep=R.get('ids',{}).get(e.get('i'),x['keep'])
            if not keep(e['v']) and e['t'] not in worn and (model,(e['n'],e['v'])) not in [(model,k) for k in EDITS.get(model,{})]:continue
            change(e,x)
        k=(e['n'],e['v'])
        if k in EDITS.get(model,{}):
            done.add((model,k));x=EDITS[model][k]
            if x is None:continue
            change(e,x)
        out.append(e)
    return out

# ---------- everything that was not sorted by hand is filled in from what the game files say
# horses that belong to somebody: the name the game's own item list or scenes give them
CALLED={'horse32body_11':'Butterfly','horse16body_07':'Nightdust','crazynightdust':'Nightdust','horse29body_08':'Zee','horse29body_08_extra':'Zee','horse31body_08':'Mayor Peanut','gh43_body_08':'Muddy','druid_nix_body_01':'Nix','horsebody_calanthe_01':'Calanthe'}
# what the sale list calls the breed of a magic horse
SALE=[('JorvikPrehistoricNorthSwedish','Jorvik Prehistoric North Swedish Horse'),('JorvikPrehistoricLusitano','Jorvik Prehistoric Lusitano'),('JorvikPrehistoricShire','Jorvik Prehistoric Shire'),('JorvikPrehistoricHorse','Jorvik Prehistoric Horse'),('AkhalTeke','Akhal-Teke'),('Fjord','Fjord Horse'),
 ('JorvikWild|JWH','Jorvik Wild Horse'),('JorvikMountainHorse','Jorvik Mountain Horse'),('GotlandPony','Gotland Pony'),('Icelandic','Icelandic Horse'),('PasoFino','Paso Fino'),('Haflinger','Haflinger'),('Shire','Shire'),('Belgian|BWP','Belgian Warmblood'),('AmericanPaint','American Paint Horse'),('Tennessee','Tennessee Walker'),('Lipizzaner','Lipizzaner'),('Mustang','Mustang'),
 ('DutchWarmblood','Dutch Warmblood'),('Ardennes','Ardennes'),('Saddlebred','American Saddlebred'),('Friesian','Friesian'),('Criollo','Criollo'),('_PRE_|Andalusian','Andalusian'),('BlackForest','Black Forest Horse'),('Brabant','Brabant'),('Appaloosa','Appaloosa'),('Marwari','Marwari'),('Clydesdale','Clydesdale'),('Curly','Curly Horse'),('IrishCob|Tinker','Irish Cob'),('Arabian','Arabian'),('Percheron','Percheron'),('QuarterHorse','American Quarter Horse')]
NUMBER={80:'Belgian Warmblood',92:'Ardennes',93:'Selle Français',98:'Hanoverian'}      # magic horses whose sale name leaves the breed out: the breed this horse number belongs to
SPECIES={'Zony','Friesian Sporthorse','Rune Runner'}                                  # a kind of horse, not the name of one
PRE={'Nixie (Jorvik Prehistoric)':('Nixie','Jorvik Prehistoric Horse'),'Whinfell (Jorvik Prehistoric Shire)':('Whinfell','Jorvik Prehistoric Shire'),'Barkhart (Jorvik Prehistoric Lusitano)':('Barkhart','Jorvik Prehistoric Lusitano'),'Vega (Zony)':('Vega','Zony'),'Mustang (Spirit)':('Spirit','Mustang'),'Concorde (foal)':('Concorde','Foal'),
 'Dutch Warmblood (Bartok)':('Bartok','Dutch Warmblood'),'Nightdust (crazy)':('Nightdust','Welsh Pony'),'Nix':('Nix','North Swedish Horse'),'Calanthe':('Calanthe',JW),'Headless Horseman’s horse':('Headless Horseman’s horse','Unknown breed'),'Acerbus':('Acerbus','Unknown breed'),'Mortifa':('Mortifa','Unknown breed'),
 **{n:(n,JW) for n in('Meteor','Starshine','Tin-Can','Concorde','Khaan','Nihili')}}    # the same breed as these horses have in Generation 0
def fill(models,sale,magical):
    import re,collections;B={};said=[]
    for m in models:                       # magic horse -> breed, from its sale name, else from its number
        for e in m['body']:
            b=e['b']
            if e.get('hand') or b in SPECIES or b in PRE or b not in magical:continue
            S=[n for x in [e['n']]+e.get('a',[]) for i,n in sale.get(x.lower(),[])];r=next((y for s in S for p,y in SALE if re.search('(?i)'+p,s)),None) or next((NUMBER.get(int(q[1])) for q in [re.match(r'(?i)gh(\d+)',e['n'])] if q),None)
            if r:B.setdefault(b,collections.Counter())[r]+=1
            elif b not in B:said.append((b,e['n'],S))
    miss=[x for x in said if x[0] not in B]
    for m in models:
        for k in('body','hair'):
            for e in m[k]:
                if not e.get('i') and not e.get('nid'):e['nid']='NPC' if e.get('np') else 1
                if e.pop('hand',0):continue
                b=e['b'];d=e.pop('d',None);nm=None
                if b in PRE:nm,b=PRE[b]
                elif b in B:nm=b;b=B[b].most_common(1)[0][0]
                elif d:b=', '.join(d)
                nm=next((CALLED[x.lower()] for x in [e['n']]+e.get('a',[]) if x.lower() in CALLED),nm)
                e['b']=b
                if d and len(d)>1:e['d']=d
                if nm and not e.get('nm'):e['nm']=nm
                if not e.get('i') and not e.get('nid'):e['nid']='NPC' if e.get('np') else 1
    return miss
# Generation 2, second round: Nixie (new model) is gone, the older Nixie joins Icelandic, Whinfell joins Shire
DROP={'gh17','feather','headless','mechhorse','otsstatue','stagantlers','plastic','statue','bear','cow3'}   # the Headless Horseman's horse still lends horse 284 its coat and mane (BORROW runs first)                                   # models left out of the app altogether
BREEDOF={'gh14':'Icelandic','gh17old':'Icelandic','gh21':'Shire'}   # every coat of the model shows this breed (names stay)
NAMES.update({'gh17old':'Icelandic','gh16':'Welsh Pony','gh21':'Shire'})
for _m,_t in {'gh17old':'6ff26c478d74400 00acd9dfba4f400 8a303aede6c5400 956a06a658c3400 5f1cfb5e5002400',
 'gh16':'4fffa1f1fe5b400 46f4fd38ed07400 ffb09b36f78e400 62d365cac825400 e9ade1584f38400 258494f7c642400 63966814ceff400',
 'gh21':'6bf280fa7535400 e305cb2f713d400 b6efae63deff400 12881031c7e4400 14f42b46b456400 629639ed8c7b400 043d7c5edd15400 d6b06cf923bb400 31d5bb0d6b4a400 b3740d9efb1f400 a02e656b1913400 55722872fe35400'}.items():
    LEFTOUT[_m]=LEFTOUT.get(_m,set())|set(_t.split())
# horse 284's magic look: the Headless Horseman's horse coat (same layout as the Whinfell coats) on the Whinfell, with 284's own mane
# (model, coat to borrow from model, like this card, what to change on the coat, the hair it wears or None)
BORROW=[('gh21','headless','e33d863aee83400','95abf8f71a48400',dict(b='Shire',nm='Whinfell',i=284,mg=1,t='e33d863a0284400'),'41594c84fd34200')]   # last: his mane and tail too; t: a cleaned copy of his coat (fixed/), without the glows that spill onto the Whinfell's legs
# the magic Whinfells of the game's "magical Whinfells" groups get the ids of the horses they belong to
IDS={'e4ae8824cbfb400':133,'575cdca2aac4400':134,'01057d297c5a400':135,'1c9b91104aba400':190,'bcdbb3e29c91400':191,'ae87ef41c8a1400':192,'4e454cefd50b400':237,'5737374b3c3b400':238,'d695e7c6947e400':239}
# pictures the game keeps outside the horse folders: (model, kind, name, picture under done/, card field to set)
ADD=[('nihili2','body','DarkRiderNihili_Eye_Magic','2026/extracted/DarkRiderNihili_Eye_Magic.png',dict(o=[1])),
     ('nihili2','hair','DarRiderNihili_Hair_Magic','2026/extracted/DarRiderNihili_Hair_Magic.png',dict(s=[1]))]
# cards changed by hand: model -> (which cards, by coat name or None for all; what to set)
CARDS={'nihili2':(None,dict(o={'1':'DarkRiderNihili_Eye_Magic'})),   # button eyes on both Nihili cards
       'stag':('GEN_Fawn_01',dict(o={'2':None,'3':None}))}                                              # the fawn has no antlers (parts 2 and 3)
# new cards made from an existing one: (model, card to copy (coat name, None = first), what to set)
NEWCARDS=[('nihili2',None,dict(s=1,o={'1':'DarkRiderNihili_Eye_Magic'},h={'1':'DarRiderNihili_Hair_Magic'}))]   # Nihili as in game: button eyes, ribbon-yarn mane and tail
# models put into another model's category (same name, game and generation), with settings changed
MOVE={'nihili2':('gh43',dict(all=False))}
# the Baroness racetrack statue's coat on the G3 English Thoroughbred, with the signature style of 392-1088 (same layout)
BORROW.append(('gh56','statue','d7324ce1e929200','6fd50e7b4f46800',dict(b='English Thoroughbred',nm='Racetrack statue',nid=1),None))
# a card's hair recoloured like another picture: every style of the racetrack statue card in the statue's bronze, Style 1 shown first
TINT=[dict(model='gh56',card='d7324ce1e929200',ref='da743c24bdba100',label='Statue',style=1)]
# magic models whose regular coats stay where they are
MAGICKEEP=set()
# magic models whose body is posed or shaped differently from their breed model (their mane is carried across, not copied)
MAGICMOVED={'gh95_friesianmagicmarchengastdragon','gh95_friesianmagicmedievaldragon','gh100_magicwerehorse'}
MAGICTOBREED=False   # regular coats stay on the magic model; each form shows only its own pieces (MAGICFORMS)

# regular coats whose mane the game puts on the breed's own mane mesh (scene/playeritemmanager.scene pairs each mane picture with a mesh)
REGHAIR={'gh63_magicwinteraurora02':('gh63','GH63_HairUnique_01'),'gh105_magicwinteraurora01':('gh105','GH_Hair_Extra_03'),
         'gh100_magicwerehorse':('gh100','GH100_HairUnique_01'),'gh80_magicmummy':('gh80','GH80_HairUnique_01')}
# magic manes drawn see-through, as the game's creature shader does (part names)
SEETHROUGH={'gh63_magicwinteraurora02':'Hair_01_Magic|Floof','gh105_magicwinteraurora01':'Hair_01_Magic|Floof'}

# ---------- Generation 3, as asked (21 Dec 2026). Removals are by exact coat picture and run before any move
LEFTOUT['gh66']=LEFTOUT.get('gh66',set())|{'11e531bc9056800','c771b396e0ad800'}   # Arabian row 4: the 2021 copies of GH66_Body_06 and _07
LEFTOUT['gh91']=LEFTOUT.get('gh91',set())|{'0eb201b05774800'}   # Dutch Warmblood 969
LEFTOUT['gh60']=LEFTOUT.get('gh60',set())|{'a136fad88a70800','4231cb06ade9800','00986bb5add9800','4b56707d18cd800','438011ef7e4a800','20482533cb50800','eb0102466576800'}   # Friesian: the 2020 – 2025 copies, the 2026 ones stay
LEFTOUT['gh63']=LEFTOUT.get('gh63',set())|{'96392e382bbf800','89d8f258f7e6800','783a8293197c800','6db7c79f87d1800','dec497bb1417800','fc757fcd36a7800','ae04158c9b9e800'}   # Gotland Pony: the 2021 – 2023 copies; 1123 stays
ONLYNEW={'nihili2'}   # only the cards made in NEWCARDS stay (Nihili: the ribbon-yarn mane one)
NAMES.update({'gh69':'American Paint Horse','gh53':'Jorvegian Quarter Horse','gh46':'Jorvik Andalusian','gh101':'Andalusian','gh66':'Arabian Thoroughbred',
 'gh28':'Jorvik Connemara','gh56':'English Thoroughbred','gh60':'Jorvik Friesian','gh39':'Jorvegian Fjord Horse','gh77':'Haflinger'})
# magic horses put into their breed's category
MOVE.update({'gh84_magicalwitchpi':('gh84',{}),'gh77_magicalwitchvala':('gh77',{}),'gh63_magicwinteraurora02':('gh63',{}),'gh93_magichalloweenvampire':('gh93',{}),
 'gh89_magichalloweendc':('gh89',{}),'gh105_magicwinteraurora01':('gh105',{}),'gh41':('gh29',{}),'gh91_magicrainbowstormy':('gh91',{}),'gh89_magichalloweenydris':('gh89',{}),
 'gh92_magicwintercaribou':('gh92',{}),'gh68':('gh60',{}),'gh62':('gh47',{})})
BREEDOF.update({'gh41':'North Swedish Horse','gh68':'Jorvik Friesian','nihili2':'Chincoteague Pony'})
BREEDREN={'gh66':{'Arabian':'Arabian Thoroughbred'},'gh39':{'Fjord Horse':'Jorvegian Fjord Horse'},'gh60':{'Friesian':'Jorvik Friesian'}}   # model -> {breed: new breed name}
MQ=lambda b:dict(name='Shop Mannequin',breed=b)
TEDIT={'a96d1da8f9ef800':MQ('Appaloosa'),'2870aa7d57c6800':MQ('Arabian Thoroughbred'),'7beb9777d071800':MQ('Belgian Warmblood'),'64607b2124f4800':MQ('Criollo'),'a1a5d17466d3800':MQ('Jorvik Friesian'),
 'f0a210351975800':dict(name='H&M All In'),'1613b5259909800':dict(name='H&M Indiana'),'21e751ebed40800':dict(name='Mudskipper'),'e0ab62a28eec800':dict(name='Clyde'),
 'd7324ce1e929200':dict(name='Racetrack Statue')}   # coat picture -> change, applied last
# Generation 3, second list (21 Dec 2026). Rows counted down the whole category, breed headings included
LO=lambda m,*t:LEFTOUT.__setitem__(m,LEFTOUT.get(m,set())|set(t))
LO('gh71','0af051498d4b800','d6f0d3eb3105800','55f968140dc6800','55077929583b800','902af95c3dc6800','e4c78ee4af6f800','b388e5eb4912800','f52279e7221f800',
   'ffc6c436383a800','13a90a56527e800','448cc1514a79800','d7371ab6e2be800','1b2516e1c266800','8397414b75e5800','f44357f2afc9800')   # Icelandic (row 9 first: the mannequin)
LO('gh31','9b47ba311ad0800','5c4dee418f59400','2995bf78c9e5800')   # Jorvik Pony: row 2 middle, the mannequin, the third Zony
LO('gh30','067d8a1512dd400','9d099351b957400','0e60c5eeb178400','5c574a906775400','863356dcf768400','dd8ef0813389400','7feeef67e0a7400','f72bfc0b7c4e400','16e7c52482c9400')   # Lusitano: rows counted under the Lusitano heading (the 2018 copies), and the 2018 NPC
LO('gh85','a3d0139d2072800','43f7d02ddd95800','4efbaa769684800','f5c66527e4d5800','5b97299e8552800','38563ebb5fc0800','60a4cf0db6a0800')   # Morgan: every second stays
LO('gh89','4912a702af08800','d477401aa9cc800','f96162f84d11800','690258c63ddf800','546fc7e7a772800','34032016d083800','21b36dc1aa4c800','bbcb93372151800',
   '32304b485330800','bee3fde5bb48800','aaf09d4c32c0800','289b641a0c12800')   # Mustang: the 2025 copies
LO('gh29','5595877f82ca400','7edb975a6595400','2792d789c063400','56bb50c63ca9400','07b4d80e8ae5400','7a3d3db0a1b5400','63a81b64c49a400','c6688138f633400',
   'dea2f8c91c1f400','08d410c1038b400','d235f19ddf1e400')   # North Swedish Horse
DROP|={'gh58old'}   # Jorvik Wild Horse (older model): the whole category goes
NAMES.update({'gh71':'Icelandic','gh86':'Lipizzaner','gh85':'Morgan','gh89':'Mustang','gh79':'Shire'})
MOVE.update({'gh81':('gh77',{}),'gh94_magicwinterdeer':('gh94',{}),'gh55':('gh44',{}),'gh71_magicwinter01':('gh71',{}),'gh83':('gh69',{}),
 'gh86_magicalwintergingerbread':('gh86',{}),'gh92_magicluna':('gh92',{}),'gh100_magicwerehorse':('gh100',{}),'gh101_magicwinternight':('gh101',{}),
 'gh101_magicwinterday':('gh101',{}),'gh80_magicmonarch':('gh80',{}),'gh88':('gh79',{}),'gh92_magicmarchengastmoth':('gh92',{}),'gh102_magicsummerwater':('gh102',{}),
 'gh97_magicsummersand':('gh97',{}),'gh80_magicmummy':('gh80',{}),'gh52':('gh29',{}),'gh78':('gh73',{}),'gh91_magicrainbowcloudy':('gh91',{})})
BREEDOF.update({'gh53':'Jorvegian Quarter Horse','gh52':'North Swedish Horse'})
BREEDREN.update({'gh71':{'Icelandic Horse':'Icelandic'},'gh71_magicwinter01':{'Icelandic Horse':'Icelandic'},'gh30':{'Jorvik Prehistoric Lusitano':'Lusitano'}})
TEDIT.update({'b9a6845a4e41800':dict(name='Mudskipper'),'5d2aebaee5f3800':dict(name='Pearl Hart'),'08c3acab4dc7800':dict(name='Zony',breed='Jorvik Pony'),
 '397ba2c5931e800':dict(name='Embermane'),'527920400df9800':dict(name='Soul Steed'),'9a0c390e73ab800':dict(name='Rocco'),'bb06bc2d0429800':dict(name='Rosemary'),
 'ce0831a0d47c800':dict(name='Juniper'),'ed27329809c7800':dict(name='Ash'),'7402a479b65c800':dict(name='Willow'),'5a1205833455800':dict(name='Galaxy'),
 '3b3d26e16711800':MQ('Lipizzaner'),'31e5e5d96ff2800':dict(name='Barkhart',id=326),'e6c0d523f906800':dict(name='Barkhart',id=327),'5877eb71d8ee400':dict(name='Sirio'),
 '971543c583ea800':MQ('Marwari'),'5a56d1aeb4a1800':MQ('Morgan'),'3713b3bca46d400':dict(name='Zee'),'dcb717e721f4800':dict(name='Rune Runner'),
 '1dae2936c09f800':MQ('Selle Français'),'9dc85f75ea7f400':dict(name='Test Horse',breed='Selle Français')})
# the five Jorvik Wild Horse NPCs as in the game (fo_npc_<name>_target.scene): their own manes, and the flowers and mushrooms
# the game hangs on their hair bones (halters, helmets, wreaths and leg gear left out)
NPCHAIR={'9a0c390e73ab800':(1,'GH58_HairExtra_06'),'ed27329809c7800':(1,'GH58_HairExtra_14'),'bb06bc2d0429800':(0,'GH58_HairUnique_02')}   # Rocco, Ash, Rosemary: (style, mane)
DECOR=[('gh58','ce0831a0d47c800','fo_npc_juniper_target','GEN_Flower\\w+','Flowers (Juniper)'),
       ('gh58','7402a479b65c800','fo_npc_willow_target','GEN_Mushroom\\w+','Mushrooms (Willow)')]   # model, card, scene, meshes, part name
# Lycan and Pharaoh: the magic mesh carries the magic form's pieces (open jaw, leg wraps, rib cage) that the regular coat cannot hide,
# so their regular form goes on the breed's own body and mane mesh, which the regular coat and mane fit (same layout)
TOBREED={'gh100_magicwerehorse':('gh100','GH100_HairUnique_01'),'gh80_magicmummy':('gh80','GH80_HairUnique_01')}
for _k in TOBREED:REGHAIR.pop(_k,None)
# Generation 3, third list (21 Dec 2026)
LO('gh32','fbc5d3e9ec0f800')   # Trakehner row 1 first
LO('gh74','9e2a90e6829e800')   # Welsh Pony: the shop mannequin (the user asked for the Welsh coats back)
NAMES.update({'gh74':'Welsh Pony'})
MOVE.update({'gh76_magicwinter01':('gh76',{}),'gh79_magicwinterice':('gh79',{})})
TEDIT.update({'1f8a0801544e800':dict(breed='Jorvik Pony'),'75b075ec1e5e800':MQ('Tennessee Walker'),
 '689c00407335800':dict(name='Bartok'),'a15e627a1105800':dict(name='Bartok'),'72beb228f756800':dict(name='Butterfly'),'722ad96faaf7800':dict(name='Valiant')})
# Generation 3 and 3.5, fourth list (21 Dec 2026)
LO('gh74','9edea3909b21800','a789fde30709800','7e178095e0cc800','0a9765eea160800','1bf40855f349800','a203dd18ecc9800','3ac3bc1bd66b800','c384cba4264f800',
   '0aca8531fa29800','c7b943616ed9800')   # Welsh Pony: every second stays (the 2026 card of each coat)
LO('gh95','c2b26ccf968c800')   # Sport Friesian: the first 1214 (2025)
NAMES.update({'gh106':'American Quarter Horse','gh103':'Connemara','gh95':'Friesian','gh98':'Hanoverian'})
GEN.update({'gh106':'3','gh103':'3','gh95':'3','gh98':'3','gh108':'3'})
MOVE.update({'gh95_friesianmagicmarchengastdragon':('gh95',{}),'gh95_friesianmagicmedievaldragon':('gh95',{}),'gh98_magichalloweenfranken':('gh98',{})})
BREEDREN.update({'gh103':{'Connemara (model 2)':'Connemara'},'gh98':{'Hanoverian (model 2)':'Hanoverian'},'gh106':{'American Quarter Horse (model 3)':'American Quarter Horse'}})
# Ryume and Keima (regular form): the dragon's mouth (red gums, beige teeth) sits just under the closed lips and showed as specks.
# texture -> (what happens to the red parts, to the beige parts): 'dark' paints them the muzzle colour, 'hide' makes them see-through
MOUTHFIX={'3041306c89b9800':('dark','dark',(18,18,18)),'8a6e8837f468800':('hide','dark',(43,42,46))}
# Characters & special horses, Foals & other animals (21 Dec 2026)
MOVE.update({'acerbus':('gh57',{}),'khaan60':('gh60',{}),'mortifa':('gh44',{})})
GEN.update({'gconcorde':'3','gmeteor':'3','gstarshine':'3','gtincan':'3','reindeer':'1'})
NAMES.update({'gconcorde':'Concorde','gmeteor':'Meteor','gstarshine':'Starshine','gtincan':'Tin-Can','bouncy':'Bouncy Horse','genbear':'Bear',
 'foalwild':'Jorvik Wild Horse Foal','stag':'Deer'})
BREEDREN.update({'bouncy':{'Bouncy horse':'Bouncy Horse'},'foalwild':{'Jorvik Wild Foal':'Jorvik Wild Horse Foal'}})
TEDIT.update({'a10112a9e412800':dict(breed='Marwari'),'1f93f55106d2800':dict(breed='Swedish Warmblood'),'d39e69586e3e800':dict(breed='Jorvik Friesian'),
 '6b9ffdabfcf5800':dict(breed='Jorvik Friesian'),'bbf4cb07940a800':dict(breed='Jorvik Wild Horse'),'23430578715c800':dict(breed='Akhal-Teke'),
 '03b5a8cb28c0800':dict(breed='Jorvik Wild Horse'),'5b5daaccd9d0800':dict(breed='Jorvik Wild Horse')})
LO('genbear','7133b4592e44400')   # Bear: the second one
LO('cow4','426791d61aa5400','823b732f768c400','db904fc0fa89400','325dbec9ffca400')   # Cow: row 1 first, row 2 first and last, row 3 first
LO('donkey','f450cfb9063a400','51ddb4d428ae400','206670e1c5a3800','5139ec5a5bf9400','17fa62a3ac28400')   # Donkey: every second stays
LO('foal','d092d079e7a5400','d083992c8700400','bc950bccc3b1400','334ca578228a400','0d3650b57575400','393653536e38400','57671324efa2400',
   'c3dcb89d7d01400','9f74f28708b2400','062f5a8e9e39400','f266ac930448400','6cb4e64bab75400','0e02eb1cadf0400','535c88922520400','014d2cb197bb400')   # Foal: by rows
LO('moose','244a9792db0f400')   # Moose: the second one
LO('stag','a4006c888d20400','2391c4a8e427400')   # Deer: the second fawn, second and third stag stay
# 21 Dec 2026: ID 317's name; the Magic filter holds exactly these horses (regular and magic coats); missing hairstyles get filled in
TEDIT.update({'64d229925b06400':dict(name='Texas Bluebell')})
MAGICONLY={x.strip() for x in '''nixie, whinfell, kampos, tellina, laverna, hjortensia, máni, sól, prisma, proteus, sedna, shadowshield, snowdancer, earik, luna, nottsoren,
 monarch, pharaoh, pelagos, borea, erinys, petra, perla, heidrun, bronte, serenus, fendwurm, keima, kyria, ryume, aurora, antheia, audra, hemera, galvatair, kátur, dorcha,
 solas, pepita, woodear, tombhoof, ayla, fawncy, umbra, aldrach, faramawr, lycan, duskgrim, songsorrow, tenebri, lebkuchen, barkhart, birkir, bolt, calliope, brinicle,
 calder, ephyra, phoebe, sylvan unicorn, tynan, hanami, bixbite, nemain, vetle, alvirah'''.split(',')}
FILLHAIR=('2','3')   # generations whose regular coats get every hairstyle of their model
# Mortifa looks pixel-for-pixel the same on the Akhal-Teke's own body and mane mesh (checked 21 Dec 2026), so she goes there and gets its hairstyles.
# The other magic horses did not (their meshes differ), so they stay on their own model.
TOBREED['mortifa']=('gh44','GH44_Hair_01');MOVE.pop('mortifa',None)
# hair pictures the game's lists pair with a style they were not drawn for: (name, styles, right set or None = fill in)
#   (False: the style is taken off those cards)
ARCH=('GH58_HairExtra_02','GH58_HairExtra_03','GH58_HairExtra_04','GH58_HairExtra_08','GH58_HairExtra_09')      # these lack the standing mane of Extra style 3 in the game's files; asked for
HAIRFROM={'gh41':('gh29',{1:2,2:3,3:4,4:0,5:1,6:5})}      # Brinicle's styles have the shapes of the older North Swedish Horse: its pictures show the strands
HAIRFOR={'gh53':((r'GH61_HairUnique_01(_Magic)?$',(1,),None),),'gh49':((r'GH49_HairUnique_\d+$',(2,3,4,5),False),),'gh57':((r'GH75_HairUnique_01(_Magic)?$',(1,),None),),
 'gh39':((r'GH48_Hair_0\d_Magic$',tuple(range(1,9)),False),),'gh30':((r'GH45_Hair_JWH_0\d$',(1,2,3,4),False),),'gh41':((r'GH41_Hair_02$',tuple(range(1,7)),False),(r'GH41_Hair_01$',tuple(range(1,7)),None)),      # magic forms whose own mane fits one style only
 'gh58':((r'GH70_HairUnique_0\d(_Magic)?$',(1,2,3),None),),'gh67':((r'GH82_HairUnique_01(_Magic)?$',(1,),None),)}
# styles of a breed whose filled-in copies need another set than the breed's cards use (the cards themselves stay as they are)
NOSTYLE={'gh55':(0,)}      # styles no horse of the model has
HAIRSET={'gh49':((2,3,4,5),r'GH49_Hair_\d+$'),'gh95':((3,),r'GH95_(SportFriesian_HairExtra03_\d+|HairExtra_\d+_03)$')}
# how the filled-in hairstyles of a horse look (hairmatch.py)
# Dorcha's scales and Solas's feathers, painted over with hair for the style that has the shape of their own (hairmatch.clean): what to cover, the breed's picture whose strands are used
_CD=dict(fill=(((0.342,0.041),(0.367,0.088),(0.412,0.095),(0.427,0.166),(0.409,0.223),(0.385,0.254),(0.345,0.271),(0.313,0.295),(0.271,0.307),(0.233,0.323),(0.204,0.354),(0.171,0.383),(0.145,0.406),(0.104,0.406),(0.062,0.395),(0.021,0.445),(0.000,0.445),(0.000,0.233),(0.098,0.197),(0.104,0.145),(0.223,0.016),(0.243,0.005)),((0.000,0.637),(0.033,0.644),(0.033,0.671),(0.000,0.668)),((0.409,0.671),(0.487,0.671),(0.487,0.756),(0.445,0.756),(0.406,0.714)),((0.657,0.171),(0.864,0.171),(0.864,0.248),(0.828,0.271),(0.828,0.414),(0.813,0.481),(0.776,0.540),(0.714,0.540),(0.673,0.461),(0.663,0.393),(0.673,0.259))),y=1,hair='GH49_HairUnique_03',dark=(33,33,33))
_CS=dict(fill=(((0.300,0.021),(0.414,0.062),(0.512,0.122),(0.523,0.153),(0.455,0.186),(0.414,0.212),(0.399,0.311),(0.385,0.357),(0.342,0.352),(0.311,0.364),(0.259,0.416),(0.186,0.414),(0.078,0.399),(0.021,0.445),(0.000,0.445),(0.000,0.233),(0.098,0.197),(0.104,0.145),(0.223,0.016),(0.243,0.005)),((0.642,0.233),(0.857,0.233),(0.864,0.435),(0.754,0.455),(0.638,0.435))),y=1,hair='GH49_HairUnique_03',dark=(33,33,33))
# the areas the user outlined on screenshots of the right side: how the picture lay over the model (x=-s*z+c*x+d, y=-s*height+q*x+e) and the outline; the left side and the top get the same
MARKS={
 'p1':((858.68, -8.28, -221.43, 158.42, 2091.84),((534, 145), (580, 115), (640, 100), (770, 95), (762, 125), (745, 190), (718, 240), (702, 280), (690, 262), (667, 210), (638, 240), (612, 307), (582, 287), (530, 360), (526, 338), (506, 305), (506, 270), (528, 210))),
 'p3':((850.68, -110.41, -322.62, 218.78, 2090.71),((492, 145), (500, 135), (610, 108), (680, 95), (652, 222), (637, 297), (636, 340), (613, 430), (595, 505), (568, 443), (560, 500), (521, 572), (512, 500), (503, 440), (503, 410), (512, 360), (512, 260))),
 'p4':((850.04, -119.04, -273.67, 169.53, 2083.71),((510, 175), (518, 140), (640, 100), (713, 95), (652, 230), (610, 330), (606, 370), (592, 520), (563, 453), (560, 520), (531, 598), (510, 500), (490, 400), (489, 350), (496, 265), (504, 210))),
 'p5':((666.81, -38.78, -150.59, 39.58, 1613.53),((282, 200), (282, -300), (520, -300), (500, 85), (483, 245), (489, 290), (484, 350), (494, 440), (480, 495), (478, 545), (470, 590), (445, 650), (428, 720), (414, 682), (390, 750), (385, 793), (355, 725), (343, 670), (326, 600), (303, 490), (302, 440), (288, 390), (286, 250))),
 'p6':((762.27, -207.45, -215.95, -27.35, 1900.68),((281, 235), (283, 215), (400, 150), (485, 140), (466, 195), (466, 235), (476, 285), (455, 315), (435, 354), (416, 307), (381, 375), (366, 338), (332, 414), (324, 380), (290, 315), (281, 275))),
 'p8':((790.74, -99.0, -295.71, 96.86, 1932.01),((218, 275), (230, 235), (257, 185), (330, 140), (420, 95), (497, 90), (497, 200), (478, 285), (458, 380), (459, 550), (439, 515), (442, 603), (393, 490), (401, 638), (355, 578), (336, 530), (313, 570), (304, 632), (266, 520), (228, 430), (218, 375))),
 'p9':((866.85, -118.17, -290.27, 119.22, 2125.66),((235, 330), (250, 280), (300, 265), (345, 215), (430, 170), (490, 140), (531, 135), (505, 220), (497, 280), (494, 350), (499, 562), (482, 530), (487, 600), (474, 660), (452, 721), (438, 625), (423, 562), (410, 610), (385, 670), (353, 740), (347, 800), (328, 700), (328, 650), (346, 600), (346, 560), (330, 530), (325, 590), (318, 630), (285, 690), (250, 766), (247, 650), (251, 560), (242, 490), (242, 420), (235, 360))),
 'p10':((627.79, -38.63, -162.39, 31.35, 1463.47),((145, 350), (180, 280), (220, 250), (262, 250), (256, 290), (265, 350), (275, 400), (284, 410), (283, 450), (273, 493), (250, 435), (235, 465), (218, 395), (197, 383), (175, 420), (160, 375), (145, 370))),
 'p17':((1238.13, -347.15, -667.08, 245.16, 3047.87),((476, 190), (480, 155), (500, 130), (570, 100), (625, 100), (619, 190), (645, 250), (646, 300), (633, 360), (632, 445), (618, 520), (605, 573), (572, 500), (550, 430), (533, 345), (515, 270), (500, 220))),
 'p18':((1234.64, -361.6, -607.8, 262.78, 3020.77),((198, 350), (197, 325), (210, 300), (235, 280), (258, 270), (258, 355), (274, 440), (274, 480), (287, 590), (294, 620), (294, 765), (277, 848), (240, 775), (237, 650), (234, 580), (218, 515), (216, 440))),
 'p19':((1077.51, -117.67, -583.41, 159.71, 2616.96),((424, 130), (424, 105), (470, 75), (505, 75), (494, 175), (492, 290), (476, 352), (462, 352), (455, 310), (438, 250), (428, 200))),
 'p20':((1088.53, 39.45, -520.68, 26.95, 2636.41),((249, 285), (249, 240), (275, 215), (318, 205), (340, 285), (360, 365), (359, 410), (326, 503), (318, 470), (285, 395), (270, 340))),
 'p48':((1068.02, -154.96, -483.55, 298.36, 2653.75),((511, 155), (515, 125), (587, 95), (594, 235), (613, 325), (613, 400), (605, 455), (585, 609), (565, 540), (545, 475), (545, 295), (532, 215))),
 'p49':((1070.2, -137.64, -439.39, 276.93, 2645.1),((252, 283), (255, 250), (308, 220), (345, 275), (350, 330), (380, 425), (381, 495), (392, 545), (392, 690), (370, 800), (356, 835), (357, 760), (334, 690), (313, 600), (280, 515), (264, 435), (263, 350))),
 'prisma6':((1, 0, 0, 0, 0),((0.4, -2.0), (0.647, -2.0), (0.647, -1.934), (0.67, -1.899), (0.7036, -1.8735), (0.69, -1.78), (0.4, -1.78))),
 'dorcha1':((1,0,0,0,0),((.87,-2.6),(.87,-2.3),(.915,-2.2),(.94,-2.15),(.96,-2.),(.958,-1.88),(.975,-1.78),(.98,-1.65),(.98,-1.4),(1.17,-1.4),(1.185,-1.7),(1.205,-1.8),(1.205,-1.87),(1.17,-1.95),(1.165,-2.05),(1.135,-2.2),(1.105,-2.28),(1.09,-2.36),(1.09,-2.6))),
 'erinys1a':((1,0,0,0,0),((0.952,-2.7),(0.952,-2.32),(0.958,-2.258),(0.966,-2.215),(0.975,-2.1),(1.005,-2.1),(1.015,-2.18),(1.02,-2.285),(1.028,-2.345),(1.03,-2.7))),
 'erinys1b':((1,0,0,0,0),((0.692,-2.7),(0.697,-2.17),(0.72,-2.108),(0.734,-2.052),(0.755,-1.95),(0.78,-1.95),(0.8,-2.057),(0.802,-2.108),(0.79,-2.164),(0.768,-2.215),(0.768,-2.7))),
 'prisma2':((1,0,0,0,0),((.3,-2.6),(.638,-2.6),(.638,-1.5),(.3,-1.5))),
 'prisma0':((1, 0, 0, 0, 0),((0.4, -2.1), (0.7, -2.1), (0.695, -1.92), (0.689, -1.9), (0.65, -1.82), (0.648, -1.77), (0.634, -1.68), (0.4, -1.65))),
}
# knots that share one piece of the picture with all the others, but have another colour on this horse: a part of their own (style, places along the neck, horse)
OWNKNOTS={'gh40':((5,((-1.06,-1.03),(-.76,-.74)),'Erinys'),)}
HAIRLOOK={'gh40':{'acc':'GH40_Hair_01'},'gh49':{'sharp':'root','fine':1,'even':1,'pics':('GH49_Hair_03','GH49_Hair_08')},'Ayla':{'fine':1,'only':(((0,.57),(.375,.57),(.375,.8),(0,.8)),.62)},'gh58':{'always':1,'wild':1},'Tenebri':{'tail':'mane'},'gh66:Shop Mannequin':{'always':1},
 'Prisma':{'sharp':'root','bands':((153,256),),'light':{1:(-.73,-.6,1.78)},'black':{2:((30,29,30),(50,31,27))},'exact':{2:(-.607,1.82,.27)},'strands':{2:'GH73_HairExtra_02_01'},'marks':{0:('prisma0',),2:('prisma2',),4:('p10',),6:('prisma6',)},'knots':{5:((-.70,-.5),)},'depth':(.6,1.1)},'Pharaoh':{'sharp':'root','bands':((58,72),(95,109),(119,134),(159,256)),'direct':(4,5),'knots':{1:((-1.62,-1.47),(-1.2,-1.11),(-.98,-.88),(-.67,-.64)),2:((-1.46,-1.45),(-1.18,-1.16),(-.92,-.91),(-.72,-.71)),3:((-1.63,-1.47),(-1.23,-1.14),(-1.02,-.92),(-.66,-.64))},'depth':(.6,1.1)},
 'Dorcha':{'clean':(1,_CD),'marks':{1:('dorcha1',),2:('p1',),6:('p1',),4:('p3',),8:('p3',),5:('p4',),9:('p4',)},'knots':{3:((-1.09,-.92),),7:((-1.09,-.92),)}},'Solas':{'clean':(1,_CS),'marks':{1:('p5',),2:('p6',),6:('p6',),4:('p8',),8:('p8',),5:('p9',),9:('p9',)},'knots':{3:((-.94,-.79),),7:((-.94,-.79),)}},
 'Erinys':{'accent':('#27314e','#7e248c'),'nohue':(180,228,60),'areas':{0:('p17','p18'),1:('p17','p18'),2:('p17','p18'),3:('p17','p18'),4:('erinys1a','erinys1b'),6:('p48','p49')},'areacol':'#3a0556','whole':(4,)},'Petra':{'accent':('#538815','#a82081'),'split':160,'dye':.92},'Lycan':{'keepacc':1},'Hanami':{'roots':('#cbbda3',.6,.3)},
 'Ash':{'wear':{0:('GH58_HairUnique_14',None)}},'Rocco':{'wear':{0:('GH58_HairUnique_11','GH58_HairUnique_07')},'tummy':1},
 'Rosemary':{'wear':{0:('GH58_HairUnique_12','green')}},'Juniper':{}}
