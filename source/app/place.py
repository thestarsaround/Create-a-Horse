# One game folder and the horses placed in it.
# Everything about a placed horse is kept in <game>/PlaceAHorse/horses/<number>/: horse.json (what was chosen), its pictures as they were
# given, and what was made from them. The game files are always written from these, all horses at once.
import array, base64, io, itertools, json, os, re, shutil, struct, threading, time, zlib
from PIL import Image
import horses, mix, models, market, native, old, pictures, quests, running, servers, spacekey, texts, world
from packs import MARK, Packs
from scene import Scene

FOLDER = 'PlaceAHorse'
SHAPE = 'shape37.bin'          # the number goes up whenever horses are built another way: 'repair' makes the older ones anew
PARKED = (0.0, -3000.0, 0.0)                   # where a horse waits in games that can be changed while they run
KINDS = {0x110: '2014', 0x118: '2015', 0x115: '2015', 0x11E: '2016', 0x148: '2017 (early)', 0x15A: '2017 (late)'}
YEARS = {51: '2018', 59: '2019', 83: '2020', 98: '2021', 120: '2023', 157: '2025', 176: '2026'}      # number of breeds in the versions known so far
SLOT = {'saddle': r'horsesaddle', 'blanket': r'horseblanket', 'bridle': r'horsereins', 'legs': r'horsedecorations_socks|horseleg', 'bag': r'saddlebag'}


def is_game(d): return os.path.exists(os.path.join(d, 'PackFiles', 'p_00000000.csaheader')) or any(os.path.exists(os.path.join(d, 'Data', f)) for f in ('Manager.pxo', 'HorseManager.pxo', 'GlobalSpaceObjects.pxo'))


def whole(d):
    """a game, and not a folder with a few files to copy into one (an add-on, a backup)? The smallest game has 18,000 files in its folder Data"""
    if os.path.isdir(os.path.join(d, 'PackFiles')): return True
    try:
        with os.scandir(os.path.join(d, 'Data')) as L: return sum(1 for _ in itertools.islice(L, 5000)) == 5000
    except OSError: return False


def find_games(folder, deep=4):
    """every game in a folder; a folder inside of a game counts as that game"""
    d = os.path.normpath(folder)
    for _ in range(3):
        if is_game(d): return [d]
        d = os.path.dirname(d)
    out = []; row = [os.path.normpath(folder)]
    for _ in range(deep):
        new = []
        for d in row:
            try: L = [e.path for e in os.scandir(d) if e.is_dir(follow_symlinks=False)]
            except OSError: continue
            for x in L:
                if is_game(x): out.append(x)
                elif os.path.basename(x) not in ('Data', 'PackFiles', FOLDER) and len(L) < 400: new.append(x)
        row = new[:2000]
    if not out:                                # other names: loose .pxo files in "Data"
        for d in [os.path.normpath(folder)]:
            p = os.path.join(d, 'Data')
            if os.path.isdir(p) and any(f.lower().endswith('.pxo') for f in os.listdir(p)): out.append(d)
    return sorted([d for d in out if whole(d)] or out)      # add-ons only when there is nothing else: the window says what they are


def label(client):
    """a short name for the list, before the game is read: the year in the folder's name, else the folder itself"""
    parts = [p for p in os.path.normpath(client).split(os.sep) if p.lower() not in ('client', 'original', 'original (extracted)', 'game')]
    y = next((p for p in reversed(parts) if re.search(r'20[12]\d', p)), None); return y or parts[-1]


def lossless(im): b = io.BytesIO(); im.save(b, 'PNG', compress_level=1); return b.getvalue()


class Place:
    def __init__(s, client, lib, say=lambda t: None):
        s.client, s.lib, s.say = client, lib, say; s.lock = threading.RLock(); s.dir = os.path.join(client, FOLDER, 'horses'); s.waiting = False
        if os.path.isdir(s.dir + '.old') and not os.path.isdir(s.dir): os.replace(s.dir + '.old', s.dir)      # broken off while a friend's horses came in
        with open(os.path.join(lib, 'catalogue.json'), encoding='utf8') as f: c = json.load(f)
        s.cat = mix.Cat({m['id']: m for m in c['models'] + c.get('old', [])}); s.effects = {}
        for m in c['models']:
            for k in ('body', 'hair'):
                for e in m[k]:
                    if e['t'] in c.get('fx', {}): s.effects.setdefault(c['fx'][e['t']]['k'], {})[e['n']] = c['fx'][e['t']]
        say('Reading the game files'); s.old = not os.path.isdir(os.path.join(client, 'PackFiles')); s.game = (old.OldGame if s.old else horses.Game)(client); s.fx = {}

    # ---- what the window needs to know
    @property
    def year(s):
        if s.old: return KINDS.get(struct.unpack_from('<I', s.game.raw[s.game.lists['horses']])[0], str(s.game.year))
        n = len(s.game.breeds); return YEARS[min(YEARS, key=lambda k: abs(k - n))]

    def draws(s, shader):
        """can this game's program use this shader? Until 2016 it draws with DirectX, and the effects of 2017 are written for OpenGL: copied into such a game they do nothing"""
        f = shader.lower() + '.psh'; P = s.game.packs
        if not s.old or not P.has(f): return True
        if not hasattr(s, '_opengl'):
            s._opengl = {b'CPXShaderResourceGL' in open(x, 'rb').read() for x in spacekey.programs(s.client)}
        return not s._opengl or (b'gl_Position' in P.read(f) or b'attribute ' in P.read(f)) in s._opengl

    def effect_of(s, kind):
        if ('any', kind) not in s.fx: P = s.game.packs; s.fx['any', kind] = pictures.other_effect(P.files, P.has, P.read, kind)
        return s.fx['any', kind]

    def effect(s, kind, want=None):            # want: the exact effect chosen (which sky, which shine). Where this game does not have that one, the one most like it
        if kind not in pictures.SHADERS: return None
        L = s.effects.get(kind, {}); P = s.game.packs; off = lambda n: ((L[n].get('x') or '').lower() != (want.get('x') or '').lower()) * 10 + sum(abs(a - b) for k in 'DASEG' for a, b in zip(L[n].get(k) or [], want.get(k) or []))
        names = sorted(L, key=off) if want else list(L); q = kind, names[0] if names else None
        if q not in s.fx: m = pictures.effect(P.has, P.read, names, kind) or s.effect_of(kind); s.fx[q] = m if m and s.draws(m['shader']) else None
        return s.fx[q]

    def words(s, want):
        P = s.game.packs
        if s.old: return {k.lower(): v for k, v in s.game.words.items() if want(k.lower())}
        f = next(f for f in ('translationen.text', *P.sized('.text')) if P.has(f)); return {k.lower(): v for k, v in texts.get(P.read(f), lambda k: want(k.decode('latin-1').lower())).items()}

    def factions(s, T):
        G, P = s.game, s.game.packs; L = []
        if s.old:
            for f in dict.fromkeys(('factionmanager.pxo', G.lists['horses'], G.lists['items'], 'manager.pxo')):
                if P.has(f) and not L: L = [(o[3], o[4]) for o in old.objects(P.read(f)) if o[2] == horses.FACTION and o[3]]
        elif P.has('factionmanager.scene'): L = [(o.id, o.name) for o in Scene(P.read('factionmanager.scene')).objs if o.cls == horses.FACTION and o.id]
        out = {}
        for i, n in L: out[i] = T.get(n.lower() + '_factionname') or T.get(n.lower() + '_faction_name') or re.sub(r'(?<=[a-z])(?=[A-Z])|_', ' ', n)
        return sorted(([i, n] for i, n in out.items() if n and n.strip('- ')), key=lambda x: x[1].lower())

    def gear(s, T):
        G = s.game; L = [(i, x.name, x.part) for i, x in G.things.items()] if s.old else [(o.id, str(o.name), o.val(horses.I_PART, '') or '') for o in G.items().objs if o.cls == horses.ITEM and o.id]
        out = {}
        for k, w in SLOT.items():
            seen = set(); R = []
            for i, n, p in L:
                if not re.match(w, p.lower()) or n.startswith('PlacedHorse'): continue
                t = (T.get(n.lower() + '_name') or '').strip()
                if t and t not in seen: seen.add(t); R.append([i, t])
            if not R: R = [[i, re.sub(r'(?<=[a-z])(?=[A-Z])|_', ' ', n)] for i, n, p in L if re.match(w, p.lower()) and not n.startswith('PlacedHorse')]
            out[k] = sorted(R, key=lambda x: x[1].lower())
        return out

    def info(s):
        G = s.game; s.say('Reading breeds and items'); T = s.words(lambda k: k.endswith(('_name', 'factionname'))); B = G.breed_list(); L = {}
        for b in B: L.setdefault(re.sub(r'^fo_|_keypose.*$', '', b['model']), []).append(b)
        guess = {}                             # price for a new breed: what the game asks for this model's breeds
        middle = lambda P: sorted(P)[len(P) // 2] if P else 0
        every = middle([b['usual'] for b in B if b['usual']])
        for m in s.cat.values():
            g = re.match(r'(gh(?:orse)?)(\d+)', m['id']); P = [b['usual'] for b in (L.get('ghorse' + g[2], []) if g else []) if b['usual']]; guess[m['id']] = middle(P) or every
        return dict(path=s.client, year=s.year, old=s.old, magic=not s.old or G.magic, cold=bool(G.cold), pony=not s.old or G.year > 2015, market=s.old or not G.newest, release=s.can_release(), quests=quests.works(G), now=servers.release(s.client), live=s.live() is not None,
                    breeds=B, guess=guess, effects=[k for k in pictures.SHADERS if s.effect(k)], factions=s.factions(T), gear=s.gear(T), server=servers.data_dir(s.client) is not None, placed=s.list(), kept=s.kept(), lost=s.missing(), sale=s.next_sale(), bare=models.bare(s.lib, s.cat))

    def next_sale(s):
        """the horse sale number the next horse will get; the same sum as in build()"""
        return 100 * (max(x.id for x in s.game.sales) // 100 + 1) + s.last() + 1

    def last(s):
        """the highest number given out so far. Never again the one of a horse that was removed: a player may have bought it, and it would turn into the new one"""
        try:
            with open(os.path.join(s.dir, 'last')) as f: n = int(f.read())
        except (OSError, ValueError): n = 0
        return max([n] + [h['n'] for h in s.all()])

    def can_release(s):
        try: L = s.game.releases(); return [L[0], L[-1]] if L else None
        except (ValueError, StopIteration, IndexError): return None

    def live(s):
        """games that can show the horse at once, while they run"""
        return {'2017 (late)': 'link2017', '2018': 'link2018'}.get(s.year)

    # ---- the placed horses
    def load(s, n):
        with open(os.path.join(s.dir, str(n), 'horse.json'), encoding='utf8') as f: h = json.load(f)
        m = h.get('market')
        if m and m.get('at'):                  # from the first version with a horse market, in 2025 and later: it stays where it is, as a placed horse
            w = m.get('when') or {}; h.pop('market'); h['release'] = int(w['of'][0]) if w.get('kind') == 'release' else None
        return h

    def near(s, pos):
        at = next((m for m in (world.BARN, world.MARKET) if (pos[0] - m[0]) ** 2 + (pos[2] - m[1]) ** 2 < 35 ** 2), None)
        if at and (at is world.BARN if not s.old and s.game.newest else at is world.MARKET and s.stall().kind == 'barn'): return 'Horse Market'
        return world.near(pos)

    def keep(s, h):
        d = os.path.join(s.dir, str(h['n'])); os.makedirs(d, exist_ok=True); p = os.path.join(d, 'horse.json')
        with open(p + '.new', 'w', encoding='utf8') as f: json.dump(h, f)
        os.replace(p + '.new', p)

    def all(s):
        L = [int(x) for x in os.listdir(s.dir) if x.isdigit() and os.path.exists(os.path.join(s.dir, x, 'horse.json'))] if os.path.isdir(s.dir) else []
        return [s.load(n) for n in sorted(L)]

    def every(s):
        if not hasattr(s, '_every'): s._every = [r for r in s.game.releases() if r]
        return s._every

    def when(s, h):
        """the releases a placed horse is there in, as spans; None: all of them"""
        if h.get('market'): L = s.stall().shows(h); L = s.stall().open if L is None else L
        elif h.get('release'): return [[h['release']] * 2]
        else: L = [r for r in s.every() if r not in h['not']] if h.get('not') else None
        return world.spans(L, s.every())

    def list(s): return [dict(n=h['n'], name=h['name'], model=h['forms'][0]['model'], breed=h.get('breed_name', ''), price=h['price'], pos=h.get('pos'), release=h.get('release'), quest=h.get('quest'), away=h.get('not') or [], when=s.when(h), magic=len(h['forms']) > 1, waiting=s.waiting, sale=h.get('sale'), shared=bool(h.get('shared')), gen=str((s.cat.get(h['forms'][0]['model'].split('~')[0]) or {}).get('gen') or 3), place='Horse Market' if h.get('market') else s.near(h['pos']) if h.get('pos') and h['pos'][1] > -2000 else '', market=dict(h['market'], says=s.stall().says(h), shows=s.stall().shows(h)) if h.get('market') else None, new=(h.get('new') or {}).get('name'), own=(h.get('new') or {}).get('n', h['n']), more={k: v for k, v in (h.get('new') or {}).items() if k in ('desc', 'cold', 'pony')}) for h in s.all() if not h.get('gone')]

    def add(s, h, files):
        """a new horse. h: what was chosen; files: {name: bytes} the pictures (raw RGBA as "w h" in h) and the layouts"""
        with s.lock:
            s.free(); n = h['n'] = s.last() + 1; d = os.path.join(s.dir, str(n)); os.makedirs(d)
            try:
                for f in h['forms']:
                    if f['model'] not in s.cat: raise ValueError('This model is not in the library.')
                    for p in f['pics']:
                        for k in ('px', 'extra'):
                            if p.get(k): w, t = p[k + '_size']; s.fits(files[p[k]], w, t); name = '%s.png' % p[k]; Image.frombytes('RGBA', (w, t), files[p[k]]).save(os.path.join(d, name), compress_level=1); p[k] = name
                    if f.get('layout'):
                        with open(os.path.join(d, f['layout'] + '.bin'), 'wb') as x: x.write(zlib.compress(files[f['layout']], 1))
                w = h.get('new')
                if w and w.get('like'):        # one of the breeds made here before
                    h['new'] = s.made_breed(w['like'])
                h['pos'] = None; h['native'] = s.same(h); s.keep(h); s.write()
                with open(os.path.join(s.dir, 'last'), 'w') as x: x.write(str(n))
            except BaseException:
                shutil.rmtree(d, ignore_errors=True); raise
            return n

    # ---- changing one that is there already
    @staticmethod
    def breed_no(h): return (h.get('new') or {}).get('n', h['n'])

    def made_breed(s, k): o = next((x for x in s.all() if x.get('new') and s.breed_no(x) == k), None); return dict(o['new'], n=k) if o else None

    def details(s, n):
        """everything that was chosen for a placed horse"""
        h = s.load(n); k = s.breed_no(h); return dict(h, own=k, shared=sum(1 for x in s.all() if x.get('new') and not x.get('gone') and x['n'] != n and s.breed_no(x) == k) if h.get('new') else 0)

    def raw(s, n, name):
        """a picture (RGBA) or a layout of a placed horse"""
        F = s.load(n)['forms']; d = os.path.join(s.dir, str(n))
        if name in [f.get('layout') for f in F]:
            with open(os.path.join(d, name + '.bin'), 'rb') as x: return zlib.decompress(x.read())
        if name not in [p.get(k) for f in F for p in f['pics'] for k in ('px', 'extra')]: raise ValueError('This picture is not there any more.')
        with Image.open(os.path.join(d, name)) as im: return im.convert('RGBA').tobytes()

    def edit(s, n, h, files):
        """a placed horse gets another look or other details. It keeps its number, its place and its files in the game, so those that players bought change with it -> written now, or when the game is closed"""
        with s.lock:
            old = s.load(n); d = os.path.join(s.dir, str(n)); t, back = d + '.new', d + '.old'; O = old['forms']; F = h['forms']; [shutil.rmtree(x, ignore_errors=True) for x in (t, back)]
            if old.get('gone'): raise ValueError('This horse was deleted.')
            for f in F:
                if f['model'] not in s.cat: raise ValueError('This model is not in the library.')
                for p in f['pics']:
                    for k in ('px', 'extra'):
                        if p.get(k): s.fits(files[p[k]], *p[k + '_size'])
            outline = lambda L: [(f['model'], f.get('style'), f['parts'], [p['px_size'] for p in f['pics']]) for f in L]; bytes_ = lambda k: files[k] if k in files else None
            shape = json.loads(json.dumps(outline(F))) == outline(O) and all(a.get('layout') == b.get('layout') and (not a.get('layout') or bytes_(a['layout']) == s.raw(n, a['layout'])) for a, b in zip(F, O)); look = shape
            os.makedirs(t); keep = {}
            try:
                for f, o in zip(F, O if shape else [None] * len(F)):
                    for i, p in enumerate(f['pics']):
                        q = o['pics'][i] if o else {}
                        for k in ('px', 'extra'):
                            if not p.get(k): look = look and not q.get(k); continue
                            name = '%s.png' % p[k]; b = files[p[k]]
                            if q.get(k) == name and q.get(k + '_size') == list(p[k + '_size']) and s.raw(n, name) == b: shutil.copyfile(os.path.join(d, name), os.path.join(t, name))
                            else: look = False; Image.frombytes('RGBA', tuple(p[k + '_size']), b).save(os.path.join(t, name), compress_level=1)
                            p[k] = name
                        look = look and p.get('fx') == q.get('fx') and p.get('cut') == q.get('cut') and p.get('preset') == q.get('preset')
                    if f.get('layout'):
                        with open(os.path.join(t, f['layout'] + '.bin'), 'wb') as x: x.write(zlib.compress(files[f['layout']], 1))
                made = os.path.join(d, 'made')      # what stays as it is need not be made again
                if look and os.path.isdir(made): shutil.copytree(made, os.path.join(t, 'made'))
                elif shape and os.path.exists(os.path.join(made, SHAPE)): os.makedirs(os.path.join(t, 'made')); shutil.copyfile(os.path.join(made, SHAPE), os.path.join(t, 'made', SHAPE))
                w = h.get('new'); new = dict(old, **{k: h.get(k) for k in ('name', 'breed', 'new', 'price', 'release', 'quest', 'set', 'forms')}); others = [x for x in s.all() if x['n'] != n and x.get('new')]
                if w and w.get('like'): new['new'] = s.made_breed(w['like'])
                elif w:
                    if w.get('n') is None and any(s.breed_no(x) == n for x in others): w['n'] = 100000 + n      # its number is the name of a breed other horses still have
                    for x in others:           # a breed made here has one name and one text, whichever horse it was changed at
                        if s.breed_no(x) == s.breed_no(new) and dict(x['new'], n=0) != dict(w, n=0): keep[x['n']] = x['new']; s.keep(dict(x, new=dict(w, n=s.breed_no(new))))
                if new.get('market'): new['release'] = new['quest'] = None
                elif new.get('release') != old.get('release'): new['not'] = []
                b = next((x for x in s.game.breed_list() if x['id'] == new.get('breed')), None); new['breed_name'] = new['new']['name'] if new.get('new') else b['name'] if b else old.get('breed_name', ''); new['changed'] = True; new['wore'] = sorted({*(old.get('wore') or []), *(int(v) for k, v in ((old.get('native') or {}).get('items') or {}).items() if int(k) in (11, 12)), *(v for k, v in (old.get('wears') or {}).items() if k != 'manes' and v)})
                os.replace(d, back); os.replace(t, d)
                if old.get('native'): new['native'] = s.same(new)
                else: new['ours'] = True; new['native'] = None; new['as'] = SHAPE      # it never turns into one of the game's own: those that were bought have our coat
                if not new['native']: new['ours'] = True
                s.keep(new); done = s.soon()
            except BaseException:
                if os.path.isdir(back): shutil.rmtree(d, ignore_errors=True); os.replace(back, d)
                for i, x in keep.items(): s.keep(dict(s.load(i), new=x))
                shutil.rmtree(t, ignore_errors=True); raise
            shutil.rmtree(back, ignore_errors=True); return done

    # ---- after a quest
    def quests(s): s.say('Looking for the quests'); return quests.listed(s.game)

    def waits(s, h):
        """the quest this horse waits for, if this game has it"""
        q = (h.get('quest') or {}).get('id'); return q if q and quests.works(s.game) and q in quests.seen(s.game) else None

    # ---- the horse market
    def stall(s):
        if not hasattr(s, '_stall'): s._stall = market.Market(s.game)
        return s._stall

    def sold(s, but=None): return [h for h in s.all() if h.get('market') and not h.get('gone') and h['n'] != but]

    def markets(s, n=None): s.say('Looking at the horse market'); return dict(s.stall().info(s.sold(n)), now=servers.release(s.client))

    def sell(s, n, m):
        """a horse goes to the horse market. m: page, stand (of a horse of the game that makes room; none: a free one), when"""
        with s.lock:
            M = s.stall(); h = s.load(n); w = m.get('when') or {'kind': 'every'}; h['market'] = dict(page=int(m.get('page') or 1), stand=m.get('stand') or None, when=w); h['not'] = []; h['release'] = h['quest'] = None
            if not M.kind: raise ValueError('This version of the game has no horse market.')
            if M.shows(h) == []: raise ValueError('The horse market is not there in any of these releases.')
            h['pos'], h['turn'] = [0, market.AWAY, 0], [0, 0, 0, 1]
            L = s.sold(n) + [h]; M.share(L); M.tidy(L)
            for x in L: s.keep(x)
            return s.soon()

    def fits(s, d, w, t):
        if len(d) != w * t * 4: raise ValueError('A picture did not arrive in one piece. Please try again.')

    def remove(s, L, files, release=None):
        """placed horses leave the world, or only one release of the game. files: for good; what a player bought stays in the lists, nobody sees it for sale any more"""
        with s.lock:
            pid = running.pid(s.client)
            for n in L:
                h = s.load(n)
                if release and h.get('release') != release:
                    h['not'] = sorted({*(h.get('not') or []), release})
                    if not h.get('market') or s.stall().shows(h) != []: s.keep(h); continue
                h['pos'] = None; h['not'] = []; h.pop('market', None)
                if files: h['gone'] = True; h.pop('shared', None)
                s.keep(h)
                if pid and s.live() and h.get('actor'):
                    try: running.move(s.live(), pid, h['actor'], list(PARKED), [0, 0, 0, 1])
                    except Exception: pass
            L = s.sold(); s.stall().tidy(L) if L else None
            for h in L: s.keep(h)
            return s.soon()

    def erase(s, L, every=False):
        """placed horses go for good, with every file of theirs, also those that players bought. every: those that were deleted before too, but stayed because somebody has one -> how many players' horses went"""
        with s.lock:
            s.free(); H = [h for h in s.all() if h['n'] in L or every and h.get('gone')]; sales = [h['sale'] for h in H if h.get('sale')]
            s.shut(); servers.purge(s.client, sales, True); last = s.last(); away = []; root = os.path.join(s.client, FOLDER, 'erased'); shutil.rmtree(root, ignore_errors=True); os.makedirs(root); stalls = {x['n']: x['market'] for x in s.sold() if x not in H}
            try:
                for h in H: os.replace(os.path.join(s.dir, str(h['n'])), os.path.join(root, str(h['n']))); away.append(h['n'])
                R = s.sold(); s.stall().tidy(R) if R else None
                for h in R: s.keep(h)
                keep = s.all(); s.write(keep_folder=True); n = servers.purge(s.client, sales)
            except BaseException:
                for i in away: os.replace(os.path.join(root, str(i)), os.path.join(s.dir, str(i)))
                for i, m in stalls.items(): s.keep(dict(s.load(i), market=m))
                shutil.rmtree(root, ignore_errors=True); s.write(); raise
            shutil.rmtree(root, ignore_errors=True); w = s.state()
            if not keep and not w['gone'] and not w.get('not'): shutil.rmtree(os.path.join(s.client, FOLDER), ignore_errors=True)
            else:
                os.makedirs(s.dir, exist_ok=True)
                with open(os.path.join(s.dir, 'last'), 'w') as x: x.write(str(last))
            return n

    def kept(s): return sum(1 for h in s.all() if h.get('gone'))      # deleted, but somebody has bought one

    def everywhere(s, n):
        with s.lock: h = s.load(n); h['not'] = []; s.keep(h); return s.soon()

    def soon(s):                               # -> written, or only when the game is closed?
        try: s.write(); return True
        except PermissionError: s.later(); return False

    # ---- the game's own horses for sale
    def state(s):
        try:
            with open(os.path.join(s.client, FOLDER, 'world.json'), encoding='utf8') as f: return json.load(f)
        except (OSError, ValueError): return {'gone': [], 'files': {}, 'not': {}}

    def set_state(s, w):
        os.makedirs(os.path.join(s.client, FOLDER), exist_ok=True); p = os.path.join(s.client, FOLDER, 'world.json')
        with open(p + '.new', 'w', encoding='utf8') as f: json.dump(w, f)
        os.replace(p + '.new', p)

    def around(s):
        """-> the horses for sale that stand in the world, how many are deleted"""
        if not hasattr(s, '_world'): s.say('Looking for the horses in the world'); s._world = [x for x in world.listed(s.game, s.cat) if x['sale']]      # (a few leftovers of the game's makers sell nothing)
        w = s.state(); g = set(w['gone']); no = {i: x['r'] for i, x in (w.get('not') or {}).items()}; E = s.every(); stall = s.stall().open if any(x['place'] == 'Horse Market' for x in s._world) else None
        def when(x):
            L = x['when']; m = stall if x['place'] == 'Horse Market' else None; a = no.get(x['id'])
            return world.spans(L if m is None and not a else [r for r in (E if L is None else L) if (m is None or r in m) and r not in (a or ())], E)
        return dict(horses=[dict(x, when=when(x), away=no.get(x['id'], []), starter=x['sale'] in s.starters) for x in s._world if x['id'] not in g], gone=len(g | set(w.get('not') or {})))

    def clear(s, ids, files, release=None):
        with s.lock:
            s.around(); w = s.state(); by = {x['id']: x for x in s._world}; new = [i for i in ids if i in by and by[i]['sale'] not in s.starters]
            if not new: raise ValueError('This is the horse everybody starts with. The game needs it, so it cannot be deleted.')
            if release:
                names = {}
                for x in s._world: k = x['id'].split('|', 2)[2].lower(); names[k] = names.get(k, 0) + 1
                same = {x['id'] for x in s._world if x['sale'] in {by[i]['sale'] for i in new}} if not s.old and s.game.newest else set(new)      # there the whole entry in the list waits for its releases
                for i in same: q = w.setdefault('not', {}).setdefault(i, {'r': [], 'sale': by[i]['sale'], 'twin': names[i.split('|', 2)[2].lower()] > 1}); q['r'] = sorted({*q['r'], release})
                s.set_state(w); return s.soon()
            if files:                          # an entry in the list serves every place where this horse stands
                k = {by[i]['sale'] for i in new}; new += [x['id'] for x in s._world if x['sale'] in k and x['id'] not in set(new)]; w['files'].update({i: by[i]['sale'] for i in new if by[i]['sale']}); w.setdefault('exact', s.old and not w['gone'])
            w['gone'] = list(dict.fromkeys(w['gone'] + new)); s.set_state(w); return s.soon()

    def wipe(s, ids, every=False):
        """the game's own horses go completely: from the world, from its list of horses for sale, and from every player. every: also those in the list that stand nowhere; only the one everybody starts with stays -> how many players' horses went"""
        with s.lock:
            s.free(); s.shut(); s.around(); was = s.state(); by = {x['id']: x for x in s._world}; k = {by[i]['sale'] for i in ids if i in by}
            if every: k |= {x.id for x in s.game.sales if x.id} | {int(x) for x in was['files'].values()}
            k -= s.starters
            if not k: raise ValueError('This is the horse everybody starts with. The game needs it, so it cannot be deleted.')
            servers.purge(s.client, k, True); w = json.loads(json.dumps(was)); new = [x['id'] for x in s._world if x['sale'] in k]
            w['files'].update({i: by[i]['sale'] for i in new}); w['files'].update({'|%d|' % x: x for x in k - {by[i]['sale'] for i in new}}); w.setdefault('exact', s.old and not w['gone']); w['gone'] = list(dict.fromkeys(w['gone'] + new)); s.set_state(w)
            try: s.write(lose=k); return servers.purge(s.client, k)
            except BaseException: s.set_state(was); s.write(); raise

    def bring_back(s):
        with s.lock: s.set_state({'gone': [], 'files': {}, 'not': {}}); return s.soon()

    def dropped(s, w, bought): return set() if bought is None else {int(x) for x in w['files'].values()} - bought - s.starters

    @property
    def starters(s):
        """the sale number of the horse everybody starts with: the servers look it up for a horse that was never bought, so it always stays"""
        return {31} if not s.old and s.game.newest else {30}

    def owned(s):
        """the horses players own, or None when nobody can tell: a server that is still open writes down a new one only after some seconds"""
        return None if servers.open_still(s.client) else servers.bought(s.client)

    def lost(s):
        """sale numbers of horses made here that players own and the game does not have any more (their files were deleted, or the saved game comes from another copy). 2018 stays black for good when one is ridden"""
        first = 100 * (max(x.id for x in s.game.sales) // 100 + 1); have = {h.get('sale') for h in s.all()} | servers.known(s.client)
        return sorted(x for x in servers.bought(s.client) or () if first < x < first + 10000 and x not in have)

    def missing(s):
        L = s.lost()
        try: return servers.purge(s.client, L, True) if L else 0
        except ValueError: return 0            # (one of the saved games cannot be read)

    def mend(s):
        """takes them out of the saved games -> how many"""
        with s.lock:
            s.free(); s.shut(); L = s.lost(); return servers.purge(s.client, L) if L else 0

    def shut(s):
        if servers.open_still(s.client): raise ValueError('Something still works with your game: most likely the window of its server or its launcher. Close it first. It remembers the horses of the players and would bring the deleted ones back.')

    def undo(s):
        with s.lock:
            s.free(); s.out([], {}); shutil.rmtree(os.path.join(s.client, FOLDER), ignore_errors=True)

    def free(s):
        if running.pid(s.client): raise ValueError('The game is running. Please close it first, so that its files can be changed.')

    # ---- the pictures and the layout of one form
    def layout(s, n, f):
        """the corners of this model: (sources, uvs, corners)"""
        M = s.shape(f['model']); k = f.get('layout')
        if not k: return range(len(M.V)), [c for v in M.V for c in v[2]], M.I
        with open(os.path.join(s.dir, str(n), k + '.bin'), 'rb') as x: b = zlib.decompress(x.read())
        a, c = struct.unpack_from('<II', b); src, uv, I = array.array('I', b[8:8 + 4 * a]), array.array('f', b[8 + 4 * a:8 + 12 * a]), array.array('I', b[8 + 12 * a:8 + 12 * a + 4 * c]); 
        if len(I) != len(M.I) or any(M.V[src[I[c]]][0] != M.V[M.I[c]][0] for c in range(0, len(I), 7)): raise ValueError('The layout of this model does not fit. Please update the app.')
        return src, uv, I

    def shape(s, m):
        if not hasattr(s, '_shapes'): s._shapes = {}
        if m not in s._shapes: s._shapes = {m: mix.load(s.lib, s.cat[m])}
        return s._shapes[m]

    def dress(s, n, f, parts, lay):
        """-> layout of these parts with all their pictures side by side, [numbers of the pictures]"""
        src, uv, I = lay; m = s.cat[f['model']]; use = list(dict.fromkeys(f['parts'][i] for i in parts if f['parts'][i] >= 0))
        if not use: return None, []
        size = [f['pics'][i]['px_size'] for i in use]; high = max(h for _, h in size); wide = [w * high / h for w, h in size]; W = sum(wide); left = {i: (sum(wide[:k]) / W, wide[k] / W) for k, i in enumerate(use)}
        at, S, T, C = {}, [], [], []
        for i in parts:
            q = f['parts'][i]
            if q < 0: continue
            p = m['parts'][i]; x, w = left[q]
            for v in I[p['s']:p['s'] + p['c']]:
                if (v, q) not in at:
                    at[v, q] = len(S); S.append(src[v]); u = uv[v * 2]; T += [x + min(1, max(0, u)) * w if len(use) > 1 else u, uv[v * 2 + 1]]
                C.append(at[v, q])
        return (S, T, C), use

    def same(s, h):
        """the game's own horse for this one, see native.find"""
        h['as'] = SHAPE
        if h.get('ours'): return None
        o = native.find(s.game, s.cat, s.lib, h, lambda i, k, y: s.flat(h['n'], h['forms'][i], k, y)); return o if o and s.fitting(h, o) else None

    def fitting(s, h, o):
        """does the game's own horse wear the tack chosen for this one? Some have none of it in their own shape, and the reins of most hang down to the ground: then it gets our shape, which has both right"""
        things = s.game.stock()[0]; P = {k: things.get(int(i), ('', ''))[1] for k, i in ((h.get('set') or {}).get('gear') or {}).items() if k in SLOT and int(i or 0)}
        if any(p and not s.game.has_part(o['model'], p) for p in P.values()): return False
        return not P.get('bridle') or not models.Model(s.lib, s.cat[h['forms'][0]['model']]).loose()

    def parts(s, f, k, y=None): m = s.cat[f['model']]; return [i for i, p in enumerate(m['parts']) if p['k'] == k and (k == 'body' or m.get('all') or p.get('all') or p['y'] == y)]

    def flat(s, n, f, k, y):
        """the window gives both sides of a horse a place of their own in a wider picture -> how much wider it is than the game's, or None when the sides are not the same"""
        M = s.shape(f['model']); src, uv, I = s.layout(n, f); P = [i for i in s.parts(f, k, y) if f['parts'][i] >= 0]; q = f['parts'][P[0]]; T = [t for i in P for t in range(s.cat[f['model']]['parts'][i]['s'], sum(s.cat[f['model']]['parts'][i][x] for x in 'sc'), 3)]
        old = lambda v: M.V[src[v]][2]; C = {}
        for t in T:
            for v in I[t:t + 3]:
                a, b = old(v)[0], uv[v * 2]
                if b > .05 and a > .05: r = round(a / b * 64) / 64; C[r] = C.get(r, 0) + 1
        w = max(C, key=C.get) if C else 1
        if w < 1.01: return 1
        im = Image.open(os.path.join(s.dir, str(n), f['pics'][q]['px'])).convert('RGBA'); extra = f['pics'][q].get('extra'); L = [im] + ([Image.open(os.path.join(s.dir, str(n), extra)).convert('RGBA')] if extra else [])
        for im in L:
            z = min(1, 512 / im.height); im = im.resize((max(1, round(im.width * z)), max(1, round(im.height * z))), Image.BOX); px = im.load(); X, Y = im.size; at = lambda u, v: px[min(X - 1, int(u % 1 * X)), min(Y - 1, int(v % 1 * Y))]; all_ = bad = 0
            for t in T:
                V = I[t:t + 3]; N = [(uv[v * 2], uv[v * 2 + 1]) for v in V]; O = [((old(v)[0]) / w, old(v)[1]) for v in V]
                if max(abs(a[0] - b[0]) for a, b in zip(N, O)) < .002: continue
                k_ = min(8, 1 + int((abs((N[1][0] - N[0][0]) * (N[2][1] - N[0][1]) - (N[2][0] - N[0][0]) * (N[1][1] - N[0][1])) * X * Y / 8) ** .5))
                for a in range(k_):
                    for b in range(k_ - a):
                        g = ((a + 1 / 3) / k_, (b + 1 / 3) / k_); g = (*g, 1 - sum(g)); A, B = (at(sum(x * p[0] for x, p in zip(g, S)), sum(x * p[1] for x, p in zip(g, S))) for S in (N, O)); all_ += 1; bad += max(abs(x * A[3] - y_ * B[3]) for x, y_ in zip(A[:3], B[:3])) > 40 * 255 or abs(A[3] - B[3]) > 60
            if bad > max(30, .02 * all_): return None
        return w

    def picture(s, n, f, use, extra=False, cut=1):
        d = os.path.join(s.dir, str(n)); L = [Image.open(os.path.join(d, f['pics'][i]['extra' if extra else 'px'])).convert('RGBA') if not extra or f['pics'][i].get('extra') else None for i in use]
        if len(L) == 1: return L[0] if cut < 1.01 or not L[0] else L[0].crop((0, 0, round(L[0].width / cut), L[0].height))
        size = [f['pics'][i]['px_size'] for i in use]; high = max(h for _, h in size); wide = [round(w * high / h) for w, h in size]; o = Image.new('RGBA', (sum(wide), high), (0, 0, 0, 255) if extra else (0, 0, 0, 0)); x = 0
        for im, w in zip(L, wide):
            if im: o.paste(pictures.sized(im, (w, high)), (x, 0))
            x += w
        return o

    def coat(s, n, f, use, hair, lay=None, cut=None):
        """files of one picture and its material, made once"""
        d = os.path.join(s.dir, str(n), 'made', *(['own'] if cut else []))      # (for the game's own shape)
        def files(name):
            out = {}; os.makedirs(d, exist_ok=True); have = [x for x in os.listdir(d) if x.rsplit('.', 1)[0].lower() in (name.lower(), name.lower() + '_extra')]
            if not have:
                s.say('Making the textures'); im = s.picture(n, f, use, cut=cut or 1); fx = f['pics'][use[0]].get('fx') or {}; k = fx.get('k'); m = s.effect(k, fx) if k else None; big = 4096 if im.width > im.height * 1.2 or im.height > im.width * 1.2 else 2048; ex = None
                mode = int(pictures.clear(im)) if hair else 0
                if not hair and k not in ('galaxy', 'shiny'):      # (those read other things there)
                    L = s.cat[f['model']]['parts']; known = any(f['pics'][i].get('cut') for i in use) or any(L[i].get('cut') or L[i].get('a') for i, q in enumerate(f['parts']) if q in use and L[i]['k'] == 'body'); mode = int((known or not all(f['pics'][i].get('preset') for i in use)) and pictures.holes(im, pictures.covered(im, lay), known))      # (a library coat not known to be cut out is solid, whatever its picture says: the antlers of the flower stag)
                see = hair or bool(mode) or k == 'shiny'
                if k == 'galaxy' or k == 'glow' and not f['pics'][use[0]].get('extra'): see = True      # these read where they show from the picture's see-through part
                out[name + '.pte'] = pictures.pte(name, im, see, s.old, big)
                if m and len(m['pics']) > 1 and any(f['pics'][i].get('extra') for i in use): ex = name + '_Extra'; out[ex + '.pte'] = pictures.pte(ex, s.picture(n, f, use, True, cut or 1), True, s.old, big)
                if k and k not in pictures.SHARED and m and len(m['pics']) > 1 and not ex and k != 'metallic': m = None
                out[name + '.pmt'] = pictures.pmt_effect(name, m, hair, mode, ex, fx.get('c')) if m else pictures.pmt(name, hair, s.old, None, mode)
                for q, b in out.items():
                    with open(os.path.join(d, q), 'wb') as x: x.write(b)
                return out
            for q in have:
                with open(os.path.join(d, q), 'rb') as x: out[q] = x.read()
            return out
        return dict(files=files)

    def form(s, n, f):
        m = s.cat[f['model']]; lay = s.layout(n, f); L = m['parts']; P = lambda k, y=None: [i for i, p in enumerate(L) if p['k'] == k and (y is None or m.get('all') or p.get('all') or p['y'] == y)]
        body, use = s.dress(n, f, P('body'), lay); o = dict(model=f['model'], style=f.get('style'), body=s.coat(n, f, use, False, body), layout={'body': body, 'hairs': {}}, hairs={})
        hair, use = s.dress(n, f, P('hair', f.get('style')), lay)
        if hair: o['hair'] = s.coat(n, f, use, True); o['layout']['hair'] = hair
        first = use
        if hair and not m.get('all'):
            for y in dict.fromkeys(p['y'] for p in L if p['k'] == 'hair' and not p.get('all')):
                if y == f.get('style'): continue
                a, use = s.dress(n, f, P('hair', y), lay)
                if a: o['layout']['hairs'][y] = a
                if a and use != first: o['hairs'][y] = s.coat(n, f, use, True)
        return o

    def onto(s, n, h, own):
        """what the game's own horse gets of ours: coat and manes in the layout of the game"""
        o = {}
        def one(i, key, k, y):
            mat = own['mat'].get(key)
            if mat: return dict(material=mat, files=lambda name: {})
            f = h['forms'][i]; M = s.shape(f['model']); lay = range(len(M.V)), [c for v in M.V for c in v[2]], M.I; d, use = s.dress(n, f, s.parts(f, k, y), lay); return s.coat(n, f, use, k == 'hair', None if k == 'hair' else d, own['cut'].get(key) or 1)
        P = own['part']; f = h['forms'][0]
        if P.get('body'): o['body'] = one(0, 'body', 'body', None)
        if P.get('hair'): o['hair'] = one(0, 'hair', 'hair', f.get('style')); o['hairs'] = {y: one(0, 'style%d' % y, 'hair', y) for y in P.get('styles') or {} if 'style%d' % y in own['mat']}
        if len(h['forms']) > 1:
            f = h['forms'][1]; q = {k: one(1, k + '2', k, f.get('style')) for k in ('body', 'hair') if P.get(k + '2')}
            if q: o['magic'] = dict(q, model=f['model'], style=f.get('style'))
        return o

    def own(s, h):
        """the game's own horse this one is, if the game still has it"""
        q = h.get('native')
        if not q: return None
        q = json.loads(json.dumps(q), object_hook=horses.numbers); items, sales = s.game.stock(); return q if any(x['id'] == q['sale'] and x['model'] == q['model'] for x in sales) and all(v in items for v in q['items'].values()) else None

    def leftover(s, h, L):
        """until December 2026 the magic form of a horse stayed on for the next one that was made: a Quarter Horse with the coat and mane of the Nixie before it"""
        key = lambda f: (f['model'], [p.get('preset') for p in f['pics']]); F = h['forms']
        if len(F) < 2 or F[0]['model'] == F[1]['model'] or None in key(F[1])[1]: return
        if any(x['n'] < h['n'] and len(x['forms']) > 1 and x['forms'][0]['model'] == F[1]['model'] and key(x['forms'][1]) == key(F[1]) for x in L): del F[1:]

    # ---- writing the game files
    def write(s, keep_folder=False, lose=()):      # lose: sale numbers that every player is about to lose
        bought = s.owned(); bought = bought if bought is None else bought - set(lose); L = s.all(); w = s.state(); P = []; s.game.made = {}; away = [h for h in L if h.get('gone') and not h.get('shared') and bought is not None and h.get('sale') not in bought]; L = [h for h in L if h not in away]
        for h in L:
            n = h['n']
            if h.get('as') != SHAPE:
                s.leftover(h, L)
                if any(f['model'] in ('stag', 'cow4') for f in h['forms']): shutil.rmtree(os.path.join(s.dir, str(n), 'made'), ignore_errors=True)      # their coats were cut out by mistake until December 2026
            if h.get('as') != SHAPE: h['native'] = s.same(h)      # placed by an older version of the app
            own = s.own(h); main = dict(s.onto(n, h, own), model=h['forms'][0]['model'], style=h['forms'][0].get('style'), native=own) if own else s.form(n, h['forms'][0]); p = dict(main, n=n, price=h['price'], breed=h.get('breed'), new=h.get('new'), set=h.get('set') or {}, release=h.get('release'), quest=s.waits(h), gone=h.get('gone'), **{'not': h.get('not') or []}, pos=h.get('pos'), turn=h.get('turn') or [0, 0, 0, 1])
            if h.get('market') and not p['gone']:
                p['market'] = h; p['release'] = p['quest'] = None; p['not'] = []
            if p['breed'] is None and p['new'] is None: raise ValueError('Choose a breed for %s.' % h['name'])
            if len(h['forms']) > 1 and not own: q = s.form(n, h['forms'][1]); p['magic'] = {k: q[k] for k in ('model', 'style', 'layout', 'body') if k in q} | ({'hair': q['hair']} if q.get('hair') else {})
            if not p['pos'] and s.live() and not p['gone']: p['pos'] = list(PARKED)
            c = os.path.join(s.dir, str(n), 'made', SHAPE); tag = 'PlacedHorse%d' % n
            if os.path.exists(c):
                with open(c, 'rb') as f: a, = struct.unpack('<I', f.read(4)); j = json.loads(f.read(a)); s.game.made[tag] = {k: f.read(z) for k, z in j['files']}, j['part'], j['name']
            P.append(p)
        mark = json.dumps({'horses': [h['n'] for h in L]}).encode(); s.out(P, {'mark': mark}, w, s.dropped(w, bought))
        for h in away: shutil.rmtree(os.path.join(s.dir, str(h['n'])), ignore_errors=True)
        if not L and not w['gone'] and not w.get('not') and not keep_folder: shutil.rmtree(os.path.join(s.client, FOLDER), ignore_errors=True)      # the game is as it was
        for h, p in zip(L, P): h.update(breed_name=p['breed_name'], breed_id=p['breed_id'], sale=p['sale'], actor=p.get('actor'), wears={'body': p['items'].get(12), 'hair': p['items'].get(11), 'manes': [i for i, _ in p.get('mane_items', [])]}); s.keep(h)
        s.refit(L)

    def refit(s, L=None):                      # what players bought before a horse was changed
        L = [h for h in (s.all() if L is None else L) if h.get('changed') and h.get('wears') and h.get('sale')]
        if L: servers.refit(s.client, L)

    def out(s, P, k, w={}, sold_out=()):
        G = s.game; gone = set(w.get('gone') or []); w = dict(w, **{'not': {i: x for i, x in (w.get('not') or {}).items() if i not in gone}}); G.more, tags = world.events(G, w); H = [p['market'] for p in P if p.get('market')]; G.more = [*G.more, *(s.stall().marks(H) if H else [])]; s.say('Building the horse' if P else 'Taking the horses out'); real = G.model
        def model(lib, m, tag, *a):
            r = real(lib, m, tag, *a); c = os.path.join(s.dir, tag[11:], 'made', SHAPE)
            if tag not in G.made:
                os.makedirs(os.path.dirname(c), exist_ok=True); F = [(f, d) for f, d in r[0].items()]; j = json.dumps({'files': [[f, len(d)] for f, d in F], 'part': r[1], 'name': r[2]}).encode()
                with open(c + '.new', 'wb') as f: f.write(struct.pack('<I', len(j)) + j + b''.join(d for _, d in F))
                os.replace(c + '.new', c)
            return r
        G.model = model
        try: files = G.build(P, k.get('mark', b'{}'), s.lib, s.cat)
        finally: del G.model; G.more = ()
        if H: files = s.stall().write(files, H)
        if gone or w['not']: files = world.strip(G, files or {MARK: k.get('mark', b'{}')}, gone, sold_out, {i: n for i, (_, n) in (w.get('paths') or {}).items() if n}, tags, w)
        s.say('Writing the game files')
        if s.old: G.packs.write(files, k.get('mark'))
        else: files = G.packs.write(files); horses.table.update(G.table, files, G.packs.at)
        servers.update(s.client, P, sold_out)

    def repair(s):
        """horses put in by an older version of the app are built anew: some of them stopped the game when they were bought -> how many"""
        torn = not s.old and s.game.packs.torn and os.path.exists(s.game.table + horses.table.KEEP)      # only ours: the game's list was changed by us
        L = [h for h in s.all() if h.get('as') != SHAPE or not s.own(h) and not os.path.exists(os.path.join(s.dir, str(h['n']), 'made', SHAPE))]
        if not s.waiting and not running.pid(s.client): s.refit()      # (a server that was still open then has written its own again)
        w = s.state(); back = [i for i, x in w['files'].items() if int(x) in s.starters]      # (could be deleted until version 1.12)
        if back and not s.waiting: w['gone'] = [i for i in w['gone'] if i not in back]; w['files'] = {i: x for i, x in w['files'].items() if i not in back}; s.set_state(w)
        own = s.owned() if any(h.get('gone') and not h.get('shared') for h in s.all()) else None; late = own is not None and any(h.get('gone') and not h.get('shared') and h.get('sale') not in own for h in s.all())      # deleted while the server was open, and nobody has one
        cut = s.old and w['files'] and not w.get('exact')      # up to version 1.13 deleting the last horse of the game's list took much more out of it when others were placed, and the game closed while it was loading
        if not L and not torn and not back and not late and not cut or s.waiting: return 0
        if running.pid(s.client): s.later(); return 0
        s.say('Repairing the horses you placed')
        with s.lock:
            try: s.write()
            except PermissionError: return 0
            if cut: s.set_state(dict(s.state(), exact=True))
        return len(L) or int(bool(torn or cut))

    # ---- where the player stands
    def put(s, n, pos=None, turn=None):
        """places a horse where the player is -> how it went"""
        with s.lock:
            h = s.load(n); pid = running.pid(s.client); now = None
            if pid and s.live():
                try: now = running.where(s.live(), pid)
                except Exception: now = None
            if pos is None:
                w = now or servers.where(s.client)
                if not w: raise ValueError('The place where you are standing was not found. Log into the game, walk to the place and wait a few seconds, then try again.')
                pos, turn = w[0], w[1]
            if not h.get('pos') or h.pop('market', None): h['not'] = []      # placed anew: in every release again
            h['pos'] = [round(float(x), 3) for x in pos]; y = turn or [0, 0, 0, 1]; k = (y[1] ** 2 + y[3] ** 2) ** .5 or 1; h['turn'] = [0, y[1] / k, 0, y[3] / k]; s.keep(h); shown = False
            if now and h.get('actor') and not h.get('quest') and h.get('release') in (None, servers.release(s.client)):
                try: shown = running.move(s.live(), pid, h['actor'], h['pos'], h['turn'])
                except Exception: shown = False
            try: s.write(); done = True
            except PermissionError: done = False; s.later()
            return dict(shown=shown, written=done, running=bool(pid), pos=h['pos'])

    def later(s):
        """the game holds its files while it runs: write them as soon as it is closed"""
        if s.waiting: return
        s.waiting = True
        def work():
            while running.pid(s.client): time.sleep(1)
            for _ in range(20):
                try:
                    with s.lock: s.write()
                    break
                except PermissionError: time.sleep(1)
                except Exception as e: s.say(str(e)); break
            s.waiting = False
        threading.Thread(target=work, daemon=False).start()
