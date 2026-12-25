# How every horse holds its head at rest -> library/heads.json {id: [place of the bone Head, its turn, from there to the middle of the eyes, and from where that counts if the bone lies elsewhere in the head]}
# Star, head decoration, hearts and breath hang on the head: on a horse borrowed from another breed they are put where that breed has them (app/fit.py, heads).   Run: python heads.py
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import models
LIB = os.path.join(HERE, '..', '..', 'library'); out = {}; none = []
for m in json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models']:
    if m.get('mix') or not os.path.exists(os.path.join(LIB, 'rigs', m['id'] + '.rig')): continue
    M = models.Model(LIB, m); h = next((b for b in M.bones if b.name in ('Head', 'faceRig_Head')), None); E = [b.g[12:15] for b in M.bones if re.search(r'(?i)eye(ball)?(_joint\d+)?(_[LR](_JNT)?)?$', b.name) and not re.search('(?i)lid|brow', b.name)]
    if not h: none.append(m['id']); continue
    e = [0, *(sum(x[c] for x in E) / len(E) - h.g[12 + c] for c in (1, 2))] if E else [0, 0, 0]
    if e[2] < .08: e = [0, -.06, .23]; none.append(m['id'])     # no eyes of its own: as most horses hold it
    out[m['id']] = [[round(x, 5) for x in v] for v in (h.g[12:15], models.quat(h.g), e)]
import tack                                    # the horses of the older games: their heads lie on that of the old Jorvik Warmblood by the places in tack.HEADS (turned, sized and moved as one)
A = tack.HEADS['gh22']; n = len(A)
for i, B in tack.HEADS.items():
    if i not in out or i.startswith('gh'): continue
    ma, mb = ([sum(p[c] for p in X) / n for c in (0, 1)] for X in (A, B)); P = [(complex(p[0] - ma[0], p[1] - ma[1]), complex(q[0] - mb[0], q[1] - mb[1])) for p, q in zip(A, B)]; k = sum(q * p.conjugate() for p, q in P) / sum(abs(p) ** 2 for p, q in P)
    def to(y, z): w = complex(z - ma[0], y - ma[1]) * k; return w.imag + mb[1], w.real + mb[0]
    h, _, e = out['gh22'][:3]; o = to(h[1], h[2]); q = to(h[1] + e[1], h[2] + e[2]); out[i][2:] = [[0, round(q[0] - o[0], 5), round(q[1] - o[1], 5)], [out[i][0][0], round(o[0], 5), round(o[1], 5)]]; print(i, out[i][2:])
json.dump(out, open(os.path.join(LIB, 'heads.json'), 'w')); print(len(out), 'without:', none)
