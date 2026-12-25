# Horses the chosen game has itself: when a preset is used as it is, the game's own shape, coat, mane and animations are taken instead of new files.
import json, os, re, struct, zlib
import models
from PIL import Image, ImageChops

SCENES = {'gh3': r'fo_gh3_keypose\w*', 'gh22': r'fo_gh3_keypose\w*', 'gh4': r'fo_ghorse3_keypose'}      # the first ones have other names in the game; the first horses got a new shape under the old name in 2017


def scene(m):
    """what the game calls the file of this model"""
    if m in SCENES: return SCENES[m]
    q = re.fullmatch(r'gh(?:orse)?(\d+)(old)?(_\w+)?', m)
    if not q or q[1] == '3': return None
    return r'fo_ghorse%s_keypose' % q[1] if not q[3] else r'fo_ghorse%s(%s_keypose|_keypose%s)' % (q[1], q[3], q[3])


def corners(d):
    """how many corners the coat of a shape has (.pme)"""
    n = 0; end = 0
    for q in re.finditer(rb'\x04\x00\x00\x00([\x12\x52])\x01\x00\x00', d):
        a = q.start()
        if a < end or a + 16 > len(d): continue
        v, c = struct.unpack_from('<II', d, a + 8); e = a + 16 + 2 * c + (32 if q[1] == b'\x12' else 36) * v
        if not 0 < v < 65536 or not c or c % 3 or e > len(d): continue
        near = d[max(0, a - 420):a]; L = [m for m in re.finditer(rb'[A-Za-z][A-Za-z0-9_ ]{2,}', near) if m.start() >= 4 and struct.unpack_from('<I', near, m.start() - 4)[0] == len(m[0])]; end = e
        if L and L[-1][0].lower() == b'horsebody': n += c
    return n


def fits(G, m, f, model):
    """is the shape in this game the one of the library?"""
    G.shapes = getattr(G, 'shapes', {}); k = base(model)
    if k not in G.shapes:
        try: G.shapes[k] = corners(G.packs.read(G.mesh_of(model) + '.pme'))
        except (KeyError, ValueError, StopIteration, IndexError, struct.error): G.shapes[k] = 0
    n = sum(p['c'] for p, q in zip(m['parts'], f['parts']) if p['k'] == 'body' and q >= 0); return abs(G.shapes[k] - n) < .08 * n


def small(im): return im.convert('RGBA').resize((128, 128), Image.BOX)


def differs(a, b):
    """how much two pictures (made small) differ in the places where they differ most, and altogether (0..255)"""
    d = ImageChops.lighter(ImageChops.difference(a.convert('RGB'), b.convert('RGB')).convert('L'), ImageChops.difference(a.getchannel('A'), b.getchannel('A'))); L = sorted(d.getdata()); return L[-40], sum(L) / len(L)


def wears(m, f, k, y=None):
    """the one picture and the one mesh a form has for its coat or for a hairstyle -> (picture, mesh); None when it takes more than that, which the game's own horse does not have"""
    on = [i for i, p in enumerate(m['parts']) if p['k'] == k and (k == 'body' or p['y'] == y or m.get('all') or p.get('all')) and f['parts'][i] >= 0]; use = {f['parts'][i] for i in on}; mesh = {m['parts'][i]['n'] for i in on}
    return (use.pop(), 'HorseBody' if k == 'body' else mesh.pop()) if len(use) == 1 and (k == 'body' or len(mesh) == 1) else None


def styles(m): return [] if m.get('all') else list(dict.fromkeys(p['y'] for p in m['parts'] if p['k'] == 'hair' and not p.get('all')))


def find(G, cat, lib, h, flat=lambda i, k, y: 1):
    """-> the game's own horse with the shape of this one, and what it needs of ours: {'sale', 'breed', 'model', 'items': {slot: number} (things the game has itself),
    'part': {'body', 'hair', 'styles', 'body2', 'hair2'} (meshes of the things to be made), 'mat': {the same: name of the game's picture or None: ours}, 'cut': {...: how much wider our picture is than the game's}},
    or None: this game does not have that horse. flat: tells the last one, or None when the two sides of the horse are painted differently, which only a shape of ours can show"""
    F = h['forms']; f = F[0]
    if any('~' in x['model'] or cat[x['model']].get('mixed') for x in F) or scene(f['model']) is None: return None
    if f['model'] == 'gh4' and getattr(G, 'year', 9999) < 2016: return None      # the game's own file of this one stops the 2014 game as soon as certain others stand near it (also its own ones)
    m = cat[f['model']]; m2 = cat[F[1]['model']] if len(F) > 1 else None; coat = wears(m, f, 'body'); mane = wears(m, f, 'hair', f.get('style'))
    if not coat or not mane: return None
    items, sales = G.stock(); name = re.compile(scene(f['model']))
    def names(M, k, q):                        # what the game may call this picture, when it is one of the library's as it came
        t = q.get('preset'); return [x for e in M[k] if t and e['t'] == t for x in (e['n'], *(e.get('a') or []))]
    def given(M, k, q, mesh):                  # -> (item, material) the game has for it
        for n in dict.fromkeys(names(M, k, q)):
            i = next((i for i, x in items.items() if x[0].lower() == n.lower() and x[1].lower() == mesh.lower()), None)
            if i and alike(G, lib, n, q['preset']): return i, items[i][0]
        return None, None
    coats = {x.lower() for x in names(m, 'body', f['pics'][coat[0]])}; manes = {x.lower() for x in names(m, 'hair', f['pics'][mane[0]])}; magic = {x.lower() for e in m2['body'] for x in (e['n'], *(e.get('a') or []))} if m2 else (); best = None
    for s in sales:
        i = s['items']; b = items.get(i.get(12))
        if not b or not name.fullmatch(base(s['model'])) or not fits(G, m, f, s['model']): continue
        if m2:
            q = [items.get(i.get(k)) for k in (112, 111)]; w = wears(m2, F[1], 'hair', F[1].get('style'))
            if None in q or not w or not wears(m2, F[1], 'body') or q[0][0].lower() not in magic or q[1][1].lower() != w[1].lower(): continue
        if not (items.get(i.get(11)) or ('', ''))[1].lower() == mane[1].lower() and not G.has_part(s['model'], mane[1]): continue
        k = (b[0].lower() not in coats, (items.get(i.get(11)) or ('',))[0].lower() not in manes, s['breed'] != h.get('breed'), bool(i.get(112)) != bool(m2), s['tag'], s['id'])
        if best is None or k < best[0]: best = k, s
    if not best: return None
    if getattr(G, 'year', 9999) < 2018 and models.Model(lib, m).lands(G.climbing(best[1]['breed'])) < -.03: return None      # the old games throw the player into the air when their own horse lets him down under the ground; ours does not
    s = best[1]; i = s['items']; o = dict(sale=s['id'], breed=s['breed'], model=s['model'], items={}, part={}, mat={}, cut={}); L = {}
    def ours(key, form, k, y, mesh, mat):
        o['part'][key] = mesh; o['mat'][key] = mat
        if not mat:
            c = flat(form, k, y)
            if c is None: raise ValueError
            o['cut'][key] = c
    try:
        n, _ = given(m, 'body', f['pics'][coat[0]], items[i[12]][1])
        if n: o['items'][12] = i[12] if items[i[12]] == items[n] else n
        else: ours('body', 0, 'body', None, items[i[12]][1] or 'HorseBody', None)
        for y in styles(m):                    # its hairstyles, as far as the game's shape has them
            w = wears(m, f, 'hair', y)
            if w and (y == f.get('style') or G.has_part(s['model'], w[1])): L[y] = (*w, *given(m, 'hair', f['pics'][w[0]], w[1]))
        a = L.pop(f.get('style'), None) or (*mane, *given(m, 'hair', f['pics'][mane[0]], mane[1]))
        if a[2] and o['items'].get(12) and all(x[2] for x in L.values()):      # nothing of ours in it. The hairdresser says no when there is no other mane with this picture
            o['items'][11] = a[2]; o['single'] = not L and not any(x[0].lower() == a[3].lower() and x[1].lower() != a[1].lower() and G.has_part(s['model'], x[1]) for x in items.values())
        else:
            ours('hair', 0, 'hair', f.get('style'), a[1], a[3]); st = {}
            for y, x in L.items():
                if x[0] == a[0]: st[y] = x[1]; continue
                k = 'style%d' % y; ours(k, 0, 'hair', y, x[1], x[3]); st[y] = o['part'].pop(k)
            if st: o['part']['styles'] = st
        if m2:
            for slot, key, k, w in (112, 'body2', 'body', wears(m2, F[1], 'body')), (111, 'hair2', 'hair', wears(m2, F[1], 'hair', F[1].get('style'))):
                x = items[i[slot]]; n, _ = given(m2, k, F[1]['pics'][w[0]], x[1])
                if n: o['items'][slot] = n
                else: ours(key, 1, k, F[1].get('style'), x[1], None)
    except ValueError: return None
    return o


def alike(G, lib, n, t):
    if not hasattr(G, 'known'):
        try:
            with open(os.path.join(lib, 'native.json')) as f: G.known = json.load(f)      # made by source/build/native.py
        except OSError: G.known = {}
    P = G.packs; return t in G.known and P.has(n + '.pmt') and P.has(n + '.pte') and zlib.crc32(P.read(n + '.pte')) in G.known[t]


def base(f): return re.sub(r'\.(pxo|scene_xml|scene)$', '', (f or '').lower())
