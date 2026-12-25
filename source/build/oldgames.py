# Horse skeletons and animations of the oldest games, read from their data.csa archives:
#   Starshine Legacy  .ssk (skin and skeleton) + .san (animation)      Season Riders  .psm + .pan, an early form of Star Stable's own
# The app's models of those games are mirrored copies (z), so everything here is mirrored as well: load() and clip() give what fits models/<id>.bin.
import struct, re, os, math, array, collections
from deco import trs, mul, inv
U = struct.unpack_from
DONE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'All SSO Data Files')); _T = {}

def table(g):
    if g not in _T:
        with open(os.path.join(DONE, g, 'original', 'data.csa'), 'rb') as f: n = U('<I', f.read(20), 16)[0]; b = f.read(n * 136)
        _T[g] = {b[i * 136 + 8:i * 136 + 136].split(b'\0')[0].decode('latin1').replace('\\', '/').split('/')[-1].lower(): U('<II', b, i * 136) for i in range(n)}
    return _T[g]

def read(g, n):
    o, s = table(g)[n.lower()]
    with open(os.path.join(DONE, g, 'original', 'data.csa'), 'rb') as f: f.seek(o); return f.read(s)

def text(d, i):
    L = U('<I', d, i)[0]; return d[i + 4:i + 4 + L].decode('latin1'), i + 4 + L

def ssk(d):
    """-> bones like rigs.bones, points like rigs.skin"""
    i = 16; S = []
    for _ in range(U('<I', d, 12)[0]):
        n = U('<I', d, i)[0]; i += 4
        for _ in range(n):
            v = U('<6f', d, i); c = d[i + 24]; w = U('<3f', d, i + 28); b = d[i + 44:i + 48]; w = list(w) + [1 - sum(w)]
            S.append((v[:3], v[3:], [(b[k], w[k]) for k in range(min(4, c)) if w[k] > 1e-4])); i += 56
    B = []; n = U('<I', d, i)[0]; i += 4
    for _ in range(n):
        a, i = text(d, i); _, i = text(d, i); p = U('<i', d, i)[0]; f = U('<26f', d, i + 36); i += 140
        B.append(dict(n=a, t=f[:3], s=f[3:6], q=f[6:10], m=[list(f[10 + r * 4:14 + r * 4]) for r in range(4)], p=p))
    for b in B: b['empty'] = b['m'] == [[float(r == c) for c in range(4)] for r in range(4)]       # no points hang on it: its place is only in t, s, q
    if i != len(d): raise ValueError('skeleton end %d of %d' % (i, len(d)))
    return B, S

def san(d):
    """-> like rigs.anim"""
    n = U('<I', d, 24)[0]; i = 28; T = []; dur = 0
    for _ in range(n):
        nm, i = text(d, i); dur = max(dur, U('<f', d, i)[0]); i += 8; x = []
        i += 4
        for w in (4, 4, 5): k = U('<I', d, i)[0]; i += 4; x.append(U('<%df' % (k * w), d, i)); i += 4 * k * w
        i += 4
        T.append((nm, x[2], x[0], x[1]))
    if i != len(d): raise ValueError('animation end %d of %d' % (i, len(d)))
    return dur, T

def psmbones(d):
    """bones of a Season Riders .psm (every bone also carries its first name)"""
    m = re.search(rb'\x12\0\0\0(....)Pelvis\0', d[:4000], re.S); i = m.start(); n = U('<I', d, i - 4)[0]; B = []
    for _ in range(n):
        if U('<I', d, i)[0] != 0x12: raise ValueError('bone %d of %d' % (len(B), n))
        a, i = text(d, i + 4); _, i = text(d, i + 4); f = U('<26f', d, i); p = U('<i', d, i + 108)[0]; i += 112
        B.append(dict(n=a, t=f[:3], s=f[3:6], q=f[6:10], m=[list(f[10 + r * 4:14 + r * 4]) for r in range(4)], p=p)); B[-1]['empty'] = B[-1]['m'] == [[float(r == c) for c in range(4)] for r in range(4)]
    return B

def psmskin(d):
    """-> [(part, points like rigs.skin + texture place)] of a Season Riders .psm"""
    R = []; a0 = d.rfind(b'Tail4\0') + 5; v = U('<I', d)[0]; gap = 8 if v >= 10 else 0
    for m in re.finditer(rb'[A-Za-z][\w .()\-]{2,60}\0\0\0\0\x01\0\0\0', d[a0:], re.S):
        i = a0 + m.end(); nv = U('<I', d, i + gap)[0]; i += 12 if gap else 8
        if not 0 < nv < 20000 or i + 56 * nv > len(d): continue
        S = []
        for q in range(i, i + 56 * nv, 56):
            c = U('<I', d, q + 24)[0]; w = list(U('<3f', d, q + 28)); w.append(1 - sum(w)); b = d[q + 44:q + 48]
            if not 0 < c < 5: S = []; break
            if c < 4: w[c - 1] = 1 - sum(w[:c - 1])
            S.append((U('<3f', d, q), U('<3f', d, q + 12), [(b[k], w[k]) for k in range(c) if w[k] > 1e-4], U('<2f', d, q + 48)))
        if S: R.append((m[0].split(b'\0')[0].decode('latin1'), S))
    return R

# model: (game, file, turned round, size, shift): where a point of models/<id>.bin lies on the resting skeleton; None: same points in the same order as the game's own mesh
SL, SR = 'Starshine Legacy 4', 'Season Riders 4'
SKIN = {'sl_concorde': (SL, 'Concorde_Sadle', -1, 1, (0, 0, 0)), 'sl_meteor': (SL, 'Meteor_Sadle', -1, 1, (0, 0, 0)), 'sl_tincan': (SL, 'Tincan_Sadle', -1, 1, (0, 0, .0005)), 'sl_khaan': (SL, 'KhaanSadle', -1, 1, (0, 0, 0)), 'sl_starshine': (SL, 'StarshineSadle', 1, .9984, (0, .0229, 0)),
        'nihili': (SL, 'KhaanSadle', 1, .9984, (0, .0062, .2539)), 'tincan3': (SL, 'Tincan_Sadle', 1, 1, (.0336, 0, -.0462)),       # Star Stable's later models of the same two horses
        'sr_irish': (SR, 'Horse_IrishDraft', None), 'sr_waler': (SR, 'Horse_Waler', None), 'sr_danish': (SR, 'Horse_DanishWarmblood', -1, 10, (2.56, .0356, .2787)),
        'sr_furioso': (SR, 'Horse_Furioso', -1, 1, (0, .0129, .2761)), 'sr_bashkir': (SR, 'Horse_AmericanSaddlebred', -1, 1, (0, 0, 0)), 'sr_azteca': (SR, 'Horse_ChoctawHorse', -1, 1, (0, 0, 0)), 'sr_appaloosa': (SR, 'Horse_Appaloosa', -1, 1, (0, 0, 0))}       # the files called BashkirCurly and Azteka have no skin; these are the same bodies
SET = {'sl_concorde': 'Concorde', 'sl_meteor': 'Meteor', 'sl_tincan': 'Tincan', 'tincan3': 'Tincan', 'sl_khaan': 'Khaan', 'nihili': 'Khaan', 'sl_starshine': 'Starshine'}       # one set of animations for each kind of horse
TACK = re.compile('(?i)saddle|sadle|blanket|halter|socks')

def name(n, g):
    n = {'SadleJoint': 'SaddleJoint'}.get(n.strip(), n.strip())
    if g == SR: n = n.replace('Bip01_', 'Bip001_'); n = re.sub('^([LR])(?=[A-Z])', lambda m: 'RL'[m[0] == 'R'], n); n = re.sub('(?<=_)[LR](?=_)', lambda m: 'RL'[m[0] == 'R'], n)       # mirrored: left is right (Starshine Legacy's own animations are mirrored with it)
    return n

def clips(i):
    return sorted(n[:-4] for n in table(SL) if n.startswith(SET[i].lower() + '_') and n.endswith('.san'))

def clip(n):
    dur, T = san(read(SL, n + '.san')); flip = lambda x, w, g: tuple(v * g[k % w] for k, v in enumerate(x))
    def rising(x, w):       # some have the same moment twice
        o = []
        for k in range(0, len(x), w):
            if not o or x[k] > o[-w] + 1e-5: o.extend(x[k:k + w])
        return tuple(o)
    T = [(b, rising(r, 5), rising(t, 4), rising(s, 4)) for b, r, t, s in T]
    return dur, [(name(b, SL), flip(r, 5, (1, -1, -1, 1, 1)), flip(t, 4, (1, 1, 1, -1)), s) for b, r, t, s in T]

def app(lib, i):
    f = open(os.path.join(lib, 'models', i + '.bin'), 'rb').read(); n = U('<I', f)[0]; A = array.array('f'); A.frombytes(f[8:8 + n * 32]); return [tuple(A[k:k + 8]) for k in range(0, len(A), 8)]

def load(lib, i):
    """-> bones and points of an old model; the points are those of models/<i>.bin, in that order, put on the resting skeleton"""
    g, f, turn, *at = SKIN[i]; V = app(lib, i)
    if g == SR: d = read(g, f + '.psm'); B = psmbones(d); L = psmskin(d); S = [s for n, x in L if not TACK.search(n) for s in x]
    else:
        d = read(g, f + 'Skin.ssk'); B, S = ssk(d); q = 16; L = []
        for _ in range(U('<I', d, 12)[0]): n = U('<I', d, q)[0]; q += 4 + 56 * n; L.append(S[:n]); S = S[n:]
        S = next(x for x in L if len(x) == {'Tincan_Sadle': 1401}.get(f, len(L[0])))
    G = []
    for b in B: X = trs(b['t'], b['s'], b['q'], 0); G.append(mul(X, G[b['p']]) if b['p'] >= 0 else X)
    K = [mul(b['m'], x) for b, x in zip(B, G)]
    def rest(p, n, w):
        v = [0, 0, 0]; u = [0, 0, 0]
        for j, a in w:
            for c in range(3): v[c] += a * (p[0] * K[j][0][c] + p[1] * K[j][1][c] + p[2] * K[j][2][c] + K[j][3][c]); u[c] += a * (n[0] * K[j][0][c] + n[1] * K[j][1][c] + n[2] * K[j][2][c])
        l = math.sqrt(sum(x * x for x in u)) or 1; return (v[0], v[1], -v[2]), (u[0] / l, u[1] / l, -u[2] / l), w
    R = []
    if turn is None:
        import meshes; M = {}; P = meshes.pme(read(g, f + '.pme')); k = 0; r = lambda x: round(x, 3) + 0.
        for p, (n, x) in zip([p for n, x in L for p in P if p['nv'] == len(x) and all(abs(p['v'][a * 8 + 6 + e] - x[a][3][e]) < .002 for a in (0, len(x) // 2, len(x) - 1) for e in (0, 1))], L):
            if TACK.search(n): continue
            for a, s in enumerate(x): v = p['v'][a * 8:a * 8 + 8]; M.setdefault((r(v[0]), r(v[1]), r(-v[2])), []).append((v, s))
        for v in V:
            o = min(M[r(v[0]), r(v[1]), r(v[2])], key=lambda t: sum((a - b) ** 2 for a, b in zip((t[0][6], t[0][7], t[0][3], t[0][4], -t[0][5]), (v[6], v[7], v[3], v[4], v[5])))); R.append(rest(*o[1][:3]))
    else:
        k, t = at; cell = collections.defaultdict(list); key = lambda p: tuple(math.floor(x * 10) for x in p); off = []
        for s in S: s = rest(*s[:3]); cell[key(s[0])].append(s)
        for v in V:
            p = (v[0] * turn * k + t[0], v[1] * k + t[1], v[2] * turn * k + t[2]); n = (v[3] * turn, v[4], v[5] * turn); c = key(p); a = 1
            while True:
                N = [s for x in range(-a, a + 1) for y in range(-a, a + 1) for z in range(-a, a + 1) for s in cell.get((c[0] + x, c[1] + y, c[2] + z), ())]
                if N or a > 20: break
                a += 1
            s = min(N, key=lambda s: math.dist(s[0], p) + 1e-3 * math.dist(s[1], n)); off.append(math.dist(s[0], p)); R.append((p, n, s[2]))
        load.off = sorted(off)[len(off) * 9 // 10]
    Z = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -1, 0], [0, 0, 0, 1]]; G = [mul(mul(Z, x), Z) for x in G]; I = {name(b['n'], g): k for k, b in enumerate(B)}
    if 'Tail' in I:       # some stand beside the middle
        z = (G[I['Head']][3][2] + G[I['Tail']][3][2]) / 2
        if abs(z) > .3:
            for x in G: x[3][2] -= z
            R = [((p[0], p[1], p[2] - z), n, w) for p, n, w in R]
    return [dict(n=name(b['n'], g), p=b['p'], m=inv(x), t=x[3][:3], s=(1, 1, 1), q=(0, 0, 0, 1)) for b, x in zip(B, G)], R
