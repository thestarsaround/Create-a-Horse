# The games before 2018: every file lies by itself in the Data folder, and the lists are .pxo files: u32 kind, u32 number of
# objects, then the objects one after another: u32 parent, u32 class, u32 id, name, and the class's fields at fixed places.
#   2014-2015  Manager.pxo          a horse for sale carries the name of its breed and its model itself
#   2016       Manager.pxo          breeds are objects of their own
#   2017       HorseManager.pxo, PlayerItemManager.pxo      as 2016, and horses with a magic form
# New objects go to the end of a file (the parents are given by number, so nothing else has to change).
import json, os, re, shutil, struct, zlib, time
import fit, models, pictures, quests, servers, spacekey, table, texts
from horses import numbers, B_KEY, ITEM, PONY, SALE, SCENE_OF, SHOWN, STATS, WHOLE, EVENT, PLAN, Game, base, seek
from packs import MARK, loose
from scene import Scene

BREED, SIZE = 192, 0x0687B785; U = struct.unpack_from
FIELDS = 'saddle blanket bridle shoes head tail legs bag1 bag2 bag bag3 level mood needs faction reputation strength discipline speed endurance agility'.split()
WORDS = re.compile(r'word(_..)?\.pxw')
OURS = 'PlaceAHorse'                           # folder in the game's folder: what is placed, and the game's own files as they were


DEEP = 1000.0
# 2016 reads the second of a breed's four clips for getting on AND off on the right side (its own horses name none, so nobody noticed): there only the left side can have the clips for small horses
CLIPS = set(models.CLIMB) | {'HorseMount', 'HorseMountRight', 'HorseDismount', 'HorseDismountRight'}      # the rider's clips stand behind a pony's sale (2014, 2015) or breed: with the numbers before them they look like an object of their own


def text(d, i):                                # -> text or None, end, how it is hidden
    if i + 4 > len(d): return None, i, 0
    n, z, k = U('<HBB', d, i)
    if z or n > 400 or i + 4 + n > len(d): return None, i, 0
    s = bytes((c + k) & 255 for c in d[i + 4:i + 4 + n]); return (s.decode('latin-1') if all(31 < c < 127 for c in s) else None), i + 4 + n, k


def put(s, k=7): b = s.encode('latin-1', 'replace'); k = k if b else 0; return struct.pack('<HBB', len(b), 0, k) + bytes((c - k) & 255 for c in b)


def objects(d, want=None):                     # [(start, parent, class, id, name, start of the fields)], end of each is the next one's start
    n = U('<I', d, 4)[0]; out = []; i = 8
    while i < len(d) - 15:
        p, c, k = U('<III', d, i)
        if (p == 0xFFFFFFFF or p < n) and 0 < c < 0x400 and k < 1000000:
            s, e, _ = text(d, i + 12)
            if s and s not in CLIPS: out.append((i, p, c, k, s, e)); i = e; continue
        i += 1
    return out


class Files:
    """the loose files of one game"""
    def __init__(s, client):
        s.client = client; s.data = os.path.join(client, 'Data'); s.keep = os.path.join(client, OURS); s.files = {}; s.own = None; s.mine = {}
        for f in os.scandir(s.data):
            if f.is_file(): s.files[f.name.lower()] = f.name
        x = os.path.join(s.data, 'Text'); s.deep = {f.name.lower() for f in os.scandir(x) if f.is_file()} if os.path.isdir(x) else set()      # the texts of 2017 lie in a folder of their own
        s.files.update({f.name.lower(): f.name for f in os.scandir(x) if f.is_file()} if s.deep else {})
        p = os.path.join(s.keep, MARK)
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f: s.mine = json.load(f)
            s.own = 1
        s.had = {f.lower(): f for f in os.listdir(os.path.join(s.keep, 'original'))} if os.path.isdir(os.path.join(s.keep, 'original')) else {}
        for f in s.mine.get('files', []):
            if f.lower() not in s.had: s.files.pop(f.lower(), None)

    def at(s, f): return os.path.join(s.data, *(['Text'] if f.lower() in s.deep else []), f)
    def has(s, f): return f.lower() in s.files
    def sized(s, end): return sorted((f for f in s.files if f.endswith(end)), key=lambda f: -os.path.getsize(s.at(s.files[f])))

    def read(s, f, mine=False):                # always as the game came, unless mine
        if mine and f == MARK: return json.dumps(s.mine.get('placed', {})).encode()
        p = os.path.join(s.keep, 'original', s.had[f.lower()]) if f.lower() in s.had else s.at(s.files[f.lower()])
        with open(p, 'rb') as h: return h.read()

    def write(s, files, mark=None):            # our files are exactly these; none: everything as it was
        loose([s.at(f) for f in {*s.mine.get('files', []), *files} if f != MARK] + [os.path.join(s.client, f) for f in ('Data.cch', 'Data.ccx', 'Data.update')])
        space = any(k.lower().endswith('.pxo') and any(JUMP in t for *_, t, _ in hidden_in(d, TRICK)) for k, d in files.items() if len(d) < 1 << 24)
        if not space: spacekey.put(s.client, False)      # (first: with the program changed and the script gone, a standing horse would say that it cannot jump)
        o = os.path.join(s.keep, 'original'); files = {k: v for k, v in files.items() if k != MARK}; low = {k.lower() for k in files}
        for f in s.mine.get('files', []):
            p = s.at(f)
            if f.lower() in low: continue
            if f.lower() in s.had: shutil.copy2(os.path.join(o, s.had[f.lower()]), p)
            elif os.path.exists(p): os.remove(p)
        os.makedirs(o, exist_ok=True)
        for f in files:                        # the game's own first, and the note of what we do, so that nothing can get lost on the way
            if f.lower() in s.files and f.lower() not in s.had: n = s.files[f.lower()]; shutil.copy2(s.at(n), os.path.join(o, n)); s.had[f.lower()] = n
        s.mine = {'files': sorted(set(s.mine.get('files', [])) | set(files)), 'placed': json.loads(mark or b'{}')}; s._note()
        for f, d in files.items():
            p = s.at(f)
            with open(p + '.new', 'wb') as h: h.write(d)
            os.replace(p + '.new', p)
        s.mine['files'] = sorted(files); s._note(); s._lists(files)
        if not files: shutil.rmtree(s.keep); s.mine, s.had, s.own = {}, {}, None
        else: s.own = 1
        if space: spacekey.put(s.client, True)

    def _note(s):
        with open(os.path.join(s.keep, MARK) + '.new', 'w', encoding='utf-8') as h: json.dump(s.mine, h)
        os.replace(os.path.join(s.keep, MARK) + '.new', os.path.join(s.keep, MARK))

    def _lists(s, files):                      # Data.cch, the launcher's list: u32 kind, u32 files, then name, u64 time, u32 patch, u32 size, u32 0, u32 packed size
        for p in (os.path.join(s.client, 'Data.cch'),):
            if not os.path.exists(p): continue
            if not files:
                if os.path.exists(p + table.KEEP): os.replace(p + table.KEEP, p)
                continue
            if not os.path.exists(p + table.KEEP): shutil.copy2(p, p + table.KEEP)
            with open(p + table.KEEP, 'rb') as h: d = h.read()
            n = U('<I', d, 4)[0]; o = 8; R = {}
            for _ in range(n): L = U('<I', d, o)[0] & 0xFFFFFF; R[d[o + 4:o + 4 + L].lower()] = d[o:o + 4 + L], d[o + 4 + L:o + 28 + L]; o += 28 + L
            for f, b in files.items():
                a = f.encode('latin-1'); t = int(os.stat(s.at(f)).st_mtime * 10 ** 7) + 116444736000000000
                R[a.lower()] = R.get(a.lower(), (struct.pack('<I', len(a)) + a,))[0], struct.pack('<QIIII', t, 0, len(b), 0, len(b))
            with open(p + '.new', 'wb') as h: h.write(d[:4] + struct.pack('<I', len(R)) + b''.join(a + b for a, b in R.values()) + d[o:])
            os.replace(p + '.new', p)
        for p in (os.path.join(s.client, 'Data.ccx'), os.path.join(s.client, 'Data.update')):      # 2017 has the newer list as well, twice
            if not os.path.exists(p): continue
            if not files:
                if os.path.exists(p + table.KEEP): os.replace(p + table.KEEP, p)
                continue
            if not os.path.exists(p + table.KEEP): shutil.copy2(p, p + table.KEEP)
            with open(p + table.KEEP, 'rb') as h: d = h.read()
            k, n = U('<II', d); o = 8; R = {}
            if k != 260: continue
            for _ in range(n): L = U('<I', d, o)[0]; R[d[o + 4:o + 4 + L].lower()] = d[o:o + 4 + L], d[o + 4 + L:o + 36 + L]; o += 36 + L
            if o != len(d): continue
            for f, b in files.items():
                a = f.encode('latin-1'); t = int(os.stat(s.at(f)).st_mtime * 10 ** 7) + 116444736000000000; c = zlib.crc32(b)
                R[a.lower()] = R.get(a.lower(), (struct.pack('<I', len(a)) + a,))[0], struct.pack('<QIIIQI', t, c, c, 0, len(b), len(b))
            with open(p + '.new', 'wb') as h: h.write(struct.pack('<II', k, len(R)) + b''.join(a + b for _, (a, b) in sorted(R.items())))
            os.replace(p + '.new', p)


DOES = 'DoesTrick'
NOJUMP = 'OnHorseJumpWhileJumpDisabled'
JUMP, TRICK = 'global/HorseJumpFailWindow.Start();', 'global/Horse.HorsePlayAnimation("SpecialMove");'


def hidden_in(d, w):                           # where a text begins that has these words in it: [(start, end, text, how it is hidden)]
    out = {}
    for k in range(16):
        e = bytes((c - k) & 255 for c in w.encode()); i = -1
        while (i := d.find(e, i + 1)) >= 0:
            a = i - 3; low = max(0, i - 20000)
            while (a := d.rfind(bytes((0, k)), low + 3, a + 3) - 2) > low:      # (its length, 0 and how it is hidden stand before a text)
                n = U('<H', d, a)[0]
                if i + len(e) <= a + 4 + n:
                    t = bytes((c + k) & 255 for c in d[a + 4:a + 4 + n])
                    if all(c in (9, 10, 13) or c > 31 for c in t): out[a] = a, a + 4 + n, t.decode('latin-1'), k; break
    return [out[a] for a in sorted(out)]


def rewrite(d, w, change):
    o = b''; at = 0
    for a, e, t, k in hidden_in(d, w):
        b = change(t).encode('latin-1')
        if len(b) < 65536: o += d[at:a] + struct.pack('<HBB', len(b), 0, k) + bytes((c - k) & 255 for c in b); at = e
    return o + d[at:]


class Sale:                                    # a horse for sale: its fields as a list
    def __init__(s, d, o, end, year, two):     # two: is there a place for the coat and mane of a second, magic form?
        s.head = d[o[0]:o[0] + 8]; s.id, s.name = o[3], o[4]; i = o[5]; s.first = d[i:i + 20]; i += 20; s.year = year; s.key = text(d, o[0] + 12)[2]
        if year < 2016: s.breed, i, s.k1 = text(d, i); s.price, = U('<I', d, i); s.model, i, s.k2 = text(d, i + 4)
        else: s.breed, s.price = U('<II', d, i); i += 8
        L = ('body', 'magic body', 'hair', 'magic hair') if two else ('body', 'hair'); s.v = dict(zip(L, U('<%dI' % len(L), d, i))); i += 4 * len(L)
        for k in FIELDS: s.v[k] = U('<f' if k in STATS and k not in WHOLE else '<I', d, i)[0]; i += 4
        s.tag, = U('<I', d, i); s.event, i, _ = text(d, i + 4); s.rest = d[i:end]

    @property
    def sane(s): return s.event is not None and all(c == '_' or c.isalnum() or c in ' -.' for c in s.event) and all(s.v[k] == 0 or .01 <= abs(s.v[k]) <= 100000 for k in STATS if k not in WHOLE)

    def bytes(s):
        o = s.head + struct.pack('<I', s.id) + put(s.name, s.key) + s.first
        if s.year < 2016: o += put(s.breed, s.k1) + struct.pack('<I', s.price) + put(s.model, s.k2)
        else: o += struct.pack('<II', s.breed, s.price)
        return o + b''.join(struct.pack('<f' if isinstance(v, float) else '<I', v) for v in s.v.values()) + struct.pack('<I', s.tag) + put(s.event or '') + s.rest


class Item:
    def __init__(s, d, o, end): s.d, s.id, s.name = d[o[0]:end], o[3], o[4]; s.T = strings(s.d, 12)

    @property
    def part(s): return s.T[-1][2] if len(s.T) > 2 else ''

    def make(s, number, name, material, part, title=None):
        out = s.d[:8] + struct.pack('<I', number); at = 12; L = s.T
        for j, (a, e, t, k) in enumerate(L):
            new = name if j == 0 else material if j == len(L) - 2 else part if j == len(L) - 1 else t; out += s.d[at:a] + put(new, k); at = e
        return out + s.d[at:]


def strings(d, i):
    out = []
    while i < len(d) - 4:
        t, e, k = text(d, i)
        if t and len(t) > 2: out.append((i, e, t, k)); i = e
        else: i += 4 if (i - (out[-1][1] if out else 12)) % 4 == 0 else 1
    return out


class Thing:                                   # what Game.model asks an item for
    cls = ITEM
    def __init__(s, part): s.part = part
    def val(s, h, d=None): return s.part


class OldGame(Game):
    def __init__(s, client):
        s.client = client; s.packs = Files(client); P = s.packs
        some = lambda c: lambda d: sum(o[2] == c for o in objects(d)) // 21 if d.count(struct.pack('<I', c)) > 20 else 0      # by the usual name, or by what is in it when the files have other names
        s.lists = {k: seek(P, L, '.pxo', test) for k, L, test in (('horses', ('horsemanager.pxo', 'manager.pxo'), some(SALE)), ('items', ('playeritemmanager.pxo', 'manager.pxo'), some(ITEM)), ('world', ('globalspaceobjects.pxo',), lambda d: any(o[4] == 'StableHorsePosition1' for o in objects(d))))}
        s.table = None; s.read_again()

    def read_again(s):
        P = s.packs; s.raw = {f: P.read(f) for f in set(s.lists.values())}; s.obj = {f: objects(d) for f, d in s.raw.items()}; ends = {f: [o[0] for o in L[1:]] + [len(s.raw[f])] for f, L in s.obj.items()}
        h, it = s.lists['horses'], s.lists['items']; d = s.raw[h]; pick = lambda f, c: [(o, e) for o, e in zip(s.obj[f], ends[f]) if o[2] == c]
        B = pick(h, BREED); B = B if len(B) > 20 else []; s.year = 2017 if B and h != it else 2016 if B else 2014; s.climbs = 'left' if s.year == 2016 else s.year > 2015; s.upper = False
        def sales(two):
            out = []
            for o, e in pick(h, SALE):
                try: out.append(Sale(d, o, e, s.year, two))
                except (struct.error, TypeError): pass
            return out
        # magic horses came in 2017, but somebody may have built them into an older game: its list of horses says so itself
        s.magic = max((s.year > 2016, s.year < 2017), key=lambda two: sum(x.sane for x in sales(two))); s.sales = sales(s.magic)
        top = max(set(U('<I', x.head)[0] for x in s.sales), key=lambda p: sum(U('<I', x.head)[0] == p for x in s.sales)); s.sales = [x for x in s.sales if U('<I', x.head)[0] == top and (x.breed or 0) and x.v['body']]
        s.breeds = []
        for o, e in B:
            T = strings(d[o[0]:e], 12)
            if len(T) > 2: s.breeds.append(dict(id=o[3], name=o[4], size=U('<I', d, o[5] + 20)[0], key=T[1][2], model=T[2][2], cold=U('<I', d, o[0] + T[2][1])[0], d=d[o[0]:e], T=T))
        if not B:
            for x in s.sales:
                if x.model and not any(b['id'] == x.breed for b in s.breeds): s.breeds.append(dict(id=x.breed, name=x.breed, key=x.breed, model=x.model, size=1))
        d = s.raw[it]; s.things = {o[3]: Item(d, o, e) for o, e in pick(it, ITEM) if o[3]}; s.words = texts.get(P.read('translationen.text'), lambda k: k.lower().endswith((b'_breed', b'_name', b'_desc'))) if P.has('translationen.text') else words(P.read(next(f for f in ('word_en.pxw', 'word.pxw', *P.sized('.pxw')) if P.has(f)))); s.low = {k.lower(): v for k, v in s.words.items()}
        s.cold = s.year > 2015; s.second = False; s.parts = {x.part for x in s.things.values() if x.part}

    def stock(s):
        B = {b['id']: b['model'] for b in s.breeds}; I = {k: (x.T[-2][2] if len(x.T) > 2 else '', x.part) for k, x in s.things.items()}
        return I, [dict(id=x.id, breed=x.breed, model=(x.model if s.year < 2016 else '') or B.get(x.breed, ''), tag=bool(x.tag), items={12: x.v['body'], 11: x.v['hair'], 112: x.v.get('magic body'), 111: x.v.get('magic hair')}) for x in s.sales]

    def mesh_of(s, model): return next(t for _, _, t, _ in strings(s.packs.read(base(model) + '.pxo')[:3000], 0) if s.packs.has(t + '.pme'))

    def parts_known(s): return s.parts
    def limits(s): return 90, 44                # (with 47 the last one is lost: a tongue hung down to the ground)

    def knows(s):                              # from 2017 a breed has a trick, from 2016 a gait of its own; before, the trick plays with an emote (tricks)
        return {'trick': None if s.year > 2016 else {'SpecialMove'}, 'gait': ('Tolt',) if s.year > 2015 else ()}

    def bends(s): return False

    def title(s, b): k = b['key'].lower(); return s.low.get(k + '_breed') or s.low.get(k + '_name') or b['name']

    def breed_list(s):
        out = []
        for b in s.breeds:
            mine = [x for x in s.sales if x.breed == b['id']]; P = sorted({x.price for x in mine if 0 < x.price < 10000})
            out.append(dict(id=b['id'], key=b['key'], name=s.title(b), file=b['name'], model=base(b['model']), pony=b['size'] == PONY and s.year > 2015, cold=bool(b.get('cold')), desc=s.low.get(b['key'].lower() + '_desc', ''), prices=P,
                            usual=max(P, key=lambda p: sum(x.price == p for x in mine)) if P else 0, magic=any(x.v.get('magic body') for x in mine), horses=len(mine)))
        return out

    def climbing(s, k):                        # does the rider use the clips for small horses on this breed of the game?
        b = next((b for b in s.breeds if b['id'] == k), None); i = b['T'][2][1] + 4 if b and 'T' in b else 0
        return bool(i and U('<I', b['d'], i)[0] == 4 and U('<H', b['d'], i + 4)[0] > 1)

    def donor(s, m, today=True):
        S = Scene(open(os.path.join(s.lib, 'old', 'gh3.scene'), 'rb').read()); return 'gh3', S, S.objs[0].val(fit.MESH, ''), False

    # ---- building: as Game.build
    def build(s, placed, mark, lib=None, cat=None):
        if not placed and not s.more: return {}
        s.lib = lib; P = s.packs; files = {MARK: mark}; new = {f: [] for f in s.raw}; H, I, W = (s.lists[k] for k in ('horses', 'items', 'world')); say = {}
        up = lambda L: 100 * (max(L) // 100 + 1); ns, ni = up(x.id for x in s.sales), up(s.things); nb = up(b['id'] for b in s.breeds) if s.year > 2015 else 0; made = s.sample()
        parent = lambda raw: U('<I', raw)[0]
        for p in placed:
            n = p['n']; tag = 'PlacedHorse%d' % n; m = cat[p['model']]; magic = p.get('magic') if s.magic else None; s2 = None; look = {}
            if magic and magic.get('model'): s2 = cat[magic['model']], magic.get('layout'), magic.get('style')
            own = p.get('native'); F, part, model = ({}, json.loads(json.dumps(own.get('part') or {}), object_hook=numbers), re.sub(r'\.\w+$', '', own['model'])) if own else s.model(lib, m, tag, p.get('layout'), p.get('style'), s2); p['model_files'] = {}
            for f, d in F.items():
                if f.endswith('.scene'): f, d = model + '.pxo', to_pxo(Scene(d), s.shape_of(m), s.year < 2017 and 'trick' in fit.special(m, s.knows()))
                p['model_files'][f.rsplit('\\', 1)[-1]] = d
            native = base(own['model']) if own else 'fo_ghorse%s_keypose' % (re.match(r'gh(?:orse)?(\d+)', m['id']) or ('', '0'))[1]; b = next((x for x in s.breeds if x['id'] == p.get('breed')), None)
            same = [x for x in s.breeds if base(x['model']) == native] or s.breeds[1:2]; t = min(s.sales, key=lambda x: (bool(x.event), bool(x.v.get('magic body')), x.breed != (b or same[0])['id'], bool(x.tag), x.id)); t = next((x for x in s.sales if own and x.id == own['sale']), t); p['like_sale'] = t.id
            key = b['key'] if b else 'PlacedBreed%d' % p['new'].get('n', n)
            if not b:
                w = p['new']
                for e, x in ('_Name', w['name']), ('_Breed', w['name']), ('_Desc', w.get('desc', '')): say[key + e] = x
            if own and b and base(b['model']) == native and not s.refuses(p, part): breed = b['id']
            elif s.year > 2015:
                q = b or same[0]; T = q['T']; r = bytearray(q['d']); size = (PONY if p['new'].get('pony') else 1) if not b else q['size']; a = T[0][1] + 20; r[a:a + 4] = struct.pack('<I', size); r = bytes(r); breed = nb + n; a = T[2][1] + 4      # behind it: the rider's clips for getting on and off
                if not own and U('<I', r, a)[0] == 4:
                    e = a + 4
                    for _ in range(4): e += 4 + U('<H', r, e)[0]
                    r = r[:a + 4] + b''.join(put(x if models.Model(lib, m).small() and not (s.year == 2016 and 'Right' in x) else '') for x in models.CLIMB) + r[e:]
                r = s.does(r, a, fit.special(m, s.knows()))
                new[H].append(r[:8] + struct.pack('<I', breed) + put('PlacedBreed%d' % n, T[0][3]) + r[T[0][1]:T[1][0]] + put(key, T[1][3]) + r[T[1][1]:T[2][0]] + put(model + '.pxo', T[2][3]) + (r[T[2][1]:] if b else struct.pack('<I', 1 if p['new'].get('cold') else 0) + r[T[2][1] + 4:]))
            else: breed = key
            if own: look = {k: (i, s.things[i].d) for k, i in own['items'].items() if i in s.things}
            for num, (slot, what, q) in enumerate(((12, 'body', p), (11, 'hair', p), (112, 'body', magic), (111, 'hair', magic))):
                pn = part.get(what + ('2' if slot > 100 and s2 else ''))
                if not q or not q.get(what) or not pn: continue
                name = '%s_%s%s' % (tag, 'Magic' if slot > 100 else '', what.title()); like = s.things.get(t.v[what]) or next(s.things[x.v[what]] for x in s.sales if x.v[what] in s.things)
                look[slot] = ni + 32 * n + num, like.make(ni + 32 * n + num, name, q[what].get('material') or name, pn); new[I].append(look[slot][1]); files.update(q[what]['files'](name))
                if slot == 11:
                    for j, (y, n_) in enumerate(sorted((part.get('styles') or {}).items())):
                        own = (p.get('hairs') or {}).get(y); name = '%s_Hair_%02d' % (tag, j + 1); k = ni + 32 * n + 4 + j; mat = (own.get('material') or name) if own else p['hair'].get('material') or '%s_Hair' % tag; new[I].append(like.make(k, name, mat, n_)); p.setdefault('mane_items', []).append((k, name))
                        if own: files.update(own['files'](name))
            r = Sale.__new__(Sale); r.__dict__.update(t.__dict__); r.v = dict(t.v); r.id = p['sale'] = ns + n; r.name = tag; r.breed = breed; r.price = int(p['price']); r.model = model + '.pxo'; r.tag, r.event = 0, ''; v = p.get('set') or {}
            for slot, k in (12, 'body'), (11, 'hair'), (112, 'magic body'), (111, 'magic hair'):
                if k in r.v: r.v[k] = look[slot][0] if slot in look else 0
            for k in STATS:
                if v.get(k) is not None: r.v[k] = int(v[k]) if k in WHOLE else float(v[k])
            for k, i in (v.get('gear') or {}).items():
                if k in r.v: r.v[k] = int(i or 0) or (436 if k == 'shoes' else 0)
            new[H].append(r.bytes()); p['breed_id'] = breed; p['breed_name'] = s.title(b) if b else p['new']['name']; p['items'] = {k: x[0] for k, x in look.items()}; p['refuse'] = s.refuses(p, part); p['shoes'] = r.v['shoes']; models.wear(p['model_files'], part, files, tag); files.update(p['model_files'])
            if p.get('gone') or not p.get('pos'): continue
            G, first = made; at = U('<I', s.raw[W], 4)[0] + len(new[W]); num = {}; box = ''
            gear = {'Saddle': 'saddle', 'Blanket': 'blanket', 'Reins': 'bridle', 'Leggings': 'legs', 'SaddleBagRight': 'bag'}; names = [o[4] for o, _ in G]
            for j, (o, raw) in enumerate(G):
                num[first + j] = at + j; q = raw[:4]; body = raw[o[5] - o[0]:]; up_ = names[o[1] - first] if o[1] >= first and o[1] != 0xFFFFFFFF else ''; name = o[4]
                if not j:
                    k = next(k for k in range(540, 720, 4) if U('<I', body, k)[0] == 57); body = bytearray(body); body[12:24] = struct.pack('<3f', p['pos'][0], p['pos'][1] - (DEEP if p.get('release') or p.get('quest') else 0), p['pos'][2]); body[24:36] = struct.pack('<3f', 1, 1, 1); body[36:52] = struct.pack('<4f', *p['turn']); body[k + 8:k + 12] = struct.pack('<I', p['sale']); body = bytes(body); name = tag
                if o[2] == ITEM and up_ in ('Body', 'Hair') and (12 if up_ == 'Body' else 11) in look: raw = look[12 if up_ == 'Body' else 11][1]; new[W].append(struct.pack('<I', num[o[1]]) + raw[4:]); continue
                if o[2] == SCENE_OF:
                    a, e, x, k = strings(body, 0)[0]; body = body[:a] + put(model + '.pxo', k) + body[e:]
                new[W].append(struct.pack('<I', num.get(o[1], 0xFFFFFFFF)) + raw[4:12] + put(name, raw[15]) + body)
            for j, (o, _) in enumerate(G):
                i = ((v.get('gear') or {}).get(gear.get(o[4])) or 0) if o[2] == 1 else 0
                if i in s.things: new[W].append(struct.pack('<I', at + j) + s.things[i].d[4:])
            p['actor'] = 'GlobalSpaceObjects/' + tag
        ids = [nb + p['n'] for p in placed if p.get('magic') or p.get('native') and 112 in p['items'] and p['breed_id'] == nb + p['n']] if s.magic else []
        raw = dict(s.raw); there = [p for p in placed if p.get('pos') and not p.get('gone')]; only = list(s.more) + [('PlacedHorse%d' % p['n'], 'GlobalSpaceObjects/PlacedHorse%d' % p['n'], [int(p['release'])], p['pos'][1]) for p in there if p.get('release') and not p.get('quest')] + [('PlacedHorse%d_%d' % (p['n'], x), 'GlobalSpaceObjects/PlacedHorse%d' % p['n'], [x], -4000.0) for p in there if not p.get('release') and not p.get('quest') for x in p.get('not') or []] + [e for p in there if p.get('quest') for e in quests.events_old(p)]
        if only: f = s.calendar()[0]; raw[f], L = s.plan(raw.get(f) or P.read(f), only); new.setdefault(f, []).extend(L)
        for f, L in new.items():
            if L: files[P.files[f]] = raw[f][:4] + struct.pack('<I', U('<I', raw[f], 4)[0] + len(L)) + raw[f][8:] + b''.join(L)
        no = {p['breed_id']: p['refuse'] for p in placed if p['refuse'] and p['breed_id'] == nb + p['n']} if s.year > 2015 else {}
        if ids or no: s.places(files, ids, no)
        if s.year < 2017 and any(not p.get('native') and 'trick' in fit.special(cat[p['model']], s.knows()) for p in placed):
            s.space(files)
        if say:
            for f in list(P.files):
                if f in P.deep and f.endswith('.text'): files[P.files[f]] = texts.put(P.read(f), say)      # what 2017 reads; it still has the older files of texts, unused
                elif not P.deep and WORDS.fullmatch(f): files[P.files[f]] = put_words(P.read(f), say)
        quests.lock(s, files, there); return files

    def space(s, files):
        """Space while the rider sits on a standing horse: with the program told to ask for it (spacekey), the script for a horse that cannot jump runs, and does the trick
        there. A horse without one does nothing. With a program it cannot be put into, everything stays as it is"""
        P = spacekey.programs(s.packs.client)
        if not P or not all(spacekey.known(p) for p in P): return
        f = next((f for f in ('networkobjects.pxo', *(f for f in s.packs.sized('.pxo')[:400] if f not in s.raw)) if s.packs.has(f) and any(t == NOJUMP for *_, t, _ in hidden_in(s.packs.read(f), NOJUMP))), None)
        if not f: return
        w = s.packs.files[f]; d = files.get(w) or s.packs.read(f); a = next((e for _, e, t, _ in hidden_in(d, NOJUMP) if t == NOJUMP), None)
        if a is None: return
        n, _, k = struct.unpack_from('<HBB', d, a); t = bytes((c + k) & 255 for c in d[a + 4:a + 4 + n]).decode('latin-1'); q = t.rstrip()      # the script stands behind the name of what it answers to
        if not q.startswith('if(') or not q.endswith(JUMP) or q.count('{') != q.count('}') or re.search(r'\{[^}]*\{', q): return
        # one question after the other, none inside another: with one inside, 2016 stood still for good. A horse without the mark is left alone: told to do a trick it does not have, it would not listen for seconds
        q = ('if( global/Horse.GetHorseState() == 0 )\n{}\nelse ' + q[:-len(JUMP)].rstrip().replace('}', '\t%s\n\treturn;\n}' % JUMP) + '\n\nif( global/Player.IsPlayerTPNetOnTransport() )\n{}\nelse\n{\n\treturn;\n}\n\n'
             'if( sys.ObjectExists(global/Horse/Skin/Pelvis/%s) )\n{\n\t%s\n}' % (DOES, TRICK))
        files[w] = d[:a] + struct.pack('<HBB', len(q), 0, k) + bytes((c - k) & 255 for c in q.encode('latin-1')) + d[a + 4 + n:]

    def does(s, r, a, do):                     # behind the rider's clips: a switch and a speed for each gait, the fourth is the breed's own; from 2017 its trick
        if U('<I', r, a)[0] != 4: return r
        e = a + 4
        for _ in range(4): e += 4 + U('<H', r, e)[0]
        r = r[:e + 24] + struct.pack('<I', int('gait' in do)) + r[e + 28:]; e += 56
        if s.year > 2016 and U('<I', r, e)[0] == 1: r = r[:e + 4] + put(do['trick'][0] if 'trick' in do else '') + r[e + 8 + U('<H', r, e + 4)[0]:]
        return r

    def places(s, files, ids, refuse):                 # the magic places ask for one breed by its name; ours are added there
        def add(t):
            q = re.search(r'ChangeTo\w+\.Start\(\);', t); return t + ''.join('\nif ( global/Horse.GetHorseType() == %d )\n{\n\tglobal/MagicAreas/%s\n}\n' % (k, q[0]) for k in ids) if q and '"JorvikPrehistoric"' in t else t
        w = s.packs.files[s.lists['world']]      # (a horse that is added but stands nowhere yet has changed nothing in this file)
        if ids: files[w] = rewrite(files.get(w) or s.raw[s.lists['world']], 'global/MagicAreas/ChangeTo', add)
        f = next((f for f in ('fo_gameplaysystems.pxo', *(f for f in s.packs.sized('.pxo') if f not in s.raw)) if s.packs.has(f) and hidden_in(s.packs.read(f), 'CANT_CHANGE_HAIR')), None)      # and the hairdresser, as in the later games
        no = 'global/InfoTextWindow4_NoDelays/TextCenter.SetDataString("CANT_CHANGE_HAIR_ON_HORSE");\n\tglobal/InfoTextWindow4_NoDelays.Start();\n\tthis/StopFlag.SetDataInt(1);\n\treturn;'
        ask = {'magic': 'if ( global/Horse.GetHorseType() == %d )\n{\n\tif ( global/Horse.IsHorseAppearanceMagical() == 1 )\n\t{\n\t' + no + '\n\t}\n}\n', 'all': 'if ( global/Horse.GetHorseType() == %d )\n{\n\t' + no + '\n}\n'}
        if f and refuse: files[s.packs.files[f]] = rewrite(s.packs.read(f), '"CANT_CHANGE_HAIR_ON_HORSE"', lambda t: ''.join(ask[how] % k for k, how in refuse.items()) + t)

    def sample(s):                             # a horse for sale somewhere in the game with all that belongs to it
        usual = ('fo_southharvestcountieshorsestobuy.pxo', 'fo_silvergladehorsestobuy.pxo')
        for f in (*usual, *(f for f in s.packs.sized('.pxo') if f not in usual and f not in s.raw)):
            if not s.packs.has(f): continue
            d = s.packs.read(f)
            if struct.pack('<I', SHOWN) not in d: continue
            O = objects(d)
            if not any(o[2] == SHOWN for o in O): continue
            n = U('<I', d, 4)[0]; k = max(i for i, o in enumerate(O) if o[2] == SHOWN); L = O[k:]; ends = [o[0] for o in L[1:]] + [len(d)]
            if 15 < len(L) < 26 and all(o[1] >= n - len(L) for o in L[1:]): return [(o, d[o[0]:e]) for o, e in zip(L, ends)], n - len(L)
        raise ValueError('No horse for sale was found in these game files')

    def calendar(s):
        """the game's events: file, where its list of releases starts and ends, {release: its events}, all events"""
        if not getattr(s, '_calendar', None):
            for f in dict.fromkeys(('recurringeventmanager.pxo', s.lists['horses'], 'manager.pxo', *s.packs.sized('.pxo')[:60])):
                if not s.packs.has(f): continue
                d = s.raw.get(f) or s.packs.read(f); O = objects(d); m = next((o for o in O if o[2] == PLAN), None)
                if not m: continue
                i = a = [x for x in strings(d[m[0]:m[0] + 1500], 0) if x[2].lower().endswith('.txt')][1][1] + m[0]; L = {}; n = U('<I', d, i)[0]; i += 4
                for _ in range(n): r, k = U('<II', d, i); L[r] = d[i + 8:i + 8 + 12 * k]; i += 8 + 12 * k
                A = [o for o in O if o[2] == EVENT]; E = [(o[3], d[o[0]:q[0]] if q else None) for o, q in zip(A, A[1:] + [None])]; s._calendar = f, a, i, L, E; break
            else: raise ValueError('This version of the game has no way to show a horse in one release only')
        return s._calendar

    def releases(s): return sorted(s.calendar()[3])

    def starts(s):                             # {name: the release from which on it is there}: a list of names in big letters, a number behind each
        d = s.packs.read(s.calendar()[0]); best = {}; end = 0
        for m in re.finditer(rb'[\x03-\x50]\x00\x00[\x00-\x0f]', d):
            i = m.start(); L = {}
            if i < end: continue
            while True:
                t, e, _ = text(d, i)
                if not t or t != t.upper() or e + 4 > len(d) or not U('<I', d, e)[0] < 1200: break
                L[t] = U('<I', d, e)[0]; i = e + 4
            if len(L) > 4: end = i
            if len(L) > len(best): best = L
        return best if len(best) > 9 else {}

    def plan(s, d, events):
        """-> the file with our events in its list of releases, the events themselves. A horse for sale can't belong to an event here,
        so it waits far below the ground and its event lifts it up; the game's own events move things the same way."""
        f, a, b, L, E = s.calendar(); L = dict(L); n = max(k for k, _ in E); out = []; best = None
        for _, x in E:
            T = [t for t in strings(x, 12) if t[2].startswith('On')] if x else []
            if len(T) == 1 and T[0][2] == 'OnRecurringEventActivated' and (not best or len(x) < len(best[0])): best = x, T[0][1]
        if not best: raise ValueError('This version of the game has no way to show a horse in one release only')
        x, i = best; z, _, k = U('<HBB', x, i); e, q = text(x, 12)[1:]
        for name, thing, releases, height in events:
            n += 1
            for r in releases: g = struct.pack('<III', n, r, r); L[r] = g + L.get(r, b'') if thing is None else L.get(r, b'') + g      # (what scripts ask for has to be there before them)
            out.append(x[:8] + struct.pack('<I', n) + put(name, q) + x[e:i] + put(height if isinstance(height, str) else 'global/%s.SetPositionY(%.3f);' % (thing, height), k) + x[i + 4 + z:])
        return d[:a] + struct.pack('<I', len(L)) + b''.join(struct.pack('<II', r, len(x) // 12) + x for r, x in sorted(L.items())) + d[b:], out

    def shape_of(s, m):
        n = re.match(r'gh(?:orse)?(\d+)', m['id']); return s.packs.read(next(f for f in ('fo_ghorse3_keypose.pxo', 'fo_ghorse4_keypose.pxo') if s.packs.has(f)))

    def write(s, placed, mark, lib=None, cat=None):
        files = s.build(placed, mark, lib, cat); s.packs.write(files, mark); servers.update(s.client, placed); return files


# ---- models: from the .scene that fit.scene made, with this game's own model as the pattern for the fields
def to_pxo(S, like, trick=False):
    O = objects(like); n = U('<I', like, 4)[0]; O = clean(O, n); ends = [o[0] for o in O[1:]] + [len(like)]; have = {}
    for o, e in zip(O, ends): have.setdefault((o[4], o[2]), []).append((o, e))
    bone = next((o, e) for o, e in zip(O, ends) if o[2] == 34); used = {}; at = {}; out = []
    for i, x in enumerate(S.objs):
        if x.parent >= 0 and x.parent not in at: continue
        k = x.name, x.cls; L = have.get(k) or ([bone] if x.cls == 34 else have.get((next((a for a, c in have if c == 33), ''), 33)) if not i else None)
        if not L: continue
        j = used.get(k, 0); used[k] = j + 1; o, e = L[min(j, len(L) - 1)]; b = bytearray(like[o[5]:e])
        for h, a, z in (fit.POS, 12, 12), (SIZE, 24, 12), (fit.TURN, 36, 16):
            v = x.get(h)
            if v is not None and v.d is not None and len(v.d) >= z: b[a:a + z] = v.d[:z]
        if x.cls == 34 and x.val(fit.NUM) is not None: b[60:64] = struct.pack('<I', x.val(fit.NUM))
        b = bytes(b)
        if not i: b = root(b, x)
        at[i] = len(out); out.append(struct.pack('<III', at[x.parent] if x.parent >= 0 else 0xFFFFFFFF, x.cls, o[3]) + put(x.name, like[o[0] + 15]) + b)
    if trick:                                  # a mark that scripts can ask for: one more of the named places every horse has
        o, e = next(v[0] for (a, c), v in have.items() if c == 1 and a.startswith('Care_')); out.append(struct.pack('<III', 0, 1, o[3]) + put(DOES, like[o[0] + 15]) + like[o[5]:e])
    return like[:4] + struct.pack('<I', len(out)) + b''.join(out)


def clean(O, n):                               # names inside of an object can look like one more object
    if len(O) == n: return O
    return [o for i, o in enumerate(O) if not (o[1] == 0 and o[2] in (1, 2) and i)] if len([o for i, o in enumerate(O) if not (o[1] == 0 and o[2] in (1, 2) and i)]) == n else O[:]


def root(b, x):
    T = strings(b, 0); a, e, _, k = T[0]; i = next(t for t in T if t[2] == 'Idle'); parts = []; clips = []; now = None
    for r in x.r:
        if r.h == fit.P_MATERIAL: parts.append(0)
        elif r.h == fit.P_SHOWN and parts: parts[-1] = int(bool(r.v))
        elif r.h == fit.ANIM: now = {'n': r.text}; clips.append(now)
        elif now is not None: now.setdefault(r.h, struct.unpack('<f', r.d)[0] if r.d is not None and len(r.d) == 4 else r.v)
    def f(c, h, d): v = c.get(h, d); return struct.unpack('<f', struct.pack('<I', v))[0] if h in c and isinstance(v, int) else float(v)
    o = b[:a] + put(x.val(fit.MESH), k) + b[e:i[0]] + b[i[0]:i[1]] + b[i[1]:i[1] + 4]
    o += struct.pack('<I', len(parts)) + b''.join(struct.pack('<III', 0, 0, v) for v in parts) + struct.pack('<I', len(clips))
    for c in clips: o += put(c['n'], k) + bytes(((2 if c.get(0x018A87F7) else 0) | (0x80 if c.get(0x0B01207E) else 0), 1 if c.get(0x0BA3DD55) else 0, 0, 0)) + struct.pack('<4f', f(c, 0x03886C5E, 0), f(c, 0x0886DCF4, 0), 0, f(c, 0x0EE64962, 1))
    return o


# ---- texts, Word_XX.pxw: u32 parent, u32 2, key, u32 0, u32 bytes, u32 5, 8 zeros, UTF-16
def entries(d):
    n, = U('<I', d, 12); i = 16; out = []
    while i < len(d) - 32:
        p, c = U('<II', d, i)
        if c == 2 and p < n:
            k, e, _ = text(d, i + 8)
            if k and e + 20 <= len(d) and U('<I', d, e + 8)[0] == 5: z = e + 20 + U('<I', d, e + 4)[0]; out.append((i, p, k, e, z)); i = z; continue
        i += 1
    return out


def words(d):
    return {k: d[e + 20:z].decode('utf-16-le', 'replace').rstrip('\0') for i, p, k, e, z in entries(d) if k.lower().endswith(('_breed', '_name', '_desc'))}


def put_words(d, new):
    E = entries(d); p = next((e[1] for e in E if e[2].lower().endswith('_breed')), E[-1][1]); o = b''      # beside the game's own breeds: it passes over the last group, texts still to be translated
    for k, t in new.items(): b = (t + '\0').encode('utf-16-le'); o += struct.pack('<II', p, 2) + put(k, 7) + struct.pack('<III', 0, len(b), 5) + bytes(8) + b
    return d[:12] + struct.pack('<I', U('<I', d, 12)[0] + len(new)) + d[16:] + o
