# Skeletons and animations for the export (the app itself never plays them).
#   library/rigs/<model>.rig   bones, rest pose and what every vertex of models/<model>.bin hangs on
#   library/anims/<set>.anim   every animation of one breed, stored once and shared by all horses that use it
#   catalogue.json             m.rig = [[set, clip], ...]: exactly the clips the game's own scene gives that horse
# Run: python rigs.py            (about two minutes)      python rigs.py gh73 gh92_magicluna     only these skeletons
import sys, os, re, struct, json, gzip, math, array, collections, multiprocessing as mp
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'Create a Horse', 'source', 'build')];   # pme.py and meshes.py are there
sys.dont_write_bytecode = True
import pme, meshes, oldgames
from deco import inv, mul, trs
U = struct.unpack_from; V = '2026'
OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'library'))
FLIP = [[-1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -1, 0], [0, 0, 0, 1]]; ONE = [[float(i == j) for j in range(4)] for i in range(4)]
# horses without a scene of their own: all animations that carry their name
FAM = {'gmeteor': 'guardianhorsemeteor', 'gstarshine': 'guardianhorsestarshine', 'gtincan': 'guardianhorsetincan', 'gconcorde': 'guardianhorseconcorde', 'nihili2': 'nihilihorse', 'acerbus': 'darkriderhorseacerbus',
       'khaan60': 'darkriderhorsekhaan', 'bouncy': 'bouncyhorse', 'donkey': 'donkey', 'cow4': 'co4', 'stag': 'genstag', 'moose': 'genmoose', 'genbear': 'genbear', 'yulegoat': 'yulegoatchest'}

# those lack some animations (even the rideable bear, moose, deer and Yule goat have none for mounting or grooming): their own always stay, the missing riding ones come from the horse whose skeleton is closest
LEND = {'gmeteor': 'gh29', 'gstarshine': 'gh29', 'gtincan': 'gh47', 'gconcorde': 'gh60', 'nihili2': 'gh43', 'acerbus': 'gh57', 'khaan60': 'gh60', 'donkey': 'gh38', 'cow4': 'gh29', 'stag': 'gh44', 'moose': 'gh60', 'genbear': 'gh60', 'yulegoat': 'gh44'}
SAME = {'idle01': 'idle_01', 'run': 'fastgallop', 'pet': 'pat'}       # other names for the same thing
CUT = re.compile(r'garnok|endarc|iceaccident|healingstarshine|prison|_cin_|entergate')       # only for one story scene
NOLEND = re.compile(r'idle_\d|norider|special|dance|wave|tolt|poses|curse|sick|kick')
# Generations 0, 1 and 1.5: one set of animations for each kind of horse, from the time of those horses. Season Riders' horses have the skeleton of Star Stable's first horse and use its set, so do the reindeer and the Fox Trotter,
# whose file (HorseParade) has no skeleton. Starshine Legacy's horses keep that game's own (oldgames.py).
OLDFAM = {'gh3': 'gh3', 'reindeer': 'gh3', 'sr_parade': 'gh3', 'gh4': 'gh4', 'ghorse2': 'ghorse2', 'ghorse5': 'ghorse2', 'ghorse6': 'gh6', 'ghorse7': 'gh7', 'gh8': 'gh8', 'gh22': 'gh22'}
SETV = {'gh3': '2014', 'gh4': '2014', 'ghorse2': '2014', 'gh6': '2014', 'gh7': '2014', 'gh8': '2015', 'gh22': '2018'}       # gh8 came in 2015
LEND.update({**{i: 'gh3' for i in oldgames.SKIN if i[:3] == 'sr_'}, 'sl_khaan': 'sl_concorde', 'nihili': 'sl_concorde'})
PLACE = {'sr_parade': (1.0076, (-.0798, -.004, .3402))}       # size and shift that lay it, turned round, over that horse
OLDSET = {oldgames.SET[i].lower() for i in oldgames.SET}
def pan(c):
    f = c.split('_')[0]; return oldgames.clip(c) if f in OLDSET else anim(pme.read(SETV.get(f, V), c + '.pan'))
def load(src):       # -> bones, points
    if src[0] == 'old': return oldgames.load(OUT, src[1])
    d = pme.read(src[0], src[1] + '.psm'); B = bones(d)
    if src[1].split('_')[0] in OLDFAM:       # helper bones without a place at rest: it follows from their neighbours
        L = [trs(b['t'], b['s'], b['q'], 0) for b in B]; none = {i for i, b in enumerate(B) if all(abs(b['m'][r][c] - (r == c)) < 1e-6 for r in range(4) for c in range(4))}; G = {i: inv(b['m']) for i, b in enumerate(B) if i not in none}
        for _ in B:
            for i in none - set(G):
                k = next((k for k in G if B[k]['p'] == i), None)
                if k is not None: G[i] = mul(inv(L[k]), G[k])
                elif B[i]['p'] in G: G[i] = mul(L[i], G[B[i]['p']])
        for i in none: B[i]['m'] = inv(G[i])
    return B, skin(d)

def want(m):       # everything but the foals
    return m['id'] not in ('foal', 'foalwild') and (str(m.get('gen')) in ('0', '1', '1.5', '2', '3') or m.get('gen') is None)

def bones(d):
    B = []; p = None
    for m in re.finditer(rb'\x12\0\0\0(....)[A-Za-z]', d[:4000], re.S):
        L = U('<I', m[1])[0]; a = m.start() + 8
        if 3 < L < 64 and d[a:a + L].isascii() and d[a + L:a + L + 8] == bytes(8): p = m.start(); break
    if p is None: return []
    n = U('<I', d, p - 4)[0]; ok = lambda p: p + 8 < len(d) and U('<I', d, p)[0] == 0x12 and 0 < U('<I', d, p + 4)[0] < 80 and d[p + 8:p + 8 + U('<I', d, p + 4)[0]].isascii(); ex = None
    while len(B) < n and ok(p):
        L = U('<I', d, p + 4)[0]; q = p + 8 + L
        if ex is None: ex = 0 if ok(q + 120) else 4       # newer files have one more number per bone
        m = U('<16f', d, q + 48); B.append(dict(n=d[p + 8:p + 8 + L].decode(), t=U('<3f', d, q + 8), s=U('<3f', d, q + 20), q=U('<4f', d, q + 32), m=[list(m[r * 4:r * 4 + 4]) for r in range(4)], p=U('<i', d, q + 116)[0])); p = q + 120 + ex
    if len(B) != n: raise ValueError('bones %d of %d' % (len(B), n))
    return B

def skin(d):
    """every vertex of a .psm: (place, normal, [(bone, weight)])"""
    R = []
    for nm, nv, q, st in meshes.psmparts(d):
        nb = None
        for k in range(1, 400):
            if U('<I', d, q - 4 * k - 4)[0] == k and U('<I', d, q - 4 * k - 12)[0] == nv: nb = k; break
        if nb is None: raise ValueError('palette of ' + nm)
        def fits(o):
            try: w = U('<4f', d, o + 24)
            except struct.error: return False
            return abs(sum(w) - 1) < .02 and all(-1e-4 <= x < 1.0001 for x in w) and all(x <= 0 or b < nb for x, b in zip(w, d[o + 40:o + 44]))
        for dq in (0, 4, -4, 8):       # newer files have one more number in front
            if all(fits(q + dq + st * i) for i in {0, nv // 3, nv // 2, nv - 1}): q += dq; break
        pal = U('<%dI' % nb, d, q - 4 * nb)
        for i in range(nv):
            o = q + st * i; w = U('<4f', d, o + 24); j = d[o + 40:o + 44]
            if abs(sum(w) - 1) > .02 or any(x > 0 and b >= nb for x, b in zip(w, j)): raise ValueError('weights of %s %s %s' % (nm, w, list(j)))
            R.append((U('<3f', d, o), U('<3f', d, o + 12), [(pal[b], x) for x, b in zip(w, j) if x > 0]))
    return R

def quat(M):       # row-vector turn matrix -> x y z w
    m = [[M[c][r] for c in range(3)] for r in range(3)]; t = m[0][0] + m[1][1] + m[2][2]
    if t > 0: s = math.sqrt(t + 1) * 2; q = [(m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, s / 4]
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]: s = math.sqrt(1 + m[0][0] - m[1][1] - m[2][2]) * 2; q = [s / 4, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s]
    elif m[1][1] > m[2][2]: s = math.sqrt(1 + m[1][1] - m[0][0] - m[2][2]) * 2; q = [(m[0][1] + m[1][0]) / s, s / 4, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s]
    else: s = math.sqrt(1 + m[2][2] - m[0][0] - m[1][1]) * 2; q = [(m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, s / 4, (m[1][0] - m[0][1]) / s]
    l = math.sqrt(sum(x * x for x in q)); return [x / l for x in q]

def looks(B):       # which way the horse faces: its head compared with its tail
    z = lambda t: [b['g'][3][2] for b in B if re.search(t, b['n'])]; h = z('(?i)head|jaw|eye|ear_|_ear'); t = z('(?i)^tail|^uppertail|_tail') or [b['g'][3][2] for b in B if re.search('Upper ?Leg|hindLeg|pelvis', b['n'])]
    return sum(h) / len(h) - sum(t) / len(t) if h and t else 0

def way(B, c):       # do the animations look the other way than the model at rest? (some of the game's files do)
    P = {t[0]: t for t in pan(c)[1]}; G = []; e = [0, 0]
    for b in B:
        t = P.get(b['n']); X = trs(t[2][1:4] if t and t[2] else b['t'], (1, 1, 1), t[1][1:5] if t and t[1] else b['q'], 0); G.append(mul(X, G[b['p']]) if b['p'] >= 0 else X)
        for k, K in enumerate((ONE, FLIP)): g = mul(b['g'], K); e[k] += sum((G[-1][r][c] - g[r][c]) ** 2 for r in range(3) for c in range(3))
    return e[1] < e[0]

mq = lambda a, b: [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]]
cq = lambda a: [-a[0], -a[1], -a[2], a[3]]
def fitted(B, X, SB, SX, fix, k, c):
    """a borrowed animation: where the root has to be so that the feet are as high over the ground as the lender's -> [times], [x, y, z, ...]"""
    dur, T = pan(c); T = {t[0]: t for t in T}; root = next(i for i, b in enumerate(B) if b['p'] < 0); rn = B[root]['n']
    def at(x, w, t):
        n = len(x) // w; a = 0
        while a < n - 1 and x[(a + 1) * w] <= t: a += 1
        b = min(a + 1, n - 1); p = x[a * w + 1:a * w + w]; q = x[b * w + 1:b * w + w]; f = 0 if a == b else max(0, min(1, (t - x[a * w]) / (x[b * w] - x[a * w])))
        if w == 5 and sum(i * j for i, j in zip(p, q)) < 0: q = [-v for v in q]
        v = [i + (j - i) * f for i, j in zip(p, q)]; l = math.sqrt(sum(i * i for i in v)) or 1; return [i / l for i in v] if w == 5 else v
    def low(C, Z, t, own):
        G = []; O = None
        for i, b in enumerate(C):
            tr = T.get(b['n']); f = None if own else fix.get(b['n']); L = b['L']; q = b['Q']; p = list(L[3][:3])
            if tr and (own or f):
                if tr[1]: q = at(tr[1], 5, t)
                if tr[1] and f: q = mq(mq(f[0], q), f[1])
                if tr[2]:
                    p = at(tr[2], 4, t)
                    if f: v = mq(mq(f[0], [p[j] - f[2][j] for j in range(3)] + [0]), cq(f[0])); p = [L[3][j] + v[j] * k for j in range(3)]
            if i == root and not own: O = p
            M = trs(p, (1, 1, 1), q, 0); G.append(mul(M, G[b['p']]) if b['p'] >= 0 else M)
        K = [mul(b['m'], m) for b, m in zip(C, G)]; return min(sum(w * (p[0] * K[j][0][1] + p[1] * K[j][1][1] + p[2] * K[j][2][1] + K[j][3][1]) for j, w in W) for p, W in Z), O
    n = max(2, round(dur * 30) + 1); ts = []; out = []
    for i in range(n):
        t = dur * i / (n - 1); a, _ = low(X, SX, t, True); b, o = low(B, SB, t, False); ts.append(round(t, 4)); out += [round(o[0], 4), round(o[1] + a * k - b, 4), round(o[2], 4)]
    return ts, out

def ground(B, S, id=None):       # points of the body, without mane and tail
    Z = [(p, w) for p, _, w in S if not re.search('(?i)tail|mane|hair|forelock|rein|stirrup', B[max(w, key=lambda t: t[1])[0]]['n'])]
    if id:       # only what the app's model has (the Yule goat's file also holds a chest)
        f = open(os.path.join(OUT, 'models', id + '.bin'), 'rb').read(); A = array.array('f'); A.frombytes(f[8:8 + U('<I', f)[0] * 32]); key = lambda x, y, z: (round(abs(x), 2), round(y, 2) + 0., round(abs(z), 2)); K = {key(*A[i:i + 3]) for i in range(0, len(A), 8)}; Z = [z for z in Z if key(*z[0]) in K]
    y = sorted(p[1] for p, _ in Z); low = [z for z in Z if z[0][1] < y[0] + (y[-1] - y[0]) * .06]; return low[::max(1, len(low) // 160)] + Z[::max(1, len(Z) // 160)]

def tail(B, A, T):
    """lays the tail bones along a tail that hangs differently: T are its points; -> weights of those points"""
    C = [b for b in B if re.match(r'Tail\d?$', b['n'])]; at = lambda b: b['g'][3][:3]; F = {i: (-A[i * 8], A[i * 8 + 1], -A[i * 8 + 2]) for i in T}; o = at(C[0]); d = {i: math.dist(p, o) for i, p in F.items()}
    U_ = [[y - x for x, y in zip(at(a), at(b))] for a, b in zip(C, C[1:])]; U_.append(U_[-1]); L = [math.hypot(*u) for u in U_]; J = [0]
    for l in L: J.append(J[-1] + l)
    k = max(1, max(d.values()) / J[-1]); J = [j * k for j in J]; P = [o]
    for a in J[1:]:
        near = sorted(F, key=lambda i: abs(d[i] - a))[:max(6, len(F) // 14)]; P.append([sum(F[i][c] for i in near) / len(near) for c in range(3)])
    for b, u, p, e in zip(C, U_, P, P[1:]):
        v = [y - x for x, y in zip(p, e)]; n = math.hypot(*v) or 1; v = [x / n for x in v]; n = math.hypot(*u); u = [x / n for x in u]; q = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0], 1 + sum(x * y for x, y in zip(u, v))]; n = math.hypot(*q); g = [r[:] for r in b['g']]; g[3][:3] = [0, 0, 0]; b['g'] = mul(g, trs((0, 0, 0), (1, 1, 1), [x / n for x in q], 0)); b['g'][3][:3] = list(p)
    W = {}
    for i in T:
        j = max(k for k in range(len(C)) if d[i] >= J[k]) if d[i] > 0 else 0; f = (d[i] - J[j]) / (J[j + 1] - J[j]) - .5; z = min(max(j + (1 if f > 0 else -1), 0), len(C) - 1); f = min(.5, abs(f)); W[i] = [(B.index(C[j]), 1 - f), (B.index(C[z]), f)] if z != j else [(B.index(C[j]), 1)]
    return W

def rig(id, src, lend=None, own=None):
    """-> how well it went; writes rigs/<id>.rig"""
    ver, name = src; old = ver == 'old'; B, S0 = load(src); G = []; e = [[], []]
    if not B: return id, 'no skeleton'
    for b in B:
        if b['p'] >= len(G): raise ValueError('bone order')
        X = trs(b['t'], b['s'], b['q'], 0); G.append(mul(X, G[b['p']]) if b['p'] >= 0 else X); b['g'] = inv(b['m'])
        for k, K in enumerate((ONE, FLIP)): g = mul(b['g'], K); e[k].append(sum((G[-1][r][c] - g[r][c]) ** 2 for r in range(3) for c in range(3)))
    turned = False if old else way(B, own) if own else sorted(e[1])[len(B) // 2] < sorted(e[0])[len(B) // 2]; K = FLIP if turned else ONE       # the animations' own direction
    for b in B: b['g'] = mul(b['g'], K)
    N = {b['n']: b for b in B}; extra = None
    if lend:       # how the lender stands compared with this one, bone by bone
        X, SX = load(lend[1]); rest = lambda b, B: mul(b['g'], inv(B[b['p']]['g'])) if b['p'] >= 0 else b['g']
        for b in X: b['g'] = inv(b['m'])
        if lend[1][0] != 'old' and way(X, lend[3]):
            for b in X: b['g'] = mul(b['g'], FLIP)
        Y = {b['n']: b for b in X}; hip = 'Bip001_Pelvis' if 'Bip001_Pelvis' in Y else 'Pelvis'; size = N[hip]['g'][3][1] / Y[hip]['g'][3][1]
        extra = {'from': lend[0], 'clips': lend[2], 'k': round(size, 4), 'back': looks(B) * looks(X) < 0, 'fix': {}}
        def hang(n):       # tails are modelled at different angles: a tail first takes the lender's angle, then moves like it
            if n not in Y or not re.match('(?i)tail', n): return [0, 0, 0, 1]
            def along(C, D):
                k = [b for b in C if b['p'] >= 0 and C[b['p']] is D[n] and re.match('(?i)tail', b['n'])]; o = D[n] if k else C[D[n]['p']]; e = k[0] if k else D[n]; v = [e['g'][3][i] - o['g'][3][i] for i in range(3)]; l = math.sqrt(sum(x * x for x in v)) or 1; return [x / l for x in v]
            u = along(B, N); v = along(X, Y); v = [-v[0], v[1], -v[2]] if extra['back'] else v
            q = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0], 1 + sum(a * b for a, b in zip(u, v))]; l = math.sqrt(sum(x * x for x in q)); return [x / l for x in q] if l > 1e-4 else [0, 0, 0, 1]
        if id[:3] == 'sr_':       # some of them were modelled in the middle of a step: they take the animations from the stance of the one that stands straight (all have the same skeleton)
            Z = oldgames.load(OUT, 'sr_azteca')[0]; Z = {b['n']: quat(mul(inv(b['m']), Z[b['p']]['m']) if b['p'] >= 0 else inv(b['m'])) for b in Z}; H = []
            for b in B: X_ = trs(rest(b, B)[3][:3], (1, 1, 1), Z[b['n']], 0); H.append(mul(X_, H[b['p']]) if b['p'] >= 0 else X_)
            for b, h in zip(B, H): b['own'] = b['g']; b['stand'] = Z[b['n']]; b['h'] = h
            for b in B: b['g'] = b['h']
        for n in N:
            if n in Y: turn = [0, 1, 0, 0] if extra['back'] else [0, 0, 0, 1]; up = lambda b, C: quat(C[b['p']]['g']) if b['p'] >= 0 else [0, 0, 0, 1]; pn = B[N[n]['p']]['n'] if N[n]['p'] >= 0 else ''; a = mq(mq(mq(cq(up(N[n], B)), cq(hang(pn))), turn), up(Y[n], X)); c = mq(mq(mq(cq(quat(Y[n]['g'])), cq(turn)), hang(n)), quat(N[n]['g'])); extra['fix'][n] = [[round(v, 6) for v in a], [round(v, 6) for v in c], [round(v, 6) for v in rest(Y[n], X)[3][:3]]]
        for b in B: b['g'] = b.get('own', b['g'])
        for C in (B, X):
            for b in C: b['L'] = rest(b, C); b['Q'] = b.get('stand') or quat(b['L'])
        SB = ground(B, S0, None if old else id); SX = ground(X, SX); extra['root'] = {c: fitted(B, X, SB, SX, extra['fix'], size, c) for c in lend[2]}; extra['bone'] = next(b['n'] for b in B if b['p'] < 0)
    if 'SaddleJoint' not in N and 'Spine1' in N and 'Bip001_Pelvis' in N or 'SaddleJoint' not in N and 'Spine1' in N and 'Head' in N:       # a place for the rider: where the Jorvik Friesian has it
        X = bones(pme.read(V, 'gh60_keypose.psm')); Y = {b['n']: b for b in X}
        for b in X: b['g'] = inv(b['m'])
        y = Y['SaddleJoint']; hip = lambda N: (N.get('LUpperLeg') or N['Spine'])['g'][3][1]; size = hip(N) / hip(Y); o = X[y['p']]; h = N[o['n']]; L = mul(y['g'], inv(o['g'])); L[3][:3] = [v * size for v in L[3][:3]]
        b = {'n': 'SaddleJoint', 'p': B.index(h), 'g': mul(L, h['g'])}; B.append(b); N['SaddleJoint'] = b
    S = S0; f = open(os.path.join(OUT, 'models', id + '.bin'), 'rb').read(); nv = U('<I', f)[0]; A = array.array('f'); A.frombytes(f[8:8 + nv * 32]); own_place = b''; hangs = {}
    if old: own_place = array.array('f', [v for p, n, _ in S for v in (*p, *n)]).tobytes()       # these lie differently on their skeleton than in the app
    if id in PLACE:       # a model without a skeleton on another horse's
        k, t = PLACE[id]
        for i in range(0, len(A), 8): A[i:i + 6] = array.array('f', [A[i + c] * k * (-1, 1, -1)[c] + t[c] for c in range(3)] + [A[i + 3 + c] * (-1, 1, -1)[c] for c in range(3)])
        own_place = b''.join(A[i:i + 6].tobytes() for i in range(0, len(A), 8)); I = array.array('I'); I.frombytes(f[8 + nv * 32:]); h = next(p for p in json.load(open(os.path.join(OUT, 'catalogue.json'), encoding='utf8'))['models'] if p['id'] == id)['parts']; h = next(p for p in h if p['k'] == 'hair')
        hangs = tail(B, A, sorted(set(I[h['s']:h['s'] + h['c']]))); S = [s for s in S if not re.match('(Pony)?Tail|.*Ponytail', B[max(s[2], key=lambda t: t[1])[0]]['n'])]
    best = None
    for s in (1, -1):       # was the model turned round when it was read?
        D = {}
        for p, n, w in S: D.setdefault((round(p[0] * s, 3) + 0., round(p[1], 3) + 0., round(p[2] * s, 3) + 0.), []).append((p, n, w))
        h = sum((round(A[i], 3) + 0., round(A[i + 1], 3) + 0., round(A[i + 2], 3) + 0.) in D for i in range(0, len(A), 8))
        if best is None or h > best[0]: best = (h, s, D)
    far = sorted(math.dist(p, B[max(w, key=lambda t: t[1])[0]]['g'][3][:3]) if not turned else 0 for p, n, w in S)[len(S) // 2]; h, s, D = best; other = None
    def borrowed(x, y, z):       # a borrowed mane: its own model knows how it hangs
        nonlocal other
        if other is None:
            other = {}; g = re.match(r'gh\d+', id); T = pme.packs()[ver]; I = {b['n']: k for k, b in enumerate(B)}
            for n in sorted(T, key=len) if g else ():
                if not n.endswith('.psm') or not re.match(g[0] + '_', n) or n == name.lower() + '.psm': continue
                try: q = pme.read(ver, n); C = bones(q); Z = skin(q)
                except Exception: continue
                up = {}
                for k, b in enumerate(C):       # a bone this skeleton lacks: the next one above it that it has
                    j = k
                    while j >= 0 and C[j]['n'] not in I: j = C[j]['p']
                    up[k] = I[C[j]['n']] if j >= 0 else 0
                for p, _, w in Z:
                    v = {}
                    for b, a in w: v[up[b]] = v.get(up[b], 0) + a
                    for f in (1, -1): other.setdefault((round(p[0] * f, 2) + 0., round(p[1], 2) + 0., round(p[2] * f, 2) + 0.), []).append(((p[0] * f, p[1], p[2] * f), list(v.items())))
        L = [t for a in (0, .005, -.005) for c in (0, .005, -.005) for e in (0, .005, -.005) for t in other.get((round(x + a, 2) + 0., round(y + c, 2) + 0., round(z + e, 2) + 0.), ())]
        t = min(L, key=lambda t: math.dist(t[0], (x, y, z)), default=None); return t[1] if t and math.dist(t[0], (x, y, z)) < .002 else None
    J = bytearray(); W = bytearray(); lost = kept = 0; cell = collections.defaultdict(list)
    for k, L in D.items(): cell[tuple(math.floor(x * 10) for x in k)].append((k, L[0][2]))
    for i in range(0, len(A), 8):
        x, y, z = A[i:i + 3]; n = A[i + 3:i + 6]; best = S[i // 8][2] if old else hangs.get(i // 8); bd = 1e9
        for a in () if best else (0, .0005, -.0005):
            for c in (0, .0005, -.0005):
                for g in (0, .0005, -.0005):
                    for p, m, w in D.get((round(x + a, 3) + 0., round(y + c, 3) + 0., round(z + g, 3) + 0.), ()):
                        q = (p[0] * s - x) ** 2 + (p[1] - y) ** 2 + (p[2] * s - z) ** 2 + 1e-6 * ((m[0] * s - n[0]) ** 2 + (m[1] - n[1]) ** 2 + (m[2] * s - n[2]) ** 2)
                        if q < bd: bd = q; best = w
            if best and a == 0: break
        if not best: best = borrowed(x, y, z); kept += bool(best)
        if not best:       # a piece from another model (a borrowed mane, a flower): it hangs on what lies nearest
            lost += 1; r = 1; o = tuple(math.floor(v * 10) for v in (x, y, z))
            while True:
                L = [t for a in range(-r, r + 1) for c in range(-r, r + 1) for g in range(-r, r + 1) for t in cell.get((o[0] + a, o[1] + c, o[2] + g), ())]
                if L or r > 30: break
                r += 1
            best = min(L, key=lambda t: (t[0][0] - x) ** 2 + (t[0][1] - y) ** 2 + (t[0][2] - z) ** 2)[1]
        t = sum(w for _, w in best); w = [round(q / t * 255) for _, q in best]; w[w.index(max(w))] += 255 - sum(w); w += [0] * (4 - len(w)); j = [b for b, _ in best] + [0] * (4 - len(best)); J += bytes(j); W += bytes(w)
    H = []
    for b in B:
        L = mul(b['g'], inv(B[b['p']]['g'])) if b['p'] >= 0 else b['g']; sc = [math.sqrt(sum(L[r][c] ** 2 for c in range(3))) for r in range(3)]
        H.append([b['n'], b['p'], [round(x, 6) for x in L[3][:3]], [round(x, 7) for x in quat([[L[r][c] / sc[r] for c in range(3)] for r in range(3)])], [round(x, 5) for x in sc], [round(x, 6) for r in inv(b['g']) for x in r]])
    hd = json.dumps({'bones': H, 'turn': not old and (s < 0) != turned, **({'pts': True} if own_place else {}), 'back': looks(B) < 0, 'n': nv, **({'lend': extra} if extra else {})}, separators=(',', ':')).encode()
    hd += b' ' * (-len(hd) % 4); os.makedirs(os.path.join(OUT, 'rigs'), exist_ok=True); open(os.path.join(OUT, 'rigs', id + '.rig'), 'wb').write(gzip.compress(struct.pack('<I', len(hd)) + hd + bytes(J) + bytes(W) + own_place, 9, mtime=0))
    return id, 'bones %d, vertices %d, from its own model %d, by nearest %d, mid distance %.3f, looks to %+.2f%s' % (len(B), nv, kept, lost, far, looks(B), ', turned' if turned else '')

# ---- animations
def anim(d):
    """-> length in seconds, [(bone, turns (t x y z w), places (t x y z), sizes (t x y z))]"""
    m = 0xFFFFFF       # older files hide their words: the top byte of the length says how far every letter was moved down
    a, b = U('<2I', d, 4); i = 16 + (b & m); L = U('<I', d, i)[0] & m; i += 12 + L + (4 if U('<I', d, 0)[0] > 31 else 0); _, dur, L = U('<IfI', d, i); i += 12 + (L & m); n = U('<I', d, i)[0]; i += 4; T = []
    for _ in range(n):
        _, L = U('<2I', d, i); i += 8; nm = bytes((c + (L >> 24)) & 255 for c in d[i:i + (L & m)]).decode(); i += L & m; c = U('<3I', d, i + 20); i += 32; x = []
        for c, w in zip(c, (5, 4, 4)): x.append(U('<%df' % (c * w), d, i)); i += 4 * c * w
        T.append((nm, *x))
    if i != len(d): raise ValueError('animation end')
    return dur, T

def thin(x, w, tol):
    """leave out keys that lie on the straight line between their neighbours"""
    n = len(x) // w; K = [x[i * w:i * w + w] for i in range(n)]
    if w == 5:
        for i in range(1, n):
            if sum(a * b for a, b in zip(K[i][1:], K[i - 1][1:])) < 0: K[i] = (K[i][0],) + tuple(-v for v in K[i][1:])
    if all(abs(k[c] - K[0][c]) < tol for k in K for c in range(1, w)): return K[:1]
    out = [K[0]]; a = 0; b = 2
    while b < n:
        A = K[a]; Z = K[b]; h = Z[0] - A[0]; ok = b - a < 40 and h > 0
        if ok:
            for k in K[a + 1:b]:
                f = (k[0] - A[0]) / h
                for c in range(1, w):
                    if abs(A[c] + (Z[c] - A[c]) * f - k[c]) > tol: ok = False; break
                if not ok: break
        if ok: b += 1
        else: a = b - 1; out.append(K[a]); b = a + 2
    out.append(K[-1]); return out

def clip(n):
    dur, T = pan(n); ts = {}; blob = bytearray(); R = []
    def times(K):
        k = array.array('f', [q[0] for q in K]).tobytes()
        if k not in ts: ts[k] = len(blob); blob.extend(k)
        return ts[k]
    for nm, r, t, s in T:
        e = [nm]
        for x, w, tol in ((r, 5, 2e-4), (t, 4, 1e-4), (s, 4, 5e-4)):
            if not x: e.append(0); continue
            K = thin(x, w, tol)
            if w == 4 and x is s and len(K) == 1 and all(abs(v - 1) < 1e-3 for v in K[0][1:]) : e.append(0); continue
            at = times(K); o = len(blob)
            if w == 5:
                for k in K: l = math.sqrt(sum(v * v for v in k[1:])) or 1; blob += struct.pack('<4h', *(max(-32767, min(32767, round(v / l * 32767))) for v in k[1:]))
            else:
                for k in K: blob += struct.pack('<3f', *k[1:])
            e.append([len(K), at, o])
        R.append(e)
    return n, round(dur, 4), R, bytes(blob)

def scenes():
    S = {}
    for n in pme.packs()[V]:
        if n.startswith('scene\\fo_ghorse'): S[n[6:-6]] = list(dict.fromkeys(m.group().decode().lower() for m in re.finditer(rb'[A-Za-z0-9_ .&\\/-]{4,}', pme.read(V, n))))
    return S

def use(cat):
    sys.argv = sys.argv[:1]; os.chdir(os.environ['CAH_SCRATCH']); import library
    T = pme.packs()[V]; S = scenes(); R = {}
    for m in cat['models']:
        if not want(m): continue
        i = m['id']; src = library.MODELS[i]['mesh']; me = src[1].lower()
        if i in FAM: R[i] = src, sorted(n[:-4] for n in T if n.startswith(FAM[i] + '_') and n.endswith('.pan') and not n.endswith('keypose.pan')); continue
        if i in oldgames.SET: R[i] = ('old', i), oldgames.clips(i); continue
        if i in oldgames.SKIN: R[i] = ('old', i), []; continue
        if i in OLDFAM: f = OLDFAM[i]; R[i] = (src if i != 'sr_parade' else library.MODELS['gh3']['mesh']), sorted(n[:-4] for n in pme.packs()[SETV[f]] if n.startswith(f + '_') and n.endswith('.pan') and not re.search('keypose|_jump(canter|fastgallop)', n)); continue
        g = re.match(r'gh(\d+)', i)[1]; L = sorted((k for k, N in S.items() if me in N), key=lambda k: (not k.startswith('fo_ghorse%s_' % g), len(k))) or ['fo_ghorse%s_keypose' % g]
        R[i] = src, sorted(x for x in S[L[0]] if x + '.pan' in T and not x.startswith('kit') and not x.endswith('keypose'))
    return {i: (s, [c for c in L if not CUT.search(c)]) for i, (s, L) in R.items()}

def job(a):
    try: return rig(*a[1:]) if a[0] == 'rig' else clip(a[1])
    except Exception as x: return a[1], 'FAILED ' + repr(x)

if __name__ == '__main__':
    P = os.path.join(OUT, 'catalogue.json'); cat = json.load(open(P, encoding='utf8')); only = sys.argv[1:]; R = use(cat); M = {m['id']: m for m in cat['models']}
    act = lambda c: SAME.get(c.split('_', 1)[1], c.split('_', 1)[1])
    calm = lambda L: next((c for w in ('walk', 'idle', 'bounceidle') for c in L if c.split('_', 1)[1] == w), None)
    def lends(i):
        if i not in LEND: return None
        have = {act(c) for c in R[i][1]}; return LEND[i], R[LEND[i]][0], [c for c in R[LEND[i]][1] if not have or act(c) not in have and not NOLEND.search(act(c))], calm(R[LEND[i]][1])
    with mp.Pool(max(2, (os.cpu_count() or 4) - 2)) as pool:
        for i, t in pool.imap_unordered(job, [('rig', i, s, lends(i), calm(L)) for i, (s, L) in R.items() if not only or i in only]): print(i, t, flush=True)
        if only: sys.exit()
        F = collections.defaultdict(dict); bad = 0; clips = sorted({c for _, L in R.values() for c in L})
        for x in pool.imap_unordered(job, [('clip', c) for c in clips], 4):
            if len(x) == 2: print(*x); bad += 1
            else: F[x[0].split('_')[0]][x[0]] = x
    os.makedirs(os.path.join(OUT, 'anims'), exist_ok=True); size = 0
    for f, L in F.items():
        H = {}; body = bytearray()
        for n in sorted(L): _, dur, tr, b = L[n]; H[n] = [dur, len(body), tr]; body += b
        h = json.dumps(H, separators=(',', ':')).encode(); h += b' ' * (-len(h) % 4); z = gzip.compress(struct.pack('<I', len(h)) + h + bytes(body), 9, mtime=0); size += len(z); open(os.path.join(OUT, 'anims', f + '.anim'), 'wb').write(z)
    for m in cat['models']:
        m.pop('rig', None); m.pop('lend', None)
        if m['id'] in R: m['rig'] = [c for c in R[m['id']][1] if c in F[c.split('_')[0]]]; m['lend'] = lends(m['id'])[2] if lends(m['id']) else []
    json.dump(cat, open(P, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); print(len(R), 'horses', len(F), 'sets', len(clips), 'clips', bad, 'failed', round(size / 1e6, 1), 'MB')
    import turns; turns.main()
