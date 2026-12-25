# The horse market. Until 2019 it travels: in some releases it stands at one of four places. From 2020 to 2023 it is always at Marley's Farm.
# In both, a script of the game puts horses for sale on the stands, page after page (the oldest games know one page only), and that script gets
# our horses too. From 2025 on the horses at Marley's Farm just stand there.
import math, re, struct
import horses, old, world
from horses import SCRIPT, SHOWN
from scene import NAME, Scene

NUMBER = 0x0B836091                            # what a number of the game's scripts is to begin with
HOME, SELL, AWAY = 'fo_gameplaysystems', 'HorseMarketHorseForSale_01.SetOrientationByObject(', -4000.0
OPENS, DISPLAY = 'HorseMarket/Open.SetPositionY(0)', 'global/MarketPlaceSystem/Script/HorseDisplayID'
PLACES = {'FortPinta': 'Fort Pinta', 'GoldenHills': 'Goldenhills Valley', 'JorvikStable': 'Jorvik Stables', 'Silverglade': 'Silverglade'}
# stands of our own at the travelling market, when all others are taken: x, z, the way it looks
MORE = [(0.5, 12.0, 180), (3.3, 12.0, 180), (6.1, 12.0, 180), (8.9, 12.0, 180), (11.5, -5.6, 270), (11.5, -2.8, 270), (11.5, 0.0, 270), (11.5, 2.8, 270)]

# the game's names for its events
SAME = [('Christmas|RaptorsXmas', 'Christmas'), ('Halloween', 'Halloween'), ('Easter', 'Easter'), ('Valentines', "Valentine's Day"), ('Midsummer', 'Midsummer'), ('NewYear', 'New Year'), ('StarStableBirthday|Birthday', 'Star Stable birthday'), ('PreFashion|Fashion', 'Fashion Week'), ('SummerDaze', 'Summerdaze Festival'),
        ('SummerBeachFun|BeachFestival', 'Beach fun'), ('SummerFestival', 'Summer Festival'), ('Winter', 'Winter Festival'), ('DeepSnow', 'Deep snow'), ('RainbowFestival', 'Rainbow Festival'), ('Western', 'Western Festival'), ('EquestrianFestival', 'Equestrian Festival'), ('Spring', 'Spring Festival'), ('DiscoEvent|FortPintaDisco', 'Disco'),
        ('TravellingSalesman', 'Travelling salesman'), ('TravellingMarket', 'Travelling market'), ('Spirit', 'Spirit horses'), ('FortPintaDisplayHorse|DisplayHorse', 'Display horses'), ('Discount|BlackFriday', 'Horse sale'), ('MagicalHorses', 'Magical horses'), ('NewHorse|NewLimitedHorse', 'New horses'), ('HorsesRerelease', 'Returning horses'),
        ('IcebergAdrift', 'Iceberg adrift'), ('AprilFools', "April Fools' Day"), ('Leprechaun', 'Leprechaun gold'), ('ChineseLantern', 'Lantern Festival'), ('Fortuna', 'Fortuna Festival'), ('Bazaar', 'Bazaar'), ('LostDelivery', 'Lost delivery'), ('UrbanHawk', 'Urban Hawk'), ('CloudWorld', 'Cloud World'), ('Tobbe', "Tobbe's questions"),
        ('JorvikstableOpenHouse', 'Jorvik Stables open house'), ('HorseBreedCompetition', 'Breed competition'), ('ShoppingMallOpening', 'Shopping mall opening'), ('FreeHairdresser', 'Free hairdresser'), ('Trailblazer', 'Trailblazer Track'), ('Smugglers', "Smugglers' treasures"), ('SilversongRiver', 'Silversong River race'), ('TravellingJumping', 'Travelling jumping challenge')]


def looks(deg): a = math.radians(deg) / 2; return [0.0, math.sin(a), 0.0, math.cos(a)]


def runs(G):
    """{event of the game: the releases it runs in}"""
    out = {}
    if hasattr(G, 'raw'):
        f, _, _, L, _ = G.calendar(); N = {o[3]: o[4] for o in old.objects(G.raw.get(f) or G.packs.read(f)) if o[2] == old.EVENT}
        for r, x in L.items():
            for q in range(0, len(x), 12): out.setdefault(N.get(struct.unpack_from('<I', x, q)[0]), set()).add(r)
    else:
        E = Scene(G.packs.read(G.calendar())); m = next(o for o in E.objs if o.cls == horses.PLAN); N = {o.id: str(o.name) for o in E.objs if o.cls == horses.EVENT}; W = G.weeks(m)
        for (i, g), e in zip(W, [i for i, _ in W[1:]] + [len(m.r)]):
            for x in m.r[g:e]:
                if x.h == horses.WHICH: out.setdefault(N.get(x.v), set()).add(m.r[i].v)
    out.pop(None, None); return out


def scripts(G, f, d):                          # the texts of the file with the market's scripts
    if hasattr(G, 'raw'): return list(dict.fromkeys(t for w in ('HorseMarketHorseForSale_01', 'HorseMarket_SwapHorses') for _, _, t, _ in old.hidden_in(d, w)))
    return [r.text for o in Scene(d).objs for r in o.r if r.h == SCRIPT and r.d is not None and (b'HorseMarketHorseForSale_01' in r.d or b'HorseMarket_SwapHorses' in r.d or OPENS.encode() in r.d)]


def what(t):
    """which of the market's scripts this is"""
    if 'HorseDisplayID.GetDataInt() == 0' in t: return 'page'
    if 'RunScript("HorseMarket_SwapHorses")' in t and re.search(r'GetDataInt\(\) > \d+', t): return 'limit'
    if OPENS in t: return 'open'
    if SELL in t: return 'start'


def on_stands(t):
    """what a script puts where: {stand: (number of the horse, what it is called in the file)}"""
    who = {}
    for h, k in re.findall(r'/(\w+)\.GlobalAccessShortcut\("HorseMarketHorseForSale_(\d+)"\)', t): who.setdefault(k, h)
    return {p: (k, who.get(k)) for k, p in re.findall(r'HorseMarketHorseForSale_(\d+)\.SetOrientationByObject\(global/[\w/]*/Positions/(\w+)\)', t) if not p.endswith('Null')}


class Market:
    def __init__(s, G):
        """what this version of the game has"""
        s.G = G; P = G.packs; pxo = hasattr(G, 'raw'); end = '.pxo' if pxo else '.scene'; s.file = s.kind = None; s.pages = []; s.stands = []; s.flat = {}; s.names = {}; s.runs = runs(G); s.every = G.releases(); s.open = None
        if not pxo and G.newest: return        # (no pages any more: a horse is placed there like anywhere else)
        s.file = next((f for f in (HOME + end, *(f for f in sorted(P.files) if f.endswith(end))) if P.has(f) and any(what(t) in ('open', 'page') for t in scripts(G, f, P.read(f)))), None)
        if not s.file: return
        T = {what(t): t for t in scripts(G, s.file, P.read(s.file)) if what(t)}; s.texts = T; t = T.get('page', ''); s.kind = 'travel' if 'open' in T else 'barn'
        if t and 'limit' in T: x = re.split(r'HorseDisplayID\.GetDataInt\(\) == \d+\s*\)', t); s.pages = [on_stands(p) for p in x[1:]]
        s.path = re.search(r'HorseForSale_\d+\.SetOrientationByObject\((global/[\w/]*/Positions/)\w+\)', t + T.get('open', '') + T.get('start', ''))[1]; s.flat = on_stands(T.get('open', '')); s.stands = sorted({p for p in re.findall(r'/Positions/(\w+)\)', t + T.get('open', '')) if not p.endswith('Null') and re.search(r'Pos_\d+$', p)}, key=lambda p: (p[:3] != 'Top', p))
        if s.flat:                             # the horses of the oldest games' only list: named by the release's own script, one for each place in some
            L = [x for x in scripts(G, s.file, P.read(s.file)) if x.count('GlobalAccessShortcut') >= len(s.flat) and 'GetNetworkReleaseVersion' not in x and what(x) is None]; who = {}
            for x in L:
                for h, k in re.findall(r'/(\w+)\.GlobalAccessShortcut\("HorseMarketHorseForSale_(\d+)"\)', x): who.setdefault(k, []).append(h)
            s.names = {k: list(dict.fromkeys(v)) for k, v in who.items()}
        if s.kind == 'travel': s.open = sorted({r for e, L in s.runs.items() if re.match(r'HorseMarket\w+_Open$', e) for r in L})

    def places(s): return [dict(id=k, name=n, releases=sorted(s.runs.get('HorseMarket%s_Open' % k, []))) for k, n in PLACES.items() if s.runs.get('HorseMarket%s_Open' % k)] if s.kind == 'travel' else []

    def events(s):
        """the game's events, with the releases in which the market is there as well; the others can't be chosen"""
        out = {}; there = set(s.open if s.open is not None else s.every)
        for e, L in s.runs.items():
            n = next((n for w, n in SAME if re.match(w, e)), None)
            if n and L & there: out.setdefault(n, set()).update(L & there)
        return [dict(id=n, name=n, releases=sorted(L)) for n, L in sorted(out.items())]

    def titles(s):
        """{what a horse of the market is called in the file: its breed}"""
        G = s.G; B = {b['id'] if hasattr(G, 'raw') else b.id: G.title(b) for b in G.breeds}; M = {x['id']: x['breed'] for x in G.stock()[1]}
        return {n: B.get(M.get(k)) for f, _, n, _, _, k in world.shown(G, 'horsemarket')}

    def info(s, mine=()):
        """for the window. mine: the horses of ours that stand here"""
        if not s.kind: return dict(kind=None)
        T = s.titles() if s.file else {}; call = lambda h: ' · '.join(dict.fromkeys(x for x in (world.spaced(h), T.get(h)) if x and not (x == T.get(h) and world.spaced(h).startswith(x)))) if h else 'The game’s horse'
        ours = {k: [h['name'] for h in mine if (h['market'].get('page') or 1) == k] for k in {h['market'].get('page') or 1 for h in mine}}
        stand = lambda D, flat: [dict(id=p, name=' / '.join(call(h) for h in s.names.get(k, [])[:2]) if flat and s.names.get(k) else call(h)) for p, (k, h) in sorted(D.items(), key=lambda x: s.stands.index(x[0]) if x[0] in s.stands else 99)]
        if s.pages: L = [dict(n=i + 1, own=False, horses=len(p), taken=stand(p, False), mine=ours.get(i + 1, [])) for i, p in enumerate(s.pages)] + [dict(n=k, own=True, horses=0, taken=[], mine=ours[k]) for k in sorted(ours) if k > len(s.pages)]
        else: L = [dict(n=1, own=False, horses=len(s.flat), taken=stand(s.flat, True), mine=ours.get(1, []))]
        for p in L: p['room'] = s.room(p['n'], mine)
        return dict(kind=s.kind, paged=bool(s.pages), pages=L, places=s.places(), events=s.events(), releases=s.open if s.open is not None else [s.every[0], s.every[-1]])

    # ---- when
    def shows(s, h):
        """the releases in which this horse is at the market; None: always when the market is there"""
        m = h['market']; w = m.get('when') or {}; k = w.get('kind'); there = set(s.open if s.open is not None else s.every); no = set(h.get('not') or [])
        if k == 'place': R = {r for p in s.places() if p['id'] in w['of'] for r in p['releases']}
        elif k == 'event': R = {r for e in s.events() if e['id'] in w['of'] for r in e['releases']}
        elif k == 'release': R = {int(w['of'][0])}
        else: R = set(there)
        R = (R & there) - no; return None if R == there else sorted(R)

    def says(s, h):
        w = h['market'].get('when') or {}; k = w.get('kind'); t = {'travel': 'At every horse market', 'barn': 'Always at the horse market'}[s.kind]; both = lambda L: ' and '.join([', '.join(L[:-1]), L[-1]] if len(L) > 1 else L)
        if k == 'place': t = 'At the horse market in ' + both([PLACES[p] for p in w['of']])
        if k == 'event': t = 'At the horse market during ' + both(w['of'])
        if k == 'release': t = 'At the horse market in release %s' % w['of'][0]
        return t + (', page %d' % (h['market'].get('page') or 1) if s.pages else '')

    # ---- where
    def share(s, H):
        """a stand for each horse: {number of the horse: [(on opening?, page, stand, number of the game's horse that makes room)]}"""
        out = {h['n']: [] for h in H}; more = ['PlacedPos_%02d' % (i + 1) for i in range(len(MORE))] if s.kind == 'travel' else []
        def seat(L, D, flat, page):
            used = {h['market']['stand'] for h in L if h['market'].get('stand')} | set(D); got = {}; busy = lambda p, h: any(x is None or when[h['n']] is None or x & when[h['n']] for x in got.get(p, []))      # (two that are never there at once can share)
            for h in sorted(L, key=lambda h: (not h['market'].get('stand'), h['n'])):
                p = h['market'].get('stand') or None
                if p and (busy(p, h) or p not in s.stands): p = None
                p = p or next((x for x in s.stands + more if x not in used and not busy(x, h)), None)
                if not p: raise ValueError('This page of the horse market is full. Choose a horse whose stand yours can have, or another page.' if s.pages else 'The horse market is full. Choose a horse whose stand yours can have.')
                got.setdefault(p, []).append(when[h['n']]); out[h['n']].append((flat, page, p, D.get(p, (None,))[0]))
        by = {}; when = {h['n']: None if (R := s.shows(h)) is None else set(R) for h in H}
        for h in H: by.setdefault((h['market'].get('page') or 1) if s.pages else 1, []).append(h)
        for k, L in by.items():
            if s.pages: seat(L, s.pages[k - 1] if k <= len(s.pages) else {}, False, k)
            if s.flat and k == 1: seat(L, s.flat, True, k)
        return out

    def room(s, k, mine):
        h = dict(n=1 << 30, market=dict(page=k, stand=None)); L = [x for x in mine if (x['market'].get('page') or 1) == k]
        try: s.share(L + [h]); return True
        except ValueError: return False

    def tidy(s, H):
        """our own pages follow the game's without gaps"""
        n = len(s.pages); L = sorted({h['market']['page'] for h in H if s.pages and (h['market'].get('page') or 1) > n})
        for h in H:
            if h['market'].get('page') in L: h['market']['page'] = n + 1 + L.index(h['market']['page'])

    # ---- writing
    def mark(s, n): return 'global/%s/PlacedMark%d' % ('GlobalSpaceObjects' if hasattr(s.G, 'raw') else 'MarketPlaceSystem/Script', n)

    def marks(s, H):
        """events that tell the market's scripts which horses are there in this release; where it is always open, it may have opened before them"""
        again = '\nglobal/MarketPlaceSystem/Script.RunScript("HorseMarket_InitHorses");' if s.kind == 'barn' else ''
        return [('PlacedMark%d' % h['n'], None, R, '%s.SetDataInt(1);%s' % (s.mark(h['n']), again)) for h in H for R in [s.shows(h)] if R]

    def write(s, F, H):
        """F: our files, {name: bytes}, gets the changed ones"""
        if not H: return F
        G = s.G; P = G.packs; pxo = hasattr(G, 'raw'); full = lambda f: P.files[f] if pxo else P.files[f][3]; read = lambda f: F.get(full(f)) or P.read(f); seats = s.share(H); R = {h['n']: s.shows(h) for h in H}; N = len(s.pages); own = max([N] + [h['market'].get('page') or 1 for h in H]) if N else 0
        thing = lambda n: 'global/%sPlacedHorse%d' % ('GlobalSpaceObjects/' if pxo else '', n)
        ask = lambda x, v, b: 'if ( %s.GetDataInt() == %d )\n{\n%s\n}' % (x, v, b); empty = [p for p in range(N + 1, own + 1) if all(R[h['n']] is not None for h in H if h['market'].get('page') == p)]      # (our pages that have no horse in some releases)
        # (the game does not understand a condition within another: a number of ours counts how many are true)
        sum_ = s.mark(0)
        def both(L, b): return '\n'.join([sum_ + '.SetDataInt(0);', *(ask(x, v, sum_ + '.AddDataInt(1);') for x, v in L), ask(sum_, len(L), b)]) if len(L) > 1 else ask(*L[0], b) if L else b
        def nobody(p, b):
            return '\n'.join([sum_ + '.SetDataInt(0);', *(ask(s.mark(h['n']), 1, sum_ + '.AddDataInt(10);') for h in H if h['market'].get('page') == p), ask('this', p - 1, sum_ + '.AddDataInt(1);'), ask(sum_, 1, b)])
        flags = [h['n'] for h in H if R[h['n']]]; flags = [0] + flags if flags else []
        def body(k):
            flat = k == 'open' and bool(s.flat); out = []
            for h in H:
                n = h['n']; out.append('%s.SetPositionY(%.1f);' % (thing(n), AWAY))
                for f, page, stand, who in seats[n]:
                    if f != flat or k == 'start' and page != 1: continue
                    t = ('global/HorseMarketHorseForSale_%s.SetPositionY(%.1f);\n' % (who, AWAY) if who else '') + '%s.SetOrientationByObject(%s%s);' % (thing(n), s.path, stand)
                    out.append(both(([(DISPLAY, page - 1)] if N and k != 'start' and not flat else []) + ([] if R[n] is None else [(s.mark(n), 1)]), t))
            sale = 'global/HorseMarket_SwapHorsesWindow/HorsePageView/CurrentHorsePage.SetViewText("%d");'
            if k == 'page' and own > N:
                counts = not pxo
                if counts: out.append('global/MarketPlaceSystem/Script/MaxHorsePages.SetDataInt(%d);' % N)
                for p in range(N + 1, own + 1):
                    if 'CurrentHorsePage.SetViewText(' in s.texts['page']: out.append(ask(DISPLAY, p - 1, sale % p))
                    one = 'global/MarketPlaceSystem/Script/MaxHorsePages.AddDataInt(1);'
                    if counts and p in empty: out += [sum_ + '.SetDataInt(0);', *(ask(s.mark(h['n']), 1, sum_ + '.AddDataInt(1);') for h in H if h['market'].get('page') == p), 'if ( %s.GetDataInt() > 0 )\n{\n%s\n}' % (sum_, one)]
                    elif counts: out.append(one)
            return '\n'.join(x for x in out if x)
        def limit(t):                          # one page more for each of ours; one without a horse in this release is passed over
            skip = ''.join(nobody(p, 'this.SetDataInt(%d);' % p) + '\n' for p in empty)
            return skip + re.sub(r'(GetDataInt\(\) > )\d+', lambda m: m[1] + str(own - 1), t)
        def change(t):
            k = what(t)
            if k == 'limit': return limit(t) if own > N else t
            if k == 'start' and s.kind == 'travel': return t      # (the market opens right after)
            return t.rstrip('\0') + '\n' + body(k) + '\n' if k else t
        d = read(s.file)
        if pxo:
            for w in ('HorseDisplayID.GetDataInt() == 0', 'RunScript("HorseMarket_SwapHorses")', OPENS): d = old.rewrite(d, w, change)
        else:
            S = Scene(d)
            for o in S.objs:
                for r in o.r:
                    if r.h == SCRIPT and r.d is not None and what(r.text): t = change(r.text); r.d, r.v = t.encode('latin-1') + b'\0', None
            k = next(i for i, o in enumerate(S.objs) if o.name == 'MaxHorsePages')
            for i in flags: o = S.objs[k].copy(); up = o.parent; o.parent = -1; n = 'PlacedMark%d' % i; o.put(NAME, n); o.put(NUMBER, 0); S.add([o], up, n)
            d = S.save()
        F[full(s.file)] = d
        more = sorted({p for L in seats.values() for _, _, p, _ in L if p.startswith('PlacedPos_')})
        if more: f = next(f for f in sorted(P.files) if re.fullmatch(r'fo_horsemarket\.(pxo|scene)', f)); F[full(f)] = (s.stand_old if pxo else s.stand_new)(read(f), more)
        if pxo:
            f = G.lists['world']; d = read(f); L = flags
            F[full(f)] = d[:4] + struct.pack('<I', struct.unpack_from('<I', d, 4)[0] + len(L)) + d[8:] + b''.join(struct.pack('<III', 0xFFFFFFFF, 91, 0) + old.put('PlacedMark%d' % n) + world.MARK_ for n in L)
        return F

    def spot(s, name): x, z, a = MORE[int(name[-2:]) - 1]; return struct.pack('<3f', x, 0, z), struct.pack('<4f', *looks(a))

    def stand_old(s, d, L):
        O = old.objects(d); i = next(i for i, o in enumerate(O) if o[4] == 'Pos_01' and O[i + 1][4] == 'Pos_02'); o = O[i]; raw = d[o[0]:O[i + 1][0]]; b = o[5] - o[0]; out = b''
        for n in L: p, q = s.spot(n); out += raw[:12] + old.put(n, raw[15]) + raw[b:b + 12] + p + raw[b + 24:b + 36] + q + raw[b + 52:]
        return d[:4] + struct.pack('<I', struct.unpack_from('<I', d, 4)[0] + len(L)) + d[8:] + out

    def stand_new(s, d, L):
        S = Scene(d); k = next(i for i, o in enumerate(S.objs) if o.name == 'Pos_01' and o.parent >= 0 and S.objs[o.parent].name == 'Positions')
        for n in L: p, q = s.spot(n); o = S.objs[k].copy(); up = o.parent; o.parent = -1; o.put(NAME, n); o.put(horses.POS, p); o.put(horses.TURN, q); S.add([o], up, n)
        return S.save()
