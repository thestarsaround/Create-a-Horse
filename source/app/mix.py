# The mane and tail of one horse on the body of another. A mixed model is called "<body>~<hair>" and works like any other model:
# its corners are those of the body's model followed by those of the hair's model, moved to where they belong on that body.
import array, json, math, os, struct
import fit, models

KEEP = ('wing', 'floof')                       # what belongs to the body although the library counts it as hair


def kept(p): return p['k'] == 'body' or any(k in p['n'].lower() for k in KEEP)
def worn(p): return p['k'] == 'hair' and not any(k in p['n'].lower() for k in KEEP)


def entry(cat, id):
    """the catalogue's entry of a mixed model (ui/mix.js makes the same one)"""
    b, h = id.split('~'); B, H = cat[b], cat[h]; n = corners(B)
    P = [dict(p, all=1, y=None) if p['k'] == 'hair' else p for p in B['parts'] if kept(p)] + [dict(p, s=p['s'] + n) for p in H['parts'] if worn(p)]
    return dict({k: v for k, v in B.items() if k not in ('cut', 'styles', 'all', 'hair')}, mix=[B, H], parts=P, styles=H['styles'], all=H.get('all'), hair=H['hair'])


def corners(m): return max(p['s'] + p['c'] for p in m['parts'])


class Cat(dict):
    def __missing__(s, id):
        if '~' not in str(id): raise KeyError(id)
        s[id] = e = entry(s, id); return e
    def __contains__(s, id): return dict.__contains__(s, id) or '~' in str(id) and all(dict.__contains__(s, k) for k in id.split('~'))


def tail_of(Y, high):
    """-> where the tail begins, which way it hangs, its row of bones (none in the oldest horses, whose tail hangs on the pelvis), its corners then"""
    G = {b.name: b.g[12:15] for b in Y.bones}; row = [n for n in ('Tail', 'Tail1', 'Tail2', 'Tail3', 'Tail4') if n in G and G[n][1] > .3 * high]
    if len(row) > 1: return G[row[0]], [G[row[-1]][c] - G[row[0]][c] for c in range(3)], row, set()
    z = min((G[n][2] for n in ('Pelvis', 'Bip001_Pelvis') if n in G and G[n][1] > .3 * high), default=None); K = {k for p in Y.m['parts'] if worn(p) for k in Y.I[p['s']:p['s'] + p['c']]} if z is not None else ()
    K = {k for k in K if Y.V[k][0][2] < z + .05 and sum(x for b, x in Y.V[k][3] if 'elvis' in Y.bones[b].name or Y.bones[b].name == 'Spine') > .6}; mean = lambda L: [sum(p[c] for p in L) / len(L) for c in range(3)]
    if len(K) > 12: L = sorted((Y.V[k][0] for k in K), key=lambda p: -p[1]); a = mean(L[:max(3, len(L) // 8)]); b = mean(L[-max(3, len(L) // 3):]); return [0, a[1], a[2]], [0, b[1] - a[1], b[2] - a[2]], [], K
    L = [v[0] for p in Y.m['parts'] if p['k'] == 'body' for v in (Y.V[k] for k in set(Y.I[p['s']:p['s'] + p['c']])) if abs(v[0][0]) < .06 and v[0][1] > high * .92]; a = min(L, key=lambda p: p[2]) if L else (0, high, -.8); return [0, a[1], a[2] + .03], [0, -1, -.35], row[:1], set()


def smooth(p, N, n=12):                        # middle of what the nearest known places say, near ones count more
    L = N.near(p, None, n); t = sum(1 / (d + .02) for d, _ in L)
    return [sum(N.P[i][1][c] / (d + .02) for d, i in L) / t for c in range(3)] if L else None


def wear(M, X):
    """the hair of X on the body of M -> [(place, direction, picture place, [(bone of M, weight)])] for every corner of X"""
    at = {b.name: i for i, b in enumerate(M.bones)}; A = {b.name: b.g[12:15] for b in M.bones}; D = {b.name: b.g[12:15] for b in X.bones}; bx = [i for i, p in enumerate(X.m['parts']) if p['k'] == 'body']; bm = [max((i for i, p in enumerate(M.m['parts']) if p['k'] == 'body'), key=lambda i: M.m['parts'][i]['c'])]
    def points(Y, L):
        V = {k for p in (Y.m['parts'][i] for i in L) for k in Y.I[p['s']:p['s'] + p['c']]}; return [Y.V[k] for k in V]
    PM, PX = points(M, bm), points(X, bx); names = [b.name for b in M.bones], [b.name for b in X.bones]
    # the horse in a few boxes: how big head, neck and hindquarters are, by the skin that hangs on their bones
    head = fit.there('Head', A), fit.there('Head', D)
    def under(Y, top):                         # the bones that hang on this one
        n = [b.name for b in Y.bones]; r = n.index(top); out = {r}
        for i, b in enumerate(Y.bones):
            j = i
            while j >= 0 and j != r: j = Y.bones[j].parent
            if j == r: out.add(i)
        return out
    def size(P, B):
        L = [v[0] for v in P if v[3] and max(v[3], key=lambda t: t[1])[0] in B]
        if len(L) < 20: return None
        m = [sum(p[c] for p in L) / len(L) for c in range(3)]; return m, math.sqrt(sum((p[1] - m[1]) ** 2 + (p[2] - m[2]) ** 2 for p in L) / len(L)), math.sqrt(sum(p[0] ** 2 for p in L) / len(L))
    turn, grow, wide = (1, 0), 1, 1
    if head[0] and head[1]:
        a, d = size(PM, under(M, head[0])), size(PX, under(X, head[1]))
        if a and d:
            oa, od = [a[0][c] - A[head[0]][c] for c in range(3)], [d[0][c] - D[head[1]][c] for c in range(3)]; w = math.atan2(oa[1], oa[2]) - math.atan2(od[1], od[2]); turn = math.cos(w), math.sin(w); grow = max(.5, min(1.8, a[1] / d[1])); wide = max(.5, min(1.8, a[2] / d[2]))
    high = lambda S: max(.2, next((S[n][1] for n in ('Spine2', 'Spine1', 'Bip001_Pelvis', 'spine_pelvis_C_JNT') if n in S), 1.5))
    body = high(A) / high(D); chain = {}
    kids = {}
    for i, b in enumerate(X.bones): kids.setdefault(b.parent, []).append(i)
    inhead = under(X, head[1]) if head[1] else set(); tail = under(X, 'Tail') if 'Tail' in D else set()
    low = {n for n in at if A[n][1] < .3 * high(A)}; stand = {n: k for n, k in at.items() if n not in low} or at      # some skeletons begin with a bone on the ground
    for i, b in enumerate(X.bones):
        j = i; n = None
        while j >= 0 and n is None: n = fit.there(X.bones[j].name, stand); j = X.bones[j].parent if n is None else j
        n = n or next((x for x in ('Bip001_Pelvis', 'spine_pelvis_C_JNT', 'Pelvis') if x in stand), M.bones[0].name); o = X.bones[max(j, 0)].name
        if i in inhead: o, n2 = head[1], head[0]
        else: n2 = n
        chain[i] = at[n], o, n2, i in inhead, i in tail
    TX, TM = tail_of(X, high(D)), tail_of(M, high(A)); own = TX[3]; rigid = len(TX[2]) < 2 or len(TM[2]) < 2      # one of them has no bones in its tail: it goes over in one piece
    if rigid: w = math.atan2(TM[1][1], TM[1][2]) - math.atan2(TX[1][1], TX[1][2]); swing = math.cos(w), math.sin(w)
    def hang(v):
        a = [(v[0][c] - TX[0][c]) * body for c in range(3)]; c = v[1]; a = [a[0], a[1] * swing[0] + a[2] * swing[1], a[2] * swing[0] - a[1] * swing[1]]; c = (c[0], c[1] * swing[0] + c[2] * swing[1], c[2] * swing[0] - c[1] * swing[1]); p = tuple(a[k] + TM[0][k] for k in range(3)); L = TM[2]
        if len(L) < 2: return p, c, v[2], [(at[L[0]] if L else at[next((x for x in ('Pelvis', 'Bip001_Pelvis', 'spine_pelvis_C_JNT') if x in stand), M.bones[0].name)], 1)]
        d = math.sqrt(sum(x * x for x in a)); go_ = 0                         # along the row of bones, as far as it is from the root
        for m, n in zip(L, L[1:]):
            l = math.dist(A[m], A[n]) or .01
            if d < go_ + l: f = (d - go_) / l; return p, c, v[2], [(at[m], 1 - f), (at[n], f)]
            go_ += l
        return p, c, v[2], [(at[L[-1]], 1)]
    row = [n for n in ('Tail', 'Tail1', 'Tail2', 'Tail3', 'Tail4') if n in D and n in A]; bend = {}      # the tail hangs the way it does on the body: the game moves it from there
    for a, b in zip(row, row[1:]):
        u, v = [D[b][c] - D[a][c] for c in range(3)], [A[b][c] - A[a][c] for c in range(3)]
        if math.hypot(u[1], u[2]) > .01 and math.hypot(v[1], v[2]) > .01: w = math.atan2(v[1], v[2]) - math.atan2(u[1], u[2]); bend[a] = bend[b] = math.cos(w), math.sin(w)
    def go(v):
        p, q, w = [0, 0, 0], [0, 0, 0], {}
        for b, x in v[3]:
            k, o, n, h, t = chain[b]; w[k] = w.get(k, 0) + x; a = [v[0][c] - D[o][c] for c in range(3)]; c = v[1]
            if h: a = [a[0] * wide, (a[1] * turn[0] + a[2] * turn[1]) * grow, (a[2] * turn[0] - a[1] * turn[1]) * grow]; c = (c[0], c[1] * turn[0] + c[2] * turn[1], c[2] * turn[0] - c[1] * turn[1])
            else:
                a = [e * body for e in a]; r = bend.get(o) if t else None
                if r: a = [a[0], a[1] * r[0] + a[2] * r[1], a[2] * r[0] - a[1] * r[1]]; c = (c[0], c[1] * r[0] + c[2] * r[1], c[2] * r[0] - c[1] * r[1])
            for e in range(3): p[e] += (a[e] + A[n][e]) * x; q[e] += c[e] * x
        return tuple(p), models.unit(q) if any(q) else (0, 1, 0), v[2], list(w.items())
    # the other body after the same move: where it still lies beside ours, the hair on it moves along
    moved = [go(v) for v in PX]; mine = fit.Cloud(PM); G = {}
    def out(P, p, n):                          # how high a place is above the skin
        L = P.near(p, None, 5); t = sum(1 / (d + .01) for d, _ in L); return (sum(sum((p[c] - P.P[i][0][c]) * P.P[i][1][c] for c in range(3)) / (d + .01) for d, i in L) / t, models.unit([sum(P.P[i][1][c] / (d + .01) for d, i in L) for c in range(3)]), L[0][0]) if L else (1, (0, 1, 0), 1)
    cell = {}
    for v in moved: cell.setdefault(tuple(round(c * 14) for c in v[0]), v)
    pull = []
    for v in cell.values():
        L = mine.near(v[0], v[1], 4)
        if not L or L[0][0] > .45: continue
        z = sum(1 / (d + .01) for d, _ in L); pull.append((v[0], [sum((PM[i][0][c] - v[0][c]) / (d + .01) for d, i in L) / z for c in range(3)]))
    soft = fit.Cloud(pull, .12) if pull else None; field = {}; old = fit.Cloud(moved)
    def shift(p):
        k = tuple(round(c * 25) for c in p)
        if k not in field: field[k] = (smooth([c / 25 for c in k], soft, 24) if soft else None)
        return field[k]
    use = {k for p in X.m['parts'] if worn(p) for k in X.I[p['s']:p['s'] + p['c']]}; res = [None] * len(X.V); known = {}
    root = shift(go(((D['Tail'][0], D['Tail'][1], D['Tail'][2]), (0, 1, 0), None, [(next(i for i, b in enumerate(X.bones) if b.name == 'Tail'), 1)]))[0]) if tail and not rigid else None
    for k in use:
        v = X.V[k]; key = v[0]
        if key in known: a, f = known[key]; g = hang(v) if f else go(v); res[k] = a, g[1], g[2], g[3]; continue
        t = sum(x for b, x in v[3] if b in tail)
        if rigid and (k in own or t >= .5): a = hang(v); known[key] = a[0], 1; res[k] = a; continue
        p, n, uv, w = go(v); s = shift(p) or (root or (0, 0, 0)); s = [a * (1 - t) + b * t for a, b in zip(s, root)] if root and t else s; q = [a + b for a, b in zip(p, s)]
        if t < .5:                             # as high above the skin as it was on its own horse, never inside
            h, _, d = out(old, p, n); e, m, d2 = out(mine, q, n)
            if d2 < .12 and d < .15:
                least = max(.004, min(h, .05)) if h > -.01 else h; lift = least - e
                if lift > 0: q = [a + b * min(lift, .12) for a, b in zip(q, m)]
        known[key] = tuple(q), 0; res[k] = tuple(q), n, uv, w
    return [r or ((0, 0, 0), (0, 1, 0), v[2], [(0, 1)]) for r, v in zip(res, X.V)]


def load(lib, m):
    """a model of the library, mixed ones too, as a models.Model"""
    if not m.get('mix'): return models.Model(lib, m)
    b, h = m['mix']; M = models.Model(lib, b); X = models.Model(lib, h); n = len(M.V); M.join = n, len(M.I); M.V = M.V + wear(M, X); M.I = M.I + array.array('I', [i + n for i in X.I]); M.m = m; return M


def places(M):
    """for the window: the places and directions of the hair's corners, in the measure of the body's own shape file"""
    n = M.join[0]; raw = M.raw; back = []; K = range(0, n, 7)
    for c in range(3):                         # each axis: shape file = a * skeleton (one of its axes) + b
        best = None; my = sum(raw[i * 8 + c] for i in K) / len(K)
        for d in range(3):
            mx = sum(M.V[i][0][d] for i in K) / len(K); s = sum((M.V[i][0][d] - mx) ** 2 for i in K) or 1; a = sum((M.V[i][0][d] - mx) * (raw[i * 8 + c] - my) for i in K) / s; b = my - a * mx; e = sum((raw[i * 8 + c] - a * M.V[i][0][d] - b) ** 2 for i in K)
            if best is None or e < best[0]: best = e, d, a, b
        back.append(best[1:])
    o = array.array('f')
    for p, d, *_ in M.V[n:]: o.extend(p[k] * a + b for k, a, b in back); o.extend(d[k] * (1 if a > 0 else -1) for k, a, b in back)
    return o.tobytes()


def skin(M):
    """for the 3D export: which bones every corner hangs on, how much, and its place and direction on the skeleton as the .rig file has it"""
    k = -1 if M.h['back'] else 1; J, W, P = bytearray(), bytearray(), array.array('f')
    for p, d, _, w in M.V:
        w = sorted(w, key=lambda x: -x[1])[:4]; t = sum(x for _, x in w) or 1; q = [int(x / t * 255) for _, x in w]; q[0] += 255 - sum(q); w = [b for b, _ in w]; z = 4 - len(w)
        J += bytes(w + [0] * z); W += bytes(q + [0] * z); P.extend((p[0] * k, p[1], p[2] * k, d[0] * k, d[1], d[2] * k))
    return bytes(J + W) + P.tobytes()
