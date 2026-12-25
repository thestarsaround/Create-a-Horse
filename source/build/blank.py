# One white picture for every texture of every model, so a model can be shown (and hairstyles without a picture filled in) without the 2.5 GB of Create a Horse -> library/blank/<texture id>.webp
# Run: python blank.py        (needs Create a Horse's library next to this folder)
import json, multiprocessing as mp, os
from PIL import Image, ImageChops, ImageStat
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(HERE, '..', '..', 'library'); TEX = os.path.join(HERE, '..', '..', '..', 'Create a Horse', 'library', 'textures')


def of(m, w):                                  # the pictures of the horse a model is shown with first: an ordinary one, all of whose hairstyles have a picture
    return {w['b'], *(t for i in range(len(m['styles'])) for t in [hair(m, w['h'], i)] if t), *(t for t in (w.get('o') or {}).values() if t)}


def lights(m, w):                              # pictures that are nothing but light (aurora): white would be a solid block, so they keep how bright they are
    o = w.get('o') or {}; return {t for i, p in enumerate(m['parts']) if p.get('g') or p.get('tr') for t in [o[str(i)] if str(i) in o else hair(m, w['h'], p['y'])] if t}


def first(m):
    B = {e['t']: e for e in m['body']}
    if m['id'] == 'gh22': return m['whole'][0]         # its first 01 is covered in stars
    return min(m['whole'], key=lambda w: ('magic' in (m['id'] + B[w['b']]['n']).lower()) * 8 + bool(B[w['b']].get('mg')) * 4 + bool(w.get('bare')) * 3 + (not B[w['b']]['n'].endswith('01')))


def magic(m):                                  # and for the second form of a magic horse, where the model has one of its own (wings, horns, ...)
    B = {e['t']: e for e in m['body']}; f = first(m)
    if '_magic' not in m['id'] and not (f.get('o') and m['id'] != 'gh58'): return None
    return next((w for w in m['whole'] if B[w['b']]['n'].lower().endswith('_magic')), None)


def hair(m, h, i):
    if h.get(str(i)): return h[str(i)]
    e = [e for e in m['hair'] if i in (e.get('s') or [])]; return e[0]['t'] if e else None


def white(t):
    t, light = t
    f = os.path.join(TEX, t + '.png')
    if not os.path.exists(f): return t
    im = Image.open(f).convert('RGBA'); im.thumbnail((1024, 1024), Image.LANCZOS); a = im.getchannel('A'); g = im.convert('RGB').convert('L'); s = ImageStat.Stat(g, a.point(lambda x: 255 if x > 60 else 0)); mean = s.mean[0] if s.count[0] else 128; dev = max(8, s.stddev[0] if s.count[0] else 30)
    g = g.point(lambda x: x * 7 // 10 if light else int(max(120, min(250, 222 + (x - mean) * 20 / dev)))); o = Image.merge('RGBA', (g, g, g, a)); os.makedirs(os.path.join(LIB, 'blank'), exist_ok=True); o.save(os.path.join(LIB, 'blank', t + '.webp'), quality=82, method=4)


if __name__ == '__main__':
    p = os.path.join(LIB, 'catalogue.json'); C = json.load(open(p, encoding='utf8')); T = set(); L = set()
    for m in C['models'] + C['old']:
        w = first(m); x = magic(m); m['first'] = w['k']; T |= of(m, w); m.pop('magic', None); L |= lights(m, w)
        if x: m['magic'] = x['k']; T |= of(m, x); L |= lights(m, x)
    with mp.Pool(8) as q: miss = [x for x in q.map(white, [(t, t in L) for t in sorted(T)], 4) if x]
    json.dump(C, open(p, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); print(len(T), 'pictures, missing:', miss)
