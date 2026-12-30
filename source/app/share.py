# Playing together: every player's game shows horses from its own files. A horse of ours that a friend's game does not have cannot be seen
# there, and that game closes itself as soon as somebody rides it nearby. So the horses go to friends as one file, and arrive under the
# same numbers (sale, breed, coat, mane) as in the game they come from: these are what the server sends.
import hashlib, io, json, os, re, shutil, uuid, zipfile
from PIL import Image
import place, servers

KIND = 'Create a Horse: horses for friends'
KEEPS = ('n', 'uid', 'name', 'breed', 'breed_id', 'breed_name', 'new', 'price', 'release', 'not', 'set', 'forms', 'pos', 'turn', 'market', 'quest', 'gone', 'ours', 'as', 'sale', 'wears')
WRONG = 'This is not a file with horses from a friend, or it did not arrive in one piece.'


def note(g, new=None):                         # who we are for friends (a number made up here), and what was shared last
    p = os.path.join(g.client, place.FOLDER, 'share.json')
    try:
        with open(p, encoding='utf8') as f: d = json.load(f)
    except (OSError, ValueError): d = {}
    if new is None: return d
    d.update(new)
    with open(p + '.new', 'w', encoding='utf8') as f: json.dump(d, f)
    os.replace(p + '.new', p); return d


def sign(g):                                   # changes with everything friends have to know about
    return hashlib.md5(json.dumps([[h.get(k) for k in KEEPS if k not in ('uid', 'as') and (k != 'quest' or h.get(k))] + [pictures(g, h)] for h in g.all()], sort_keys=True).encode()).hexdigest()


def pictures(g, h):                            # an edited coat keeps the name of its file
    out = []
    for f in names(h):
        try: s = os.stat(os.path.join(g.dir, str(h['n']), f)); out.append([f, s.st_size])
        except OSError: out.append([f, 0])
    return out


def names(h): return [p[k] for f in h['forms'] for p in f['pics'] for k in ('px', 'extra') if p.get(k)] + [f['layout'] + '.bin' for f in h['forms'] if f.get('layout')]


def state(g):
    d = note(g); L = g.all(); return dict(some=bool(L), before=bool(d.get('sent')), fresh=d.get('sent') == sign(g))


def save(g, path):
    """all horses of this game into one file for friends -> how many are for sale"""
    with g.lock:
        L = g.all()
        if not L: raise ValueError('There are no horses of yours in this game yet.')
        if g.waiting: raise ValueError('Your last change is not in the game files yet. Close the game, wait a moment, then try again.')
        for h in L:
            if not h.get('uid'): h['uid'] = uuid.uuid4().hex; g.keep(h)
        me = note(g).get('id') or uuid.uuid4().hex; t = path + '.part'
        J = dict(kind=KIND, v=1, year=g.year, base=g.next_sale() - g.last(), id=me, last=g.last(), horses=[dict({k: h[k] for k in KEEPS if k in h}, native=bool(h.get('native'))) for h in L])
        try:
            with zipfile.ZipFile(t, 'w', zipfile.ZIP_STORED) as z:
                z.writestr('horses.json', json.dumps(J))
                for h in L:
                    for f in dict.fromkeys(names(h)): z.write(os.path.join(g.dir, str(h['n']), f), '%d/%s' % (h['n'], f))
            os.replace(t, path)
        except OSError:
            if os.path.exists(t): os.remove(t)
            raise ValueError('This file could not be saved there. It may be open in another program, or the disk is full or protected.')
        note(g, {'id': me, 'sent': sign(g)}); return sum(1 for h in L if not h.get('gone'))


def read(g, path):
    """-> what the file says, after a look at everything in it: it comes from somebody else"""
    try:
        with zipfile.ZipFile(path) as z:
            J = json.loads(z.read('horses.json')) if z.getinfo('horses.json').file_size < 1 << 26 else {}; have = {i.filename: i.file_size for i in z.infolist()}
        if J.get('kind') != KIND: raise ValueError
        if J.get('v') != 1: raise RuntimeError
        H = J['horses']; seen = set()
        for h in H:
            n = h['n']; assert type(n) is int and 0 < n < 100000 and n not in seen and h['forms'] and isinstance(h['name'], str) and re.fullmatch(r'\w{1,64}', h['uid']); seen.add(n); int(h['price']); int(h['sale'])
            for k in [k for k in h if k not in KEEPS + ('native',)]: del h[k]
            assert all(re.fullmatch(r'[\w-]+(\.png|\.bin)', f) and have['%d/%s' % (n, f)] < 1 << 28 for f in names(h))
            q = h.get('quest'); assert not q or re.fullmatch(r'\w{1,64}', q['id']) and isinstance(q['name'], str) and len(q['name']) < 300
            for f in h['forms']:
                if f['model'] not in g.cat: raise RuntimeError
                for p in f['pics']:
                    for k in ('px', 'extra'): assert not p.get(k) or p[k].endswith('.png') and len(p[k + '_size']) == 2 and all(type(x) is int and 0 < x <= 8192 for x in p[k + '_size'])
        assert H and type(J['last']) is int and max(seen) <= J['last'] < 100000 and re.fullmatch(r'\w{1,64}', J['id'])
    except RuntimeError: raise ValueError('This file comes from a newer version of Create a Horse. Update your app first: close it and open it again.')
    except (OSError, ValueError, KeyError, TypeError, AssertionError, AttributeError, IndexError, zipfile.BadZipFile): raise ValueError(WRONG)
    if J['year'] != g.year: raise ValueError('These horses are from Star Stable %s, but the game you chose is %s. Choose the same version your friend plays, then open the file again.' % (str(J['year'])[:20], g.year))
    if J['base'] != g.next_sale() - g.last(): raise ValueError('Your game has other horses in it than your friend\'s game, so these would get the wrong numbers. Both of you need the same copy of the game.')
    return J


def sort(g, J):
    """-> our own horses that stay, those that make way for the ones in the file, {old number: new number} for those that move"""
    F = {h['n']: h for h in J['horses']}; ids = {h['uid'] for h in J['horses']}; key = lambda h: json.dumps([h['name'], h['forms']], sort_keys=True); stay, go = [], []
    for h in g.all():
        same = h.get('uid') in ids or h['n'] in F and key(h) == key(F[h['n']]); (go if same or h.get('shared') and (h['shared'] == J['id'] or h['n'] in F) else stay).append(h)
    n = max(g.last(), J['last']); move = {}
    for h in stay:
        if h['n'] in F: n += 1; move[h['n']] = n
    return stay, go, move


def look(g, path):
    """what opening the file would do"""
    J = read(g, path); stay, go, move = sort(g, J); had = {h.get('uid') for h in go} | {h['n'] for h in go}; there = lambda L: [h for h in L if not h.get('gone')]; ids = {h['uid'] for h in J['horses']}; N = {h['n'] for h in J['horses']}
    return dict(names=[h['name'] for h in there(J['horses'])], new=sum(1 for h in there(J['horses']) if h['uid'] not in had and h['n'] not in had), moved=len([h for h in there(stay) if h['n'] in move]), lost=[h['name'] for h in there(go) if h.get('uid') not in ids and h['n'] not in N])


def shift(client, move):
    """horses that players bought follow the horse to its new number. move: {old sale number: (new one, old number, new number, first item number, how much further the items are)}"""
    if not move or not servers.data_dir(client): return
    def things(x, m):
        if isinstance(x, dict): return {k: things(v, m) for k, v in x.items()}
        if isinstance(x, list): return [things(v, m) for v in x]
        if isinstance(x, str): return re.sub(r'\bPlacedHorse%d(?!\d)' % m[1], 'PlacedHorse%d' % m[2], x)
        return x + m[4] if type(x) is int and m[3] and m[3] <= x < m[3] + 32 else x
    def mine(h):
        try: return move.get(int(h.get('sale_id') or 0))
        except (TypeError, ValueError): return None
    def walk(d):
        if isinstance(d, list): return [walk(x) for x in d]
        if not isinstance(d, dict): return d
        m = mine(d); r = d.get('horse'); side = mine(r) if isinstance(r, dict) else None; d = {k: walk(v) for k, v in d.items()}
        if side and 'horse_items' in d: d['horse_items'] = things(d['horse_items'], side)      # what the ridden one wears stands beside it
        if m:
            d['sale_id'] = type(d['sale_id'])(m[0])
            for k in ('items', 'models', 'breed'):
                if k in d: d[k] = things(d[k], m)
        return d
    for f in servers._saves(client, True):
        if 'login' in os.path.basename(f).lower(): continue
        try: servers._change(f, walk)
        except ValueError: raise ValueError('A saved game could not be read, so nothing was changed:\n%s' % f)


def take(g, path):
    """a friend's horses come into this game, all under the numbers they have there -> how many"""
    with g.lock:
        g.free()
        if g.waiting: raise ValueError('Your last change is not in the game files yet. Wait a moment, then try again.')
        J = read(g, path); stay, go, move = sort(g, J); new, old = g.dir + '.new', g.dir + '.old'; last = max([g.last(), J['last'], *move.values()])
        if move and servers.open_still(g.client): raise ValueError('Something still works with your game: most likely the window of its server or its launcher. Close it first.')
        for d in new, old: shutil.rmtree(d, ignore_errors=True)
        os.makedirs(new); sales = {}
        def link(a, b):                        # none of these files is ever written over, only replaced
            try: os.link(a, b)
            except OSError: shutil.copy2(a, b)
        theirs = {place.Place.breed_no(h) for h in J['horses'] if h.get('new')}; breeds = {}
        try:
            for h in stay:
                a = h['n']; b = move.get(a, a); shutil.copytree(os.path.join(g.dir, str(a)), os.path.join(new, str(b)), copy_function=link)
                if h.get('new'):               # a breed made here is known by the number of its first horse
                    k = g.breed_no(h)
                    if k in theirs or k in move: breeds.setdefault(k, 100000 + b); h['new'] = dict(h['new'], n=breeds[k])
                if b != a:
                    shutil.rmtree(os.path.join(new, str(b), 'made'), ignore_errors=True); h['n'] = b; h['changed'] = True; d = 32 * (b - a); w = h.get('wears') or {}
                    has = servers.given(h); at = next((w[k] - i for i, k in enumerate(('body', 'hair')) if w.get(k) and w[k] not in has), 0)      # its first item number; one of the game's own horses may have only a coat or a mane of ours
                    if h.get('sale'): sales[h['sale']] = (h['sale'] + b - a, a, b, at, d); h['sale'] += b - a
                put_(new, h)
            with zipfile.ZipFile(path) as z:
                for h in J['horses']:
                    d = os.path.join(new, str(h['n'])); os.makedirs(d); size = {p[k]: tuple(p[k + '_size']) for f in h['forms'] for p in f['pics'] for k in ('px', 'extra') if p.get(k)}
                    for f in dict.fromkeys(names(h)):
                        b = z.read('%d/%s' % (h['n'], f))
                        if f in size:
                            with Image.open(io.BytesIO(b), formats=['PNG']) as im:
                                if im.size != size[f]: raise ValueError(WRONG)
                                im.load()
                        with open(os.path.join(d, f), 'wb') as x: x.write(b)
                    put_(new, dict({k: v for k, v in h.items() if k != 'native'}, shared=J['id']))
        except BaseException as e:
            shutil.rmtree(new, ignore_errors=True)
            if isinstance(e, (zipfile.BadZipFile, SyntaxError, Image.DecompressionBombError)) or isinstance(e, OSError) and not e.filename: raise ValueError(WRONG)
            raise
        back = {v[0]: (k, v[2], v[1], v[3] and v[3] + v[4], -v[4]) for k, v in sales.items()}; moved = False
        with open(os.path.join(new, 'last'), 'w') as f: f.write(str(last))
        if os.path.isdir(g.dir): os.replace(g.dir, old)
        try:
            os.replace(new, g.dir)
            for h in J['horses']:
                if h['native']:
                    q = g.load(h['n']); as_ = q.get('as'); q['native'] = g.same(q); q['as'] = as_; g.keep(q)
            L = g.sold()
            if L: g.stall().share(L); g.stall().tidy(L); [g.keep(h) for h in L]
            moved = True; shift(g.client, sales); g.write()
            for h in J['horses']:              # the whole point: the same numbers as in the friend's game
                q = g.load(h['n'])
                if any(json.loads(json.dumps(q.get(k))) != h.get(k) for k in ('sale', 'breed_id', 'wears')): raise ValueError('%s would get other numbers in your game than in your friend\'s, so nothing was changed. Both of you need the same copy of the game and the newest Create a Horse.' % h['name'])
        except BaseException:
            shutil.rmtree(g.dir, ignore_errors=True)
            if os.path.isdir(old): os.replace(old, g.dir)
            if moved: shift(g.client, back)
            g.write(); raise
        shutil.rmtree(old, ignore_errors=True); return sum(1 for h in J['horses'] if not h.get('gone'))


def put_(d, h):
    with open(os.path.join(d, str(h['n']), 'horse.json.new'), 'w', encoding='utf8') as f: json.dump(h, f)
    os.replace(f.name, f.name[:-4])
