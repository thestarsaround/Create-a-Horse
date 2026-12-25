# Collects the saddles, bridles, blankets, leg wraps... every horse wears in the games themselves -> library/tack/<id>.tack
# Run: python tack.py [ids]          One horse fits its own tack exactly; see SOURCE for where each comes from.
import collections, glob, json, math, multiprocessing as mp, os, re, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, '..', 'app'); sys.path.insert(0, APP)
import fit, models
from packs import Packs

TOP = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
LIB = next(p for p in (os.path.join(HERE, '..', '..', 'library'), os.path.join(TOP, 'Create a Horse', 'library')) if os.path.exists(os.path.join(p, 'catalogue.json')))
OUT = os.path.join(HERE, '..', '..', 'library', 'tack')
TACK = re.compile(r'(?i)saddle|blanket|rein|bridle|halter|socks|boot|decoration|girth|breast|legwrap|bag|martingale|bit$|hood|fly')
NOT = re.compile(r'(?i)^(horsebody|horsehair|gh\d+|gh_?hair|body|hair|horsemane|horsetail)')


def is_tack(n): return bool(TACK.search(n)) and not NOT.match(n)


def save(i, M, parts, how):
    os.makedirs(OUT, exist_ok=True); head = {'bones': [b.old for b in M.bones], 'how': how, 'parts': [[p.name, len(p.V), len(p.I)] for p in parts]}; o = bytearray()
    for p in parts:
        for a, n, t, w in p.V:
            w = sorted(w, key=lambda x: -x[1])[:4]; z = sum(x for _, x in w) or 1; w += [(0, 0)] * (4 - len(w)); o += struct.pack('<8f4H4f', *a, *n, *t, *(b for b, _ in w), *(x / z for _, x in w))
        o += struct.pack('<%dI' % len(p.I), *p.I)
    h = json.dumps(head).encode()
    with open(os.path.join(OUT, i + '.tack'), 'wb') as f: f.write(struct.pack('<I', len(h)) + h + zlib.compress(bytes(o), 6))


def off(A, B, n=400):                          # how far the points of A lie from the nearest of B, on average
    C = fit.Cloud(B); s = max(1, len(A) // n); d = [C.near(v[0], None, 1) for v in A[::s]]; return sum(x[0][0] if x else 1 for x in d) / max(1, len(d))


def horse(m):
    M = models.Model(LIB, m); M.shape('HorseBody', [k for k, p in enumerate(m['parts']) if p['k'] == 'body']); return M


def own(m, P, f):                              # a file of a game with this very horse in its tack
    M = horse(m); B, L = models.read_parts(P.read(f), P.read(f[:-4] + '.pme'), lambda n: is_tack(n) or bool(fit.BODY.match(n)))
    body = [p for p in L if fit.BODY.match(p.name)]; T = [p for p in L if is_tack(p.name)]; seen = set(); T = [p for p in T if not (p.name.lower() in seen or seen.add(p.name.lower()))]
    skip = fit.SKIP; fit.SKIP = re.compile('(?!)')
    try: D = fit.gear(M, (B, body + T), True)
    finally: fit.SKIP = skip
    n = len(body); d = off([v for p in D[:n] for v in p.V], M.parts[0].V) if n else 9
    return M, D[n:], d


# ---- the horses of the games before Star Stable Online: gh3 has the very body of Season Riders' horses, and tack
def like(m, D, bones=True, last=True):                    # another old horse in the outfit of that one; bones: moved with the bones, as their games did
    M0, T = D; M = horse(m); B = [b for b in M0.bones]; out = limbs(M0, T, M, fit.gear(M, (B, [M0.parts[0]] + T), bones)); out = fit.clear(out, M.parts[0]); return M, snug(moving(M, out), M.parts[0]) if last else out      # the bridle lies on the skin already


def round_(M, G, a):                           # a pose in a turn: the game bends the horse at these four bones
    H = []
    for b, g in zip(M.bones, G):
        if b.parent >= 0: g = models.mul(models.mul(g, models.inv(G[b.parent])), H[b.parent])
        if b.name in ('Spine2', 'Spine3', 'Neck', 'Neck1'): g = [*models.mul([*g[:12], 0, 0, 0, 1], models.mat((0, math.sin(a / 2), 0, math.cos(a / 2)), (0, 0, 0)))[:12], *g[12:15], 1]
        H.append(g)
    return H


def moving(M, T):                              # pads and saddles stay out of the skin at every step too, not only at rest: shoulders come forward and up under them
    P = [p for p in T if 'saddle' in p.name.lower() and 'bag' not in p.name.lower() or 'blanket' in p.name.lower()]; body = M.parts[0]; near = [v[0][2] for p in P for v in p.V]; lo, hi = min(near) - .15, max(near) + .15
    I = [n for i in range(0, len(body.I), 3) if all(lo < body.V[n][0][2] < hi for n in body.I[i:i + 3]) for n in body.I[i:i + 3]]; no = {n: k for k, n in enumerate(sorted(set(I)))}; skin = [body.V[n] for n in no]; most = {}
    for c in (c for c in M.clips() if re.search('(?i)_(idle|walk|trot|canter|gallop)$', c) and not re.search('(?i)sick|curse|norider', c)):
        L = list(M.poses(c, (0, .25, .5, .75)))
        for G in L + ([round_(M, L[0], a) for a in (-.3, -.15, .15, .3)] if re.search('(?i)_(walk|canter)$', c) and 'jump' not in c else []):
            A = [models.mul(b.ibm, g) for b, g in zip(M.bones, G)]
            def go(v):
                m = [sum(w * A[b][k] for b, w in v[3]) for k in range(16)]; n = v[1]; return tuple(models.move(v[0], m)), tuple(fit.models_unit3([sum(n[r] * m[4 * r + k] for r in range(3)) for k in range(3)])), v[2], v[3]
            Q = [models.Part(p.name, [go(v) for v in p.V], list(p.I)) for p in P]; was = [[v[0] for v in q.V] for q in Q]; fit.clear(Q, models.Part('body', [go(v) for v in skin], [no[n] for n in I]))
            for p, q, old in zip(P, Q, was):
                for n, (v, u, o) in enumerate(zip(p.V, q.V, old)):
                    d = [x - y for x, y in zip(u[0], o)]; l = math.hypot(*d)
                    if l > most.get((p.name, v[0]), (0,))[0]: m = [sum(w * A[b][k] for b, w in v[3]) for k in range(16)]; most[p.name, v[0]] = l, [sum(d[k] * m[4 * r + k] for k in range(3)) for r in range(3)]
    high = max((v[0][1] for p in P for v in p.V if 'blanket' in p.name.lower()), default=0)
    for k, (l, d) in most.items():             # under the seat only a little, as the rider sits there and would sink in; more over the shoulders
        cap = .02 + .045 * max(0, min(1, (high - .08 - k[1][1]) / .14)); most[k] = l, [x * min(1, cap / l) for x in d] if l else d
    for p in P: p.V = [(tuple(x + y for x, y in zip(v[0], most[p.name, v[0]][1])), *v[1:]) if (p.name, v[0]) in most else v for v in p.V]
    return over(T)


def over(T, step=.012, R=.05):                 # where a pad was pushed out through the flap of a saddle, all of the saddle at that place goes along, so that its layers stay in order
    pads = [p for p in T if 'blanket' in p.name.lower()]
    def outer(p):                              # (side, y, z) in steps -> how far out this piece reaches there
        H = {}
        for i in range(0, len(p.I), 3):
            a, b, c = (p.V[n][0] for n in p.I[i:i + 3]); D = (b[1] - c[1]) * (a[2] - c[2]) + (c[2] - b[2]) * (a[1] - c[1])
            if abs(D) < 1e-9: continue
            for m in range(math.ceil(min(a[1], b[1], c[1]) / step), math.floor(max(a[1], b[1], c[1]) / step) + 1):
                for n in range(math.ceil(min(a[2], b[2], c[2]) / step), math.floor(max(a[2], b[2], c[2]) / step) + 1):
                    y, z = m * step, n * step; u = ((b[1] - c[1]) * (z - c[2]) + (c[2] - b[2]) * (y - c[1])) / D; v = ((c[1] - a[1]) * (z - c[2]) + (a[2] - c[2]) * (y - c[1])) / D
                    if min(u, v, 1 - u - v) < 0: continue
                    x = u * a[0] + v * b[0] + (1 - u - v) * c[0]; k = x > 0, m, n; H[k] = max(H.get(k, 0), abs(x))
        return H
    B = {}
    for p in pads:
        for k, x in outer(p).items(): B[k] = max(B.get(k, 0), x)
    for p in T:
        if 'saddle' not in p.name.lower() or 'bag' in p.name.lower(): continue
        was = [v[0][0] for v in p.V]; high = max(v[0][1] for v in p.V) - .16      # only the flaps: near the seat the pad runs level, and sideways says nothing there
        for turn in range(6):
            need = [(k[0], k[1] * step, k[2] * step, B[k] + .004 - x) for k, x in outer(p).items() if x > .08 and k[1] * step < high and k in B and -.004 < B[k] - x < .03]
            if not need: break
            def go(q):
                d = max((n * (1 - (((q[1] - y) ** 2 + (q[2] - z) ** 2) / R ** 2) ** 2) for s, y, z, n in need if s == (q[0] > 0) and (q[1] - y) ** 2 + (q[2] - z) ** 2 < R * R), default=0) * min(1, abs(q[0]) / .08); return (q[0] + (d if q[0] > 0 else -d), *q[1:])
            p.V = [((max(x - .03, min(x + .03, q[0])), *q[1:]), *v[1:]) for v, x in zip(p.V, was) for q in [go(v[0])]]
    return T


def main(M, v): return M.bones[max(v[3], key=lambda t: t[1])[0]].name


def skull(M0, M, head=re.compile('(?i)head|jaw|mouth|snout|eye|ear')):     # the turn, size and place that lay the one head on the other -> how to move a point there
    A, B = ([v[0] for v in m.parts[0].V if head.search(main(m, v))] for m in (M0, M)); mid = lambda P: [sum(p[c] for p in P) / len(P) for c in (1, 2)]
    a = A[::max(1, len(A) // 160)]; CB = fit.Cloud([(p, None) for p in B]); near = lambda C, p: (C.near(p, None, 1) or [(.3, 0)])[0][0]; wa = max(p[0] for p in A) - min(p[0] for p in A); wb = max(p[0] for p in B) - min(p[0] for p in B)
    def make(w, k, y, z): c, e = math.cos(w), math.sin(w); return lambda p: (p[0] * wb / wa, (p[1] * c - p[2] * e) * k + y, (p[1] * e + p[2] * c) * k + z)
    def bad(q):
        F = make(*q); X = [F(p) for p in a]; d = sorted(near(CB, p) for p in X); C = fit.Cloud([(p, None) for p in X]); b = sorted(near(C, p) for p in B[::max(1, len(B) // 160)]); return sum(d[:int(len(d) * .85)]) / len(d) + sum(b[:int(len(b) * .85)]) / len(b)
    def start(w): F = make(w, 1, 0, 0); y, z = mid([F(p) for p in A]); u, v = mid(B); return [w, 1, u - y, v - z]
    best = min((bad(q), q) for q in map(start, (-.9, -.6, -.3, 0, .3, .6, .9))); y0, z0 = mid(A)
    for step in (.15, .07, .03, .012, .005):
        go = True
        while go:
            go = False
            for i in range(4):
                for f in (step, -step):
                    q = list(best[1]); q[i] += f * (1 if i != 2 and i != 3 else .4)
                    if i < 2:                  # turned and sized about the middle of the head
                        u = make(*best[1])((0, y0, z0)); v = make(*q)((0, y0, z0)); q[2] += u[1] - v[1]; q[3] += u[2] - v[2]
                    e = bad(q)
                    if e < best[0] - 1e-6: best = e, q; go = True
    return make(*best[1]), best


def joints(M):                                 # (fore or hind, side) -> knee, fetlock and hoof, whatever the skeleton calls them
    at = {re.sub('(?i)^bip001_', '', b.name).replace('_', ''): i for i, b in enumerate(M.bones)}; W = {}; R = {}; high = lambda n: n in at and M.bones[at[n]].g[13] > .45
    for v in M.parts[0].V: W.setdefault(max(v[3], key=lambda t: t[1])[0], []).append(v[0])
    fore = ('Hand', 'Thumb') if high('LHand') else ('LowerArm', 'Hand'); hind = ('BigToe', None) if high('LBigToe') else ('HorseLink', 'Foot') if 'LHorseLink' in at else ('Foot', 'BigToe')
    for k, (a, b) in enumerate((fore, hind)):
        for s in 'LR':
            i = at[s + a]; j = at[s + b] if b else next(n for n, x in enumerate(M.bones) if x.parent == i); under = [j]
            for n, x in enumerate(M.bones):
                if x.parent in under: under.append(n)
            H = max((W.get(n, []) for n in under), key=len); p = [M.bones[n].g[12:15] for n in (i, j)]; R[k, p[0][0] > 0] = p + [[sum(x[c] for x in H) / len(H) for c in range(3)]]
    return R


class Limb:                                    # a leg: the line through its middle, and where the skin is, seen from there
    def __init__(s, M, J, k):
        P = M.parts[0]; s.V = P.V; s.J = J; r = .22; far = lambda p: min(math.dist(p, J[0]), math.dist(p, J[1]), math.dist(p, J[2]), math.dist(p, [(a + b) / 2 for a, b in zip(J[0], J[1])]))
        s.F = [P.I[i:i + 3] for i in range(0, len(P.I), 3) if all(far(P.V[n][0]) < .3 and (P.V[n][0][0] > 0) == k[1] for n in P.I[i:i + 3])]
        for n in (0, 1):                       # joints lie at the edge of the leg now and then: into the middle of it
            d = [b - a for a, b in zip(J[n], J[n + 1])]; l = math.hypot(*d); d = [x / l for x in d]; ring = [q for t in range(12) for q in [s.hit(J[n], s.turned(d, t * math.pi / 6))] if q]
            if len(ring) > 5: J[n] = [sum(q[0][c] for q in ring) / len(ring) for c in range(3)]
    def turned(s, d, w):                       # a direction square to d, w round it from straight ahead
        u = fit.models_unit3([-d[2] * d[0], -d[2] * d[1], 1 - d[2] * d[2]]); v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]; return [u[c] * math.cos(w) + v[c] * math.sin(w) for c in range(3)]
    def hit(s, o, d, most=.2):                          # the outermost skin that way -> place, what carries it, how far
        best = None
        for I in s.F:
            a, b, c = (s.V[n][0] for n in I); e = [b[k] - a[k] for k in range(3)]; f = [c[k] - a[k] for k in range(3)]; h = [d[1] * f[2] - d[2] * f[1], d[2] * f[0] - d[0] * f[2], d[0] * f[1] - d[1] * f[0]]; D = sum(x * y for x, y in zip(e, h))
            if abs(D) < 1e-12: continue
            t = [o[k] - a[k] for k in range(3)]; u = sum(x * y for x, y in zip(t, h)) / D
            if u < -1e-6 or u > 1 + 1e-6: continue
            q = [t[1] * e[2] - t[2] * e[1], t[2] * e[0] - t[0] * e[2], t[0] * e[1] - t[1] * e[0]]; v = sum(x * y for x, y in zip(d, q)) / D
            if v < -1e-6 or u + v > 1 + 1e-6: continue
            r = sum(x * y for x, y in zip(f, q)) / D
            if 0 < r < most and (not best or r > best[2]):
                w = {}
                for n, x in zip(I, (1 - u - v, u, v)):
                    for bn, y in s.V[n][3]: w[bn] = w.get(bn, 0) + max(0, x) * y
                best = [o[k] + d[k] * r for k in range(3)], w, r
        return best
    def spot(s, p):                            # -> how far along (0 knee, 1 fetlock, 2 hoof), and the angle round the line
        g = []
        for n in (0, 1):
            a, b = s.J[n], s.J[n + 1]; d = [y - x for x, y in zip(a, b)]; g.append(sum((p[c] - a[c]) * d[c] for c in range(3)) / sum(x * x for x in d))
        t = g[0] if g[0] < 1 and math.dist(p, s.J[1]) > 0 and g[1] < 0 or g[0] < .9 else 1 + max(0, g[1]) if g[1] > 0 else 1.0
        o, d = s.line(t); x = [p[c] - o[c] for c in range(3)]; u, v = s.turned(d, 0), s.turned(d, math.pi / 2); return t, math.atan2(sum(a * b for a, b in zip(x, v)), sum(a * b for a, b in zip(x, u)))
    def line(s, t):                            # the middle there, and which way the leg runs (turning gently at the fetlock)
        n = 0 if t < 1 else 1; a, b = s.J[n], s.J[n + 1]; o = [a[c] + (b[c] - a[c]) * (t - n) for c in range(3)]; D = [fit.models_unit3([y - x for x, y in zip(s.J[m], s.J[m + 1])]) for m in (0, 1)]; w = max(0, min(1, (t - .8) / .5)); return o, fit.models_unit3([D[0][c] * (1 - w) + D[1][c] * w for c in range(3)])


def wraps(M0, p, M):                           # leg wraps as thick as on the horse they come from, on the legs of this one: every point goes along with the skin under it
    X, Y = joints(M0), joints(M); A = {k: Limb(M0, X[k], k) for k in X}; B = {k: Limb(M, Y[k], k) for k in Y}; V = []; known = {}
    for v in p.V:
        q = known.get(v[0])
        if not q:
            k = min(X, key=lambda k: min(math.dist(v[0], x) for x in [*X[k], [(a + b) / 2 for a, b in zip(X[k][0], X[k][1])]])); t, w = A[k].spot(v[0]); o, d = A[k].line(t); h = A[k].hit(o, A[k].turned(d, w)); thick = max(.013, min(.03, math.dist(o, v[0]) - h[2])) if h else .015
            o, d = B[k].line(t if t < 1 else 1 + (t - 1) * .75); e = B[k].turned(d, w); h = B[k].hit(o, e)
            if not h: h = min(((x[0], dict(x[3]), 0) for x in B[k].V), key=lambda x: math.dist(x[0], o))
            z = sum(h[1].values()); q = known[v[0]] = tuple(h[0][c] + e[c] * thick for c in range(3)), tuple(e), [(b, x / z) for b, x in h[1].items() if x > 1e-4]
        V.append((q[0], q[1], v[2], list(q[2])))
    q = models.Part('blanket', V, list(p.I)); fit.clear([q], M.parts[0], pads=.007); q.name = p.name; return q


# the same eight places on each head, seen from the side (forward, up): behind the ear, before the ear, eye, bridge of the nose where a noseband goes, corner of the mouth, throat, chin groove, tip of the nose
HEADS = {'gh22': ((1.309, 2.339), (1.367, 2.325), (1.427, 2.16), (1.584, 2.05), (1.507, 1.88), (1.232, 1.932), (1.462, 1.88), (1.671, 1.943)), 'gh3': ((.93, 2.37), (1.0, 2.35), (1.085, 2.18), (1.205, 2.15), (1.17, 1.9), (.918, 1.975), (1.078, 1.927), (1.36, 1.965)),
         'sr_furioso': ((1.05, 2.27), (1.12, 2.22), (1.165, 2.035), (1.28, 1.966), (1.193, 1.73), (.946, 1.885), (1.12, 1.775), (1.37, 1.77)), 'sr_danish': ((1.068, 2.257), (1.12, 2.222), (1.163, 2.035), (1.265, 1.967), (1.166, 1.743), (.937, 1.882), (1.089, 1.771), (1.362, 1.752)),
         'sr_irish': ((1.093, 2.016), (1.16, 1.972), (1.143, 1.79), (1.219, 1.702), (1.087, 1.493), (.9, 1.68), (1.03, 1.525), (1.271, 1.498)), 'sr_appaloosa': ((.913, 2.372), (.98, 2.343), (1.074, 2.18), (1.206, 2.133), (1.192, 1.89), (.91, 1.97), (1.095, 1.93), (1.347, 1.98)),
         'sl_starshine': ((.887, 2.418), (.945, 2.4), (1.04, 2.22), (1.167, 2.17), (1.204, 1.935), (.968, 1.973), (1.114, 1.954), (1.36, 2.05)), 'sl_khaan': ((.75, 2.37), (.81, 2.357), (.975, 2.207), (1.1, 2.162), (1.115, 1.89), (.862, 1.95), (1.025, 1.946), (1.28, 2.056)),
         'sl_concorde': ((.74, 2.4), (.797, 2.376), (.9, 2.193), (1.048, 2.109), (1.085, 1.882), (.787, 1.996), (.985, 1.963), (1.208, 1.995)), 'sl_meteor': ((.829, 2.35), (.887, 2.348), (.996, 2.19), (1.138, 2.167), (1.149, 1.942), (.903, 1.956), (1.045, 1.948), (1.316, 2.053)),
         'sl_tincan': ((.884, 2.32), (.945, 2.295), (1.047, 2.118), (1.19, 2.107), (1.171, 1.912), (.928, 1.862), (1.074, 1.874), (1.357, 2.022))}
HEADS.update(sr_bashkir=HEADS['sr_irish'], nihili=HEADS['sl_khaan'], tincan3=HEADS['sl_tincan'])
BROW = {'gh22': ((1.27, 2.28), (1.43, 2.28)), 'sr_irish': ((1.035, 1.895), (1.175, 1.893)), 'sr_danish': ((1.03, 2.18), (1.17, 2.178)), 'sr_furioso': ((1.015, 2.193), (1.172, 2.178)), 'sl_tincan': ((.869, 2.236), (1.02, 2.235))}      # end and middle of the browband, where the eight places alone would lead it over the roots of the ears
BROW['sr_appaloosa'] = (.897, 2.272), (1.077, 2.262)
BROW.update(sr_bashkir=BROW['sr_irish'], tincan3=BROW['sl_tincan'])


def bent(A, B, soft=.002):                                # the smoothest bending that brings the places A onto B (a thin plate)
    n = len(A); U = lambda d: d * math.log(d) if d > 1e-12 else 0; q = lambda p, r: (p[0] - r[0]) ** 2 + (p[1] - r[1]) ** 2
    K = [[U(q(p, r)) + (soft if p is r else 0) for r in A] + [1, *p] for p in A] + [[1] * n + [0] * 3, [p[0] for p in A] + [0] * 3, [p[1] for p in A] + [0] * 3]; R = [list(r) for r in B] + [[0, 0]] * 3; M = [a + r for a, r in zip(K, R)]; m = n + 3
    for i in range(m):
        k = max(range(i, m), key=lambda k: abs(M[k][i])); M[i], M[k] = M[k], M[i]; M[i] = [x / M[i][i] for x in M[i]]
        for k in range(m):
            if k != i and M[k][i]: M[k] = [x - M[k][i] * y for x, y in zip(M[k], M[i])]
    W = [r[m:] for r in M]
    def go(p): L = [U(q(p, r)) for r in A] + [1, *p]; return [sum(l * w[c] for l, w in zip(L, W)) for c in (0, 1)]
    return go


class Skull(Limb):                             # the skin of a head without its ears, and the line through its middle
    def __init__(s, M, h):
        P = M.parts[0]; s.V = P.V; (a, b), t = h[:2], h[5]; s.c = next(x.g[12] for x in M.bones if x.name == 'Head'); mid = lambda p, q: [s.c, (p[1] + q[1]) / 2, (p[0] + q[0]) / 2]; s.o = mid(a, t); s.e = mid(h[3], h[6]); l = math.dist(a, b); d = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
        def ear(p, high=.012): z, y = p[2] - a[0], p[1] - a[1]; return abs(p[0] - s.c) > .03 and z * d[0] + y * d[1] > -.02 and (y * d[0] - z * d[1] if z * d[0] + y * d[1] < l else p[1] - b[1]) > high or p[1] < t[1] - .015 and p[2] < t[0] + .04      # nor the front of the neck
        s.F, s.more = ([I for I in (P.I[i:i + 3] for i in range(0, len(P.I), 3)) if not any(ear(P.V[n][0], high) for n in I) and all(math.dist(P.V[n][0], s.o) < .6 or math.dist(P.V[n][0], s.e) < .4 for n in I)] for high in (.012, .045)); s.every = [I for I in (P.I[i:i + 3] for i in range(0, len(P.I), 3)) if all(math.dist(P.V[n][0], s.o) < .6 for n in I)]
        X = [P.V[n][0][0] for I in s.F for n in I if math.dist(P.V[n][0][1:], (h[2][1], h[2][0])) < .08]; s.wide = max(X) - min(X)
    def skin(s, o, d):                         # between the ears their roots count
        if not hasattr(s, 'mem'): s.mem = {}
        key = tuple(round(x, 5) for x in (*o, *d))
        if key in s.mem: return s.mem[key]
        h = s.hit(o, d, .4)
        for more in (s.more, s.every):
            if h: break
            F, s.F = s.F, more; h = s.hit(o, d, .4); s.F = F
            if h and more is s.every and abs(h[0][0] - s.c) > .07: h = None      # only right in the middle: elsewhere that would be an ear
        s.mem[key] = h; return h
    def by(s, p):                              # the nearest place on the line, and which way p lies from there
        d = [y - x for x, y in zip(s.o, s.e)]; t = max(0, min(1, sum((x - y) * z for x, y, z in zip(p, s.o, d)) / sum(x * x for x in d))); o = [x + y * t for x, y in zip(s.o, d)]; return o, fit.models_unit3([x - y for x, y in zip(p, o)])


def bridle(M0, M):                             # -> what lays a bridle on the other head: every strap where it goes on a head, as far from the skin as before. Neighbours move together: straps keep their width, buckles their shape, the rings of the bit stay round
    a, b = HEADS[M0.m['id']], HEADS[M.m['id']]; A, B = Skull(M0, a), Skull(M, b); more = [BROW[x] for x in (M0.m['id'], M.m['id'])] if M0.m['id'] in BROW and M.m['id'] in BROW else [(), ()]; go = bent([*a, *more[0]], [*b, *more[1]], .02); k = B.wide / A.wide; ring = {'gh22': (1.521, 1.896)}.get(M0.m['id'], (a[4][0] + .008, a[4][1] - .005)); to = go((a[4][0] + .008, a[4][1] - .005)); side = lambda S, z, y: (lambda L: sum(L) / len(L) if L else .06)([h[2] for u, v in ((0, 0), (.02, .02), (-.02, .02), (.02, -.02), (-.02, -.02)) for h in [S.hit([S.c, y + u, z + v], [w, 0, 0], .4) for w in (1, -1)] if h]); push = side(B, *to) - side(A, *ring) + .008
    def lay(P, I):                             # P: the points, I: their triangles
        bit = {p for p in P if math.dist((p[2], p[1]), ring) < (.066 if M0.m['id'] == 'gh22' else .058)}; old = {}; far = {}
        for i in range(0, len(I), 3):          # which piece a point belongs to: the buckle, the ring, one strap after the other
            for n in I[i:i + 3]: old.setdefault(P[n], set()).update(P[m] for m in I[i:i + 3])
        L = sorted(set(P)); near = {}; wide = {}; R = .045; W_ = .08; seen = set()
        up = list(range(len(P)))
        def end(x):
            while up[x] != x: x = up[x]
            return x
        for i in range(0, len(I), 3):
            for n in I[i + 1:i + 3]: up[end(n)] = end(I[i])
        for r in {end(n) for n in range(len(P))}:                                          # what goes over the middle of the head is a strap, however near it comes to the ring
            N = {P[n] for n in range(len(P)) if end(n) == r}
            if min(x[0] for x in N) < A.c - .02 and max(x[0] for x in N) > A.c + .02: seen |= N
            elif any(p in bit for p in N): far.update(dict.fromkeys(N))
        bit -= {p for p in seen if p not in far}
        for p in L:                            # neighbours along the leather, not across the head
            N = {p: 0}; todo = [p]
            while todo:
                x = todo.pop()
                for y in old.get(x, ()):
                    if y not in N and math.dist(p, y) < W_: N[y] = math.dist(p, y); todo.append(y)
            for y in L:
                if y not in N and math.dist(p, y) < .022: N[y] = math.dist(p, y)      # what lies on it
            near[p] = [(y, (1 - (d / R) ** 2) ** 2) for y, d in N.items() if d < R]; wide[p] = [(y, 1 - (d / W_) ** 4) for y, d in N.items()]
        Q = {}; D = {}; want = {}; lift = {}
        for p in L:
            if p in bit: Q[p] = [B.c + p[0] - A.c + push * (1 if p[0] > A.c else -1), p[1] + to[1] - ring[1], p[2] + to[0] - ring[0]]; continue
            w = sum(w for _, w in near[p]); m = [sum(q[c] * u for q, u in near[p]) / w for c in (2, 1)]; g = go(m); e = [go((m[0] + .01, m[1])), go((m[0], m[1] + .01))]; t = math.atan2((e[0][1] - g[1]) - (e[1][0] - g[0]), (e[0][0] - g[0]) + (e[1][1] - g[1])); u = p[2] - m[0], p[1] - m[1]      # turned with its surroundings but not stretched: a strap stays as wide as it is
            z, y = g[0] + u[0] * math.cos(t) - u[1] * math.sin(t), g[1] + u[0] * math.sin(t) + u[1] * math.cos(t); Q[p] = [B.c + (p[0] - A.c) * k, y, z]; o, d = A.by(p); h = A.skin(o, d); o2, D[p] = B.by(Q[p]); g = B.skin(o2, D[p])
            if h and g: want[p] = max(.005, min(.02, math.dist(o, p) - h[2])) + g[2] - math.dist(o2, Q[p])
        way = {p: fit.models_unit3([sum(D[y][c] * w for y, w in near[p] if y in D) for c in range(3)]) for p in D}      # the whole width of a strap goes the same way
        for p in D:
            W = [(want[y], w) for y, w in near[p] if y in want]
            lift[p] = sum(x * w for x, w in W) / sum(w for _, w in W) if W else None
        low = {p for p in D if p[1] < a[5][1] + .05 and p[2] < (a[5][0] + a[6][0]) / 2}      # the end of the throat lash hangs free under the jaw: level with where it leaves the cheeks, not down along the front of the neck
        for p in low: want.pop(p, 0); lift[p] = None
        for p in [p for p in D if lift[p] is None]: lift[p] = min(((math.dist(p, y), l) for y, l in lift.items() if l is not None), default=(0, 0))[1]
        at = lambda p: Q[p] if p in bit else [x + y * lift[p] for x, y in zip(Q[p], way[p])]
        most = {p: l + .022 for p, l in lift.items()}      # but not up the root of an ear
        for turn in range(8):                  # where the skin still comes through, that piece as a whole a little further out
            V = {p: at(p) for p in L}; need = {}
            def ask(p, T):
                o, d = B.by(p); h = B.skin(o, d)
                if h and .005 > (l := math.dist(o, p) - h[2]) > -.07:
                    for t in T:
                        if t in D: need[t] = max(need.get(t, 0), .005 - l)
            for p in D: ask(V[p], [p])
            for i in range(0, len(I), 3):
                t = [P[n] for n in I[i:i + 3]]
                if any(p in bit for p in t): continue
                for w in ((.5, .5, 0), (0, .5, .5), (.5, 0, .5), (1 / 3, 1 / 3, 1 / 3)): ask([sum(V[p][c] * x for p, x in zip(t, w)) for c in range(3)], [p for p, x in zip(t, w) if x])
            if not need: break
            for p in D: lift[p] = max(lift[p], min(most[p], lift[p] + max((need[y] * w for y, w in wide[p] if y in need), default=0)))
        F = {p: tuple(at(p)) for p in L}
        # the strap over the poll lies on the head and does not rise with what the ears push aside. Some heads have a hole there, under the mane: as high as next to it
        up = lambda h: (lambda d: [0, d[1] / math.hypot(*d), d[0] / math.hypot(*d)])((h[0][0] - h[5][0], h[0][1] - h[5][1])); ua, ub = up(a), up(b); dot = lambda p, u: p[1] * u[1] + p[2] * u[2]
        def tops(S, P, u):                     # how high the skin is under these places
            H = {}
            for p in P:
                g = dot(p, u) - .2; q = [p[0], p[1] - .2 * u[1], p[2] - .2 * u[2]]; h = S.skin(q, u); H[p] = g + h[2] if h and h[2] < .3 else None
            have = sorted((p[0], h) for p, h in H.items() if h is not None)
            for p in [p for p in P if H[p] is None]:
                l = [x for x in have if x[0] < p[0]][-3:]; r = [x for x in have if x[0] > p[0]][:3]; E = [sum(h for _, h in x) / len(x) for x in (l, r) if x]
                if E: H[p] = sum(E) / len(E) + .004
            return H
        top = [p for p in D if abs(p[0] - A.c) < .105 and dot(p, ua) > dot((0, a[0][1], a[0][0]), ua) - .045 and p[2] < a[0][0] - .02]
        ha = tops(A, top, ua); hb = tops(B, [F[p] for p in top], ub)
        for p in top:
            x, y = ha[p], hb[F[p]]
            if x is not None and y is not None: d = y + .005 + max(0, min(.012, dot(p, ua) - x)) - dot(F[p], ub); F[p] = tuple(v + w * d for v, w in zip(F[p], ub))
        return F
    return lay


def limbs(M0, T, M, out):                      # a bridle sits on the head as it did
    lay = bridle(M0, M); rope = re.compile('(?i)(bip001_)?ponytail|(left|right)rein'); by = {p.name: p for p in out}; N = [b.name for b in M0.bones]
    for p in T:
        o = by.get(p.name); low = p.name.lower()
        if not o or len(o.V) != len(p.V) or not re.search('rein|bridle|halter', low): continue
        R = [sum(w for x, w in v[3] if rope.match(N[x])) for v in p.V]; H = [i for i, r in enumerate(R) if r < .5]; no = {n: i for i, n in enumerate(H)}; F = lay([tuple(p.V[i][0]) for i in H], [no[n] for i in range(0, len(p.I), 3) if all(n in no for n in p.I[i:i + 3]) for n in p.I[i:i + 3]])
        low_ = sorted(H, key=lambda i: p.V[i][0][1])[:max(1, len(H) // 6)]; G = [F[tuple(p.V[i][0])] for i in low_]; d = [sum(g[c] - o.V[i][0][c] for g, i in zip(G, low_)) / len(G) for c in range(3)]
        o.V = [(F[tuple(v[0])], u[1], v[2], u[3]) if r < .5 else (tuple(x + y for x, y in zip(u[0], d)), *u[1:]) for v, u, r in zip(p.V, o.V, R)]
    # leg wraps and the straps of the bridle come from the old Jorvik Warmblood: those of the first horse are bowed, and its cheek strap is double. Only its reins stay, they hang on the bones
    M1 = horse(CAT['gh22']); S = {p.name: p for p in stored('gh22')}; lay = bridle(M1, M); N1 = [b.name for b in M1.bones]; A, B = HEADS['gh22'], HEADS[M.m['id']]; ma, mb = ([sum(p[c] for p in X) / len(X) for c in (0, 1)] for X in (A, B))
    k = sum(complex(q[0] - mb[0], q[1] - mb[1]) * complex(p[0] - ma[0], p[1] - ma[1]).conjugate() for p, q in zip(A, B)); k /= abs(k); done = []; N = [b.name for b in M.bones]
    def split(p, names):                       # the triangles of the reins, and the others
        T = [p.I[i:i + 3] for i in range(0, len(p.I), 3)]; hung = [sum(w for x, w in v[3] if rope.match(names[x])) > .5 for v in p.V]
        key = [tuple(round(x, 4) for x in v[0]) for v in p.V]; edge = {key[n] for t in T if any(hung[n] for n in t) for n in t if not hung[n]}; mine = lambda t: any(hung[n] or key[n] in edge for n in t)      # with the first stretch from the bit, which hangs on the head
        return [t for t in T if mine(t)], [t for t in T if not mine(t)]
    def cut(p, T, new=lambda n, v: v): no = {n: i for i, n in enumerate(sorted({n for t in T for n in t}))}; return [new(n, p.V[n]) for n in no], [no[n] for t in T for n in t]
    for o in out:
        if 'sock' in o.name.lower(): done.append(wraps(M1, next(p for n, p in S.items() if 'sock' in n.lower()), M)); continue
        p = S.get(o.name)
        if p and re.search('rein|bridle|halter', o.name.lower()):
            V, I = cut(o, split(o, N)[0]); W = [v for t in split(o, N)[1] for v in (o.V[n] for n in t)]
            if W:
                hold = W[0][3]; T = split(p, N1)[1]; P, J = cut(p, T, lambda n, v: tuple(v[0])); F = lay(P, J)
                def new(n, v): w = complex(v[1][2], v[1][1]) * k; return F[tuple(v[0])], (v[1][0], w.imag, w.real), v[2], list(hold)
                X, J = cut(p, T, new); o = models.Part(o.name, V + X, I + [n + len(V) for n in J])
        done.append(o)
    return done


def stored(i):                                 # the pieces of <id>.tack
    with open(os.path.join(OUT, i + '.tack'), 'rb') as f: d = f.read()
    n = struct.unpack_from('<I', d)[0]; h = json.loads(d[4:4 + n]); z = zlib.decompress(d[4 + n:]); o = 0; P = []
    for name, a, b in h['parts']:
        V = [(x[:3], x[3:6], x[6:8], [(j, w) for j, w in zip(x[8:12], x[12:16]) if w]) for x in struct.iter_unpack('<8f4H4f', z[o:o + 56 * a])]; o += 56 * a; P.append(models.Part(name, V, list(struct.unpack_from('<%dI' % b, z, o)))); o += 4 * b
    return P


LEGACY = {'sl_starshine': 'StarshineSadle', 'sl_concorde': 'Concorde_Sadle', 'sl_meteor': 'Meteor_Sadle', 'sl_tincan': 'Tincan_Sadle', 'sl_khaan': 'KhaanSadle', 'tincan3': 'Tincan_Sadle', 'nihili': 'KhaanSadle'}


def legacy(old, i):                            # the tack this horse wears in Starshine Legacy: [(place, main bone)], standing on our model of it
    O = old; d = O.read(O.SL, LEGACY[i] + 'Skin.ssk'); B, S = O.ssk(d); q = 16; L = []; G = []
    for _ in range(struct.unpack_from('<I', d, 12)[0]): n = struct.unpack_from('<I', d, q)[0]; q += 4 + 56 * n; L.append(S[:n]); S = S[n:]
    for b in B: X = O.trs(b['t'], b['s'], b['q'], 0); G.append(O.mul(X, G[b['p']]) if b['p'] >= 0 else X)
    K = [O.mul(b['m'], x) for b, x in zip(B, G)]; L.sort(key=lambda x: not any('Foot' in B[b]['n'] for s in x for b, _ in s[2])); M = horse(CAT[i])
    def place(s): return [sum(a * (s[0][0] * K[j][0][c] + s[0][1] * K[j][1][c] + s[0][2] * K[j][2][c] + K[j][3][c]) for j, a in s[2]) for c in range(3)]
    body = [place(s) for s in L[0]]; best = min((off([((p[0] * x, p[1], p[2] * z),) for p in body], M.parts[0].V, 200), x, z) for x in (1, -1) for z in (1, -1)); e, x, z = best
    return M, e, [((p[0] * x, p[1], p[2] * z), B[max(s[2], key=lambda t: t[1])[0]]['n']) for l in L[1:] if len(l) > 100 for s in l for p in [place(s)]]


def settle(old, i, D):                         # a Starshine Legacy horse: today's pieces, with saddle and bridle exactly where its own were
    M, e, R = legacy(old, i); _, T = M, like(CAT[i], D, False, False)[1]; N = [b.name for b in M.bones]; main = lambda v: N[max(v[3], key=lambda t: t[1])[0]]
    span = lambda P: [(min(p[c] for p in P), max(p[c] for p in P)) for c in range(3)]; ends = lambda a, b: [((y1 - y0) / (x1 - x0), y0 - x0 * (y1 - y0) / (x1 - x0)) for (x0, x1), (y0, y1) in zip(a, b)]
    by = {p.name.lower(): p for p in T}; head = re.compile('(?i)head|jaw'); rope = re.compile('(?i)(bip001_)?ponytail|(left|right)rein')
    S = ends(span([v[0] for v in by['horsesaddle2'].V]), span([p for p, n in R if re.search('(?i)spine|stirrup|pelvis|sad', n)]))
    S[1] = 1, 0; go = lambda A, p: tuple(p[c] * A[c][0] + A[c][1] for c in range(3)); far = sum(go(S, (0, 0, v[0][2]))[2] - v[0][2] for v in by['horsesaddle2'].V) / len(by['horsesaddle2'].V)
    for p in T:
        low = p.name.lower()
        if 'saddle' in low or 'blanket' in low: p.V = [((v[0][0], v[0][1], v[0][2] + far), *v[1:]) for v in p.V]
    return M, snug(moving(M, fit.clear(T, M.parts[0])), M.parts[0])


# ---- the newest horses (2026): one set of tack for all, and per horse a list of where each bone of a piece goes (which bone it follows, turn, place, size)
class Drivers:                                 # joints 2026 hangs between two bones: at the weighted middle of both, turned like the bone they sit on (or also blended, where the file says so)
    def __init__(s, objs, M, H):
        from scene import elf
        s.M = M; s.D = {}; clips = [c for c in M.clips() if c.lower().endswith(('_idle', '_walk', '_trot', '_canter', '_gallop'))]
        s.poses = [[b.g for b in M.bones]] + [G for c in clips for G in M.poses(c, (0, .2, .4, .6, .8))]
        def local(o):
            v = {r.h: r.d for r in o.r if r.h in (0x0e6cd8ee, 0x09f1160e) and r.d is not None}
            q, p = v.get(0x0e6cd8ee), v.get(0x09f1160e); return models.mat(struct.unpack('<4f', q[:16]) if q else (0, 0, 0, 1), struct.unpack('<3f', p[:12]) if p else (0, 0, 0))
        def end(path, b):                      # -> bone, place on it
            n = path.split('/')
            if n[-1] == 'parent':
                for _ in n[1:]: b = M.bones[b].parent
                return b, None
            if elf(n[-1]) in H: return H[elf(n[-1])], None
            o = next(o for o in objs if str(o.name) == n[-1]); return H[elf(str(objs[o.parent].name))], local(o)
        for o in objs:
            if o.cls != 337: continue
            b = H[elf(str(objs[o.parent].name))]; E = []; turn = [any(r.h == 0x06321808 + k and r.v for r in o.r) for k in range(3)]
            for r in o.r:
                if r.h == 0x0d5f0cd2: E.append([*end(r.text, b), 0])
                elif r.h == 0x0e86fc75 and E: E[-1][2] = struct.unpack('<f', struct.pack('<I', r.v))[0]
            s.D.setdefault(elf(str(o.name)), []).append((b, E, turn))

    def find(s, t, h):
        L = s.D.get(t); return L and next((d for d in L if d[0] == h), L[0])

    def at(s, d, G):
        b, E, turn = d; W = [(models.mul(x, G[k]) if x else G[k], w) for k, x, w in E]; z = sum(w for _, w in W); q = None
        p = [sum(m[12 + c] * w for m, w in W) / z for c in range(3)]
        if any(turn):                          # only the file's marked axes would turn; taken together here
            for m, w in W:
                a = models.quat(m)
                if q is None: q = a; continue
                g = -1 if sum(x * y for x, y in zip(q, a)) < 0 else 1; f = w / z; q = models.unit([x * (1 - f) + g * y * f for x, y in zip(q, a)])
        return models.mat(q or models.quat(G[b]), p)

    def bones(s, d, X):
        """which bones, and how much of each, move a joint most like that"""
        b, E, turn = d; c = [b]
        for k, x, w in E:
            for j in (k, s.M.bones[k].parent):
                if j >= 0 and j not in c and w: c.append(j)
        c = c[:4]; Z = models.mul(X, s.at(d, s.poses[0])); pts = [models.move(p, Z) for p in ((0, 0, 0), (.08, 0, 0), (0, .08, 0), (0, 0, .08))]; back = models.inv(Z); A = []; R = []
        for G in s.poses[1:]:
            D = models.mul(X, s.at(d, G)); now = [models.mul(s.M.bones[k].ibm, G[k]) for k in c]
            for p in pts: R.append(models.move(models.move(p, back), D)); A.append([models.move(p, m) for m in now])
        def bad(w): return sum(sum((sum(x * a[i] for x, a in zip(w, q)) - r[i]) ** 2 for i in range(3)) for q, r in zip(A, R))
        def mixes(n, left):
            if n == 1: yield (left,); return
            for a in range(left + 1):
                for r in mixes(n - 1, left - a): yield (a, *r)
        if not R: return [(k, w / sum(e[2] for e in E)) for k, _, w in E if w], 0
        w = min(mixes(len(c), 10), key=lambda w: bad([x / 10 for x in w])); return [(k, x / 10) for k, x in zip(c, w) if x], (bad([x / 10 for x in w]) / len(R)) ** .5


def mirrored(m, P, f, say=False):
    from scene import Scene, elf
    M = horse(m); H = {}
    for i, b in enumerate(M.bones):
        for n in (b.name, b.old): H.setdefault(elf(n), i); H.setdefault(elf(n.lower()), i)
    Q = Scene(P.read('fo_horsetack.scene')).objs
    def path(i):
        n = []
        while i >= 0: n.append(str(Q[i].name)); i = Q[i].parent
        return '/'.join(n[::-1])
    mesh = {path(i): o.val(fit.MESH, '') for i, o in enumerate(Q) if o.cls == 33}; out = []; lost = set(); done = set()
    objs = Scene(P.read(f)).objs; drive = Drivers(objs, M, H); known = {}
    for o in objs:
        if o.cls != 327: continue
        L = []; where = ''
        for r in o.r:
            if r.h == 0x061888f4: where = (r.text or '').split('HorseTack/')[-1]
            elif r.h == 0x0767a464: L.append([r.v, r.v, (0, 0, 0, 1), (0, 0, 0), (1, 1, 1), None]); last = 0
            elif L and r.h == 0x02437e94: L[-1][1] = r.v
            elif L and r.h == 0x08b639b4: L[-1][5] = r.v
            elif L and r.h in (0x0e6cd8ee, 0x09f1160e, 0x0bab6135) and r.d is not None:
                k = {0x0e6cd8ee: 2, 0x09f1160e: 3, 0x0bab6135: 4}[r.h]
                if k <= last: break            # the same numbers follow once more at the end
                last = k; L[-1][k] = struct.unpack('<%df' % (4 if k == 2 else 3), r.d[:16 if k == 2 else 12])
        g = mesh.get(where, '').lower()
        if g + '.psm' not in P.files or g in done: continue
        done.add(g); B, parts = models.read_parts(P.read(g + '.psm'), P.read(g + '.pme'), lambda n: True); K = {}
        for i, b in enumerate(B): K.setdefault(elf(b.name), i); K.setdefault(elf(b.name.lower()), i)
        n = 115
        for i, b in enumerate(B):              # the newest pieces are listed by the numbers of their bones
            k = models.ID.get(b.name)
            if k is None: n += 1; k = n
            K.setdefault(k, i)
        rest = [models.inv(b.ibm) for b in B]; G = [None] * len(B); to = [0] * len(B); set_ = {}
        for a, c, q, p, s, by in L:
            t, h = K.get(c), H.get(a)               # a: the horse's bone, c: the piece's
            if t is None or h is None: lost.add((a, c)); continue
            x, y, z, w = models.unit(q); R = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]
            d = drive.find(by, h); set_[t] = d or h, [R[0] * s[0], R[1] * s[0], R[2] * s[0], 0, R[3] * s[1], R[4] * s[1], R[5] * s[1], 0, R[6] * s[2], R[7] * s[2], R[8] * s[2], 0, *p, 1]
        for i, b in enumerate(B):
            if i in set_:
                h, X = set_[i]
                if type(h) is int: G[i] = models.mul(X, M.bones[h].g); to[i] = [(h, 1)]
                else:
                    G[i] = models.mul(X, drive.at(h, drive.poses[0])); k = (id(h), tuple(X)); to[i], e = known[k] = known.get(k) or drive.bones(h, X)
                    if say: print('      ', where[:30], b.name, [(M.bones[j].name, w) for j, w in to[i]], 'off %.3f' % e)
            elif b.parent >= 0: G[i] = models.mul(models.mul(rest[i], models.inv(rest[b.parent])), G[b.parent]); to[i] = to[b.parent]
            else: h = H.get(elf(b.name), 0); G[i] = M.bones[h].g; to[i] = [(h, 1)]
        T = [models.mul(b.ibm, x) for b, x in zip(B, G)]
        if L and not set_: continue          # made for other horses only
        for p in parts:
            V = []
            for a, n, t, w in p.V:
                q = [0, 0, 0]; u = [0, 0, 0]; z = {}
                for b, x in w:
                    e, k = models.move(a, T[b]), models.turn(n, T[b]); 
                    for j, y in to[b]: z[j] = z.get(j, 0) + x * y
                    for c in range(3): q[c] += e[c] * x; u[c] += k[c] * x
                z = sorted(z.items(), key=lambda j: -j[1])[:4]; g = sum(j[1] for j in z); V.append((tuple(q), fit.models_unit3(u), t, [(j, y / g) for j, y in z]))
            p.V = V; out.append(p)
        if say: print('  ', where, g, len(L), 'links', len(set_), 'used', [p.name for p in parts])
    if say: print('  not found:', len(lost))
    return M, out


# ---- everything
SAME = {'gconcorde': 'gh60', 'khaan60': 'gh60', 'nihili2': 'gh43', 'acerbus': 'gh57'}      # the very same body as a horse with tack
LIKE = {'gh24': 'gh10', 'gmeteor': 'gh30', 'gstarshine': 'gh30', 'gtincan': 'gh30'}          # nearly
NEW = {'gh102': 'fo_ghorse102_keypose.scene', 'gh102_magicsummerwater': 'fo_ghorse102_magicsummerwater_keypose.scene', 'gh103': 'fo_ghorse103_keypose.scene', 'gh104': 'fo_ghorse104_keypose.scene', 'gh105': 'fo_ghorse105_keypose.scene',
       'gh105_magicwinteraurora01': 'fo_ghorse105_magicalaurora_keypose.scene', 'gh106': 'fo_ghorse106_keypose.scene', 'gh107': 'fo_ghorse107_keypose.scene', 'gh108': 'fo_ghorse108_keypose.scene'}


def make(job):
    i, D, get = job; m = CAT[i]
    try:
        if i in SRC or i in SAME: v, f = SRC[SAME.get(i, i)][:2]; M, T, d = own(m, get(v), f); how = 'own ' + v
        elif i in NEW: M, T = mirrored(m, get('2026'), NEW[i]); d = 0; how = 'shared 2026'
        elif i in LIKE:
            v, f = SRC[LIKE[i]][:2]; P = get(v); M = horse(m); M.settle('like ' + LIKE[i]); B, L = models.read_parts(P.read(f), P.read(f[:-4] + '.pme'), lambda n: is_tack(n) or bool(fit.BODY.match(n))); L.sort(key=lambda p: not fit.BODY.match(p.name)); seen = set()
            T = fit.clear(fit.gear(M, (B, [p for p in L if not (p.name in seen or seen.add(p.name))]), False), M.parts[0]); d = 0; how = 'like ' + LIKE[i]
        elif i in LEGACY: import oldgames; M, T = settle(oldgames, i, D); d = 0; how = 'Starshine Legacy'
        else: M, T = like(m, D, False); d = 0; how = 'Season Riders'
        save(i, M, T, how); return i, how, round(d, 4), len(T), sum(len(p.V) for p in T)
    except Exception as e: import traceback; return i, 'FAIL ' + traceback.format_exc()[-300:], 9, 0, 0


def start():
    global CAT, SRC
    CAT = {m['id']: m for m in json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models']}; SRC = json.load(open(os.path.join(HERE, 'tack_sources.json')))


def every(get, ids=None):
    start(); sys.path.insert(0, os.path.join(TOP, 'Create a Horse', 'source', 'build')); import oldgames
    L = [i for i in CAT if i in SRC or i in SAME or i in LIKE or i in NEW or i in LEGACY or i.startswith('sr_')]; L = [i for i in L if not ids or i in ids]
    D = own(CAT['gh3'], get(SRC['gh3'][0]), SRC['gh3'][1])[:2] if any(i in LEGACY or i.startswith('sr_') for i in L) else None
    with mp.Pool(6, start) as p: return p.map(make, [(i, D if i in LEGACY or i.startswith('sr_') else None, get) for i in L], 1)


def snug(parts, body):                         # a girth that hangs below the belly is drawn up to it
    for p in parts:
        if 'saddle' not in p.name.lower(): continue
        up = list(range(len(p.V)))
        def top(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        at = {}
        for i, v in enumerate(p.V): k = tuple(round(c, 4) for c in v[0]); up[top(i)] = top(at.setdefault(k, i))
        for i in range(0, len(p.I), 3): a, b, c = p.I[i:i + 3]; up[top(a)] = top(b); up[top(b)] = top(c)
        L = {}
        for i in range(len(p.V)): L.setdefault(top(i), []).append(i)
        for G in L.values():
            y = [p.V[i][0][1] for i in G]; lo, hi = min(y), max(y); U = [i for i in G if p.V[i][0][1] < lo + .03]
            if not any(abs(p.V[i][0][0]) < .06 for i in U): continue
            z = sum(p.V[i][0][2] for i in U) / len(U); B = [v[0][1] for v in body.V if abs(v[0][0]) < .1 and abs(v[0][2] - z) < .12 and v[1][1] < -.5 and v[0][1] > .6]
            if not B: continue
            belly = min(B); gap = belly - .012 - lo; edge = belly + .3
            if not .015 < gap < .9 or hi < belly: continue
            for i in G:
                v = p.V[i]
                if v[0][1] < edge: p.V[i] = ((v[0][0], edge - (edge - v[0][1]) * (edge - lo - gap) / (edge - lo), v[0][2]), *v[1:])
    return parts


_packs = {}
def game(v):
    if v not in _packs: _packs[v] = Packs(os.path.join(TOP, '..', 'All SSO Data Files', v, 'original'))
    return _packs[v]


if __name__ == '__main__':
    for r in every(game, sys.argv[1:]): print(*r)
