# Where the rider sits on every horse, where the feet go, the saddlebag hangs... -> library/seats.json   {id: {marker: [bone, place, turn]}}
# The games hang markers on the bones of every horse, each horse has its own. They are for horses a version of the game does not know: those it knows keep that game's own.
# Run: python seats.py <client folder of 2026> [of 2025, 2018 ...]
import json, math, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import fit, models
from packs import Packs
from scene import Scene
LIB = os.path.join(HERE, '..', '..', 'library'); CAT = json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models']; SRC = json.load(open(os.path.join(HERE, 'tack_sources.json'), encoding='utf8'))
MOVE = {'bouncy': (-.36, -.14), 'yulegoat': (-.03, -.16)}       # up, ahead: the dip in the toy's back, room for the horns
MARKS = 'PlayerPosition', 'SaddlePosition', 'LfootPos', 'RfootPos', 'BackOnHorse', 'HorseSaddleBagRight'
SIZE = {'moose': 1.2, 'yulegoat': 2}      # as in the ride files of the game
ANIMAL = {'yulegoat': 'fo_yulegoat_keypose', 'genbear': 'fo_bear_keypose', 'stag': 'fo_stag_keypose', 'moose': 'fo_moose_keypose', 'reindeer': 'fo_deerhorse'}


def mat(p, q):                                 # turn and place as a matrix of row vectors, as the bones have it
    x, y, z, w = models.unit(q); return [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 0, 2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 0, 2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y), 0, *p, 1]


def scenes(P):                                 # {mesh: (file, {marker: (bone, place, turn)})}
    out = {}
    for f in sorted(P.files, key=lambda f: (not re.match(r'fo_ghorse\d+_keypose', f), f)):
        if not re.match(r'fo_.*\.scene$', f) or b'PlayerPosition' not in (d := P.read(f)): continue
        try: S = Scene(d)
        except Exception: continue
        root = S.objs[0]; m = str(root.val(fit.MESH, '') or '').lower() if root.cls == fit.SKELETON else ''; got = {}
        for o in S.objs:
            if str(o.name) in MARKS and o.parent >= 0 and S.objs[o.parent].cls == fit.BONE and str(o.name) not in got:
                g = lambda h, n, e: struct.unpack('<%df' % n, o.get(h).d) if o.get(h) and o.get(h).d else e
                got[str(o.name)] = S.objs[o.parent].name, g(fit.POS, 3, (0, 0, 0)), g(fit.TURN, 4, (0, 0, 0, 1))
        if 'PlayerPosition' in got: out.setdefault(f[:-6], got); (m and out.setdefault(m, got))
    return out


class All:
    def __contains__(s, n): return True


def place(P, G, p):                            # a point of the body, moved with the bones
    o = [0, 0, 0]
    for b, w in p[3]:
        a = models.move(p[0], models.mul(P.bones[b].ibm, G[b]))
        for c in range(3): o[c] += a[c] * w
    return o


def middle(M, G, parts): return {p.name: [sum(x[c] for x in L) / len(L) for c in range(3)] for p in parts for L in [[place(M, G, v) for v in p.V]]}
def still(M): L = [c for c in M.clips() if re.search('(?i)_(bounce)?idle$', c)] or list(M.clips()); return M.pose(min(L, key=len))
def saddles(M): return [p for p in M.tack(All()) if re.match('(?i)horsesaddle(?!bag)', p.name)]
def bone(M, n): L = [i for i, b in enumerate(M.bones) if b.old == n] or [i for i, b in enumerate(M.bones) if b.name == models.OLD.get(n, n)] or [i for i, b in enumerate(M.bones) if b.old.lower().endswith(n.lower())]; return L[0] if L else None


if __name__ == '__main__':
    G = []; out = {}; miss = []; by = {m['id']: m for m in CAT}
    for c in sys.argv[1:]: P = Packs(c); G.append(scenes(P)); print(c[-30:], len(G[-1]), 'with a rider', flush=True)
    for m in CAT:
        i = m['id']; n = re.match(r'gh(?:orse)?(\d+)', i); want = ([ANIMAL[i]] if i in ANIMAL else []) + ([SRC[i][1][:-4].lower()] if i in SRC else []) + [i.lower(), i.lower() + '_keypose'] + (['fo_ghorse%s_keypose' % n[1]] if n else [])
        hit = next(((w, S[w]) for w in want for S in G if w in S), None)
        if not hit: miss.append(i); continue
        M = models.Model(LIB, m); L = {}
        for k, (b, p, q) in hit[1].items():
            j = bone(M, b)
            if j is not None: L[k] = [M.bones[j].name, *([round(x, 5) for x in v] for v in (p, q))]
        if 'PlayerPosition' not in L: print(i, 'its bone is missing', hit[1]['PlayerPosition']); miss.append(i); continue
        out[i] = L; print('%-34s own  %-28s %s' % (i, hit[0][:28], len(L)), flush=True)
    # not ridden in these games: the places of the horse its tack or its riding comes from, moved as far as the saddle (or the back) moved, both standing still
    for i in miss:
        g = next((x.split('_')[0] for x in by[i].get('lend') or [] if x.split('_')[0] in out), 'gh3' if str(by[i].get('gen')) in ('0', '1') else 'gh29'); M, L = models.Model(LIB, by[i]), models.Model(LIB, by[g]); H, K = still(M), still(L); a, b = saddles(M), saddles(L)
        both = {p.name for p in a} & {p.name for p in b}
        if both: a, b = (middle(X, Y, [p for p in Z if p.name in both]) for X, Y, Z in ((M, H, a), (L, K, b))); d = [sum(a[n][c] - b[n][c] for n in both) / len(both) for c in range(3)]; how = 'saddle'
        else:
            def back(X, Y):                    # height of the back over the middle of the spine
                X.shape('B', [k for k, p in enumerate(X.m['parts']) if p['k'] == 'body']); V = [place(X, Y, v) for v in X.parts[-1].V]; names = {b.name for b in X.bones}; s = next(k for k, b in enumerate(X.bones) if b.name == ('Spine2' if 'Spine2' in names else fit.there('Spine2', names))); z = Y[s][14]
                return [0, max(p[1] for p in V if abs(p[2] - z) < .06 and abs(p[0]) < .06), z]
            a, b = back(M, H), back(L, K); d = [0, a[1] - b[1], a[2] - b[2]]; how = 'back'
        if i in MOVE: d = [0, d[1] + MOVE[i][0], d[2] + MOVE[i][1]]
        d[0] = 0; o = {}
        for k, (n, p, q) in out[g].items():
            if k in ('LfootPos', 'RfootPos') and how == 'back': continue
            W = models.mul(mat(p, q), K[bone(L, n)]); W = [*W[:12], *(W[12 + c] + d[c] for c in range(3)), 1]; j = bone(M, n)
            if j is None: j = next(x for x, b in enumerate(M.bones) if b.name == fit.there('Spine2', {b.name for b in M.bones}))
            X = models.mul(W, models.inv(H[j])); o[k] = [M.bones[j].name, [round(x, 5) for x in X[12:15]], [round(x, 5) for x in models.quat(X)]]
        out[i] = o; print('%-34s like %-6s by its %-6s moved %.2f %.2f' % (i, g, how, d[1], d[2]), flush=True)
    for i, k in SIZE.items(): out[i]['size'] = k
    json.dump(out, open(os.path.join(LIB, 'seats.json'), 'w'), separators=(',', ':')); print(len(out), 'of', len(CAT))
