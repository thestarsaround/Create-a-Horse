# The game's own horses for sale: where they stand, and taking them out. The files are always made from the game's originals,
# with what is on the list of deleted ones left out, so everything can come back.
import re, struct
import native, old
from horses import COUNT, POS, SALE, SALE_ID, SCRIPT, SHOWN, TAG, TAG_NAME, WHEN, base, field
from scene import CLASS, FILE_ID, ID, NAME, PARENT_ID, Rec, Scene

# places in the world: name, x, z
PLACES = [('Moorland', -155, -415), ('Fort Pinta', 295, -618), ('Jorvik Stables', -1880, -350), ('Goldenhills Valley', -1690, 1150), ('New Hillcrest', -653, -1435), ('South Hoof', 577, -1475), ('Silverglade Equestrian Center', -582, 330),
          ('Valedale', 838, 1010), ('Dundull', 1905, -1417), ('Firgrove', 792, 160), ("The Hermit's", 20, -1912), ("Steve's Farm", -5, 122), ("Marley's Farm", -350, 270), ('Starshine Ranch', 900, -235), ('Southern Harvest Counties', -1230, -1230)]
# where the horse market always stands: from 2025 on by the vintage barn, right beside the rest of Marley's Farm; from 2020 to 2023
BARN, MARKET = (-377, 282), (-285, 129)
# files whose horses stand in a place of their own or only come with an event
KNOWN = [(r'horsemarket|vintagebarn', 'Horse Market'), (r'blackfriday', 'Black Friday sale'), (r'halloween', 'Halloween'), (r'_wv_|wintervillage', 'Winter Village'), (r'summerdaze', 'Summerdaze Festival'), (r'equestrianfestival', 'Equestrian Festival'), (r'medieval', 'Medieval Festival'),
         (r'birthday', 'Birthday Festival'), (r'westernfestival', 'Western Festival'), (r'bazaar', 'Bazaar'), (r'hiddendinosaur', 'Valley of the Hidden Dinosaur'), (r'southnewcounty', 'South New County'), (r'fo_test', 'Test area'), (r'spirithorse', 'Spirit horse'), (r'rerelease|resale', 'Returning horses')]


def spaced(t): return re.sub(r'\s+', ' ', re.sub(r'(?<=[a-z])(?=[A-Z0-9])|_', ' ', t)).strip()


NAMES = {'ab': 'Test area', 'gui': 'Test area', 'druidmissionsystem': 'Druid missions', 'magical hollowwoodsunicorns': 'Magical unicorns', 'magical druidunicorn': 'Magical druid unicorn', 'magical whinfellsgroup 1': 'Magical Whinfells', 'magical whinfellsgroup 2': 'Magical Whinfells', 'travellingsalesman jorvikur': 'Travelling salesman', 'valedalevillage': 'Valedale', 'goldenhills': 'Goldenhills Valley', 'forgottenfields': 'Forgotten Fields', 'marchenghastcastle': 'Marchenghast Castle', 'marchenghastwitchvillage': 'Marchenghast witch village', 'paddockisland': 'Paddock Island', 'championship pony': 'Pony Championship',
         'silverglade': 'Silverglade', 'americanquarter': 'Discounted horses', 'arabian': 'Discounted horses', 'curly': 'Discounted horses', 'jorvikwarmblood': 'Discounted horses', 'jorvikwild': 'Discounted horses', 'lusitano': 'Discounted horses', 'trakehner': 'Discounted horses'}


def where(f, group, pos):
    """a name for the place: from the file, else the nearest place, else what the game calls it"""
    if group == 'MarketTrigger_Open': return 'Horse Market'
    n = next((n for w, n in KNOWN if re.search(w, f)), None)
    if n: return n
    if pos and max(abs(pos[0]), abs(pos[2])) > 1:
        d, n = min(((pos[0] - x) ** 2 + (pos[2] - z) ** 2, n) for n, x, z in PLACES)
        if d < 170 ** 2: return n
    t = re.sub(r'^(fo|gameplay|locations?)_|_?(horses?|to_?buy|for_?sale|display|discounted|location|gameplay|shops?|services|mainhub)(?=_|$|horses?|tobuy|forsale)|\.\w+$', '', re.sub(r'\.\w+$', '', f)); t = re.sub(r'horses?(tobuy|forsale)?$', '', t).strip('_')
    t = spaced(t); t = NAMES.get(t.lower(), t); return t[:1].upper() + t[1:] if t else 'Somewhere else'


def near(pos):
    """the same for a horse placed with the app"""
    d, n = min(((pos[0] - x) ** 2 + (pos[2] - z) ** 2, n) for n, x, z in PLACES); return n if d < 170 ** 2 else 'Near ' + n


def files(G, only=''):                         # the files with horses for sale in them
    P = G.packs; k = struct.pack('<I', SHOWN); end = '.pxo' if hasattr(G, 'raw') else '.scene'
    for f in sorted(P.files):
        if f.endswith(end) and only in f:
            d = P.read(f)
            if k in d: yield f, d


def shown(G, only=''):
    """-> [(file, number in the file, name, group, place in the world, sale number)]"""
    out = []
    for f, d in files(G, only):
        if hasattr(G, 'raw'):
            O = old.objects(d)
            parent = lambda i: O[i][1] if O[i][1] < i else -1; name = lambda i: O[i][4]
            def at(i): p = struct.unpack_from('<3f', d, O[i][5] + 12) if O[i][5] + 24 <= len(d) else (0, 0, 0); return p if all(abs(x) < 20000 and (x == 0 or abs(x) > 1e-4) for x in p) else (0, 0, 0)
            L = [i for i, o in enumerate(O) if o[2] == SHOWN]
            def sale(i): b = d[O[i][5]:O[i][5] + 800]; q = next((q for q in range(540, min(720, len(b) - 12), 4) if struct.unpack_from('<I', b, q)[0] == 57), None); return struct.unpack_from('<I', b, q + 8)[0] if q else 0
        else:
            S = Scene(d, {CLASS, NAME, FILE_ID, PARENT_ID, POS, SALE_ID}); O = S.objs; parent = lambda i: O[i].parent; name = lambda i: str(O[i].name)
            def at(i): p = O[i].get(POS); return p.floats if p and p.d and len(p.d) == 12 else (0, 0, 0)
            L = [i for i, o in enumerate(O) if o.cls == SHOWN]; sale = lambda i: O[i].val(SALE_ID)
        for i in L:
            if name(i).startswith('PlacedHorse'): continue
            p = [0, 0, 0]; j = i; n = 0
            while j >= 0 and n < 30: p = [a + b for a, b in zip(p, at(j))]; j = parent(j); n += 1
            out.append((f, i, name(i), name(parent(i)) if parent(i) >= 0 else '', p, sale(i)))
    return out


def times(G):
    """-> function: sale number -> the releases in which this horse is for sale: None (all of them) or their numbers. The list of the horses for sale names a release
    from which on, or an event; events run in some releases, or are only a name for a release in the calendar's list"""
    import market
    every = [r for r in G.releases() if r]; runs = {k.lower(): v for k, v in market.runs(G).items() if k}; first = {k.lower(): v for k, v in G.starts().items()}; O = hasattr(G, 'raw'); out = {}
    for o in G.sales:
        if O: e, t = o.event or '', o.tag
        else: x = o.get(TAG_NAME); e, t = x.text if x is not None and x.d is not None else '', o.val(TAG) or 0
        e = e.lower(); a = first.get(e, 0 if e else t) or 0; out[o.id] = sorted(runs[e]) if e in runs else None if a <= (every[0] if every else 0) else [r for r in every if r >= a]
    return out.get


def spans(L, every):
    """numbers of releases -> [[first, last], ...] of those that follow each other in the game's list; None stays None: all of them"""
    if L is None: return None
    at = {r: i for i, r in enumerate(every)}; out = []
    for r in sorted(r for r in L if r in at):
        if out and at[r] == at[out[-1][1]] + 1: out[-1][1] = r
        else: out.append([r, r])
    return None if out and out[0] == [every[0], every[-1]] else out


def generations(G, cat):
    """-> function: model of the game -> generation"""
    seen = {}; M = [(m, re.compile(native.scene(i))) for i, m in cat.items() if '~' not in i and m.get('gen') and native.scene(i)]; full = lambda m: dict(parts=[0] * len(m['parts']))
    def gen(model):
        if model not in seen:
            L = [m for m, r in M if r.fullmatch(base(model))]; F = [m for m in L if native.fits(G, m, full(m), model)] if len({m['gen'] for m in L}) > 1 else L; n = re.search(r'(?i)ghorse(\d+)', model)
            L = F or L or [m for i, m in cat.items() if n and m.get('gen') and re.match(r'gh(?:orse)?%s(?!\d)' % n[1], i)]; seen[model] = str(L[0]['gen']) if L else '' if n else '3'      # a magic horse the library does not have: that of the horse it is made of; animals: 3
        return seen[model]
    return gen


def listed(G, cat, factor=None):
    """what the window shows: every horse for sale the game itself has in its world"""
    gen = generations(G, cat); O = hasattr(G, 'raw'); out = []; when = times(G)
    B = {b['id'] if O else b.id: (b, G.title(b)) for b in G.breeds}; models_ = {x['id']: x for x in G.stock()[1]}; price = {x.id: (x.price if O else x.val(0x01DA6705)) for x in G.sales}
    for f, i, n, g, p, k in shown(G):
        s = models_.get(k); out.append(dict(id='%s|%d|%s' % (f, i, n), name=spaced(re.sub(r'^(DisplayHorse|MagicHorseForSale|MagicHorse|Premium|Gen3)_?', '', n)) or n, sale=k, breed=B[s['breed']][1] if s and s['breed'] in B else '', gen=gen(s['model']) if s else '', price=price.get(k), place=where(f, g, p), when=when(k)))
    return sorted(out, key=lambda x: (x['place'].lower(), x['gen'], x['breed'].lower(), x['sale'] or 0))


# ---- taking out
# The horse stays in its file, far below the ground and under a name no script of the game knows: other things in these files are
# counted by their place in the file or know each other, and nothing may go missing for them.
AWAY = -4000.0


def hide(d, go, pxo, swap):
    """go: {number in the file: sale number}; swap: sale numbers that are gone -> one that is there"""
    if pxo:
        d = bytearray(d); O = old.objects(bytes(d))
        for i in go:
            o = O[i]; b = o[5]; struct.pack_into('<f', d, b + 16, AWAY); n, _, k = struct.unpack_from('<HBB', d, o[0] + 12); d[o[0] + 16] = (ord('q') - k) & 255
            q = next((q for q in range(540, 720, 4) if struct.unpack_from('<I', d, b + q)[0] == 57), None)
            if q and struct.unpack_from('<I', d, b + q + 8)[0] in swap: struct.pack_into('<I', d, b + q + 8, swap[struct.unpack_from('<I', d, b + q + 8)[0]])
        return bytes(d)
    S = Scene(d)
    for i in go:
        o = S.objs[i]; p = o.get(POS); x = list(p.floats) if p and p.d and len(p.d) == 12 else [0.0, 0.0, 0.0]
        if p: o.put(POS, struct.pack('<3f', x[0], AWAY, x[2]))
        else: o.put(POS, struct.pack('<3f', 0, AWAY, 0), after=SALE_ID, t=pos_type(S))
        o.put(NAME, 'q' + str(o.name)[1:])
        if o.val(SALE_ID) in swap: o.put(SALE_ID, swap[o.val(SALE_ID)])
    return S.save()


def pos_type(S): return next((r.t for o in S.objs for r in o.r if r.h == POS and r.d is not None), 0x0403)


GLOBAL = 0x04B24EA3, 0x0B5AE2E3               # with both of these on, a script finds a thing by its name alone; most horses for sale have them off


def rename(d, go, pxo):
    """go: {number in the file: new name of the same length}; the scripts of the game's events can find them from now on"""
    if pxo:
        O = old.objects(d); d = bytearray(d)
        for i, t in go.items(): n, _, k = struct.unpack_from('<HBB', d, O[i][0] + 12); d[O[i][0] + 16:O[i][0] + 16 + n] = bytes((c - k) & 255 for c in t.encode('latin-1')); d[O[i][5] + 1] |= 1; d[O[i][5] + 5] |= 0x10
        return bytes(d)
    S = Scene(d)
    for i, t in go.items():
        S.objs[i].put(NAME, t)
        for h in GLOBAL: field(S.objs[i], h, 1)
    return S.save()


def other_name(w, i):                          # several horses in the world have the same name: this one gets one of its own, as long as the old one
    f, k, n = i.split('|', 2)
    if not w['not'][i].get('twin'): return n
    c = sorted(x for x in w['not'] if w['not'][x].get('twin')).index(i); a = 'abcdefghijklmnopqrstuvwxyz'; return ('q' + a[c // 26 % 26] + a[c % 26] + n[3:])[:max(3, len(n))]


def above(O, j):
    """what a thing of an old file is in. The files count things without the names of scripts inside them, which old.objects() takes for things too:
    a thing's first child comes right behind it, and that child knows its real number"""
    p = O[j][1]
    if p == 0xFFFFFFFF or p > j: return -1
    if not p: return 0
    k = next((k for k in range(p + 1, j + 1) if O[k][1] == p and O[k][2] not in (1, 2) or O[k][1] == p and not re.match('_*On[A-Z]', O[k][4])), j) - 1
    while k > p and O[k][2] in (1, 2) and re.match('_*On[A-Z]|.*_On[A-Z]', O[k][4]): k -= 1
    return k


def paths(G, w):
    """how the scripts of the game find the horses that are away in some releases -> {id: (what they call it, its new name or None)}"""
    pxo = hasattr(G, 'raw'); out = {}; have = {}
    for i in w['not']:
        f, k, n = i.split('|', 2); k = int(k); out[i] = n, None
        if not G.packs.has(f): continue
        if f not in have:
            d = G.packs.read(f); have[f] = (d, old.objects(d)) if pxo else (d, Scene(d).objs)
        d, O = have[f]
        if k >= len(O): continue
        name = (lambda j: O[j][4]) if pxo else (lambda j: str(O[j].name)); up = (lambda j: above(O, j)) if pxo else (lambda j: O[j].parent)
        open_ = (lambda j: d[O[j][5] + 1] & 1 and d[O[j][5] + 5] & 0x10) if pxo else (lambda j: all(O[j].val(h) for h in GLOBAL))
        j = k; c = []; clear = True
        while j >= 0:                          # by way of the first thing around it that has a name for the whole game: most are the way the game does it
            c.append(name(j))
            if open_(j) and (j != k or not w['not'][i].get('twin')): break
            clear = clear and sum(name(x) == name(j) and up(x) == up(j) for x in range(j)) == 0; j = up(j)      # (of two with the same name in the same place, the game finds the first)
        if j >= 0 and clear: out[i] = '/'.join(c[::-1]), None
        else: t = other_name(w, i); out[i] = t, t
    return out


def events(G, w):
    """horses of the game that are away in some releases only -> what horses.plan wants, {sale number: name of its event} (from 2025 on)"""
    if not w.get('not'): return [], {}
    new = not hasattr(G, 'raw') and G.newest
    if not new:
        w['paths'] = L = paths(G, w); out = [('PlacedAway_%d_%d' % (k, r), L[i][0], [r], AWAY) for k, i in enumerate(sorted(w['not'])) for r in w['not'][i]['r']]
        if hasattr(G, 'raw'): out += [('PlacedAwayMark_%d' % r, None, [r], 'global/GlobalSpaceObjects/PlacedAway%d.SetDataInt(1);' % r) for r in sorted({r for x in w['not'].values() for r in x['r']})]
        return out, {}
    out = []; tags = {}; by = {}; every = G.releases(); since = {k.lower(): v for k, v in G.starts().items()}
    for x in w['not'].values(): by.setdefault(x['sale'], set()).update(x['r'])
    for o in G.sales:
        if o.id not in by: continue
        t = o.get(TAG_NAME); e = t.text if t is not None and t.d is not None else ''; have = G.event_releases(e) if e else None
        if have is None: first = since.get(e.lower(), 0 if e else o.val(TAG)) or 0; have = {r for r in every if r >= first}      # most names are no event at all: such a horse is always for sale, some of them from a release on
        tags[o.id] = 'PlacedAway_%d' % o.id; out.append((tags[o.id], '', sorted(r for r in have if r not in by[o.id]), 0))
    return out, tags


def unsell(d, sales, pxo):
    """the list of the horses for sale without these"""
    if not pxo:
        S = Scene(d); go = {i for i, o in enumerate(S.objs) if o.cls == SALE and o.get(ID) and o.val(ID) in sales}; new = {-1: -1}; keep = []
        for i, o in enumerate(S.objs):
            if i not in go: new[i] = len(keep); keep.append(o)
        for o in keep: o.parent = new.get(o.parent, -1)
        S.objs = keep; return S.save()
    # the game's own lie one behind the other, right behind the box they are in; ours, and those somebody else built in, stand at the end of the file with much between
    O = old.objects(d); n = struct.unpack_from('<I', d, 4)[0]; L = [i for i, o in enumerate(O) if o[2] == SALE]; P = O[L[0]][1]; R = [i for i, a in zip(L, range(L[0], len(O))) if i == a and O[i][1] == P]; top = P + len(R)
    ends = [O[k][0] for k in R[1:]] + [next((o[0] for o in O[R[-1] + 1:] if o[2] == SALE or (o[1] == 0xFFFFFFFF or o[1] == P - 1) and o[2] == 1), len(d))]
    cut = [(O[i][0], e) for i, e in zip(R, ends) if O[i][3] in sales]; k = len(cut); D = bytearray(d); most = max((o[1] for o in O if o[1] < n), default=0)
    for o in O[R[-1] + 1:]:
        if o[1] != 0xFFFFFFFF and o[1] > top: struct.pack_into('<I', D, o[0], o[1] - k)
    for i in L[len(R):]:                       # one at the end can go when nothing behind it is a box for others: those are found by their number. If in doubt it stays in the list, and nobody sees it for sale
        if O[i][3] in sales and O[i][1] == P and most < n - (len(O) - i): cut.append((O[i][0], O[i + 1][0] if i + 1 < len(O) else len(d))); k += 1
    struct.pack_into('<I', D, 4, n - k)
    for a, e in reversed(cut): del D[a:e]
    return bytes(D)


def late(G, F, w, full):
    """Two kinds of horses come after the events of the release have done their work: those in files the game only opens later, and those the
    horse market puts on its stands. There the file's own opening, or the market's script, asks for the release once more."""
    pxo = hasattr(G, 'raw'); P = G.packs; by = {}; market = {}
    for i, (path, _) in w['paths'].items():
        f = i.split('|')[0]
        for r in w['not'][i]['r']:
            by.setdefault(f, {}).setdefault(r, []).append(path)
            if path.startswith('HorseMarket/'): market.setdefault(r, []).append(path)
    ask = 'global/GlobalSpaceObjects/PlacedAway%d.GetDataInt() == 1' if pxo else 'global/Network.GetNetworkReleaseVersion() == %d'
    def script(L): return '\n'.join('if ( %s )\n{\n%s\n}' % (ask % r, '\n'.join('\tglobal/%s.SetPositionY(%.1f);' % (p, AWAY) for p in L[r])) for r in sorted(L)) + '\n'
    want = {f.rsplit('.', 1)[0]: f for f in by}; stand = 'HorseMarketHorseForSale_01.SetOrientationByObject('; opened = 'OnFileObjectLoaded'
    if pxo:
        for r in sorted({r for x in by.values() for r in x}):      # what the events tell the scripts: a number of our own for each release
            W = G.lists['world']; d = F.get(full(W)) or P.read(W); F[full(W)] = d[:4] + struct.pack('<I', struct.unpack_from('<I', d, 4)[0] + 1) + d[8:] + struct.pack('<III', 0xFFFFFFFF, 91, 0) + old.put('PlacedAway%d' % r) + MARK_
    pattern = None; L = [f for f in sorted(P.files) if f.endswith('.pxo' if pxo else '.scene')]
    if pxo:
        for f in ('world.pxo', *L):            # how this game writes down such a script
            if not P.has(f): continue
            d = P.read(f); O = None
            for a, e, t, k in old.hidden_in(d, opened):
                if t != opened: continue
                O = O or old.objects(d); o = next((o for o in reversed(O) if o[2] == FILE and o[5] + 12 < a), None)
                if o and a - o[5] - 12 in (8, 12) and not d[o[5] + 4] & 4 and 1 in struct.unpack_from('<%dI' % ((a - o[5] - 12) // 4), d, o[5] + 12): pattern = d[o[5] + 12:a]; break
            if pattern: break
    for f in L:
        d = F.get(full(f)) or P.read(f)
        if pxo:
            if struct.pack('<I', FILE) in d and pattern:
                O = old.objects(d); cut = []
                for i, o in enumerate(O):
                    if o[2] != FILE: continue
                    e = O[i + 1][0] if i + 1 < len(O) else len(d); b = d[o[5]:e]; t = next((t for _, _, t, _ in old.strings(b[:260], 0) if t.lower().endswith('.pxo')), '').lower().rsplit('.', 1)[0]
                    if t in want and len(b) > 24 and not b[6] & 1 and not b[4] & 4 and not struct.unpack_from('<I', b, 16)[0] & 2: cut.append((o[5], b[:6] + bytes([b[6] | 1]) + b[7:12] + pattern + old.put(opened) + old.put(script(by[want[t]])) + b[12:], e))
                for a, x, e in reversed(cut): d = d[:a] + x + d[e:]
                if cut: F[full(f)] = d
            if market and old.hidden_in(d, stand): F[full(f)] = old.rewrite(d, stand, lambda t: t + '\n' + script(market))
            continue
        low = d.lower(); near_ = [t for t in want if t.encode() in low]; stands = market and stand.encode() in d
        if not near_ and not stands: continue
        S = Scene(d); hit = False
        for o in S.objs:
            if o.cls == FILE:
                t = next((r.text for r in o.r if r.h == FILE_NAME and r.d is not None), '').strip('\0').lower().rsplit('.', 1)[0]
                if t in want and not o.val(AT_START) and not o.get(HANDLERS):
                    n = len(o.r); o.r += [Rec(0x03E04624, o.base, 0x100), Rec(0x0D9B6D25, 0, 0x0A04), Rec(HANDLERS, o.base + n, 0x100), Rec(COUNT, 1, 0x0A02), Rec(0, o.base + n + 2, 0x100), Rec(WHEN, None, 0x0204, opened.encode() + b'\0'), Rec(SCRIPT, None, 0x0204, script(by[want[t]]).encode('latin-1') + b'\0')]; hit = True
                    if o.get(HAS): o.put(HAS, 1)
            elif stands:
                for r in o.r:
                    if r.d is not None and stand.encode() in r.d: r.d = r.d.rstrip(b'\0') + b'\n' + script(market).encode('latin-1') + b'\0'; r.v = None; hit = True
        if hit: F[full(f)] = S.save()


MARK_ = struct.pack('<12I', 1, 0x2001, 0, 0, 0, 0, 4, 1, 0, 0, 0, 0)      # a number that scripts can set and ask for, 0 to begin with; written like this in all the games with old files
FILE, FILE_NAME, AT_START, HANDLERS, HAS = 36, 0x03929705, 0x012D0404, 0x0B1F1493, 0x01FFCB44      # a place in the world where another file is opened


def strip(G, F, gone, sales, away={}, tags={}, w=None):
    """F: our files, {name: bytes}, gets the changed ones. gone: ids as listed() gives them; sales: numbers of horses for sale that leave the list too"""
    pxo = hasattr(G, 'raw'); P = G.packs; full = lambda f: P.files[f] if pxo else P.files[f][3]; by = {}; have = [x['id'] for x in G.stock()[1]]; stays = next((i for i in have if i not in sales), None); sales = set(sales) & set(have) if stays is not None else set(); swap = {k: stays for k in sales}
    for x in gone:
        f, i, n = x.split('|', 2)
        if P.has(f): by.setdefault(f, []).append((int(i), n))
    for f, L in by.items():
        d = F.get(full(f)) or P.read(f); O = old.objects(d) if pxo else Scene(d).objs
        go = [i for i, n in L if i < len(O) and (O[i][4] == n and O[i][2] == SHOWN if pxo else str(O[i].name) == n and O[i].cls == SHOWN)]      # (an update of the game may have moved them)
        if go: F[full(f)] = hide(d, go, pxo, swap)
    by = {}
    for i, n in away.items():                  # {id: its name from now on}
        f, k, was = i.split('|', 2)
        if P.has(f): by.setdefault(f, {})[int(k)] = n
    for f, L in by.items(): F[full(f)] = rename(F.get(full(f)) or P.read(f), L, pxo)
    if w and w.get('paths'): late(G, F, w, full)
    if tags:
        f = G.lists['horses']; S = Scene(F.get(full(f)) or P.read(f))
        for o in S.objs:
            if o.cls == SALE and o.get(ID) and o.val(ID) in tags:
                for h in (TAG, TAG_NAME):
                    if o.get(h): o.drop(o.get(h))
                field(o, TAG_NAME, tags[o.val(ID)])
        F[full(f)] = S.save()
    if sales: f = G.lists['horses']; F[full(f)] = unsell(F.get(full(f)) or P.read(f), sales, pxo)
    return F
