"""Last step of the catalogue: the hair of the horses as the games have it.
 - the old Warmbloods wear the mane they are sold with (sold.json: sale number -> coat, mane; the same in every version from 2014 to 2026)
 - magic horses have one hairstyle, as in the game: it refuses to change theirs. Nixie keeps hers, the game has items for them
 - the four Warmbloods of generation 1 are one model: same body, same layout of the coat. The two manes of Season Riders become hairstyles of it
Finds nothing to do the second time. Run alone: python tidy.py"""
import array, gzip, hashlib, json, os, re, struct, sys
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(1, os.path.join(HERE, '..', 'app'))
STRAY = {'fa9321be275c200', 'a221ac3d0e6c200', '8d7c2743d92a200', 'e7d35768b19d200'}      # files of 2023 with the names of old manes, drawn for other shapes; no horse wears them
KEEPS = {'gh17old'}; MULTI = re.compile('aurora')
SR = ('sr_waler', 'Season Riders, long mane'), ('sr_azteca', 'Season Riders, short mane'), ('sr_parade', None)


def manes(cat, m):
    with open(os.path.join(HERE, 'sold.json')) as f: sold = {int(k): v for k, v in json.load(f).items()}
    m['hair'] = [e for e in m['hair'] if e['t'] not in STRAY]; n = 0
    for w in m['whole']:
        e = next((e for e in m['body'] if e['t'] == w['b'] and e['b'] == w.get('br', e['b'])), None); ids = e and (e.get('ids') or [e['i']] if e.get('i') else [])
        name = next((sold[i][1].lower() for i in ids or [] if i in sold), None)
        if not name: continue
        L = [h for h in m['hair'] if name in {x.lower() for x in [h['n'], *(h.get('a') or [])]}]
        if not L: continue
        t = max(L, key=lambda h: (h['n'].lower() == name and bin(h['z'] & e['z']).count('1'), bin(h['z'] & e['z']).count('1')))['t']
        if set(w['h'].values()) & {h['t'] for h in L}: continue
        w['h'] = {y: t for y in w['h']}; w['p'] = w['k'] = w['b'][:12] + '_' + hashlib.md5((t + w.get('br', '')).encode()).hexdigest()[:8]; n += 1
    print('manes as sold on', m['id'], n)


def magic(cat):
    n = 0
    for m in cat['models']:
        if m.get('all') or m['id'] in KEEPS or MULTI.search(m['id']): continue
        mg = {e['t'] for e in m['body'] if e.get('mg') or e.get('magic')}; before = {t for w in m['whole'] for t in w['h'].values()}
        for w in m['whole']:
            if w['b'] not in mg or not w['h']: continue
            y = str(w['s']); no = [i for i in range(len(m['styles'])) if str(i) != y]
            if len(w['h']) > 1: n += 1
            w['h'] = {y: w['h'][y]}
            if no: w['no'] = no
        gone = before - {t for w in m['whole'] for t in w['h'].values()}; m['hair'] = [e for e in m['hair'] if e['t'] not in gone]
    print('magic horses with their one hairstyle:', n)


def joined(out, hair, mane):
    """tail and mane beside each other in one picture"""
    a, b = (Image.open(os.path.join(out, 'textures', t + '.png')) for t in (hair, mane)); see = 'A' in a.getbands() or 'A' in b.getbands(); o = Image.new('RGBA', (512, 256)); a, b = a.convert('RGBA'), b.convert('RGBA'); o.paste(a, (0, 0)); o.paste(b, (256, 0))
    if b.size[1] < 256: o.paste(b.crop((0, b.size[1] - 1, 256, b.size[1])).resize((256, 256 - b.size[1])), (256, b.size[1]))
    t = hashlib.md5((hair + mane).encode()).hexdigest()[:12] + '200'; (o if see else o.convert('RGB')).save(os.path.join(out, 'textures', t + '.png')); return t, [512, 256, 1 if see else 0]


def warmblood(cat, out):
    import mix, models
    by = {m['id']: m for m in cat['models']}
    if 'sr_waler' not in by: return
    g = by['gh3']; C = mix.Cat({k: m for k, m in by.items()}); f = lambda *p: os.path.join(out, *p)
    raw = open(f('models', 'gh3.bin'), 'rb').read(); n, k = struct.unpack_from('<II', raw); V = array.array('f', raw[8:8 + n * 32]); I = array.array('I', raw[8 + n * 32:]); z = gzip.decompress(open(f('rigs', 'gh3.rig'), 'rb').read()); q = struct.unpack_from('<I', z)[0]; o = 4 + q; h = json.loads(z[4:o]); J, W, P = bytearray(z[o:o + n * 4]), bytearray(z[o + n * 4:o + n * 8]), z[o + n * 8:]
    if h.get('pts'): raise ValueError('points')
    for id, title in SR:
        m = by[id]; y = len(g['styles']) if title else y
        if title:
            M = mix.load(out, C['gh3~' + id]); at = struct.iter_unpack('<6f', mix.places(M)); at = list(at); b0 = M.join[0]; X = M.V[b0:]; s = len(I); new = {}
            for p in m['parts']:
                if p['k'] != 'hair': continue
                L = array.array('I'); src = open(f('models', id + '.bin'), 'rb').read(); a = struct.unpack_from('<I', src)[0]; L.frombytes(src[8 + a * 32:]); half = p['y']
                tall = .5 if half and id != 'sr_waler' else 1      # the short mane has a flat picture
                for c in L[p['s']:p['s'] + p['c']]:
                    if (c, half) not in new:
                        new[c, half] = len(V) // 8; u, v = X[c][2]; V.extend([*at[c], (u + half) / 2, v * tall]); w = sorted(X[c][3], key=lambda t: -t[1])[:4]; w = {b: sum(x for d, x in w if d == b) for b, _ in w}; t = sum(w.values()); w = [(b, round(x / t * 255)) for b, x in w.items()]; w[0] = w[0][0], w[0][1] + 255 - sum(x for _, x in w); w += [(0, 0)] * (4 - len(w)); J.extend(b for b, _ in w); W.extend(x for _, x in w)
                    I.append(new[c, half])
            g['styles'].append(title); g['parts'].append(dict(s=s, c=len(I) - s, k='hair', y=y, n='SeasonRidersHair%d' % (y - 3)))
        done = {}
        def picture(a, b):
            if (a, b) not in done:
                t, size = joined(out, a, b); cat['tex'][t] = size; H = {e['t']: e for e in m['hair']}; e = {k: v for k, v in H[a].items() if k not in ('s', 'a')}; g['hair'].append({**e, 't': t, 'a': [H[b]['n']], 's': [y]}); done[a, b] = t
            return done[a, b]
        for e in m['body']: g['body'].append(e)
        for w in m['whole']: g['whole'].append(dict(b=w['b'], h={str(y): picture(w['h']['0'], w['h']['1'])}, s=y, k=w['k']))
        if id == 'sr_waler': picture('a138d14be8f3100', '685cc5bedfda100')      # the Swedish one of the later games: same coat
        cat['old'].append(m)
    cat['models'] = [m for m in cat['models'] if m['id'] not in {i for i, _ in SR}]; every = set(range(len(g['styles'])))
    for w in g['whole']: w['no'] = sorted(every - ({int(y) for y in w['h']} or set(range(4))))
    X = [V[i::8] for i in range(3)]; g['lo'], g['hi'] = [min(x) for x in X], [max(x) for x in X]; N = len(V) // 8
    with open(f('models', 'gh3.bin'), 'wb') as F: F.write(struct.pack('<II', N, len(I)) + V.tobytes() + I.tobytes())
    with open(f('rigs', 'gh3.rig'), 'wb') as F: F.write(gzip.compress(z[:o] + bytes(J) + bytes(W) + P, 9, mtime=0))
    d = open(f('stencils', 'fit', 'gh3.bin'), 'rb').read()
    with open(f('stencils', 'fit', 'gh3.bin'), 'wb') as F: F.write(d[:k * 4] + bytes(4 * (len(I) - k)))
    print('one Warmblood of generation 1:', len(g['whole']), 'coats,', len(g['styles']), 'hairstyles')


def statue(cat):
    """the coat of 392 shared the mane of the racetrack statue"""
    m = next(m for m in cat['models'] if m['id'] == 'gh56')
    for w in m['whole']:
        if w['b'] == '6fd50e7b4f46800': w['h'] = {y: 'a0da7509ef8e400' if y == '0' else '1ebf857bee64800' for y in w['h']}


PLAIN = '8176766f'                             # a grey mane of this model with every strand to be seen
def classic(cat, out):
    """the coats of Season Riders get the Warmblood's own four manes too: its strands in the colours of their own hair, dark to dark and light to light"""
    m = next(m for m in cat['models'] if m['id'] == 'gh3'); H = {}; [H.setdefault(e['t'], e) for e in m['hair']]; B = {e['t']: e for e in m['body']}; n = 0
    pic = lambda t: Image.open(os.path.join(out, 'textures', t + '.png')); base = next(t for t in H if t.startswith(PLAIN)); p = pic(base); g = p.convert('L'); at = 0; rank = []
    raw = open(os.path.join(out, 'models', 'gh3.bin'), 'rb').read(); nv = struct.unpack_from('<I', raw)[0]; V = array.array('f', raw[8:8 + nv * 32]); I = array.array('I', raw[8 + nv * 32:])
    def worn(Y, size):                         # only where there is hair on the horse, not the ground around it
        o = Image.new('L', size); d = ImageDraw.Draw(o)
        for q in m['parts']:
            if q['k'] == 'hair' and q['y'] in Y:
                for i in range(q['s'], q['s'] + q['c'], 3): d.polygon([(V[v * 8 + 6] * size[0], V[v * 8 + 7] * size[1]) for v in I[i:i + 3]], fill=255)
        return o.filter(ImageFilter.MinFilter(5))
    h = g.histogram(worn(range(4), g.size))
    for c in h: rank.append((at + c / 2) / sum(h)); at += c
    for w in m['whole']:
        if w['s'] not in (4, 5) or '0' in w['h']: continue
        own = pic(w['h'][str(w['s'])]).convert('RGBA'); see = worn([w['s']], own.size); box = (0, 0, 512 if w['s'] == 4 else 256, 256); own, see = own.crop(box), see.crop(box)      # the short mane is a flat colour: its tail tells
        L = sorted((r * 3 + g_ * 6 + b, r, g_, b) for (r, g_, b, a), on in zip(own.getdata(), see.getdata()) if on and a > 200); k = len(L); L = L[k // 25:-(k // 100) or None]; k = len(L); S = []
        for i in range(64): q = L[i * k // 64:(i + 1) * k // 64]; S.append([sum(x[j] for x in q) / len(q) for j in (1, 2, 3)])
        S = [[sum(S[max(0, min(63, i + d))][j] for d in (-3, -2, -1, 0, 1, 2, 3)) / 7 for j in range(3)] for i in range(64)]
        lut = lambda j: [round(S[int(r * 63)][j] * (1 - r * 63 % 1) + S[min(63, int(r * 63) + 1)][j] * (r * 63 % 1)) for r in rank]
        im = Image.merge('RGB', [g.point(lut(j)) for j in range(3)])
        if 'A' in p.getbands(): im.putalpha(p.getchannel('A'))
        t = hashlib.md5(('classic2' + base + w['b']).encode()).hexdigest()[:15]; im.save(os.path.join(out, 'textures', t + '.png')); cat['tex'][t] = cat['tex'][base]; e = B[w['b']]
        m['hair'].append({**{k: v for k, v in H[w['h'][str(w['s'])]].items() if k not in ('i', 'ids', 'np', 'nid', 'a')}, 't': t, 'n': e['b'] + ' hair, Styles 1 to 4', 's': [0, 1, 2, 3], 'hide': 1})
        for y in range(4): w['h'][str(y)] = t
        w['no'] = [y for y in w['no'] if y > 3]; n += 1
    print('Season Riders coats with the four manes of the Warmblood:', n)


def apply(cat, out):
    for m in cat['models']:
        if m['id'] in ('gh3', 'gh22'): manes(cat, m)
    statue(cat); magic(cat); warmblood(cat, out); classic(cat, out)


if __name__ == '__main__':
    out = os.path.abspath(os.path.join(HERE, '..', '..', 'library')); p = os.path.join(out, 'catalogue.json')
    with open(p, encoding='utf8') as F: cat = json.load(F)
    apply(cat, out)
    with open(p, 'w', encoding='utf8') as F: json.dump(cat, F, ensure_ascii=False, separators=(',', ':'))
