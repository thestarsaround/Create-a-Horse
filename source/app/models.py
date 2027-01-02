# Any horse of the library as files of the game: .psm (skeleton and skin), .pme (shape) and .pan (animations), in the version
# (19) that every game from 2014 to today can read.
#   models/<id>.bin   the shape         rigs/<id>.rig   bones, rest pose, weights         anims/<set>.anim   animations of a breed
import array, gzip, json, math, os, re, struct, zlib
from pictures import stamp, word


def wear(F, part, files, tag):
    """The coat and mane a horse has when nobody says which: its own. Else it is the game's plain bay for every horse: a server that was started
    before the horse was added, or somebody else's, sells it without the numbers of its coat and mane"""
    for f in F:
        if not f.lower().endswith('.pme'): continue
        for k in 'body', 'hair':
            own = '%s_%s' % (tag, k.title())
            if part.get(k) and own + '.pmt' in files: F[f] = F[f].replace(struct.pack('<II', 0, 25) + word(part[k], False), struct.pack('<II', 0, 25) + word(own, False), 1)


U = struct.unpack_from
STD = ('Pelvis Bip001_Pelvis RUpperLeg RLowerLeg RFoot RBigToe RBigToe1 LUpperLeg LLowerLeg LFoot LBigToe LBigToe2 Tail Tail1 Tail2 Tail3 Tail4 Bip001_Tail4 Spine Spine1 Spine2 Spine3 LShoulder LUpperArm LLowerArm LHand LThumb RShoulder '
       'RUpperArm RLowerArm RHand RThumb Neck Neck1 Neck2 Head Bip001_Jaw Jaw Bip001_L_Ear Bip001_R_Ear SaddleJoint Bip001_L_Stirrup Bip001_R_Stirrup spine_pelvis_C_JNT jaw_mandible_C_JNT RThumb1 LThumb1 RBigToe2 LBigToe3').split()
OLD = {'Spine 1': 'Spine1', 'Spine 2': 'Spine2', 'Spine 3': 'Spine3', 'Neck 1': 'Neck', 'Neck 2': 'Neck1', 'Neck 3': 'Neck2', 'LeftEar1': 'Bip001_L_Ear', 'RightEar1': 'Bip001_R_Ear', 'LeftFingerBase': 'LThumb', 'RightFingerBase': 'RThumb',
       'LeftToeBase': 'LBigToe', 'RightToeBase': 'RBigToe', 'LeftStirrup1': 'Bip001_L_Stirrup', 'RightStirrup1': 'Bip001_R_Stirrup', 'Tail 2': 'Tail', 'Tail 3': 'Tail1', 'Tail 4': 'Tail2', 'Tail 5': 'Tail3',
       **{'%sRein%d' % (s, i + 1): ('PonyTail%d%s' % (k, i or '') if i < 5 else 'Bip001_Ponytail%d%d' % (k, i)) for s, k in (('Left', 1), ('Right', 2)) for i in range(7)},
       **{'%s %s' % (s, t): s + t.replace(' ', '') for s in 'LR' for t in ('Upper Arm', 'Lower Arm', 'Hand', 'Upper Leg', 'Lower Leg', 'Foot')}}

REINS = ['PonyTail%d%s' % (k, i or '') for k in (1, 2) for i in range(5)]
# the numbers the game's scenes know the usual bones by; all others follow from 116
ID = {'Pelvis': 0, 'Neck': 42, 'Neck1': 43, 'Neck2': 44, 'Neck3': 45, 'Neck4': 46, 'Head': 47, 'Jaw': 86, 'LEye': 91, 'REye': 92, **{'Spine' + str(i or ''): 37 + i for i in range(5)}, **{'Tail' + str(i or ''): 101 + i for i in range(5)},
      **{'PonyTail%d%s' % (k, i or ''): 101 + 5 * k + i for k in (1, 2) for i in range(5)}, **{s + n: a + i for s, a in (('L', 1), ('R', 19)) for i, n in enumerate(('UpperLeg', 'LowerLeg', 'Foot', 'BigToe'))},
      'LBigToe2': 5, 'LBigToe3': 6, 'RBigToe1': 23, 'RBigToe2': 24, **{s + n: a + i for s, a in (('L', 48), ('R', 67)) for i, n in enumerate(('Shoulder', 'UpperArm', 'LowerArm', 'Hand', 'Thumb', 'Thumb1', 'Thumb2'))}}


def mq(a, b): return (a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2])
def unit(q): l = math.sqrt(sum(x * x for x in q)) or 1; return tuple(x / l for x in q)
def mul(a, b): return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]       # row vectors


def inv(m):                                    # of a matrix that turns, moves and sizes
    a, b, c, d, e, f, g, h, i = m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]; D = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    R = [(e * i - f * h) / D, (c * h - b * i) / D, (b * f - c * e) / D, (f * g - d * i) / D, (a * i - c * g) / D, (c * d - a * f) / D, (d * h - e * g) / D, (b * g - a * h) / D, (a * e - b * d) / D]
    t = m[12:15]; return [*R[:3], 0, *R[3:6], 0, *R[6:], 0, *(-sum(t[k] * R[k * 3 + j] for k in range(3)) for j in range(3)), 1]


def move(p, m): return tuple(p[0] * m[c] + p[1] * m[4 + c] + p[2] * m[8 + c] + m[12 + c] for c in range(3))
def turn(p, m): return tuple(p[0] * m[c] + p[1] * m[4 + c] + p[2] * m[8 + c] for c in range(3))


def mat(q, t):                                 # the matrix of a turn and a move
    x, y, z, w = q; return [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 0, 2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 0, 2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y), 0, *t, 1]
def quat(m):                                   # the turn of such a matrix
    a = [[m[r * 4 + c] / (math.sqrt(sum(m[r * 4 + k] ** 2 for k in range(3))) or 1) for c in range(3)] for r in range(3)]; q = [0, 0, 0, 0]; t = a[0][0] + a[1][1] + a[2][2]
    if t > 0: w = math.sqrt(t + 1) / 2; q = [(a[1][2] - a[2][1]) / (4 * w), (a[2][0] - a[0][2]) / (4 * w), (a[0][1] - a[1][0]) / (4 * w), w]
    else:
        i = max(range(3), key=lambda k: a[k][k]); j, k = (i + 1) % 3, (i + 2) % 3; x = math.sqrt(1 + a[i][i] - a[j][j] - a[k][k]) / 2; q[i] = x; q[j] = (a[i][j] + a[j][i]) / (4 * x); q[k] = (a[i][k] + a[k][i]) / (4 * x); q[3] = (a[j][k] - a[k][j]) / (4 * x)
    return unit(q)


def unzip(path):
    with open(path, 'rb') as f: b = gzip.decompress(f.read())
    n = U('<I', b)[0]; return json.loads(b[4:4 + n]), b, 4 + n


class Bone:
    __slots__ = 'name old parent t q s ibm g hold off lead low'.split()


class Part:                                    # V: (place, normal, uv, [(bone, weight)])
    def __init__(s, name, V, I): s.name, s.V, s.I = name, V, I


def sort(name):                                # the game's own marker of what a part is
    n = name.lower(); return next((v for k, v in (('body', 4), ('hair', 8), ('rein', 16), ('bridle', 16), ('halter', 16), ('saddle', 32), ('blanket', 64), ('sock', 2), ('boot', 2), ('decoration', 2)) if k in n), 2)


PACE = {'walk': 2, 'trot': 3.1, 'tolt': 3.1, 'canter': 5.3, 'gallop': 9, 'fastgallop': 11, 'ultrafastgallop': 12, 'run': 11, 'reverse': -1.3, 'jump': 9, 'jump_canter': 6.5, 'jump_gallop': 9.7, 'jump_fastgallop': 9.7, 'jump_ultrafastgallop': 11}

# the Yule goat has one walk and one run in its files. How fast it goes with them, and how long one round of steps lasts (of the time in the file), so that its feet do not slide
GOAT = {'walk': (2.7, .6), 'trot': (3.5, .88), 'tolt': (3.5, .88), 'canter': (4.5, .8), 'gallop': (5.6, .72), 'fastgallop': (6.5, .66), 'run': (6.5, .66), 'ultrafastgallop': (7, .64)}

def forward(M, clip, name, dur, size=1):
    """a horse is carried along by its own steps. Some animals walk on the spot in their files (goat, bouncy horse, the trot of the cow): they get the pace of a horse"""
    a = name.split('_', 1)[-1].lower(); a = a if a in PACE else {'jumpcanter': 'jump_canter', 'jumpgallop': 'jump_gallop', 'jumpfastgallop': 'jump_fastgallop'}.get(a); toy = clip.startswith('bouncyhorse_')
    goat = clip.startswith('yulegoat') and GOAT.get(a)
    if toy and name.lower().endswith(('turnleft', 'turnright')): v = 0
    elif a: v = PACE[a]
    else: return M
    if goat: v = goat[0] * goat[1]
    v /= size; far = M[-1][3] - M[0][3]; now = far / max(dur, .01)
    if not toy and not goat and (now * v > 0 and abs(now) > .3) and not (clip.startswith('yulegoat') and abs(now) < .5 * abs(v)): return M
    if len(M) < 2: M = [M[0], (dur, *M[0][1:])]
    A, Z = M[0], M[-1]; T = max(Z[0] - A[0], .01); return [(e, x, y, z - far * (e - A[0]) / T + v * dur * (e - A[0]) / T) for e, x, y, z in M]


# magic horses whose own game puts leg wraps on the list of what they cannot wear, although their files have some (the others without wraps have none in their files either)
BARE, WRAPS = {'gh92_magicwintercaribou', 'gh94_magicwinterdeer'}, re.compile(r'(?i)socks|legwraps|legprotectors|boots_jumping')


def bare(lib, cat):                            # the horses that wear no leg wraps, as in their own games
    out = []
    for i in cat:
        f = os.path.join(lib, 'tack', i + '.tack')
        if not os.path.exists(f): continue
        with open(f, 'rb') as g: L = json.loads(g.read(U('<I', g.read(4))[0]))['parts']
        if i in BARE or not any('socks' in p[0].lower() for p in L): out.append(i)
    return out


SMALL = '4 9 11 12 14 16 23 25 27 28 31 39 43 52 63 74 77 81 90'.split(); CLIMB = 'HorseMountLow', 'HorseDismountRightLow', 'HorseDismountLow', 'HorseMountRightLow'      # the rider's clips a breed can ask for
# how far under his place on the horse the rider's feet are when those clips begin (getting on) or end (getting off), measured in the game: usual clips, clips for small horses
FEET = {'mount': (1.80, 1.62), 'mountright': (1.76, 1.67), 'dismount': (1.80, 1.52), 'dismountright': (1.80, 1.53)}
DOWN = 1.83; HOLD = 2.6                    # seconds: the rider's clips; how long the horse stays as it is while he gets off (when it stood as always before he was down, his place fell under the ground; a busy PC lets him down later. In 2014 and 2016 he comes down 1.83-1.86 under his place as the horse stands, whatever this clip says, and drops the rest)
LOWER = .068                                   # so much lower the games put a rider without a saddle


class Model:
    def __init__(s, lib, m, new=None):
        """m: the model's entry in the catalogue"""
        f = os.path.join(lib, 'seats.json'); s.seat = json.load(open(f)).get(m['id']) if os.path.exists(f) else None; s.size = (s.seat or {}).pop('size', 1)      # the games show the moose and the Yule goat bigger than they are in their files
        s.lib, s.m = lib, m; h, b, o = unzip(os.path.join(lib, 'rigs', m['id'] + '.rig')); s.h = h; names = {x[0] for x in h['bones']}; s.bones = []
        for name, p, t, q, z, ibm in h['bones']:
            x = Bone(); x.old = name; n = OLD.get(name, name); x.name = n if n == name or n not in names else name; x.parent, x.t, x.q, x.s, x.ibm = p, tuple(t), tuple(q), tuple(z), list(ibm); s.bones.append(x)
        if h['back']:                          # looks the other way than the game's horses
            for x in s.bones:
                if x.parent < 0: x.t = (-x.t[0], x.t[1], -x.t[2]); x.q = mq((0, 1, 0, 0), x.q)
                x.ibm = mul([-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1], x.ibm)
        for x in s.bones: x.g = inv(x.ibm)
        s.settle(s.lent())
        with open(os.path.join(lib, 'models', m['id'] + '.bin'), 'rb') as f: raw = f.read()
        n = U('<I', raw)[0]; s.raw = array.array('f', raw[8:8 + n * 32]); s.I = array.array('I', raw[8 + n * 32:]); f = -1 if h['turn'] else 1; k = -1 if h['back'] else 1
        P = array.array('f', b[o + n * 8:o + n * 32]) if h.get('pts') else None; J, W = b[o:o + n * 4], b[o + n * 4:o + n * 8]; s.V = []
        for i in range(n):
            a = P[i * 6:i * 6 + 6] if P else s.raw[i * 8:i * 8 + 6]; l = (math.sqrt(a[3] ** 2 + a[4] ** 2 + a[5] ** 2) or 1); e = f * k
            s.V.append(((a[0] * e, a[1], a[2] * e), (a[3] * e / l, a[4] / l, a[5] * e / l), (s.raw[i * 8 + 6], s.raw[i * 8 + 7]), [(J[i * 4 + c], W[i * 4 + c] / 255) for c in range(4) if W[i * 4 + c]]))
        s.parts = []

    def shape(s, name, parts, layout=None):
        """adds one mesh. parts: numbers in the catalogue's list; layout: (sources, uvs, corners) as the window laid the picture out"""
        if layout: src, uv, I = layout; V = [(*s.V[k][:2], (uv[i * 2], uv[i * 2 + 1]), s.V[k][3]) for i, k in enumerate(src)]
        else:
            at = {}; I = []; V = []
            for p in (s.m['parts'][i] for i in parts):
                for k in s.I[p['s']:p['s'] + p['c']]:
                    if k not in at: at[k] = len(V); V.append(s.V[k])
                    I.append(at[k])
        s.parts.append(Part(name, V, I))

    def tack(s, known, also=None):             # also: its magic form; when that one wears no leg wraps in its own game, neither form does
        """the saddles, bridles, ... this horse wears in its games, those that these game files have"""
        f = os.path.join(s.lib, 'tack', s.m['id'] + '.tack')
        if not os.path.exists(f): return []
        with open(f, 'rb') as g: d = g.read()
        no = s.m['id'] in BARE or bool(also) and bool(bare(s.lib, [also.split('~')[0]]))
        n = U('<I', d)[0]; h = json.loads(d[4:4 + n]); d = zlib.decompress(d[4 + n:]); at = {b.old: i for i, b in enumerate(s.bones)}; to = [at[b] for b in h['bones']]; q = 0; out = []
        for name, v, k in h['parts']:
            if name in known and not (no and WRAPS.search(name)): out.append(Part(name, [(r[:3], r[3:6], r[6:8], [(to[r[8 + j]], r[12 + j]) for j in range(4) if r[12 + j] > 0]) for r in struct.iter_unpack('<8f4H4f', d[q:q + v * 56])], list(U('<%dI' % k, d, q + v * 56))))
            q += v * 56 + k * 4
        return out

    def lent(s):                               # whose tack it wears
        f = os.path.join(s.lib, 'tack', s.m['id'] + '.tack')
        if not os.path.exists(f): return ''
        with open(f, 'rb') as g: return str(json.loads(g.read(U('<I', g.read(4))[0]))['how'])

    def settle(s, how):
        """the body's file leaves bones it does not use (reins, stirrups) without a place at rest, but tack hangs on them: where the skeleton itself has them (rests.json), or the horse whose tack it is"""
        none = [b for b in s.bones if b.parent >= 0 and max(map(abs, b.ibm[12:15])) < 1e-5]; G = {}; f = os.path.join(s.lib, 'rests.json')
        if none and how.startswith('like '):
            with open(os.path.join(s.lib, 'catalogue.json'), encoding='utf8') as c: L = Model(s.lib, next(m for m in json.load(c)['models'] if m['id'] == how[5:]))
            G = {b.name: b.ibm for b in L.bones if max(map(abs, b.ibm[12:15])) > 1e-5}
        elif none and os.path.exists(f):
            with open(f) as c: G = json.load(c).get(s.m['id']) or {}
        for b in none:
            m = G.get(b.name) or G.get(b.old)
            if m: b.ibm = list(m); b.g = inv(b.ibm)

    def helpers(s, names):
        """bones that newer games name in their saddles and reins although this body has none: without them the game stops. They carry nothing and lie where they belong"""
        s.needs = set(names)
        at = {b.name: i for i, b in enumerate(s.bones)}
        for n in names:
            if n in at: continue
            l = n.lower(); K = ('Head', 'faceRig_Head', 'Neck2', 'Neck1', 'Neck') if re.search('rein|jaw|mouth|ear_|eye', l) else ('Bip001_Pelvis', 'Pelvis') if re.search('pelvis|backleg|tail', l) else ('Spine2', 'Spine1', 'Spine')
            p = next((at[k] for k in (*K, 'Pelvis') if k in at), 0); x = Bone(); x.name = x.old = n; x.parent = p; x.t = (0, 0, 0); x.q = (0, 0, 0, 1); x.s = (1, 1, 1); x.g = list(s.bones[p].g); x.ibm = inv(x.g); at[n] = len(s.bones); s.bones.append(x)

    def reins(s):
        """the game moves two chains of reins on every horse somebody rides, and stops working (when the horse is bought) if one of them has no links. Animals without reins get chains that carry nothing"""
        at = {b.name: i for i, b in enumerate(s.bones)}; up = next((at[n] for n in ('Head', 'Neck2', 'Neck1', 'Neck', 'Spine3', 'Spine2', 'Spine1', 'Spine', 'Pelvis') if n in at), 0)
        def add(n, p, t):
            x = Bone(); x.name = x.old = n; x.parent = p; x.t = t; x.q = (0, 0, 0, 1); x.s = (1, 1, 1); x.g = mul([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *x.t, 1], s.bones[p].g); x.ibm = inv(x.g); at[n] = len(s.bones); s.bones.append(x)
        back = next((at[x] for x in ('Spine1', 'Spine2', 'Pelvis') if x in at), 0)
        # it asks these for their place as well. The last two when it takes the little picture of a horse for the list of the pasture (from late 2017 on)
        for n, L, t in ('Spine3', ('Spine2', 'Spine1', 'Spine', 'Pelvis'), (0, .1, 0)), ('Neck', ('Neck1', 'Spine3'), (0, .1, 0)), ('Head', ('faceRig_Head', 'Neck2', 'Neck1', 'Neck'), (0, 0, 0)), ('Spine', (s.bones[back].name,), (0, 0, 0)):
            if n not in at: add(n, next((at[x] for x in L if x in at), 0), t)
        for k, side in (1, .08), (2, -.08):
            p = up; own = 'PonyTail%d' % k in at
            for i in range(5):
                n = 'PonyTail%d%s' % (k, i or '')
                if n not in at:
                    if i > 2 and own: break        # the horse's own chain, only shorter; the game looks at the last two links
                    add(n, p, s.mouth(up, side) if not i else (0, -.12, 0))
                p = at[n]
        s.order()

    def mouth(s, up, side):
        """where the ring of a bridle would be, seen from this bone. The game looks across the two rings when it takes the little picture for the pasture"""
        below = {up}
        for i, b in enumerate(s.bones):
            if b.parent in below: below.add(i)
        V = [v[0] for p in s.parts if 'Body' in p.name for v in p.V if sum(w for b, w in v[3] if b in below) > .6]
        if not V: return side, 0, 0
        far = max(v[2] for v in V); L = [v for v in V if v[2] > far - .06 * (far - min(v[2] for v in V)) - .01]; h = s.bones[up].g[12:15]; m = 0, sum(v[1] for v in L) / len(L), far
        g = inv(s.bones[up].g); p = [side, *(h[k] + (m[k] - h[k]) * .8 for k in (1, 2))]; return tuple(sum(p[r] * g[r * 4 + c] for r in range(3)) + g[12 + c] for c in range(3))

    def level(s, clip):
        """where the first links of the reins are while the game takes its little picture: side by side and level, one a little ahead of the other. It turns its camera the short way round
        to look from one to the other, and with both exactly across the horse that way is any way, also upside down -> {bone: its place}"""
        at = {b.name: i for i, b in enumerate(s.bones)}; a, b = (at.get('PonyTail%d' % k) for k in (1, 2))
        if a is None or b is None: return {}
        G = s.pose(clip); P, Q = G[a][12:15], G[b][12:15]; m = [(x + y) / 2 for x, y in zip(P, Q)]; r = max(math.dist(P, Q) / 2, .04); k = 1 if P[0] > Q[0] else -1; out = {}
        for i, w in (a, k), (b, -k):
            g = inv(G[s.bones[i].parent]); p = m[0] + w * r, m[1], m[2] - w * k * r * .08; out[i] = tuple(sum(p[c] * g[c * 4 + j] for c in range(3)) + g[12 + j] for j in range(3))
        return out

    def order(s):
        """branch by branch: the game counts the bones that way, whatever the order in the file, and hangs the skin on wrong ones otherwise"""
        K = {}; L = []; todo = []
        for i, b in enumerate(s.bones): K.setdefault(b.parent, []).append(i)
        todo = K[-1][::-1]
        while todo: i = todo.pop(); L.append(i); todo += K.get(i, [])[::-1]
        if L == list(range(len(L))): return
        new = {i: k for k, i in enumerate(L)}; s.bones = [s.bones[i] for i in L]
        for b in s.bones: b.parent = new.get(b.parent, -1)
        turn = lambda V: [(a, n, t, [(new[b], w) for b, w in x]) for a, n, t, x in V]; s.V = turn(s.V)
        for p in s.parts: p.V = turn(p.V)

    def grow(s):
        """games before about 2020 do not look at the size in a horse's scene: the animal itself is made that much bigger"""
        k = s.size
        if k == 1: return
        s.size = 1; s.grown = k; far = lambda m: [*m[:12], *(x * k for x in m[12:15]), 1]
        for b in s.bones: b.t = tuple(x * k for x in b.t); b.g = far(b.g); b.ibm = [*b.ibm[:12], *(x * k for x in b.ibm[12:15]), 1]
        for p in s.parts: p.V = [(tuple(x * k for x in a), *r) for a, *r in p.V]
        if s.seat: s.seat = {n: [v[0], [x * k for x in v[1]], *v[2:]] for n, v in s.seat.items()}

    def sit(s, newer=False, newest=False, low=False):
        """without a saddle a game lowers the rider along the bone he hangs on. Games before 2018 only know bones that point up, as on their own horses: today's saddle bone points down there and lifts
        the rider off the back, the oldest horses' one points forward; and the newest horses carry the rider on a bone of its own, which goes sideways. So there is one more bone, lying as those games
        need it; the place itself stays the same. newer: the game (2018 on) knows today's saddle bone itself; newest: also the bone of the rider's own"""
        at = {b.name: i for i, b in enumerate(s.bones)}; o = (s.seat or {}).get('PlayerPosition'); c = s.idle() or next(iter(s.clips()), None)
        s.low = low; s.deep = .065 if newer else 0; far = s.reach()
        if not o or o[0] not in at or newest and o[0].startswith('playerAttachment'): return
        G = s.pose(c) if c else [b.g for b in s.bones]; up = unit((*G[at[o[0]]][:3], 0))[1]; j = at['SaddleJoint'] if 'SaddleJoint' in at and o[0].startswith('playerAttachment') else at[o[0]]
        if (up > .9 or newer and abs(up) > .9) and max(map(abs, far.values()), default=0) < .06: return
        t, q = [-.1, 0, -.03], [.70711, .70711, 0, 0]      # as on the games' own horses
        w = mul(mat(o[2], o[1]), G[at[o[0]]]); w[13] += LOWER / s.size * (s.m['id'] in ('stag', 'moose', 'genbear', 'cow4', 'bouncy'))      # these never have a saddle: their place is the one without (the Yule goat's is as high over its back as a saddle)
        m = mul(mul(inv(mat(q, t)), w), inv(G[j])); x = Bone(); x.name = 'PlayerSeat'; x.old = '-'; x.parent = j; x.t = tuple(m[12:15]); x.q = tuple(quat(m)); x.s = (1, 1, 1); x.g = mul(mat(x.q, x.t), s.bones[j].g); x.ibm = inv(x.g); s.bones.append(x)
        s.seat = {**s.seat, 'PlayerPosition': ['PlayerSeat', t, q]}

    def lower(s, k):                           # does the rider use the clip for small horses here? low can also be 'left': only on that side
        return bool(s.low) and not (s.low == 'left' and k.endswith('right'))

    def feet(s, k): return 1.73 if s.low == 'left' and k == 'dismountright' else FEET[k][s.lower(k)]      # 2016's small horses, usual clip: as close to the ground as with the ones for small horses

    def reach(s):
        """the rider's clips are made for one height of horse: on smaller ones his feet began and ended under the ground (and the game threw him into the air), on bigger ones above it
        -> {clip: how much higher his place has to be at that moment}"""
        o = (s.seat or {}).get('PlayerPosition'); at = {b.name: i for i, b in enumerate(s.bones)}; out = {}
        for c in s.clips() if o and o[0] in at else ():
            k = c.lower().split('_', 1)[-1].replace('_', '')
            if k in FEET: G = s.poses(c, (0 if k[0] == 'm' else 1,))[0]; y = mul(mat(o[2], o[1]), G[at[o[0]]])[13] * s.size; out[k] = s.feet(k) - y + (LOWER / 2 if k[0] == 'm' else LOWER + .02 + getattr(s, 'deep', 0))
        for k in FEET:                         # animations for one side only (bouncy horse, gh30): the other side uses the same one
            t = k[:-5] if k.endswith('right') else k + 'right'
            if k not in out and t in out: out[k] = out[t] + s.feet(k) - s.feet(t)
        return out

    def lands(s, low):
        """how high over the ground the horse as the games have it lets its rider down, without a saddle"""
        s.low = low; return LOWER + .02 - s.reach().get('dismount', 0) - LOWER

    def lifted(s, clip, k, times, dur):             # the rider's place in its bone's own terms along such a clip: on the ground beside the horse, then as always
        o = s.seat['PlayerPosition']; j = next(i for i, b in enumerate(s.bones) if b.name == o[0]); p = s.bones[j].parent; h = s.reach().get(k, 0) / s.size; out = []
        for t, G in zip(times, s.poses(clip, times)):
            if h > 0 and getattr(s, 'soon', False) == 'touch':      # 2016: her feet come down after a second already, and leave the ground after .6: she has to be high enough by then, else they go into the ground
                f = max(0, min(1, (t * dur - .62) / .48 if k[0] == 'm' else 1 - (t * dur - .45) / .5)); m = list(G[j]); m[13] += h * (1 - f * f * (3 - 2 * f)); out.append(tuple(mul(m, inv(G[p]))[12:15])); continue
            f = t * dur / DOWN if k[0] == 'm' else 1 - t * dur / DOWN; f = max(0, min(1, (f - .2) / .4 if k[0] == 'm' else (f - (.5 if getattr(s, 'soon', False) is True else .08)) / .42)); w = 1 - f * f * (3 - 2 * f); m = list(G[j]); m[13] += h * w; out.append(tuple(mul(m, inv(G[p]))[12:15]))
        return out

    def hang(s, rows):
        """the program of older games bends the two rows of reins itself, each link along its own length as on the horses of its time (rows, in bends.json). Links that lie another way stick out
        to the sides or up in the air: they get that way of lying, and those horses' bends up to the rider's hands"""
        c = s.idle(); at = {b.name: i for i, b in enumerate(s.bones)}; now = s.pose(c) if c else [b.g for b in s.bones]; back = lambda q: (-q[0], -q[1], -q[2], q[3])
        if 'PonyTail12' not in at or not rows: return
        s.start(at); new = re.match('s[lr]_|tincan3|nihili$', s.m['id'])      # these never were in the game: like today's
        if new: s.threaded(at)
        if not new and max(range(3), key=lambda k: s.bones[at['PonyTail12']].t[k]) != 1 and min(s.bones[at['PonyTail12']].t) > -.05:      # only: the scene shows them bent up to the hands, that is where the program goes on from
            for i, b in enumerate(s.bones):
                if re.match('(?i)(bip001_)?ponytail', b.name) and b.parent >= 0: b.q = unit(mq(back(quat(now[b.parent])), quat(now[i])))
            return
        for k in '12':
            i = at.get('PonyTail' + k)
            for n, (rest, q) in enumerate(rows[k]):
                if i is None: break
                b = s.bones[i]; kid = next((j for j, x in enumerate(s.bones) if x.parent == i), None); g = mat(rest, b.g[12:15])
                if not n:                      # they start on a bone that lies like the head of those horses
                    j = b.parent; h = unit(mq(back(quat(now[j])), rows['head'])); x = Bone(); x.name = 'ReinsAbove' + k; x.old = '-'; x.parent = j; x.t = (0, 0, 0); x.q = x.hold = h; x.s = (1, 1, 1); x.g = mul(mat(h, (0, 0, 0)), s.bones[j].g); x.ibm = inv(x.g); s.bones.append(x)
                    b.t = tuple(mq(mq(back(h), (*b.t, 0)), h)[:3]); b.parent = len(s.bones) - 1; s.needs = getattr(s, 'needs', set()) | {x.name}
                if n > 4: b.name = 'Bip001_Ponytail%s%d' % (k, n)
                b.t = (0, 0, math.sqrt(sum(x * x for x in b.t)) * (1 if k == '1' else -1)) if n else b.t; b.q = b.hold = tuple(q) if n else unit(mq(back(rows['head']), q)); b.old = '-'; b.g = g; b.ibm = inv(g); s.needs = getattr(s, 'needs', set()) | {b.name}; i = kid
        s.order(); s.rope(s.LINKS, s.aside() if new else {}); s.order()

    def start(s, at):
        """the reins begin where they are fastened to the bit. On today's horses their first hand's breadth is stiff and points to the ground, which makes a kink when the rest goes up to the rider: it bends along"""
        tail = {i for i, b in enumerate(s.bones) if re.match('(?i)(bip001_)?ponytail|reins', b.name)}; key = lambda v: tuple(round(x, 4) for x in v[0]); mid = lambda L: [sum(k[c] for k in L) / len(L) for c in range(3)];
        for k in '12':
            i, j = at['PonyTail' + k], at['PonyTail%s1' % k]; moved = None
            for p in s.parts:
                if not any(b == j for v in p.V for b, w in v[3]): continue
                K = [key(v) for v in p.V]; E = {}; at_ = {}
                for q, v in zip(K, p.V): at_[q] = v
                for n in range(0, len(p.I), 3):
                    for x in p.I[n:n + 3]: E.setdefault(K[x], set()).update(K[y] for y in p.I[n:n + 3])
                is_ = lambda q: sum(w for b, w in at_[q][3] if b in tail) > .5; A = {q for q in at_ if sum(w for b, w in at_[q][3] if b == j) > .5}; one = {y for x in A for y in E.get(x, ()) if not is_(y)}; two = {y for x in one for y in E.get(x, ()) if not is_(y) and y not in one}
                if not one or not two: continue
                a, b = mid(one), mid(two); stiff = math.dist(a, b) > .04
                if moved is None:
                    moved = b if stiff else a; x = s.bones[i]; d = [u - v for u, v in zip(moved, x.g[12:15])]; g = inv(s.bones[x.parent].g); x.t = tuple(x.t[c] + sum(d[r] * g[4 * r + c] for r in range(3)) for c in range(3)); x.g = [*x.g[:12], *moved, 1]; x.ibm = inv(x.g)
                if stiff:                      # onto the line to the first link, and marked: rope() lets them bend
                    e = s.bones[j].g[12:15]; l = [y - x for x, y in zip(moved, e)]; t = max(.02, sum((u - v) * y for u, v, y in zip(a, moved, l)) / sum(y * y for y in l)); o = [v + y * t - u for u, v, y in zip(a, moved, l)]; p.V = [(tuple(x + y for x, y in zip(v[0], o)), v[1], v[2], [(i, 1 - t), (j, t)]) if q in one else v for q, v in zip(K, p.V)]

    def threaded(s, at):
        """on the oldest horses the leather lies beside its links: onto them, or it ends beside the rider's hand"""
        L = {at[n] for k in '12' for n in ('PonyTail%s%d' % (k, j) for j in range(1, 5)) if n in at} | {i for i, b in enumerate(s.bones) if re.match('(?i)bip001_ponytail[12][5-8]$', b.name)}; R = {}
        for p in s.parts:
            for v in p.V:
                for b, w in v[3]:
                    if b in L and w > .9: R.setdefault((p.name, b), []).append(v[0])
        spin = {}                              # and all of it hangs straight down at rest, some lie aslant
        for k in '12':
            row = [at['PonyTail' + k]] + sorted((i for i in L if s.bones[i].name[-2] == k), key=lambda i: int(s.bones[i].name[-1])); P = [s.bones[i].g[12:15] for i in row]; y = P[0][1]
            for n, i in enumerate(row[1:], 1):
                l = [u - v for u, v in zip(P[min(n + 1, len(P) - 1)], P[n - 1])]; h = math.hypot(*l) or 1; l = [x / h for x in l]; q = unit((l[2], 0, -l[0], 1 - l[1])); y -= math.dist(P[n], P[n - 1]); spin[i] = q; s.bones[i].g = [*s.bones[i].g[:12], P[0][0], y, P[0][2], 1]
        way = lambda q, v: mq(mq(q, (*v, 0)), (-q[0], -q[1], -q[2], q[3]))[:3]; mid = {k: [sum(x[c] for x in V) / len(V) for c in range(3)] for k, V in R.items()}
        def lay(p, v):
            W = [(b, w) for b, w in v[3] if (p.name, b) in mid]
            if sum(w for _, w in W) < .98: return v
            return tuple(sum(w * (s.bones[b].g[12 + c] + way(spin[b], [x - y for x, y in zip(v[0], mid[p.name, b])])[c]) for b, w in W) / sum(w for _, w in W) for c in range(3)), *v[1:]
        for p in s.parts: p.V = [lay(p, v) for v in p.V]
        last = {k: max((i for i in L if s.bones[i].name[-2] == k), key=lambda i: int(s.bones[i].name[-1]), default=None) for k in '12'}      # and what joins the two between the hands goes straight across
        for p in s.parts:
            J = [n for n, v in enumerate(p.V) if {b for b, w in v[3] if w > .3} == set(last.values())]
            if J: m = [sum(p.V[n][0][c] for n in J) / len(J) for c in range(3)]; o = s.bones[last['1']].g[12:15]
            for n in J: v = p.V[n]; p.V[n] = (tuple(x - y + z for x, y, z in zip(v[0], m, o)), v[1], v[2], [(last['1'], 1.0)])

    LINKS = 3

    def aside(s):
        """a rope goes straight from the bit to the hand, also through the thick necks of the Legacy and Season Riders horses: there the middle of each rein hangs on a bone beside the neck -> row: that bone"""
        at = {b.name: i for i, b in enumerate(s.bones)}; seat = (s.seat or {}).get('PlayerPosition'); clips = [c for c in s.clips() if re.search('(?i)_(walk|trot|canter|gallop)$', c)]; out = {}
        if not clips or not seat or seat[0] not in at or 'PonyTail1' not in at or 'PonyTail2' not in at: return out
        body = s.parts[0]; T = [body.I[i:i + 3] for i in range(0, len(body.I), 3)]; most = {'1': .0, '2': .0}; seen = []; under = {}
        for c in clips:
            G = s.pose(c); A = [mul(b.ibm, g) for b, g in zip(s.bones, G)]; far = lambda p, m: [sum(p[r] * m[4 * r + q] for r in range(3)) + m[12 + q] for q in range(3)]
            P = [[sum(w * x[q] for w, x in z) for q in range(3)] for v in body.V for z in [[(w, far(v[0], A[b])) for b, w in v[3]]]]; o = mul(mat(seat[2], seat[1]), G[at[seat[0]]])[12:15]; ends = {}
            for k in '12':
                a = G[at['PonyTail' + k]][12:15]; e = 1 if a[0] > G[at['PonyTail' + '21'[int(k) - 1]]][12] else -1; b = [o[0] + e * .1, o[1] + .2, o[2] + .38]; ends[k] = a, b, e
                for m in range(3, 18):
                    u = m / 20; p = [x + (y - x) * u for x, y in zip(a, b)]; p[1] -= .06 * u * (1 - u) * 4; hits = []
                    for I in T:
                        x, y, z = (P[i] for i in I); D = (y[1] - x[1]) * (z[2] - x[2]) - (z[1] - x[1]) * (y[2] - x[2])
                        if abs(D) < 1e-12: continue
                        f = ((p[1] - x[1]) * (z[2] - x[2]) - (z[1] - x[1]) * (p[2] - x[2])) / D; h = ((y[1] - x[1]) * (p[2] - x[2]) - (p[1] - x[1]) * (y[2] - x[2])) / D
                        if f >= 0 and h >= 0 and f + h <= 1: hits.append((e * (x[0] + f * (y[0] - x[0]) + h * (z[0] - x[0])), I))
                    if hits:
                        x, I = max(hits, key=lambda h: h[0]); most[k] = max(most[k], (x + .03 - e * p[0]) / (2 * u * (1 - u)))
                        for i in I:
                            for b_, w in body.V[i][3]: under[b_] = under.get(b_, 0) + w
            seen.append((G, ends))
        if max(most.values()) < .03: return out
        j = max((b for b in under if re.search('(?i)neck|spine', s.bones[b].name)), key=under.get, default=None)
        if j is None: return out
        d = min(max(most.values()), .5); s.clear = d
        for k in '12':
            l = [0, 0, 0]
            for G, ends in seen: a, b, e = ends[k]; q = [(x + y) / 2 for x, y in zip(a, b)]; q[0] += e * d; q[1] -= .07; g = mul([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *q, 1], inv(G[j]))[12:15]; l = [x + y / len(seen) for x, y in zip(l, g)]
            G = seen[0][0]; link = at['PonyTail%s2' % k]; x = Bone(); x.name = 'ReinsBeside' + k; x.old = '-'; x.parent = j; x.t = tuple(l); x.q = x.hold = unit(quat(mul(G[link], inv(G[j])))); x.s = (1, 1, 1); x.g = mul(mat(x.q, x.t), s.bones[j].g); x.ibm = mul(s.bones[link].ibm, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, .001, 0, 0, 0, 0, 1]); s.bones.append(x); out[k] = len(s.bones) - 1; s.needs = getattr(s, 'needs', set()) | {x.name}
        return out

    def rope(s, n, beside={}):
        """that program lays the reins as a rope from the bit to the rider's hand and chooses the length of a link itself: only how many there are decides how low they hang. The horses of today's
        game carry them nearly straight, so they get n links (3 at most), and the leather runs in one smooth curve past those (a Bezier curve: every bone flattens it along the reins, so it lies where the program puts the links)"""
        at = {b.name: i for i, b in enumerate(s.bones)}; new = {}; place = {}; gone = set()
        def on(L, u, k): return [(i, w) for i, w in ([(L[c], math.comb(n, c) * u ** c * (1 - u) ** (n - c)) for c in range(n + 1)] if k not in beside else [(L[0], (1 - u) ** 2), (beside[k], 2 * u * (1 - u)), (L[n], u * u)]) if w > 1e-3]
        for k in '12':
            L = [at[x] for x in ['PonyTail' + k, *('PonyTail%s%d' % (k, j) for j in range(1, 5)), *('Bip001_Ponytail%s%d' % (k, j) for j in range(5, 9))] if x in at]; m = len(L) - 1
            if m <= n: continue
            for j, i in enumerate(L):
                place[i] = L, j, k; new[i] = on(L, j / m, k)
                if j <= n: b = s.bones[i]; w = max(range(3), key=lambda c: abs(s.bones[L[1]].t[c])); b.ibm = mul(b.ibm, [.001 if r == c == w else float(r == c) for r in range(4) for c in range(4)])
                else: gone.add(i)
        if not gone: return
        while more := {i for i, b in enumerate(s.bones) if b.parent in gone} - gone:      # what still hangs on them (some have end pieces) goes along: the game does not show a horse with loose bones
            for i in more: gone.add(i); new[i] = new[s.bones[i].parent]
        def turn(V):
            out = []
            for a, q, t, x in V:
                pair = [(w, i) for i, w in x if i in place]
                if len(pair) == 2 and len(x) == 2 and pair[0][1] != pair[1][1] and place[x[0][0]][0] is place[x[1][0]][0]:
                    L, _, k = place[x[0][0]]; out.append((a, q, t, on(L, sum(w * place[i][1] for w, i in pair) / (len(L) - 1), k))); continue
                if any(b in new for b, _ in x):
                    z = {}
                    for b, w in x:
                        for c, y in new.get(b, ((b, 1),)): z[c] = z.get(c, 0) + w * y
                    x = sorted(z.items(), key=lambda j: -j[1])[:4]; g = sum(w for _, w in x); x = [(b, w / g) for b, w in x]
                out.append((a, q, t, x))
            return out
        s.V = turn(s.V)
        for p in s.parts: p.V = turn(p.V)
        s.needs = getattr(s, 'needs', set()) - {s.bones[i].name for i in gone}; keep = [i for i in range(len(s.bones)) if i not in gone]; no = {i: j for j, i in enumerate(keep)}; s.bones = [s.bones[i] for i in keep]
        for b in s.bones: b.parent = no.get(b.parent, -1)
        move = lambda V: [(a, q, t, [(no[b], w) for b, w in x]) for a, q, t, x in V]; s.V = move(s.V)
        for p in s.parts: p.V = move(p.V)

    TURNS = 'Spine2', 'Spine3', 'Neck', 'Neck1'; ABOVE = {'Spine2': 'Spine1', 'Spine3': 'Spine2', 'Neck': 'Spine3', 'Neck1': 'Neck'}

    def lies(s, psm, first=True):
        """does the back of the game's own horse of this kind lie as here? In 2018 and 2019 the third generation still had the bones of the first horses, ours is today's"""
        A, B = ({b.name: quat(b.g) for b in L} for L in (_bones(psm)[0], s.bones)); return all(abs(sum(x * y for x, y in zip(A[n], B[n]))) > .9 for n in ('Spine1', *s.TURNS)[not first:] if n in A and n in B)

    def steer(s, bend, axes):
        """Until about 2021 the program itself turns these four bones when a horse goes round a corner, always the way that suits the skeletons of the first horses. On all others the
        head looks out of the turn. bend: the model's line in bends.json; with none it stays straight: the program gets empty bones under those names.
        Otherwise each gets two bones that lie as in the first horses (axes), one as the bone above it and one for the program to turn (it turns them the way the bone above lies),
        and hangs on them with all its own movements"""
        at = {b.name: i for i, b in enumerate(s.bones)}; c = s.idle(); now = s.pose(c) if c else [b.g for b in s.bones]; back = lambda q: (-q[0], -q[1], -q[2], q[3])
        def bone(name, old, parent, t, q, g): x = Bone(); x.name = name; x.old = old; x.parent = parent; x.t = t; x.q = q; x.s = (1, 1, 1); x.g = g; x.ibm = inv(g); s.bones.append(x); return x
        o = next(i for i, b in enumerate(s.bones) if b.parent < 0); i = at.get('Spine1')
        if i is not None and abs(s.bones[i].q[3]) < .5 and 'Bip001_Pelvis' not in at:      # the old Soul Steeds: their first bone is the hip itself and lies half rolled over; the game lays the horse of its little picture in the
            b = s.bones[o]; x, y, z = b.t; t = 0, 0, z                                     # pasture list by it: upside down. They get a first bone that only goes ahead, as the games' own horses have, and the hip hangs on it
            F = bone(b.name, b.old, -1, t, (0, 0, 0, 1), mat((0, 0, 0, 1), t)); F.hold = F.q; F.lead = True; b.name = 'Bip001_Pelvis'; b.parent = len(s.bones) - 1; b.t = x, y, 0; b.low = True
            s.seat = s.seat and {n: ['Bip001_Pelvis' if v[0] == F.name else v[0], *v[1:]] for n, v in s.seat.items()}
        if bend and now[at['Neck1' if 'Neck1' in at else 'Neck']][1] > .5 and mat(axes['Neck'], (0, 0, 0))[1] > .5: return
        for n in s.TURNS:
            i = at.get(n)
            if i is None or s.bones[i].parent < 0: continue
            b = s.bones[i]; b.name += 'Own'; up = b.parent
            if not bend: bone(n, '-', i, (0, 0, 0), (0, 0, 0, 1), list(b.g)); continue
            u = quat(now[up]); f = unit(mq(back(u), axes[s.ABOVE[n]])); q = unit(mq(back(axes[s.ABOVE[n]]), axes[n]))
            F = bone(n + 'Above', b.old, up, b.t, f, mul(mat(f, b.t), s.bones[up].g)); F.hold = f
            x = bone(n, '-', len(s.bones) - 1, (0, 0, 0), q, mul(mat(q, (0, 0, 0)), F.g)); x.hold = q; b.parent = len(s.bones) - 1; b.t = (0, 0, 0); b.off = back(unit(mq(f, q))); b.q = mq(b.off, b.q)
        s.seat = s.seat and {n: [v[0] + 'Own' if v[0] + 'Own' in {b.name for b in s.bones} else v[0], *v[1:]] for n, v in s.seat.items()}      # bags and the like stay on the horse's own bones
        s.V = []; s.order()                    # (the parts are cut out already)

    # ---- fewer bones: a bone that goes gives what hangs on it to the one above
    def fewer(s, most, per_part):
        """the bones that go are those nobody misses: whose skin stays nearly where it was, in every movement, when the bone above carries it"""
        keep = set(range(len(s.bones))); must = getattr(s, 'needs', set()) | set(STD) | set(REINS) | {'Spine3', 'Neck'} | {b.name for b in s.bones if b.parent < 0} | {v[0] for v in (s.seat or {}).values()}
        parts = [p for p in s.parts if len({b for v in p.V for b, _ in v[3]}) > per_part]
        if len(keep) <= most and not parts: return
        for i, b in enumerate(s.bones):        # and what those hang on
            if b.name in must:
                while i >= 0: must.add(s.bones[i].name); i = s.bones[i].parent
        S = [[mul(b.ibm, g) for b, g in zip(s.bones, G)] for c in s.moves() for G in s.poses(c, (0, .2, .4, .6, .8))]
        def points(P):                         # for every bone a few places of the skin it moves -> {bone: [(place, how much)]}
            L = {}
            for p in P:
                for v in p.V:
                    for b, w in v[3]:
                        if w > .02: L.setdefault(b, []).append((v[0], w))
            out = {}
            for b, X in L.items(): n = len(X); X.sort(key=lambda x: -x[1]); k = max(1, n // 14); out[b] = [(q, w) for q, w in X[:2] + X[::k]]
            return out
        def miss(L, j):                        # how far, at worst, the skin goes off
            m = 0
            for b, X in L:
                for K in S:
                    A, B = K[b], K[j]
                    for q, w in X: m = max(m, w * w * math.dist(move(q, A), move(q, B)) ** 2)
            return m
        P = points(s.parts); under = {i: [(i, P[i])] if i in P else [] for i in keep}; kids = [0] * len(s.bones); cost = {}; drop = set()
        for b in s.bones:
            if b.parent >= 0: kids[b.parent] += 1
        free = lambda i: not kids[i] and s.bones[i].name not in must; near = {i for i in keep if free(i)}
        while len(keep) > most and near:
            for i in near:
                if i not in cost: cost[i] = miss(under[i], s.bones[i].parent)
            i = min(near, key=lambda i: cost[i]); a = s.bones[i].parent; keep.discard(i); near.discard(i); drop.add(i); under[a] += under[i]; kids[a] -= 1; cost.pop(a, None)
            if free(a): near.add(a)
        up = {}
        for i in range(len(s.bones)):
            j = i
            while j in drop: j = s.bones[j].parent
            up[i] = j
        def moved(p, to):
            for k, (q, n, t, w) in enumerate(p.V):
                x = {}
                for b, v in w: x[to[b]] = x.get(to[b], 0) + v
                p.V[k] = q, n, t, list(x.items())
        for p in s.parts:                      # and no more in one mesh than the graphics of that game can hold
            use = {b for v in p.V for b, _ in v[3]}; to = dict(up)
            if len({up[b] for b in use}) > per_part:
                P = points([p]); L = {}; cost = {}
                for b in use: L.setdefault(up[b], []).extend([(b, P[b])] if b in P else [])
                def above(i):
                    i = s.bones[i].parent
                    while i >= 0 and i not in L: i = s.bones[i].parent
                    return i
                while len(L) > per_part:
                    for i in L:
                        if (i not in cost or cost[i][1] != above(i)) and above(i) >= 0: cost[i] = miss(L[i], above(i)), above(i)
                    i = min((i for i in L if above(i) >= 0), key=lambda i: cost[i][0]); a = above(i); L[a] += L.pop(i); cost.pop(a, None); to = {k: a if v == i else v for k, v in to.items()}
            moved(p, to)
        new = {i: k for k, i in enumerate(sorted(keep))}
        for p in s.parts: p.V = [(a, n, t, [(new[b], v) for b, v in w]) for a, n, t, w in p.V]
        B = [s.bones[i] for i in sorted(keep)]
        for b in B: b.parent = new[b.parent] if b.parent >= 0 else -1
        s.bones = B

    def moves(s):                              # one animation of every kind
        out = {}
        for c in s.clips():
            k = c.split('_', 1)[-1].lower()
            if re.match(r'(idle|walk|gallop|fastgallop|canter|trot|jump_gallop|rear|stop|feed|groom|bounce)', k): out.setdefault(k, c)
        return list(out.values())[:16] or list(s.clips())[:3]

    def numbers(s):
        n = 115; out = []; seen = set()
        for b in s.bones:
            k = ID.get(b.name)
            if k is None or k in seen: n += 1; k = n
            seen.add(k); out.append(k)
        return out

    # ---- writing
    def made(s):
        """how the game was given this skeleton: 0 the old way (generation 0-2), 1 or 3 today's. With today's it turns the links of the reins a quarter, else those of a horse somebody owns hang straight to the ground"""
        b = next((b for b in s.bones if b.name == 'PonyTail12'), None)
        if not b or hasattr(b, 'hold') or max(range(3), key=lambda k: abs(b.t[k])) != 1: return 0
        return 1 if getattr(s, 'most', 3) == 1 or re.match('(donkey|gh(28|29|30|32|40|41|44|46|47|51|52|53|57|62|67|73|78|79|79_magicwinterice|88))$', s.m['id']) else 3

    def psm(s, name):
        o = bytearray(struct.pack('<II', 19, 16) + word(name, False) + struct.pack('<I', 4) + word('Media\\Characters\\GameHorse\\%s.PTF' % name, False) + stamp() + struct.pack('<I', s.made()) + word(name, False) + struct.pack('<I', len(s.bones)))
        for b, n in zip(s.bones, s.numbers()): o += struct.pack('<I', 18) + word(b.name, False) + bytes(8) + struct.pack('<10f', *b.t, *b.s, *b.q) + struct.pack('<16f', *b.ibm) + struct.pack('<Ii', n, b.parent)
        o += struct.pack('<I', len(s.parts))
        for p in s.parts:
            pal = sorted({b for v in p.V for b, _ in v[3]}); at = {b: i for i, b in enumerate(pal)}
            o += struct.pack('<I', 17) + word(p.name, False) + struct.pack('<4I', 0, 1, 0, sort(p.name) << 24) + struct.pack('<3I', len(p.V), 0x4112, len(pal)) + struct.pack('<%dI' % len(pal), *pal)
            for a, n, t, w in p.V:
                w = sorted(w, key=lambda x: -x[1])[:4]; z = sum(x for _, x in w) or 1; w += [(pal[0], 0)] * (4 - len(w)); o += struct.pack('<10f4B2f', *a, *n, *(x / z for _, x in w), *(at[b] for b, _ in w), *t)
        return bytes(o)

    def pme(s, name):
        def box(V):
            lo = [min(v[0][c] for v in V) for c in range(3)]; hi = [max(v[0][c] for v in V) for c in range(3)]; m = [(a + b) / 2 for a, b in zip(lo, hi)]
            return struct.pack('<10f', *m, max(math.dist(m, v[0]) for v in V), *lo, *hi)
        o = bytearray(struct.pack('<II', 19, 14) + word(name, False) + struct.pack('<I', 4) + word('Media\\Characters\\GameHorse\\%s.PTF' % name, False) + stamp() + bytes(4) + box([v for p in s.parts for v in p.V]) + struct.pack('<I', len(s.parts)))
        for p in s.parts:
            o += struct.pack('<I', len(s.parts)) + word(p.name, False) + struct.pack('<II', 0, 25) + word(p.name, False) + bytes(4) + box(p.V) + struct.pack('<5I', 0, 4, 0x112, len(p.V), len(p.I)) + struct.pack('<%dH' % len(p.I), *p.I)
            for a, n, t, _ in p.V: o += struct.pack('<8f', *a, *n, *t)
        return bytes(o)

    # ---- animations
    def clips(s): return {**{c: False for c in s.m.get('lend') or []}, **{c: True for c in s.m.get('rig') or []}}

    def travels(s, clip):                      # how far a clip carries the horse, in metres
        a, z = s.poses(clip, (0, 1)); return max(abs(q[14] - p[14]) * s.size for p, q, b in zip(a, z, s.bones) if b.parent < 0 or 'pelvis' in b.name.lower())

    def caught(s, clip):
        """the newest breeds (Hanoverian, Andalusian, Fjord, ...) come down from a jump into a standing pose, and older games show that to its end while the horse runs on: it glides. All others end on the first picture of their run -> (length, tracks) of the run that has to follow, or None"""
        k = clip.lower().split('_', 1)[1]
        if clip not in getattr(s, '_caught', {}):
            s._caught = getattr(s, '_caught', {}); s._caught[clip] = None; C = {c.lower().split('_', 1)[1]: c for c, own in s.clips().items() if own}; g = k[:5] == 'jump_' and (C.get(k[5:]) or C.get('gallop')); at = {b.name: i for i, b in enumerate(s.bones)}; F = [at.get(n) for n in ('LHand', 'RHand', 'LFoot', 'RFoot')]; p = next((at[n] for n in ('Bip001_Pelvis', 'spine_pelvis_C_JNT', 'Pelvis') if n in at), None)
            if g and s.idle() and None not in (p, *F):
                feet = lambda P: [P[f][c] - P[p][c] for f in F for c in (13, 14)]; end, run, still = (feet(s.poses(c, (t,))[0]) for c, t in ((clip, 1), (g, 0), (s.idle(), 0))); off = lambda a, b: math.dist(a, b) / 2
                if off(end, still) < .25 and off(end, run) > .2: h = Model.sets[g.split('_')[0]][0][g]; s._caught[clip] = h[0], {t[0]: t for t in h[2]}, h[1], Model.sets[g.split('_')[0]]
        return s._caught[clip]

    def onward(s, R, M, dur, long, tracks, off, F, bone):
        """from touching the ground on, one bone goes over into the run, so that the clip ends where the run begins"""
        t = tracks.get(bone); a, z = .68 * dur, .86 * dur
        if not t: return R, M
        def keys(k, w, f): n, i, q = k; ts = U('<%df' % n, F[1], F[2] + off + i); v = U('<%d%s' % (n * w, f), F[1], F[2] + off + q); return [(ts[i], *v[i * w:i * w + w]) for i in range(n)]
        def at(K, e):
            i = next((i for i, k in enumerate(K) if k[0] >= e), len(K) - 1)
            if i == 0 or K[i][0] <= e: return K[i][1:]
            (u, *p), (v, *q) = K[i - 1:i + 1]; f = (e - u) / ((v - u) or 1)
            if len(p) == 4 and sum(x * y for x, y in zip(p, q)) < 0: q = [-x for x in q]
            return [x + (y - x) * f for x, y in zip(p, q)]
        T = [a + (dur - a) * i / 12 for i in range(13)]; share = [(lambda f: f * f * (3 - 2 * f))(max(0, min(1, (e - a) / (z - a)))) for e in T]; then = [long - (dur - e) % long if e < dur else 0 for e in T]
        if t[1]:
            G = [(e, *unit(q)) for e, *q in keys(t[1], 4, 'h')]; new = []
            for e, f, g in zip(T, share, then):
                p, q = unit(at(R, e)), unit(at(G, g)); q = q if sum(x * y for x, y in zip(p, q)) >= 0 else [-x for x in q]; new.append((e, *unit([x + (y - x) * f for x, y in zip(p, q)])))
            R = [k for k in R if k[0] < a - .001] + new
        if t[2] and M:
            G = keys(t[2], 3, 'f'); on = abs(M[-1][3] - M[0][3]) > 1      # the bone that carries it on keeps its own way ahead
            M = [k for k in M if k[0] < a - .001] + [(e, *(x + (y - x) * (0 if on and c == 2 else f) for c, (x, y) in enumerate(zip(at(M, e), at(G, g))))) for e, f, g in zip(T, share, then)]
        return R, M

    def pan(s, clip, name, key, places={}, plain=False):
        """one animation of the library for this horse; borrowed ones are fitted to its skeleton (as in Create a Horse)"""
        own = clip in (s.m.get('rig') or []); F = Model.sets.get(clip.split('_')[0])
        if not F: F = Model.sets[clip.split('_')[0]] = unzip(os.path.join(s.lib, 'anims', clip.split('_')[0] + '.anim'))
        h, b, o = F; dur, off, tracks = h[clip]; o += off; T = {t[0]: t for t in tracks}; L = s.h.get('lend') or {}; B = [x for x in s.bones]
        climb = re.search('_((?:dis)?mount(?:_?right)?)$', name.lower()); climb = climb and climb[1].replace('_', ''); climb = climb if not plain and hasattr(s, 'low') and climb in FEET and s.seat['PlayerPosition'][0].startswith(('PlayerSeat', 'playerAttachment')) else None
        wait = HOLD if climb and climb[0] == 'd' and dur < HOLD else 0
        fast = (GOAT.get(name.split('_', 1)[-1].lower()) or (0, 1))[1] if clip.startswith('yulegoat') else 1
        out = bytearray(struct.pack('<II', 19, 20) + word(name) + struct.pack('<I', 4) + word('Media\\Characters\\GameHorse\\Animations\\%s.ptf' % name) + stamp() + struct.pack('<If', 1, (wait or dur) * fast) + word(key) + struct.pack('<I', len(B))); ends = (0, dur)
        s.nth = {id(b): i for i, b in enumerate(s.bones)}; run = own and getattr(s, 'lively', False) and s.caught(clip)
        for x, no in zip(B, s.numbers()):
            t = T.get(x.old); fix = None if own else L['fix'].get(x.old); R = [(e, *x.q) for e in ends]; g_ = getattr(s, 'grown', 1); M = [(e, *(v / g_ for v in x.t)) for e in ends]; Z = [(e, *x.s) for e in ends]; top = x.parent < 0 or hasattr(x, 'low'); flip = s.h['back'] and top
            if t and (own or fix):
                def keys(k, w, f): n, a, q = k; ts = U('<%df' % n, b, o + a); v = U('<%d%s' % (n * w, f), b, o + q); return [(ts[i], v[i * w:i * w + w]) for i in range(n)]
                if t[1]: R = [(e, *unit(mq(mq(fix[0], q), fix[1]) if fix else q)) for e, q in keys(t[1], 4, 'h')]
                if t[2] and not (fix and x.old == L['bone']):
                    M = []
                    for e, p in keys(t[2], 3, 'f'):
                        if fix: c = fix[0]; v = mq(mq(c, (p[0] - fix[2][0], p[1] - fix[2][1], p[2] - fix[2][2], 0)), (-c[0], -c[1], -c[2], c[3])); r = s.rest[x.old]; p = [r[j] + v[j] * L['k'] for j in range(3)]
                        M.append((e, *p))
                if own and run: R, M = s.onward(R, M, dur, *run, x.old)
                if t[2] and not (fix and x.old == L['bone']):
                    if flip: M = [(e, -p[0], p[1], -p[2]) for e, *p in M]
                    if top and own: M = forward(M, clip, name, dur, s.size * getattr(s, 'grown', 1))      # after the turn: ahead is ahead for all of them
                if t[3] and own: Z = [(e, *z) for e, z in keys(t[3], 3, 'f')]
                if flip and t[1]: R = [(e, *mq((0, 1, 0, 0), q)) for e, *q in R]
            if not own and x.old == L['bone'] and clip in L['root']:
                ts, v = L['root'][clip]; M = [(e, *v[i * 3:i * 3 + 3]) for i, e in enumerate(ts)]
                if flip: M = [(e, -p[0], p[1], -p[2]) for e, *p in M]
            if g_ != 1: M = [(e, *(v * g_ for v in p)) for e, *p in M]
            if not plain and (clip, s.nth[id(x)]) in getattr(s, 'laid', ()): R = s.laid[clip, s.nth[id(x)]]
            if hasattr(x, 'hold'): R = [(e, *x.hold) for e in ends]; Z = [(e, 1, 1, 1) for e in ends]      # the bone the program turns
            elif hasattr(x, 'off'): R = [(e, *mq(x.off, q)) for e, *q in R]; M = [(e, 0, 0, 0) for e in ends]
            if hasattr(x, 'lead'): M = [(e, 0, 0, p[2]) for e, *p in M]
            elif hasattr(x, 'low'): M = [(e, p[0], p[1], 0) for e, *p in M]
            if x in places: M = [(e, *places[x]) for e in ends]
            if climb and x.name == s.seat['PlayerPosition'][0]: at = [i / 16 for i in range(17)]; M = [(e * dur, *p) for e, p in zip(at, s.lifted(clip, climb, at, dur))]
            for K in R, M, Z:
                if len(K) == 1: K.append((dur, *K[0][1:]))
            if wait: R, M, Z = (K + [(wait, *K[-1][1:])] if K[-1][0] < wait - .01 else K for K in (R, M, Z))
            if fast != 1: R, M, Z = ([(e * fast, *v) for e, *v in K] for K in (R, M, Z))
            out += struct.pack('<I', 21) + word(x.name) + struct.pack('<IIfII3I', 0, 7, (wait or dur) * fast, no, 0, len(R), len(M), len(Z)) + b''.join(struct.pack('<5f', *k) for k in R) + b''.join(struct.pack('<4f', *k) for k in M) + b''.join(struct.pack('<4f', *k) for k in Z)
        return bytes(out)

    # ---- reins of a horse without a rider
    def loose(s, most=.6):
        """do the reins hang straight down, or stand off the neck, when nobody holds them? -> None, or {side: links}, the bones of the neck, all animations, the test, those in which it stands"""
        at = {b.name: i for i, b in enumerate(s.bones)}; rows = {}
        for k in '12':
            i = at.get('PonyTail' + k); L = []
            while i is not None:
                L.append(i); i = next((j for j, b in enumerate(s.bones) if b.parent == i and re.match('(?i)(bip001_)?ponytail%s\\d$' % k, b.name) and b.name[-1] in '1234'), None)
            if len(L) < 3 or any(hasattr(s.bones[j], 'hold') for j in L): return None
            rows[k] = L
        neck = [at[n] for n in ('Head', 'Neck2', 'Neck1', 'Neck', 'Spine3') if n in at]; clips = s.clips()
        if len(neck) < 4: return None
        def off(e, P):                         # from the line of the neck
            o = 9
            for a, z in zip(P, P[1:]): v = [y - x for x, y in zip(a, z)]; t = max(0, min(1, sum((p - q) * w for p, q, w in zip(e, a, v)) / (sum(w * w for w in v) or 1))); o = min(o, math.dist(e, [x + w * t for x, w in zip(a, v)]))
            return o
        def hangs(G): return max(off(G[L[-1]][12:15], [G[n][12:15] for n in neck]) for L in rows.values()) > .5 or min((G[L[0]][13] - G[L[-1]][13]) / max(.01, sum(math.dist(G[a][12:15], G[b][12:15]) for a, b in zip(L, L[1:]))) for L in rows.values()) > most
        idle = [c for c in clips if re.search('(?i)_idle|_feed', c)]
        if not any(hangs(G) for c in idle for G in s.poses(c, (0, .5))): return None
        return rows, neck, clips, hangs, idle

    def drape(s):
        """on most horses of today the reins hang straight down to the ground when nobody holds them. They get a way of lying as on the good ones: back along both sides of the neck and over its crest.
        In every animation in which they hang (the rider's hands take them in any case) -> s.laid: {(animation, bone): [(time, turn)]}"""
        s.laid = {}; f = s.loose()
        if not f: return
        rows, neck, clips, hangs, idle = f
        tip = {}; I = s.pose(s.idle() or idle[0]); like = {i: quat(mul(I[i], inv(I[s.bones[i].parent]))) for L in rows.values() for i in L}      # how far the leather goes on past the last link
        for k, L in rows.items():
            end = {L[-1]}
            while more := {i for i, b in enumerate(s.bones) if b.parent in end} - end: end |= more
            a, b = I[L[-1]], I[L[-2]]; n = math.dist(a[12:15], b[12:15]); g = inv(a); d = [x - y for x, y in zip(a[12:15], b[12:15])]; d = [sum(d[r] * g[4 * r + c] for r in range(3)) for c in range(3)]; h = math.hypot(*d); d = [x / h for x in d]; A = {i: mul(s.bones[i].ibm, mul(I[i], g)) for i in end}
            far = [[sum(w * (sum(v[0][r] * A[b][4 * r + c] for r in range(3)) + A[b][12 + c]) for b, w in v[3]) for c in range(3)] for p in s.parts if re.search('(?i)rein|bridle|halter', p.name) for v in p.V if all(b in end for b, w in v[3])]; e = max((math.hypot(*p) for p in far), default=0); far = [p for p in far if math.hypot(*p) > .9 * e]
            if e > .3 * n: d = [sum(p[c] for p in far) / len(far) for c in range(3)]; e = math.hypot(*d); d = [x / e for x in d]
            tip[k] = max(.5 * n, min(3 * n, e or n)), d
        ring = s.collar(neck)
        if not ring: return
        for c in clips:
            if c not in idle and not any(hangs(G) for G in s.poses(c, (0, .35, .7))): continue
            dur = s.length(c); n = max(2, min(40, math.ceil(dur / .3) + 1)); T = [i / (n - 1) for i in range(n)]; last = {}
            for t, G in zip(T, s.poses(c, T)):
                A = {b: mul(s.bones[b].ibm, G[b]) for b in {b for r in ring for side in r for x in side for b, _ in x[1]}}; put = lambda x: [sum(w * (sum(x[0][r] * A[b][4 * r + q] for r in range(3)) + A[b][12 + q]) for b, w in x[1]) for q in range(3)]
                N = [[[put(x) for x in side] for side in r] for r in ring]
                for k, L in rows.items():
                    a = G[L[0]][12:15]; o = G[rows['21'[int(k) - 1]][0]][12:15]; side = 0 if s.side(N, a, o) else 1; l = [math.dist(G[x][12:15], G[y][12:15]) for x, y in zip(L, L[1:])] + [tip[k][0]]
                    P = s.over([r[side] for r in N], a, l); H = G[s.bones[L[0]].parent]; up = H
                    for j, i in enumerate(L):
                        d = mul(G[L[j + 1]], inv(G[i]))[12:15] if j + 1 < len(L) else tip[k][1]; h = math.hypot(*d); d = [x / h for x in d]; w = mq(quat(up), like[i]); v = mq(mq(w, (*d, 0)), (-w[0], -w[1], -w[2], w[3]))[:3]; e = [y - x for x, y in zip(P[j], P[j + 1])]; h = math.hypot(*e) or 1; e = [x / h for x in e]
                        q = unit((v[1] * e[2] - v[2] * e[1], v[2] * e[0] - v[0] * e[2], v[0] * e[1] - v[1] * e[0], 1 + sum(x * y for x, y in zip(v, e)))); w = unit(mq(q, w)); u = quat(up); r = unit(mq((-u[0], -u[1], -u[2], u[3]), w))
                        if i in last and sum(x * y for x, y in zip(last[i], r)) < 0: r = tuple(-x for x in r)
                        last[i] = r; s.laid.setdefault((c, i), []).append((t * dur, *r)); up = mat(w, (0, 0, 0))

    def length(s, clip):
        d = s.pan(clip, 'x', 'x', plain=True); i = 8; i += 4 + U('<H', d, i)[0] + 4; i += 4 + U('<H', d, i)[0] + 4; return U('<f', d, i + 8)[0]

    @staticmethod
    def side(N, a, o):                         # is a on the first side of the neck?
        m = [(x + y) / 2 for x, y in zip(a, o)]; d = [x - y for x, y in zip(N[2][0][3], N[2][1][3])]; return sum((x - y) * z for x, y, z in zip(a, m, d)) > 0

    @staticmethod
    def over(N, a, l):
        """from the bit a along this side of the neck and over its crest, as long as the reins are -> the places of the links. N: [[places from under the neck over its side to the crest]] from the head to the withers"""
        m = len(N) - 1; r = len(N[0]) - 1; low = 3 / r      # low: the middle of the side
        def on(u, v):
            u = max(0, min(m, u * m)); v = max(0, min(r, v * r)); i, j = min(m - 1, int(u)), min(r - 1, int(v)); u -= i; v -= j; A, B, C, D = N[i][j], N[i + 1][j], N[i][j + 1], N[i + 1][j + 1]; w, x, y, z = (1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v; return [A[c] * w + B[c] * x + C[c] * y + D[c] * z for c in range(3)]
        o = [x - y for x, y in zip(a, on(0, low))]
        def way(k, n=20):                      # k: 0..1 how far back they reach, 1..2 how low they lie on the side, 2.. how much they hang between bit and neck
            end = .3 + .7 * min(1, k); dip = max(0, min(1, k - 1)) * low; sag = max(0, k - 2); out = []
            for i in range(n + 1):
                u = i / n; p = on(u * end, low - dip * math.sin(math.pi * u ** .6) + (1 - low) * max(0, (u - .45) / .55) ** 1.5); f = max(0, 1 - u / .4) ** 2; out.append([p[0] + o[0] * f, p[1] + o[1] * f - (sag * math.sin(math.pi * u / .65) if u < .65 else 0), p[2] + o[2] * f])
            return out
        def walk(W):                           # link by link along it -> places, how much of the way is left (or missing, below 0)
            P = [W[0]]; i = 0
            for x in l:
                c = P[-1]
                while i < len(W) - 1 and math.dist(c, W[i + 1]) < x: i += 1
                if i >= len(W) - 1: d = math.dist(c, W[-1]) or 1; P.append([p + (q - p) * x / d for p, q in zip(c, W[-1])]); continue
                p, q = W[i], W[i + 1]; g, h = 0, 1
                for _ in range(8): e = (g + h) / 2; g, h = (e, h) if math.dist(c, [y + (z - y) * e for y, z in zip(p, q)]) < x else (g, e)
                P.append([y + (z - y) * h for y, z in zip(p, q)])
            return P, math.dist(P[-1], W[-1]) if i < len(W) - 1 else -math.dist(P[-1], W[-1])
        lo, hi = 0, 3
        for _ in range(9): k = (lo + hi) / 2; lo, hi = (k, hi) if walk(way(k))[1] < 0 else (lo, k)
        return walk(way(hi))[0]

    def collar(s, neck, stations=8, turns=(-.8, -.55, -.3, -.1, .1, .35, .6, .8, 1)):
        """the skin of the neck from behind the ears to the withers -> [station][side 0/1][from under it over the side to the crest]: (place, [(bone, weight)]), a finger's breadth over the coat"""
        body = s.parts[0]; C = [s.bones[i].g[12:15] for i in neck]; mid = sum(c[0] for c in C) / len(C); D = [0]
        for a, b in zip(C, C[1:]): D.append(D[-1] + math.dist(a, b))
        T = [body.I[i:i + 3] for i in range(0, len(body.I), 3)]; out = []; fwd = [x - y for x, y in zip(C[0], C[-1])]
        for k in range(stations):
            g = D[-1] * (.12 + .76 * k / (stations - 1)); i = next((i for i in range(len(D) - 1) if D[i + 1] >= g - 1e-6), len(D) - 2); f = (g - D[i]) / ((D[i + 1] - D[i]) or 1); c = [mid, *(C[i][q] + (C[i + 1][q] - C[i][q]) * f for q in (1, 2))]; x = [p - q for p, q in zip(C[max(0, i - 1)], C[min(len(C) - 1, i + 2)])]; x[0] = 0; h = math.hypot(*x); ax = [p / h for p in x]; up = [0, abs(ax[2]), -ax[1] if ax[2] > 0 else ax[1]]
            if up[1] < 0: up = [-p for p in up]
            near = []
            for I in T:
                P = [body.V[j][0] for j in I]; d = [sum((p[q] - c[q]) * ax[q] for q in range(3)) for p in P]
                if min(d) <= 0 <= max(d): near.append((I, P))
            row = []
            for e in (1, -1):
                R = []
                for t in turns:
                    w = t * math.pi / 2; r = [e * math.cos(w), *(math.sin(w) * up[q] for q in (1, 2))]; best = None
                    if t == 1: r[0] = 0
                    for I, (A, B, E) in near:
                        a1 = [y - x for x, y in zip(A, B)]; a2 = [y - x for x, y in zip(A, E)]; p = [r[1] * a2[2] - r[2] * a2[1], r[2] * a2[0] - r[0] * a2[2], r[0] * a2[1] - r[1] * a2[0]]; det = sum(x * y for x, y in zip(a1, p))
                        if abs(det) < 1e-12: continue
                        z = [y - x for x, y in zip(A, c)]; u = sum(x * y for x, y in zip(z, p)) / det
                        if u < -.001 or u > 1.001: continue
                        q = [z[1] * a1[2] - z[2] * a1[1], z[2] * a1[0] - z[0] * a1[2], z[0] * a1[1] - z[1] * a1[0]]; v = sum(x * y for x, y in zip(r, q)) / det
                        if v < -.001 or u + v > 1.001: continue
                        far = sum(x * y for x, y in zip(a2, q)) / det
                        if far > 0 and (best is None or far > best[0]) and far < 1: best = far, I, (1 - u - v, u, v)
                    if best is None:
                        if t < 0: continue      # nothing there between chest and legs
                        return None
                    W = {}
                    for j, w in zip(best[1], best[2]):
                        for b, x in body.V[j][3]: W[b] = W.get(b, 0) + max(0, w) * x
                    h = sum(W.values()); R.append((tuple(c[q] + r[q] * (best[0] + (.03 if t == 1 else .05 if t > .7 else .075)) for q in range(3)), [(b, x / h) for b, x in W.items()]))
                row.append([R[0]] * (len(turns) - len(R)) + R)
            out.append(row)
        return out

    def idle(s):                               # how it stands: not the sick, cursed or riderless ones
        return min((c for c in s.clips() if c.lower().endswith('_idle')), key=len, default=None)

    def small(s):                              # does the rider get on and off this horse as on a small one? As the newest game has it, else by the height of the seat
        n = re.match(r'gh(?:orse)?(\d+)', s.m['id'])
        if n: return n[1] in SMALL
        q = (s.seat or {}).get('PlayerPosition'); c = s.idle(); at = {b.name: i for i, b in enumerate(s.bones)}
        return bool(q and c and q[0] in at) and mul(mat(q[2], q[1]), s.pose(c)[at[q[0]]])[13] * s.size < 1.72

    def pose(s, clip): return s.poses(clip, (0,))[0]

    def poses(s, clip, at):
        """where every bone is at these moments (0 to 1) of an animation -> [[matrix]]"""
        d = s.pan(clip, 'x', 'x', plain=True); i = 8; out = [[] for _ in at]
        def skip(i): return i + 4 + U('<H', d, i)[0]
        def value(i, n, w, t):
            a = 0; z = 4 * w
            while a < n - 1 and U('<f', d, i + (a + 1) * z)[0] <= t: a += 1
            t0, *p = U('<%df' % w, d, i + a * z)
            if a == n - 1: return p
            t1, *q = U('<%df' % w, d, i + (a + 1) * z); f = max(0, min(1, (t - t0) / ((t1 - t0) or 1)))
            if w == 5 and sum(x * y for x, y in zip(p, q)) < 0: q = [-v for v in q]
            return [x + (y - x) * f for x, y in zip(p, q)]
        i = skip(skip(i) + 4) + 4; dur = U('<f', d, i + 8)[0]; i += 12; i = skip(i) + 4
        for b in s.bones:
            i = skip(i + 4); nr, nm, nz = U('<3I', d, i + 20); i += 32
            for f, G in zip(at, out):
                T = f * dur; x, y, k, w = unit(value(i, nr, 5, T)); t = value(i + nr * 20, nm, 4, T); z = value(i + nr * 20 + nm * 16, nz, 4, T)
                R = [1 - 2 * (y * y + k * k), 2 * (x * y + k * w), 2 * (x * k - y * w), 2 * (x * y - k * w), 1 - 2 * (x * x + k * k), 2 * (y * k + x * w), 2 * (x * k + y * w), 2 * (y * k - x * w), 1 - 2 * (x * x + y * y)]
                m = [*(v * z[0] for v in R[:3]), 0, *(v * z[1] for v in R[3:6]), 0, *(v * z[2] for v in R[6:]), 0, *t, 1]; G.append(mul(m, G[b.parent]) if b.parent >= 0 else m)
            i += nr * 20 + nm * 16 + nz * 16
        return out

    sets = {}

    @property
    def rest(s): return {n[0]: n[2] for n in s.h['bones']}


# ---- reading a model of the game (its saddles and bridles)
def read_parts(psm, pme, want):
    """-> bones, [Part]: the parts of the game's model whose name want() takes"""
    B, at = _bones(psm); S = {}; lim = 0
    for m in re.finditer(rb'[\x12\x52]\x41\0\0', psm):
        a = m.start() - 4
        if a < max(at, lim): continue
        name = next((psm[a - e - L:a - e].decode() for e in (16, 17) for L in range(1, 90) if U('<I', psm, a - e - 4 - L)[0] == L and re.fullmatch(rb'[\w .:&/-]+', psm[a - e - L:a - e])), None)
        nv, nb = U('<I', psm, a)[0], U('<I', psm, a + 8)[0]; st = 52 if psm[a + 4] == 0x12 else 56; q = a + 12 + 4 * nb
        if name is None or not nv or nv > 65535 or nb > 400 or q + st * nv > len(psm) + 8: continue
        lim = q + st * nv - 16; pal = U('<%dI' % nb, psm, q - 4 * nb)
        if want(name): S.setdefault((name.lower(), nv), []).append((name, nv, q, st, pal))
    out = []; i = 16
    for m in re.finditer(rb'\x04\0\0\0([\x12\x52])\x01\0\0', pme):
        a = m.start()
        if a < i: continue
        st = 32 if m[1] == b'\x12' else 36; nv, ni = U('<II', pme, a + 8); e = a + 16 + 2 * ni + st * nv
        if not nv or nv > 65535 or not ni or ni % 3 or e > len(pme): continue
        I = U('<%dH' % ni, pme, a + 16)
        if max(I) >= nv: continue
        i = e; uv = lambda k: U('<2f', pme, a + 16 + 2 * ni + st * k + st - 8)
        for key, L in S.items():
            if key[1] != nv: continue
            for x in L:
                name, _, q, z, pal = x; ok = None
                for dq in (0, 4, -4, 8):
                    try:
                        if all(abs(U('<f', psm, q + dq + z * k + z - 8)[0] - uv(k)[0]) < .002 and abs(U('<f', psm, q + dq + z * k + z - 4)[0] - uv(k)[1]) < .002 for k in (0, nv // 3, nv // 2, nv - 1)): ok = dq; break
                    except struct.error: pass
                if ok is None: continue
                V = []; pal = U('<%dI' % len(pal), psm, q + ok - 4 * len(pal))     # the list of bones lies right in front of the points
                for k in range(nv): v = U('<10f4B', psm, q + ok + z * k); V.append((v[:3], v[3:6], uv(k), [(pal[b], w) for w, b in zip(v[6:10], v[10:14]) if w > 0 and b < len(pal) and pal[b] < len(B)] or [(0, 1.0)]))
                out.append(Part(name, V, list(I))); L.remove(x); break
            else: continue
            break
    return B, out


def mark(psm):
    """how the game was given the skeleton of this model (Model.made)"""
    i = psm.find(b'\x12\0\0\0', 60) - 4; j = next((j for j in range(i - 4, 60, -1) if U('<I', psm, j)[0] == i - j - 4), None); return U('<I', psm, j - 4)[0] if j else 0


def today(lib):
    """how the back and neck lie in the first horse of today's kind (2019), for the games of 2019 to 2021, whose program turns them by itself"""
    if not hasattr(today, 'axes'):
        with open(os.path.join(lib, 'catalogue.json'), encoding='utf8') as f: M = Model(lib, next(m for m in json.load(f)['models'] if m['id'] == 'gh44'))
        today.axes = {b.name: quat(g) for b, g in zip(M.bones, M.pose(M.idle())) if b.name in ('Spine1', *M.TURNS)}
    return today.axes


def _bones(d):
    p = None
    for m in re.finditer(rb'\x12\0\0\0(....)[A-Za-z]', d[:4000], re.S):
        L = U('<I', m[1])[0]; a = m.start() + 8
        if 3 < L < 64 and d[a:a + L].isascii() and d[a + L:a + L + 8] == bytes(8): p = m.start(); break
    if p is None: return [], 0
    n = U('<I', d, p - 4)[0]; B = []; ok = lambda p: p + 8 < len(d) and U('<I', d, p)[0] == 18 and 0 < U('<I', d, p + 4)[0] < 80; ex = None
    for _ in range(n):
        L = U('<I', d, p + 4)[0]; q = p + 8 + L
        if ex is None: ex = 0 if ok(q + 120) else 4
        b = Bone(); b.name = b.old = d[p + 8:q].decode('latin-1'); b.t, b.s, b.q = U('<3f', d, q + 8), U('<3f', d, q + 20), U('<4f', d, q + 32); b.ibm = list(U('<16f', d, q + 48)); b.parent = U('<i', d, q + 116)[0]; b.g = inv(b.ibm); B.append(b); p = q + 120 + ex
    return B, p
