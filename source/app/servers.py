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
