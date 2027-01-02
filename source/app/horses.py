# Turns "this model, these pictures, this breed, this price, this place" into game files (2018 and later; older games: old.py).
import json, os, re, struct
from collections import Counter
import fit, mix, models, pictures, servers, table, texts
from packs import MARK, Packs
from scene import CLASS, FILE_ID, ID, NAME, PARENT_ID, Obj, Rec, Scene

ITEM, SALE, SHOWN, BREED, SCENE_OF = 101, 166, 167, 192, 36
B_CLIMB = 0x0623C943
B_KEY, B_MODEL, B_SIZE, B_COLD, B_MAGIC_MODEL, B_MAGIC_FX = 0x00D6F684, 0x02523E98, 0x00D75593, 0x039FBCD5, 0x0F83C888, 0x0995FDF4
S_BREED, S_PRICE, S_BODY, S_MAGIC_BODY, S_HAIR, S_MAGIC_HAIR, S_SHOES = 0x0BB21504, 0x01DA6705, 0x0ADFB629, 0x045994F9, 0x0ADFC592, 0x0459E742, 0x0DEBEC63
STATS = {'level': 0x0E00F51C, 'needs': 0x0274FDA4, 'faction': 0x0303BCB4, 'reputation': 0x067601BE, 'strength': 0x00AE4A15, 'discipline': 0x0278B695, 'speed': 0x03E87CB5, 'endurance': 0x0042DD65, 'agility': 0x00790545}
WHOLE = {'level', 'needs', 'faction', 'reputation'}
BOX = {'saddle': 'Saddle', 'blanket': 'Blanket', 'bridle': 'Reins', 'legs': 'Leggings', 'bag': 'SaddleBagRight'}
GEAR = {'saddle': (0x0EB431F5, 1), 'blanket': (0x0B1FFC34, 2), 'bridle': (0x0DEA87F3, 0), 'legs': (0x084724E3, 6), 'bag': (0x03F90AC4, 9), 'shoes': (0x0DEBEC63, 3)}
TAG, TAG_NAME, KEY, VALUE = 0x0828F87E, 0x01682E97, 0x038351B9, 0x035C1035
I_MATERIAL, I_PART, I_ICON, I_TITLE = 0x015401AC, 0x0A426144, 0x00736D5C, 0x03292CE4
MORE = 0x07443B23
# the fields of a horse for sale always come in this order, in every version
ORDER = [int(x, 16) for x in '0bb21504 025054f4 01da6705 0adfb629 045994f9 0adfc592 0459e742 0eb431f5 0b1ffc34 0dea87f3 0debec63 085ff0dc 085ebc54 084724e3 033934a4 0bd6e2e4 03f90ac4 07d508e4 0e00f51c 0d02fdb5 0274fda4 0303bcb4 067601be 00ae4a15 0278b695 03e87cb5 0042dd65 00790545 0a203ad4 0035bb65 0c646f87 0986f8f9 0828f87e 01682e97 07443b23'.split()]
SALE_ID, POS, SIZE, TURN, FILE = 0x00FBDDE4, 0x049AC8CE, 0x0687B785, 0x04B2C82E, 0x03929705
PLAY = 'fo_gameplaysystems.scene'
WORLD, HORSES, ITEMS = 'globalspaceobjects.scene', 'horsemanager.scene', 'playeritemmanager.scene'
SHOPS = 'fo_mistfallhorsestobuy.scene', 'fo_southharvestcountieshorsestobuy.scene'
PONY, HORSE, BIG = 0, 1, 2
FACTION = 156
# A horse that is only there in one release: the game has events that run in the releases of a list, and horses for sale can belong to one.
EVENTS, EVENT, PLAN = 'recurringeventmanager.scene', 179, 178
DEEP, SCRIPT, WHEN = 1000.0, 0x0B030B95, 0x030C23F5
RELEASES, RUNS, COUNT, WHICH, FIRST, LAST = 0x0407A675, 0x014FAB44, 0x0B65A8C5, 0x0B363B04, 0x03DBB524, 0x0DB3EB54



def bends(lib, model):
    with open(os.path.join(lib, 'bends.json')) as f: return json.load(f).get(model.split('~')[0])

# the horse whose scene is used for a model this game does not have itself: the one with the closest skeleton first
KIN = {'sl_': ('gh15', 'gh3', 'gh4'), 'sr_': ('gh3', 'gh15', 'gh4'), '': ('gh15', 'gh10', 'gh4', 'gh3')}


# how far each bone goes along in a turn (since about 2021): pelvis, four of the back, three of the neck, head
B_NOT = 0x0C208C43
B_GEN = 0x0F8583CE                             # which generation it is, for the buying window (since about 2023)
B_TRICK, B_GAIT, B_ON = 0x0DB54E63, 0x01DAB914, 0x0C4095F4      # its own trick; its own gait, and whether it has one
B_BEND = 0x0B47BC38, 0x0E4FA668, 0x0E4FA658, 0x0E4FA648, 0x0C9072B8, 0x09144FB8, 0x09144F88, 0x09144F98, 0x07FB60F8

def field(r, h, value, t=0x0A02):              # sets a field of a horse for sale; a new one goes where the game has it
    if r.get(h) is None: k = ORDER.index(h); i = next((i for i, x in enumerate(r.r) if x.h in ORDER and ORDER.index(x.h) > k), len(r.r)); r.insert(i, Rec(h, 0, t))
    x = r.put(h, value)
    if not isinstance(value, str): x.t = t if x.t in (0x0A02, 0x0A04) else x.t


def seek(P, usual, end, test):                 # one of the game's lists: by its usual name, or else by what is in it
    best = 0, None                             # test: how much of it is in there
    for f in (*usual, None, *P.sized(end)[:3000]):
        if f is None:
            if best[0]: return best[1]
            continue
        try: n = test(P.read(f)) if P.has(f) else 0
        except (ValueError, IndexError, struct.error): n = 0
        if n > best[0]: best = n, f
        if f in usual and n: return f
    if best[0]: return best[1]
    raise ValueError('The horses for sale were not found in these game files')


def numbers(d): return {int(k) if k.isdigit() else k: v for k, v in d.items()}
def base(f): return re.sub(r'\.(pxo|scene_xml|scene)$', '', f.lower())


class Game:
    def __init__(s, client):
        s.client = client; s.packs = Packs(client); s.table = os.path.join(client, 'Data.ccx'); s.read_again()

    def read_again(s):
        P = s.packs; some = lambda c: lambda d: sum(o.cls == c for o in Scene(d).objs) // 21 if d.count(struct.pack('<I', c)) > 20 else 0
        if not hasattr(s, 'lists'): s.lists = {k: seek(P, (f,), '.scene', t) for k, f, t in (('horses', HORSES, some(SALE)), ('items', ITEMS, some(ITEM)), ('world', WORLD, lambda d: b'BlockSilvergladeMountains\0' in d))}
        s.horses = Scene(P.read(s.lists['horses'])); s.sales = [o for o in s.horses.objs if o.cls == SALE]; s.breeds = [o for o in s.horses.objs if o.cls == BREED]
        s.words = texts.get(P.read(next(f for f in ('translationen.text', *P.sized('.text')) if P.has(f))), lambda k: k.lower().endswith((b'_breed', b'_name', b'_desc')))
        s.low = {k.lower(): v for k, v in s.words.items()}; s.upper = 'BREED' in next(k for k in s.words if k.lower().endswith('_breed'))
        s.cold = any(b.val(B_COLD) for b in s.breeds); s.second = any(b.get(B_MAGIC_MODEL) for b in s.breeds)

    def look(s, sale, slot):                   # item number of a sale horse's coat (12), mane (11) or shoes (3)
        n = sale.val({12: S_BODY, 11: S_HAIR, 3: S_SHOES}[slot])
        if n: return n
        k = None
        for r in sale.r:
            if r.h == KEY: k = r.v
            elif r.h == VALUE and k == slot and r.t != 0x100: return r.v
            elif r.h == VALUE: k = None
        return 0

    def title(s, b):
        key = (b.val(B_KEY, '') or b.name).lower(); return s.low.get(key + '_breed') or s.low.get(key + '_name') or b.name

    def stock(s):
        """the horses the game sells itself -> {item: (picture, mesh)}, [{id, breed, model, tag, items}]"""
        if not getattr(s, '_stock', None):
            I = {o.id: (o.val(I_MATERIAL, '') or '', o.val(I_PART, '') or '') for o in s.items().objs if o.cls == ITEM}; B = {b.id: b.val(B_MODEL, '') or '' for b in s.breeds}
            s._stock = I, [dict(id=o.id, breed=o.val(S_BREED), model=B.get(o.val(S_BREED), ''), tag=bool(o.val(TAG)), items={12: s.look(o, 12), 11: s.look(o, 11), 112: o.val(S_MAGIC_BODY), 111: o.val(S_MAGIC_HAIR)}) for o in s.sales if o.get(ID)]
        return s._stock

    def has_part(s, model, part):              # does the game's own horse have this piece?
        try: return b'\0' + part.lower().encode() in (b'\0' + s.packs.read(s.mesh_of(model) + '.pme')).lower()
        except (KeyError, ValueError, TypeError, IndexError): return False

    def mesh_of(s, model): return Scene(s.packs.read(base(model) + '.scene')).objs[0].val(fit.MESH, '')

    def breed_list(s):
        out = []
        for b in s.breeds:
            key = b.val(B_KEY, '') or b.name; mine = [o for o in s.sales if o.val(S_BREED) == b.id]
            prices = sorted({o.val(S_PRICE) for o in mine if 0 < o.val(S_PRICE) < 10000})
            out.append(dict(id=b.id, key=key, name=s.title(b), file=b.name,
                            model=base(b.val(B_MODEL, '') or ''), pony=b.val(B_SIZE) == PONY, cold=bool(b.val(B_COLD)), desc=s.low.get(key.lower() + '_desc', ''),
                            prices=prices, usual=max(prices, key=lambda p: sum(o.val(S_PRICE) == p for o in mine)) if prices else 0,
                            magic=any(o.val(S_MAGIC_BODY) for o in mine), horses=len(mine)))
        return out

    def wears(s, r, like, pme, bare=False):    # the list of the tack a breed cannot wear (2023 on): that of the horse's own breed, and every piece its shape does not have
        L = {b.id: [x for x in (b.val(B_NOT, '') or '').split(',') if x] for b in s.breeds if b.get(B_NOT)}
        if not L: return
        no = list(L.get(like.id, [])) if like is not None else []
        if pme: no += [x for x in dict.fromkeys(x for l in L.values() for x in l) if x not in no and b'\0' + x.lower().encode() not in b'\0' + pme.lower()]
        if pme: no += [x for x in sorted(s.parts_known()) if x.startswith('GH_') and 'Hair' not in x and x not in no and b'\0' + x.lower().encode() not in b'\0' + pme.lower()]      # the new tack only fits the newest horses: the game says so instead of showing nothing
        if bare: no += [x for x in ('HorseDecorations_Socks', 'GH_Boots_Jumping_01', 'GH_LegWraps_01', 'GH_LegProtectors_01') if x not in no]      # no leg wraps in its own game; not every horse like that is on the game's own list
        r.put(B_NOT, ','.join(no), after=B_MODEL)

    def bends(s):                              # whether this game keeps for every breed how its bones turn
        return any(b.get(B_BEND[6]) for b in s.breeds)

    def marks(s):
        """how this game's own horses of today are marked (Model.made): 0 where it knows none yet (2018), 1 from 2019 on, 3 from 2025 on.
        Skeleton, mark and scene of a horse must all be of one kind: with today's scene and reins of the old kind these flew about the horse in 2020"""
        if not hasattr(s, '_marks'):           # (a 2018 game somebody added newer horses to has their files, but not this field, and still moves the reins its own way)
            old = next((f for f in ('fo_ghorse%d_keypose.scene' % n for n in (10, 22, 15)) if s.packs.has(f)), None); s._marks = 0
            if old and Scene(s.packs.read(old)).objs[0].get(0x06D029F4): s._marks = max([models.mark(s.packs.read(f)) for f in ('gh%d_keypose.psm' % n for n in (44, 38, 49, 56, 63)) if s.packs.has(f)], default=0)
        return s._marks

    def bend(s, r, lib, model):
        L = bends(lib, model) or [(0, 0, 0)] * 9
        for h, v in zip(B_BEND, L):
            if r.get(h): r.put(h, struct.pack('<3f', *(v or (0, 0, 0))))

    climbs = True                              # do its breeds say which clips the rider uses?

    def climbing(s, k):                        # does the rider use the clips for small horses on this breed of the game?
        return any(x.text for b in s.breeds if b.id == k for i, x in enumerate(b.r[:-5]) if x.h == B_CLIMB for x in b.r[i + 2:i + 6])

    def climb(s, r, low):                      # the rider's clips for getting on and off a horse of this breed
        L = lambda b: next((b.r[i + 2:i + 6] for i, x in enumerate(b.r[:-5]) if x.h == B_CLIMB and b.r[i + 1].v == 4), None); mine = L(r); like = next((q for q in map(L, s.breeds) if q and any(x.text for x in q) == low), None)
        for x, y in zip(mine or (), like or ()): x.v, x.t, x.d = y.v, y.t, y.d

    # ---- building
    more = ()                                  # events for horses of the game that are not there in one release (world.py)

    def build(s, placed, mark, lib=None, cat=None):
        """All our files for these horses. placed: list of dicts (see place.py)."""
        files = {MARK: mark}
        if not placed and not s.more: return {}
        P = s.packs; H, I, W = (Scene(P.read(s.lists[k])) for k in ('horses', 'items', 'world')); shown = s.example(); words = {}
        nb, ns, ni = (100 * (max(o.id for o in L if o.cls == c) // 100 + 1) for L, c in ((H.objs, BREED), (H.objs, SALE), (I.objs, ITEM)))
        item = {o.id: i for i, o in enumerate(I.objs) if o.cls == ITEM and o.get(ID)}; bi = next(i for i, o in enumerate(H.objs) if o.cls == BREED); si = next(i for i, o in enumerate(H.objs) if o.cls == SALE)
        breeds_in, sales_in = (Counter(o.parent for o in H.objs if o.cls == c).most_common(1)[0][0] for c in (BREED, SALE)); made = {}; events = list(s.more); every = s.releases() if any(p.get('not') for p in placed) else []

        for p in placed:
            n = p['n']; tag = 'PlacedHorse%d' % n; magic = p.get('magic'); part = {}; m = cat[p['model']]; s2 = None
            if magic and magic.get('model'): s2 = cat[magic['model']], magic.get('layout'), magic.get('style')
            own = p.get('native')              # the game's own horse, as it is: nothing new but the entry in the list of horses for sale
            if own: p['model_files'], model, native = {}, re.sub(r'\.\w+$', '', own['model']), base(own['model']); part = json.loads(json.dumps(own.get('part') or {}), object_hook=numbers)
            else: p['model_files'], part, model = s.model(lib, m, tag, p.get('layout'), p.get('style'), s2); native = 'fo_ghorse%s_keypose' % (re.match(r'gh(?:orse)?(\d+)', m['id']) or ('', '0'))[1]
            same = [b for b in s.breeds if base(b.val(B_MODEL, '') or '') == native] or s.breeds[1:2]
            # the breed: one of the game's when model and settings fit, else a new one (with the texts of the chosen breed, or its own)
            b = next((x for x in s.breeds if x.id == p.get('breed')), None)
            if own and b is not None and base(b.val(B_MODEL, '') or '') == native and not s.refuses(p, part): breed = b.id
            else:                              # a horse with its own shape needs an entry of its own, under the name and text of its breed
                if True:
                    keeps = own and s.second and (112 in own['items'] or 'body2' in part)      # the magic form goes with the breed the game gave it
                    r = (next(x for x in s.breeds if x.id == own['breed']) if keeps else b if b is not None and not s.kind_differs(b, same[0]) else same[0]).copy(); r.parent = -1; made[n] = nb + n; r.put(ID, made[n])
                    key = b.val(B_KEY, '') if b is not None else 'PlacedBreed%d' % p['new'].get('n', n)
                    r.put(NAME, 'PlacedBreed%d' % n); r.put(B_KEY, key); r.put(B_MODEL, s.scene_name(model, same[0].val(B_MODEL)))
                    if b is None:
                        w = p['new']; r.put(B_SIZE, PONY if w.get('pony') else (r.val(B_SIZE, HORSE) or HORSE), after=ID)
                        if s.cold: r.put(B_COLD, 1 if w.get('cold') else 0, after=B_MODEL)
                        for e, t in ('_Name', w['name']), ('_Breed', w['name']), ('_Desc', w.get('desc', '')): words[(key + e).upper() if s.upper else key + e] = t
                    if base((b if b is not None else same[0]).val(B_MODEL, '') or '') != native:      # a body the copied breed does not know: it bends by its own skeleton, or stays straight
                        s.bend(r, lib, m['id'])
                    s.climb(r, any(x.text for x in next((q.r[i + 2:i + 6] for q in same[:1] for i, x in enumerate(q.r) if x.h == B_CLIMB), ())) if own else models.Model(lib, m).small())
                    s.wears(r, same[0] if native == base(same[0].val(B_MODEL, '') or '') else None, None if own else next((d for f, d in p['model_files'].items() if f.lower().endswith('.pme')), b''), bool(models.bare(lib, [x for x in (m['id'].split('~')[0], s2 and s2[0]['id'].split('~')[0]) if x])))
                    s.specials(r, m, lib, same[0] if own else None)
                    if r.get(B_GEN) and not keeps: r.put(B_GEN, struct.unpack('<I', struct.pack('<f', float(m.get('gen') or 3)))[0])
                    if s.second and not keeps:
                        for h in B_MAGIC_MODEL, B_MAGIC_FX:
                            if r.get(h): r.drop(r.get(h))
                    H.add([r], breeds_in, tag + 'breed')
                breed = made[n]

            # the coat and mane, as items made after those of a horse with this model
            like = [o for o in s.sales if o.get(ID) and o.val(S_BREED) in {x.id for x in same}]; plain = [o for o in like if not o.val(S_MAGIC_BODY) and not o.val(TAG)] or [o for o in like if not o.val(S_MAGIC_BODY)] or like or [o for o in s.sales if o.get(ID)]
            t = next((o for o in s.sales if own and o.id == own['sale']), plain[0]); look = {k: (i, I.objs[item[i]]) for k, i in own['items'].items() if i in item} if own else {}; p['like_sale'] = t.id
            for num, (slot, what, q) in enumerate(((12, 'body', p), (11, 'hair', p), (112, 'body', magic), (111, 'hair', magic))):
                if not q or not q.get(what) or not part.get(what + ('2' if slot > 100 and s2 else '')): continue
                name = '%s_%s%s' % (tag, 'Magic' if slot > 100 else '', what.title()); old = s.look(t, slot % 100)
                if old not in item: old = next(s.look(o, slot % 100) for o in s.sales if s.look(o, slot % 100) in item)
                r = I.objs[item[old]].copy(); par = I.objs[item[old]].parent; r.parent = -1; number = ni + 32 * n + num; r.put(ID, number); r.put(NAME, name); r.put(I_MATERIAL, q[what].get('material') or name, after=NAME)
                r.put(I_PART, part[what + ('2' if slot > 100 and s2 else '')], after=I_MATERIAL)
                if r.get(I_TITLE): r.put(I_TITLE, p.get('name') or name)
                I.add([r], par, name); look[slot] = number, r
                for f, d in q[what]['files'](name).items(): files[P.files[f.lower()][3] if P.has(f) else f] = d

            if 11 in look and p.get('hair'):   # the other hairstyles, for the hair stylist: the game finds them by the name and the picture of the first
                first = look[11][1]; par = I.objs[item[s.look(t, 11)]].parent if s.look(t, 11) in item else I.objs[item[old]].parent
                for num, (y, n_) in enumerate(sorted((part.get('styles') or {}).items())):
                    own = (p.get('hairs') or {}).get(y); r = first.copy(); r.parent = -1; name = '%s_Hair_%02d' % (tag, num + 1); r.put(ID, ni + 32 * n + 4 + num); r.put(NAME, name); r.put(I_PART, n_)
                    p.setdefault('mane_items', []).append((r.val(ID), name))
                    if own:
                        r.put(I_MATERIAL, own.get('material') or name)
                        for f, d in own['files'](name).items(): files[P.files[f.lower()][3] if P.has(f) else f] = d
                    I.add([r], par, name)

            # the sale horse
            r = t.copy(); r.parent = -1; sale = p['sale'] = ns + n; r.put(ID, sale); r.put(NAME, tag); r.put(S_BREED, breed); field(r, S_PRICE, int(p['price']), 0x0A01)
            for h in (0x0A203AD4, 0x0035BB65, STATS['faction'], STATS['reputation']):       # a gift with a fixed name, or only for friends of someone: not ours
                if r.get(h): r.put(h, 0) if all(o.get(h) for o in s.sales if o.get(ID)) else r.drop(r.get(h))
            s.settings(r, p.get('set') or {})
            for slot, h in (12, S_BODY), (11, S_HAIR):
                if slot not in look: continue
                if r.get(h) and r.val(h): r.put(h, look[slot][0]); continue
                k = None
                for x in r.r:
                    if x.h == KEY: k = x.v
                    elif x.h == VALUE and k == slot and x.t != 0x100: x.v = look[slot][0]; break
                else: field(r, h, look[slot][0])
            for slot, h in (112, S_MAGIC_BODY), (111, S_MAGIC_HAIR):
                if slot in look: field(r, h, look[slot][0])
                elif r.get(h): r.put(h, 0)
            i = next((i for i, x in enumerate(r.r) if x.h == MORE), None)        # the copied horse's other times on sale do not count for ours
            if i is not None:
                for x in r.r[i + 1:]: r.drop(x)
            for h in TAG, TAG_NAME:            # always for sale is: since one of the first releases, and no event to wait for (with neither, the newest games never show it)
                x = r.get(h)
                if x and H.kind == 5: r.drop(x)
                elif x: x.d, x.v = None, 0; x.t = 0x0A02 if h == TAG else 0x0A04
            if p.get('release') and not p.get('quest'):
                if r.get(TAG_NAME): r.drop(r.get(TAG_NAME))
                field(r, TAG_NAME, tag); events.append((tag, tag, [int(p['release'])], (p.get('pos') or [0, 0, 0])[1]))
            elif p.get('not') and H.kind == 5: field(r, TAG_NAME, tag); events.append((tag, tag, [x for x in every if x not in p['not']], 0))      # in all releases but these
            else:
                field(r, TAG, s.since())
                for x in p.get('not') or []: events.append(('%s_%d' % (tag, x), tag, [x], -4000.0))
            H.add([r], sales_in, tag + 'sale'); p['breed_id'] = breed; p['breed_name'] = s.title(b) if b is not None else p['new']['name']; p['items'] = {k: v[0] for k, v in look.items()}; p['refuse'] = s.refuses(p, part); p['shoes'] = s.look(t, 3)

            # the horse you see (a removed one stays in the lists, so that bought ones keep working)
            models.wear(p['model_files'], part, files, tag)
            for f, d in p['model_files'].items(): files[f] = d
            if p.get('gone') or not p.get('pos'): continue
            G = [o.copy() for o in shown]; G[0].put(NAME, tag); G[0].put(SALE_ID, sale, after=NAME)
            G[0].put(POS, struct.pack('<3f', p['pos'][0], p['pos'][1] - (DEEP if (p.get('release') or p.get('quest')) and H.kind != 5 else 0), p['pos'][2])); G[0].put(TURN, struct.pack('<4f', *p['turn'])); G[0].put(SIZE, struct.pack('<3f', 1, 1, 1))
            for slot, box in (12, 'Body'), (11, 'Hair'):
                i = next((i for i, o in enumerate(G) if o.cls == ITEM and G[o.parent].name == box), None)
                if i is None or slot not in look: continue
                q = look[slot][1].copy(); q.parent = G[i].parent
                if q.kindless(): q.put(PARENT_ID, 0, after=CLASS)
                G[i] = q
            for k, n_ in ((p.get('set') or {}).get('gear') or {}).items():
                i = next((i for i, o in enumerate(G) if o.name == BOX.get(k)), None)
                if i is None or n_ not in item: continue
                q = I.objs[item[n_]].copy(); q.parent = i
                if q.kindless(): q.put(PARENT_ID, 0, after=CLASS)
                G.append(q)
            for o in G:
                if o.cls == SCENE_OF: o.put(FILE, s.scene_name(model, o.val(FILE)))
            W.add(G, -1, tag); p['actor'] = tag

        # until 2020 the magic places ask for one breed by its name, so ours are added there
        no = {p['breed_id']: p['refuse'] for p in placed if p['refuse'] and p['breed_id'] == nb + p['n']}; ids = [nb + p['n'] for p in placed if p.get('magic') or p.get('native') and 112 in p['items'] and p['breed_id'] == nb + p['n']]
        if ids:
            for o in W.objs:
                for x in o.r:
                    if x.d is None or b'== "JorvikPrehistoric"' not in x.d or b'global/MagicAreas/ChangeTo' not in x.d: continue
                    q = re.search(rb'ChangeTo\w+\.Start\(\);', x.d)
                    if q: x.d, x.v = x.d.rstrip(b'\0') + b''.join(b'\nif ( global/Horse.GetHorseType() == %d ) { global/MagicAreas/%s }' % (k, q[0]) for k in ids) + b'\0', None

        full = lambda f: P.files[f][3]
        # the hairdresser: the regular coat of a magic horse can have another mane, its magic form gets the game's own yellow line instead, and so does every horse of ours with only one hairstyle
        play = next((f for f in (PLAY, *(f for f in P.sized('.scene')[:400] if f != PLAY)) if P.has(f) and b'"CANT_CHANGE_HAIR_ON_HORSE"' in P.read(f)), None) if no else None
        if play:
            Q = Scene(P.read(play)); hit = False
            for o in Q.objs:
                for x in o.r:
                    if x.d is None or b'"CANT_CHANGE_HAIR_ON_HORSE"' not in x.d or b'GetHorse' not in x.d: continue
                    say = b'global/InfoTextWindow4_NoDelays/TextCenter.SetDataString("CANT_CHANGE_HAIR_ON_HORSE");\n\t\tglobal/InfoTextWindow4_NoDelays.Start();\n\t\tthis/StopFlag.SetDataInt(1);'
                    x.d = b''.join((b'if ( global/Horse.GetHorseType() == %d )\n{\n\tif ( global/Horse.IsHorseAppearanceMagical() == 1 )\n\t{\n\t\t%s\n\t}\n\treturn;\n}\n' if how == 'magic' else b'if ( global/Horse.GetHorseType() == %d )\n{\n\t\t%s\n\treturn;\n}\n') % (k, say) for k, how in no.items()) + x.d.lstrip(); x.v = None; hit = True
            if hit: files[full(play)] = Q.save()
        if events: files[full(s.calendar())] = s.plan(Scene(P.read(s.calendar())), events)
        files[full(s.lists['horses'])] = H.save(); files[full(s.lists['items'])] = I.save(); files[full(s.lists['world'])] = W.save()
        if words:
            for f in list(P.files):
                if re.fullmatch(r'translation..\.text', f): files[full(f)] = texts.put(P.read(f), words)
        import quests; quests.lock(s, files, placed); return files      # (it needs this file itself)

    def refuses(s, p, part):                   # what the hairdresser says no to: 'all', only the 'magic' form, or nothing. The game's own horses are the game's own matter, unless they have a single mane
        if p.get('native') and not part: return 'all' if p['native'].get('single') else ''
        return 'all' if not part.get('styles') else 'magic' if p.get('magic') else ''

    def since(s):
        """the release the game's oldest always-there horses are for sale from"""
        return min((o.val(TAG) for o in s.sales if o.val(TAG) and not (o.get(TAG_NAME) and o.get(TAG_NAME).d is not None)), default=1)

    def kind_differs(s, a, b): return False

    def settings(s, r, v):
        """everything else in the buying window; what is not given stays as with the breed"""
        for k, h in STATS.items():
            if v.get(k) is None: continue
            x = r.get(h)
            if k in WHOLE:
                if x or v[k]: field(r, h, int(v[k]))
            elif x or v[k]: field(r, h, struct.unpack('<I', struct.pack('<f', v[k]))[0], 0x0A03)
        if 'gear' not in v: return
        for k, (h, slot) in GEAR.items():
            n = int(v['gear'].get(k) or (436 if k == 'shoes' else 0)); L = [i for i, x in enumerate(r.r) if x.h == KEY]
            if not L:
                if r.get(h) or n: field(r, h, n)
                continue
            i = next((i for i in L if r.r[i].v == slot), None)        # the newest games keep a list of slots
            if i is not None: r.r[i + 1].v = n or r.r[i + 1].v
            elif n:
                a = L[0] - 1; group, key, val = (r.r[a + j].copy() for j in range(3)); key.v, val.v = slot, n
                for j, x in enumerate((group, key, val) if slot else (group, val)): r.insert(a + j, x)

    # ---- the horse itself: skeleton, shape, animations and scene, made from the library
    def donor(s, m, today=True):               # today: has its skeleton the reins of today (Model.made)? If not it takes no scene of theirs
        P = s.packs; own = re.match(r'gh(?:orse)?(\d+)', m['id']); L = (['gh' + own[1]] if own else []) + ([m['lend'][0].split('_')[0]] if m.get('lend') else []) + [r for r in [(m.get('rig') or [''])[0].split('_')[0]] if re.fullmatch(r'gh\d+', r)] + (['gh106', 'gh101', 'gh85', 'gh71'] + ['gh57'] * (s.marks() > 0)) * (m.get('gen') == '3') + list(next(v for k, v in KIN.items() if m['id'].startswith(k)))
        f = {'genbear': 'fo_bear_keypose.scene', 'stag': 'fo_stag_keypose.scene', 'moose': 'fo_moose_keypose.scene', 'yulegoat': 'fo_yulegoat_keypose.scene'}.get(m['id'])      # an animal this game has itself: everything as the game does it
        if f and P.has(f):
            S = Scene(P.read(f)); mesh = S.objs[0].val(fit.MESH, '')
            if P.has(mesh + '.psm') and P.has(mesh + '.pme') and any(o.name == 'PlayerPosition' for o in S.objs): return L[0], S, mesh, True
        for g in L:
            f = 'fo_ghorse%s_keypose.scene' % g[2:]
            if P.has(f):
                S = Scene(P.read(f)); mesh = S.objs[0].val(fit.MESH, '')
                if not today and not s.bends() and s.marks() and models.mark(P.read(mesh + '.psm')): continue
                if P.has(mesh + '.psm') and P.has(mesh + '.pme'): return g, S, mesh, bool(own) and g == 'gh' + own[1]
        raise ValueError('No horse was found in these game files')

    def seats(s, lib):                         # whether this game has horses that carry the rider on a bone of its own
        if not hasattr(s, '_seats'):
            with open(os.path.join(lib, 'seats.json')) as f: L = [k for k, v in json.load(f).items() if (v.get('PlayerPosition') or [''])[0].startswith('playerAttachment')]
            s._seats = any(s.packs.has('fo_ghorse%s_keypose%s' % (k[2:], e)) for k in L for e in ('.scene', '.pxo'))
        return s._seats

    def knows(s):                              # the special animations this game can play: the newest ones have a list of them, the others take any trick by the name its breed gives it
        if not hasattr(s, '_knows'):
            t = s.packs.read('horse_sm.xml').decode('latin-1') if s.packs.has('horse_sm.xml') else ''; L = {*re.findall(r'<string key="map.value">(\w+)</string>', t)}
            s._knows = {'trick': L, 'gait': L} if 'Tolt' in L else {'trick': None, 'gait': ('Tolt',)}
        return s._knows

    def specials(s, r, m, lib, like=None):     # the breed says which trick its horses do, and whether they have a gait of their own. like: the game's own horse stays as it is, also under another breed
        do = fit.special(m, s.knows())
        if like is not None:
            L = like.r; do = {}; k = next((k for k, x in enumerate(L) if x.h == B_TRICK), None); g = next((k for k, x in enumerate(L) if x.h == B_GAIT), None)
            if k is not None and L[k + 1].v == 1 and L[k + 2].d and L[k + 2].text: do['trick'] = L[k + 2].text, ''
            if g is not None and next((x.v for x in L[g + 1:g + 3] if x.h == B_ON), 0): do['gait'] = 'Tolt', next(iter(fit.special(m, {'trick': (), 'gait': None}).values()), ('', ''))[1]
        i = next((i for i, x in enumerate(r.r) if x.h == B_TRICK), None); g = next((i for i, x in enumerate(r.r) if x.h == B_GAIT), None)
        if i is not None and r.r[i + 1].v == 1 and r.r[i + 2].h == 0: x = r.r[i + 2]; n = do['trick'][0] if 'trick' in do else ''; x.t, x.d, x.v = 0x0204, n.encode() + b'\0', None
        if g is not None:
            j = next((j for j in range(g + 1, g + 3) if r.r[j].h == B_ON), None)
            if j: r.r[j].v = int('gait' in do)
            elif 'gait' in do: r.insert(g + 2, Rec(B_ON, 1, 0x0A0E))
        if any(b.get(fit.B_LOUD) for b in s.breeds):
            with open(os.path.join(lib, 'specials.json')) as f: loud = 'gait' in do and do['gait'][1] in json.load(f)['loud']
            if loud: r.put(fit.B_LOUD, 0x3F800000, after=B_GEN, t=0x0A03)
            elif r.get(fit.B_LOUD): r.drop(r.get(fit.B_LOUD))

    def limits(s): return (90 if s.horses.kind == 1 else 140), (60 if s.packs.has('gh60_keypose.psm') else 45)      # what one part may have: never more than the game's own horses of that time (from 2020 up to 61, before 46)

    @property
    def newest(s):                             # from 2025 on: a horse for sale itself waits for its event
        if not hasattr(s, '_newest'): s._newest = Scene(s.packs.read(s.lists['horses'])).kind == 5
        return s._newest

    def parts_known(s): return {o.val(I_PART) for o in s.items().objs if o.cls == ITEM and o.val(I_PART)}

    def items(s):
        if not getattr(s, '_items', None): s._items = Scene(s.packs.read(s.lists['items']))
        return s._items

    def model(s, lib, m, tag, layout, style, second=None):
        """-> files, {'body': mesh name, 'hair': mesh name, 'body2', 'hair2'}, name of the scene. m: the catalogue's entry; style: which hairstyle;
        layout: {'body': (sources, uvs, corners), 'hair': ...} or None for the game's own; second: (m, layout, style) of the magic horse"""
        if tag in getattr(s, 'made', {}): F, part, name = s.made[tag]; return dict(F), json.loads(json.dumps(part), object_hook=numbers), name       # made before: nothing about its shape has changed
        P = s.packs; M = mix.load(lib, m); known = s.parts_known(); part = {'body': 'HorseBody'}; L = m['parts']; layout = layout or {}
        M.shape('HorseBody', [i for i, p in enumerate(L) if p['k'] == 'body'], layout.get('body')); body = M.parts[0]; free = ['HorseHair'] + ['HorseHair%d' % i for i in range(2, 38)]
        def hair(X, lay, st, taken):
            H = [i for i, p in enumerate(X.m['parts']) if p['k'] == 'hair' and (p['y'] == st or X.m.get('all') or p.get('all'))]
            if not H: return None
            n = X.m['parts'][H[0]]['n']; n = n if n in known and n not in taken else next(f for f in free if f in known and f not in taken); X.shape(n, H, lay.get('hair')); return n
        g, S, mesh, same = s.donor(m, bool(M.made())); kit = M.tack(known, second and second[0]['id'])
        part['hair'] = hair(M, layout, style, ()); own = {part['hair']}
        if second:                             # the magic form: its body and mane lie in the same skeleton, in the game's second place for a body
            m2, l2, st2 = second; X = mix.load(lib, m2); X.shape('HorseBody21', [i for i, p in enumerate(m2['parts']) if p['k'] == 'body'], (l2 or {}).get('body')); part['body2'] = 'HorseBody21'; part['hair2'] = hair(X, l2 or {}, st2, own | {p['n'] for p in L}); own.add(part['hair2'])
            both = fit.onto(M, X); M.parts += both; b2 = both[0]; n = len(body.V); fit.clear(kit, models.Part('', body.V + b2.V, list(body.I) + [i + n for i in b2.I]), bridles=.003)      # one set of tack for both forms
        for y in dict.fromkeys(p['y'] for p in L if p['k'] == 'hair' and not m.get('all') and not p.get('all')):      # the other hairstyles, for the game's hairdresser
            n = next(p['n'] for p in L if p['y'] == y and p['k'] == 'hair')
            if y == style: continue
            if n not in known or n in own: n = next((f for f in free if f in known and f not in own), None)
            if n: M.shape(n, [i for i, p in enumerate(L) if p['k'] == 'hair' and p['y'] == y], (layout.get('hairs') or {}).get(y)); own.add(n); part.setdefault('styles', {})[y] = n
        M.parts += [p for p in kit if p.name not in own]; M.helpers(fit.named(S, M)); M.reins(); y = getattr(s, 'year', 2018); M.soon = 'touch' if y == 2016 else y < 2016; same or M.sit(P.has('fo_ghorse28_keypose.scene'), s.seats(lib), s.climbs and models.Model(lib, m).small() and (s.climbs if s.climbs == 'left' else True)); most, each = s.limits(); new = s.bends(); day = s.marks(); M.most = day or 3; now = not new and day and models.mark(P.read(mesh + '.psm')) and M.made(); new or now or M.hang(bends(lib, 'reins')); new or M.grow(); M.fewer(most - 8 * (not new), each); M.V = [] if now else M.V; new or g == re.sub(r'^gh(?:orse)?(\d+).*', r'gh\1', m['id']) and M.lies(P.read(mesh + '.psm')) or now and M.lies(P.read('gh44_keypose.psm'), False) or M.steer(bends(lib, m['id']), models.today(lib) if now else bends(lib, 'axes')); M.order(); M.drape(); name = tag + '_KeyPose'; an = tag
        M.halts = not same and not P.has('gh57_break.pan'); M.lively = not same and not P.has('gh98_break.pan')      # do the game's own horses trot to a halt (from 2020 on), or catch themselves after a jump (from 2025 on)?
        clips = fit.scene(S, M, name, an, same, s.knows()); same or fit.heads(S, M, lib, g); files = {name + '.psm': M.psm(name), name + '.pme': M.pme(name), 'Scene\\FO_%s_Keypose.scene' % tag: S.save()}
        for a, c in clips.items(): files[a + '.pan'] = M.pan(c, a, name, {M.bones[i]: t for i, t in M.level(c).items()} if a.lower().endswith('_keypose') else {})
        for p in M.parts:                      # the game drops the whole horse when a part has no material of its own name
            if not P.has(p.name.lower() + '.pmt'):
                like = 'HorseBody' if 'body' in p.name.lower() else 'HorseHair'; files[p.name + '.pmt'] = pictures.pmt(p.name, like == 'HorseHair', False, like)
        return files, part, 'FO_%s_Keypose' % tag

    def scene_name(s, model, like): return model + ('.pxo' if (like or '').lower().endswith('.pxo') else '.scene_xml')

    def calendar(s):                           # the file with the game's events
        if not getattr(s, '_calendar', None):
            for f in (EVENTS, *(f for f in s.packs.sized('.scene')[:600] if f != EVENTS)):
                if s.packs.has(f) and any(o.cls == PLAN for o in Scene(s.packs.read(f)).objs): s._calendar = f; break
            else: raise ValueError('This version of the game has no way to show a horse in one release only')
        return s._calendar

    def releases(s):
        """the releases this game knows events for"""
        m = next(o for o in Scene(s.packs.read(s.calendar())).objs if o.cls == PLAN); return sorted(m.r[i].v for i, _ in s.weeks(m))

    def weeks(s, m):                           # [(place of the number of a release, place of the group with its events)]
        return [(i, next(k for k in range(i, min(i + 6, len(m.r))) if m.r[k].h == RUNS)) for i in range(len(m.r) - 2) if m.r[i].h == KEY and m.r[i].d is None and m.r[i + 1].h == VALUE and m.r[i + 1].t == 0x100]

    def plan(s, E, events):
        """events of our own: [(name, thing of the game it moves, releases, height)]. Until 2023 an event's script moves the horse, the way the game's own events
        bring their horses; from 2025 on the horse itself waits for the event"""
        a = next(i for i, o in enumerate(E.objs) if o.cls == PLAN); m = E.objs[a]; L = [o for o in E.objs if o.cls == EVENT and o.parent == a]; n = max(o.id for o in E.objs if o.cls == EVENT)
        if E.kind != 5: L = [o for o in L if sum(x.h == SCRIPT for x in o.r) == 1 and any(x.h == WHEN and x.text == 'OnRecurringEventActivated' for x in o.r) and not any(x.t == 0x0402 or x.h == 0 and x.d is not None for x in o.r)]
        like = min(L, key=lambda o: len(o.r)); at = {m.r[i].v: g for i, g in s.weeks(m)}; add = {}; new = []; moved = {}; i = 0
        for name, thing, releases, y in events:
            n += 1
            for r in releases:
                if r not in at: raise ValueError('This game has no release %d.' % r)
                add.setdefault(at[r], []).append((n, r))
            o = like.copy(); o.parent = -1; o.put(ID, n); o.put(NAME, name)
            if E.kind != 5: o.put(SCRIPT, y if isinstance(y, str) else 'global/%s.SetPositionY(%.3f);' % (thing, y))
            E.add([o], a, name + 'event')
        while i < len(m.r):                    # into the list of every release, first
            moved[i] = len(new); new.append(m.r[i])
            if i in add:
                g = i; k = len(add[g])
                if i + 1 < len(m.r) and m.r[i + 1].h == COUNT: i += 1; m.r[i].v += k; moved[i] = len(new); new.append(m.r[i])
                else: new.append(Rec(COUNT, k, 0x0A02))
                for e, r in reversed(add[g]): new += [Rec(0, m.base + g, 0x100), Rec(WHICH, e, 0x0A02), Rec(FIRST, r, 0x0A02), Rec(LAST, r, 0x0A02)]
            i += 1
        for r in new[1:]:
            if r.t == 0x100 and r.v is not None and m.base <= r.v < m.base + len(m.r): r.v = m.base + moved[r.v - m.base]
        m.r[:] = new; return E.save()

    def event_releases(s, name):
        """the releases this event of the game runs in; None: the game has no event of that name"""
        E = Scene(s.packs.read(s.calendar())); m = next(o for o in E.objs if o.cls == PLAN); n = {o.id for o in E.objs if o.cls == EVENT and o.name == name}; W = s.weeks(m); out = set()
        if not n: return None
        for (i, g), e in zip(W, [i for i, _ in W[1:]] + [len(m.r)]):
            if any(x.h == WHICH and x.v in n for x in m.r[g:e]): out.add(m.r[i].v)
        return out

    def starts(s):                              # {name: the release from which on it is there}, a list in the calendar
        out = {}
        for o in Scene(s.packs.read(s.calendar())).objs:
            n = None
            for r in o.r:
                if r.h == 0x038351b9: n = r.text
                elif r.h == 0x035c1035 and n: out[n] = r.v; n = None
        return out

    def example(s):                            # a horse for sale somewhere in the game, with everything around it
        for f in (*SHOPS, *(f for f in s.packs.sized('.scene')[:3000] if f not in SHOPS and f not in s.lists.values())):
            if s.packs.has(f) and struct.pack('<I', SHOWN) in s.packs.read(f):
                S = Scene(s.packs.read(f))
                for i, o in enumerate(S.objs):
                    if o.cls == SHOWN:
                        G = S.take(i)
                        if len(G) > 15 and any(x.cls == SCENE_OF for x in G): return G
        raise ValueError('No horse for sale was found in these game files')

    def write(s, placed, mark, lib=None, cat=None):
        files = s.build(placed, mark, lib, cat); files = s.packs.write(files); table.update(s.table, files, s.packs.at); servers.update(s.client, placed)
        return files
