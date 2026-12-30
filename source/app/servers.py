# The offline servers keep their own lists of horses for sale and items; without an entry there a horse can't be bought.
import glob, json, os, re, shutil

BEFORE = '.before_placeahorse'
KEYS = {'price': ('preis', 'starPrice'), 'breed': ('rasse', 'breedId'), 'needs': ('req', 'levelRequirement'), 'level': ('stufe', 'level')}


def data_dir(client):
    for d in (os.path.join(client, '..', 'server', 'data'), os.path.join(client, 'server', 'data'), os.path.join(client, '..', 'data')):
        if glob.glob(os.path.join(d, 'horses_for_sale*.json')): return os.path.normpath(d)
    return None


def _change(path, work, back=None):
    with open(path, encoding='utf8') as f: raw = f.read()
    d = json.loads(raw); before = json.dumps(d)
    if back and os.path.exists(path + BEFORE):
        with open(path + BEFORE, encoding='utf8') as f: d = back(d, json.load(f))
    d = work(d)
    if json.dumps(d) == before: return
    if not os.path.exists(path + BEFORE): shutil.copy2(path, path + BEFORE)
    head = raw[:300].split('\n'); indent = len(head[1]) - len(head[1].lstrip()) if len(head) > 1 else None
    tight = '": ' not in raw[:300]
    with open(path + '.new', 'w', encoding='utf8', newline='\n') as f: json.dump(d, f, ensure_ascii=raw.isascii(), indent=indent, separators=(',', ':') if tight else None)
    os.replace(path + '.new', path)


ours = lambda v: str(v.get('name', '') if isinstance(v, dict) else v).startswith('PlacedHorse')


given = lambda p: set(((p.get('native') or {}).get('items') or {}).values())      # what the game had already


def _put(d, rows):                             # rows: {id: entry}
    if isinstance(d, list): return [x for x in d if not ours(x)] + [dict(v, id=k) for k, v in rows.items()]
    d = {k: v for k, v in d.items() if not ours(v)}; d.update({str(k): v for k, v in rows.items()}); return d


def _key(d): return {str(x.get('id', x.get('name'))): x for x in d} if isinstance(d, list) else dict(d)


def update(client, placed, sold_out=()):
    """placed: the list after horses.Game.build, which filled in the numbers. An empty list takes ours out again. sold_out: numbers of the game's own horses that are not for sale any more"""
    folder = data_dir(client)
    if not folder: return False
    items = {}
    def sale(d):
        have = d if isinstance(d, list) else list(d.values()); rows = {}
        for p in placed:
            like = next((x for x in have if p.get('like_sale') in (x.get('id'), x.get('name'))), have[0]); e = json.loads(json.dumps(like))
            v_ = p.get('set') or {}
            for k, v in ('price', int(p['price'])), ('breed', p['breed_id']), ('needs', int(v_.get('needs') or 1)), ('level', int(v_.get('level') or 1)):
                for n in KEYS[k]:
                    if n in e or k == 'price' and any(n in x for x in have): e[n] = v         # one that was a gift has no price to copy
            for k, names in ('strength', ('strength', 'strengthBaseValue')), ('discipline', ('discipline', 'disciplineBaseValue')), ('endurance', ('endurance', 'enduranceBaseValue')), ('agility', ('agility', 'agilityBaseValue')), ('speed', ('speed', 'speedBaseValue')):
                if v_.get(k) is not None:
                    for q in names:
                        if any(q in x for x in have): e[q] = float(v_[k])
            e['name'] = 'PlacedHorse%d' % p['n']; [e.pop(k, None) for k in ('group', 'horseNameLocked', 'horseName')]
            if 'breed' in e: e['breed'] = p['breed_name']
            if 'id' in e: e['id'] = p['sale']
            for slot, k in (12, 'body'), (11, 'hair'):
                if slot in p['items']:
                    if p['items'][slot] not in given(p): items[p['items'][slot]] = e.get(k), '%s_%s' % (e['name'], k.title())      # the game's own things are in the lists already
                    e[k] = p['items'][slot]
                    if isinstance(e.get('slots'), dict): e['slots'][str(slot)] = p['items'][slot]
            for i, name in p.get('mane_items', []): items[i] = items.get(p['items'].get(11), (None,))[0], name
            for slot in (112, 111):
                if slot in p['items'] and p['items'][slot] not in given(p): items[p['items'][slot]] = e.get('body'), '%s_Magic_%s' % (e['name'], 'Body' if slot == 112 else 'Hair')
            rows[p['sale']] = e
        gone = {str(x) for x in sold_out}; d = [x for x in d if str(x.get('id')) not in gone] if isinstance(d, list) else {k: v for k, v in d.items() if k not in gone and str(v.get('id', k) if isinstance(v, dict) else k) not in gone}
        return _put(d, rows)
    def back(d, first):                        # those deleted before and wanted again
        have = _key(d); return d + [x for k, x in _key(first).items() if k not in have] if isinstance(d, list) else {**{k: v for k, v in first.items() if k not in have}, **d}
    def item(d):
        any_ = next(iter(d.values())) if isinstance(d, dict) else d[0]
        return _put(d, {i: dict((d.get(str(like)) if isinstance(d, dict) else None) or any_, name=name) for i, (like, name) in items.items()})
    def names(d):
        if isinstance(d.get('breeds'), dict): d['breeds'] = {k: v for k, v in d['breeds'].items() if not k.startswith('PlacedHorse')} | {'PlacedHorse%d' % p['n']: p['breed_name'] for p in placed}
        return d
    for f in glob.glob(os.path.join(folder, 'horses_for_sale*.json')): _change(f, sale, back)
    for f in glob.glob(os.path.join(folder, 'items*.json')): _change(f, item)
    for f in glob.glob(os.path.join(folder, 'name_pools*.json')): _change(f, names)
    return True


# ---- where the player is, and which release the server gives out
def _saves(client, friends=False):
    out = []
    for d in (os.path.join(client, '..', 'server'), os.path.join(client, 'server'), os.path.join(client, '..')):
        for sub in ('saves', 'save', os.path.join('saves', 'accounts'), *([os.path.join('saves', 'friends')] if friends else [])): out += glob.glob(os.path.join(d, sub, '*.json'))
    return sorted({os.path.normpath(f) for f in out}, key=os.path.getmtime, reverse=True)


def bought(client):
    """the sale numbers of all horses the players of this game own, or None when there are no saved games to look at"""
    out = set(); n = 0
    def look(d):
        if isinstance(d, dict):
            for k, v in d.items():
                if k == 'sale_id':
                    try: out.add(int(v))
                    except (TypeError, ValueError): pass
                else: look(v)
        elif isinstance(d, list):
            for x in d: look(x)
    for f in _saves(client, True):              # also the characters of friends who play on this server
        if 'login' in os.path.basename(f).lower(): continue
        try:
            with open(f, encoding='utf8') as x: d = json.load(x)
        except (OSError, ValueError): return None      # one that cannot be read may have any horse in it
        look(d); n += isinstance(d, dict) and ('horse' in d or 'horses' in d)
    return out if n else None


def known(client):
    """the sale numbers the server itself has, without ours"""
    folder = data_dir(client); out = set()
    for f in glob.glob(os.path.join(folder, 'horses_for_sale*.json')) if folder else ():
        try:
            with open(f, encoding='utf8') as x: out |= {int(v.get('id', k)) if isinstance(v, dict) else int(k) for k, v in _key(json.load(x)).items() if not ours(v)}
        except (OSError, ValueError, TypeError): continue
    return out


def refit(client, horses):
    """a horse for sale got another coat: the ones players bought before wear what it wears now. Only needed where the server wrote down the numbers of coat and mane; and only for our own sale numbers"""
    folder = data_dir(client); by = {int(h['sale']): dict(h['wears'], ours=not h.get('native'), wore=h.get('wore') or []) for h in horses}; names = {}
    if not folder: return
    for f in glob.glob(os.path.join(folder, 'items*.json')):
        try:
            with open(f, encoding='utf8') as x: d = json.load(x)
        except (OSError, ValueError): continue
        for k, v in _key(d).items(): names[str(k)] = v.get('name', '') if isinstance(v, dict) else str(v)
    def look(d, w):                            # one horse; d: its things, by number or by name
        have = d if isinstance(d, dict) else dict(enumerate(d)); text = any(isinstance(v, str) for v in have.values()); say = (lambda i: names.get(str(i), '')) if text else lambda i: i
        for slot, i, ok in (12, w['body'], ()), (11, w['hair'], w['manes']):
            k = slot if not isinstance(d, dict) or slot in d else str(slot)
            if k not in have or not i or not say(i) or have[k] in [say(x) for x in (i, *ok)]: continue
            if w['ours'] or have[k] in [say(x) for x in w['wore']] or names and have[k] not in (names.values() if text else map(int, names)): d[k] = say(i)      # (one of the game's own horses may have been to the hairdresser)
    def walk(d):
        if isinstance(d, list): [walk(x) for x in d]
        if not isinstance(d, dict): return d
        q = d.get('horse')
        for h, L in (d, (d.get('items'), d.get('models'))), (q if isinstance(q, dict) else {}, (d.get('horse_items'),)):      # the one that is ridden has its things beside it
            try: w = by.get(int(h.get('sale_id') or 0))
            except (TypeError, ValueError): w = None
            if w: [look(x, w) for x in L if isinstance(x, (list, dict)) and len(x) > (0 if isinstance(x, dict) else 12)]
        for v in d.values(): walk(v)
        return d
    for f in _saves(client, True):
        if 'login' in os.path.basename(f).lower(): continue
        try: _change(f, walk)
        except (OSError, ValueError): continue


def open_still(client):
    """does something still work in the folders of the game, like the window of its server? It has the saved games in its memory and would write them back"""
    if not data_dir(client): return False
    up = os.path.normpath(os.path.join(client, '..'))
    for d in (up, os.path.join(up, 'server'), os.path.join(up, 'stub')):
        if not os.path.isdir(d): continue
        try: os.rename(d, d)                   # changes nothing; Windows refuses while a program works in it or has a file in it open
        except PermissionError: return True
        except OSError: pass
    return False


def purge(client, sales, check=False):
    """takes the horses with these sale numbers away from every player. Whoever rides one gets on their starter horse (number 1 in every version), never on another one; who sold it gets a new one. check: only looks whether all saved games can be read -> how many horses"""
    folder = data_dir(client); sales = {int(x) for x in sales}; n = 0
    if not folder: return 0
    def mine(h):
        try: return isinstance(h, dict) and int(h.get('sale_id') or 0) in sales
        except (TypeError, ValueError): return False
    def plain():                               # -> coat, mane, their names: a horse the game sells itself
        T = {}
        for f in glob.glob(os.path.join(folder, 'items*.json')):
            with open(f, encoding='utf8') as x: T.update({str(k): v.get('name', '') if isinstance(v, dict) else str(v) for k, v in _key(json.load(x)).items()})
        for f in glob.glob(os.path.join(folder, 'horses_for_sale*.json')):
            with open(f, encoding='utf8') as x: d = _key(json.load(x))
            for v in [d.get('30')] + list(d.values()):      # (30: the first Jorvik Warmblood, the horse everybody starts with)
                if isinstance(v, dict) and not ours(v) and v.get('body') and v.get('hair'): return v['body'], v['hair'], T.get(str(v['body']), ''), T.get(str(v['hair']), '')
        raise ValueError('No other horse was found for a player who rides this one.')
    def clean(d):                              # out of every list of horses
        nonlocal n
        if isinstance(d, list): k = [x for x in d if not mine(x)]; n += len(d) - len(k); d[:] = k; [clean(x) for x in d]
        elif isinstance(d, dict): [clean(v) for v in d.values()]
    def player(d):
        nonlocal n
        ids = {h['id'] for h in d.get('horses') or [] if mine(h) and 'id' in h}; clean(d); h = d.get('horse'); L = d.get('horses') if isinstance(d.get('horses'), list) else []
        if d.get('ridden') in ids:             # 2025, 2026: only its number is written down; the horse of the beginning is always there
            d['ridden'] = 1; s = d.setdefault('starter', {}); p = d.get('progress')
            if isinstance(p, dict):
                for k, v in ('xp', 0), ('level', 1), ('wellbeing', 7): p['horse_' + k] = s.get(k, v)
            s.update(position=0, in_box=False)
        if not mine(h): return d
        n += 1; new = None
        for K in L, d.get('island') or []:     # (it can be on Horse Island)
            x = next((x for x in K if x.get('id') == 1), None)
            if x and not new: K.remove(x); x.pop('island_package', None); new = x
        if 'horse_items' in d:                 # 2017, 2018: what the ridden one wears stands beside it
            if new: d['horse'] = {k: new.get(k, v) for k, v in dict(id=1, name='Horse', xp=0, level=1, sale_id=0).items()}; d['horse_items'] = new.get('items') or d['horse_items']; d['horse_stats'] = new.get('stats') or [0] * 5
            else: a = plain(); d['horse'] = dict(id=1, name='Starter', xp=0, level=1); d['horse_items'][12], d['horse_items'][11] = a[0], a[1]; d['horse_stats'] = [0] * 5
        elif new: new.pop('stall', None); d['horse'] = new
        else:
            a = plain(); m = (list(h.get('models') or []) + [''] * 13)[:13]; m[12], m[11] = a[2], a[3]; d['horse'] = dict(id=1, name='Starter', xp=0, level=1, models=m)
        return d
    for f in _saves(client, True):
        if 'login' in os.path.basename(f).lower(): continue
        try:
            with open(f, encoding='utf8') as x: raw = x.read()
            d = json.loads(raw)
        except (OSError, ValueError): raise ValueError('A saved game could not be read, so nothing was deleted:\n%s' % f)
        if not isinstance(d, dict): continue
        was = json.dumps(d); d = player(d)
        if json.dumps(d) == was or check: continue
        shutil.copy2(f, f + '.before_deleting'); head = raw[:300].split('\n'); indent = len(head[1]) - len(head[1].lstrip()) if len(head) > 1 else None
        with open(f + '.new', 'w', encoding='utf8', newline='\n') as x: json.dump(d, x, ensure_ascii=raw.isascii(), indent=indent)
        os.replace(f + '.new', f)
    return n


def where(client):
    """-> place and turn from the save written last"""
    for f in _saves(client):
        try:
            with open(f, encoding='utf8') as x: d = json.load(x)
        except (OSError, ValueError): continue
        if not isinstance(d, dict): continue
        for a, b in ('pos', 'rot'), ('position', 'rotation'):
            p, r = d.get(a), d.get(b)
            if isinstance(p, list) and len(p) == 3 and all(isinstance(v, (int, float)) for v in p) and any(abs(v) > .01 for v in p): r = r if isinstance(r, list) and len(r) == 4 and any(r) else [0, 0, 0, 1]; return p, r
    return None


def release(client):
    """the release the offline server is set to, or None"""
    up = os.path.join(client, '..')
    try:
        f = os.path.join(up, 'launcher', 'release.txt')
        if os.path.exists(f):
            with open(f) as x: return int(x.readline())
        for f in ('server_2018.py', 'server_2017.py'):
            f = os.path.join(up, 'server', f)
            if os.path.exists(f):
                with open(f, encoding='utf8') as x: m = re.search(r'^EVENT_RELEASE = (\d+)', x.read(), re.M)
                if m: return int(m[1])
        for f in ('config.json', 'settings.json'):
            f = os.path.join(up, 'server', f)
            if os.path.exists(f):
                with open(f, encoding='utf8') as x: d = json.load(x)
                v = d.get('event_version') or d.get('release_version')
                if isinstance(v, dict): v = v.get(str(d.get('client')), next(iter(v.values()), None))
                if v: return int(v)
        f = os.path.join(up, 'server', 'server.py')
        if os.path.exists(f):
            with open(f, encoding='utf8') as x: m = re.search(r'^RELEASE_VERSION = (\d+)', x.read(), re.M)
            if m: return int(m[1])
    except (OSError, ValueError): pass
    return None
