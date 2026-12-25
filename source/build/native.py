"""library/native.json: which pictures of the games look exactly like the library's ones, {picture of the library: [checksums of the game's files]}.
With it the app knows when a preset can be the game's own horse. Needs the game packs (packs.pkl, see library.py) and the converted pictures in "done".  native.py [-v]"""
import json, os, sys, zlib, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(HERE, '..', '..', 'library'); DONE = os.path.join(HERE, '..', '..', '..', '..', 'All SSO Data Files'); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'app')]
import importlib.util
q = importlib.util.spec_from_file_location('app_native', os.path.join(HERE, '..', 'app', 'native.py')); A = importlib.util.module_from_spec(q); q.loader.exec_module(A)
from PIL import Image
from meshes import VERS
from pme import read
NEAR, MEAN = 20, 5


def pictures(v):
    out = {}
    for sub in 'extracted', 'converted':
        for r, _, F in os.walk(os.path.join(DONE, v, sub)):
            for f in F:
                if f.lower().endswith('.png'): out[f[:-4].lower()] = os.path.join(r, f)
    return out


def one(a):
    n, t, L = a
    try:
        with Image.open(os.path.join(LIB, 'textures', t + '.png')) as im: mine = A.small(im)
    except OSError: return n, t, []
    out = []
    for c, p, v in L:
        with Image.open(p) as im: out.append((c, v, A.differs(A.small(im), mine)))
    return n, t, out


if __name__ == '__main__':
    cat = json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8')); want = sorted({(e['n'].lower(), e['t']) for m in cat['models'] for k in ('body', 'hair') for e in m[k] if e.get('n')}); have = {}
    for v in VERS:
        P = pictures(v)
        for n in {n for n, _ in want}:
            if n in P:
                b = read(v, n + '.pte')
                if b: have.setdefault(n, {}).setdefault(zlib.crc32(b), (P[n], v))
    with mp.Pool() as p: R = p.map(one, [(n, t, [(c, *x) for c, x in have.get(n, {}).items()]) for n, t in want], chunksize=8)
    out = {}
    for n, t, L in R:
        ok = [c for c, v, d in L if d[0] < NEAR and d[1] < MEAN]
        if ok: out[t] = sorted({*out.get(t, []), *ok})
    json.dump(out, open(os.path.join(LIB, 'native.json'), 'w'), separators=(',', ':')); D = sorted(max(d[0], d[1] * 3) for _, _, L in R for _, _, d in L)
    print(len(want), 'pictures,', len(have), 'names in the games,', len(out), 'the same; differences', [round(D[int(k * (len(D) - 1))]) for k in (.1, .3, .5, .7, .8, .9, .95, 1)])
    if '-v' in sys.argv:
        for n, t, L in R:
            for c, v, d in L:
                if d[0] > 14: print(n, t, v, [round(x, 1) for x in d])
