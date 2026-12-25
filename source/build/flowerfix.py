# flowerfix.py : rigs.py finds the bones of a point by its place. For gh58's (Juniper, Willow) flowers and mushrooms that tore single ones apart: half on the hair, half on the shoulder, some in the tail even on
# the head. Here every single flower or mushroom goes along as one piece, with the bones of its middle. Run after rigs.py
import collections, gzip, json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
from models import Model, unzip
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'library')
m = next(x for x in json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models'] if x['id'] == 'gh58'); M = Model(LIB, m); f = os.path.join(LIB, 'rigs', 'gh58.rig'); h, b, o = unzip(f); b = bytearray(b); n = len(M.V)
head = {i for i, x in enumerate(M.bones) if x.name.startswith('faceRig') or x.name == 'Head'}; done = big = 0
for p in m['parts']:
    if not p['n'].startswith(('Flowers', 'Mushrooms')): continue
    I = M.I[p['s']:p['s'] + p['c']]; up = {}; spot = {}
    def top(k):
        while up.setdefault(k, k) != k: k = up[k]
        return k
    for a in range(0, len(I) - 2, 3):
        for k in I[a:a + 3]:
            up[top(k)] = top(I[a]); j = spot.setdefault(tuple(round(x, 3) for x in M.V[k][0]), k); up[top(k)] = top(j)
    G = collections.defaultdict(list)
    for k in up: G[top(k)].append(k)
    for ks in G.values():
        c = [sum(M.V[k][0][q] for k in ks) / len(ks) for q in range(3)]; size = 2 * max(math.dist(M.V[k][0], c) for k in ks)
        if size > .4: big += 1; continue
        ok = [k for k in ks if not (c[2] < -.6 and any(i in head for i, _ in M.V[k][3]))] or ks; g = min(ok, key=lambda k: math.dist(M.V[k][0], c)); done += 1
        new = [bytes(b[at + g * 4:at + g * 4 + 4]) for at in (o, o + n * 4)]
        for k in ks:
            for at, x in zip((o, o + n * 4), new): b[at + k * 4:at + k * 4 + 4] = x
    print(p['n'], len(G), 'pieces')
print(done, 'pieces,', big, 'left alone (large)')
with open(f, 'wb') as g: g.write(gzip.compress(bytes(b), 9, mtime=0))
