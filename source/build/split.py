# The oldest horses had their mane and tail built into the body: here they get a mesh part and a picture of their own.
# The pixels are copied one to one, so the horses look the same as before. The one-piece originals stay in the library as <id>-1 (cat['old']):
# the app shows them nowhere, it only needs them to open paintings that were saved before.
import os, struct, array, collections, hashlib, json, math, re, shutil, zlib, copy
from PIL import Image, ImageDraw, ImageFilter

def box(*B):
    f = lambda u, v: any(a <= u <= b and c <= v <= d for a, b, c, d in B); f.whole = True; return f
def poly(k, *P):
    def f(u, v):
        r = False
        for Q in P:
            c = False
            for i in range(len(Q)):
                (x, y), (z, w) = Q[i - 1], Q[i]
                if (y > v * k) != (w > v * k) and u * k < (z - x) * (v * k - y) / (w - y) + x: c = not c
            r |= c
        return r
    return f
# Concorde's mane and tail share their place in the picture with the body: outlines along the mesh lines (picture of 4096 dots)
_MANE = [(2 * x + 200, 2 * y) for x, y in ((150, 0), (190, 90), (264, 151), (315, 155), (405, 131), (547, 190), (611, 235), (685, 320), (735, 432), (772, 548), (838, 548), (870, 480), (800, 260), (650, 80), (440, 10))]
_TAIL = [(x + 3000, y + 900) for x, y in ((230, 270), (273, 334), (420, 429), (604, 439), (654, 605), (686, 704), (709, 776), (714, 823), (760, 920), (930, 920), (1050, 800), (1030, 640), (930, 590), (910, 500), (770, 320), (590, 130), (330, 40), (230, 160))]
# model: (which pieces of the picture: whole pieces that lie in a box, or the triangles whose middle is inside an outline; name of the new style; ending of the new pictures' names)
SPLIT = {'sl_starshine': (box((0, .59, 0, .195), (.63, 1.01, .75, 1)), 'Hair', 'Hair'), 'sl_khaan': (box((.42, .71, 0, .31), (.29, .61, .785, .89)), 'Hair', 'Hair'), 'sl_meteor': (box((0, .42, .165, .31), (.42, .77, 0, .32)), 'Hair', 'Hair'),
         'sl_tincan': (box((.25, .51, 0, .17), (.42, .81, .21, .34), (.56, .93, .03, .44)), 'Hair', 'Hair'), 'sl_concorde': (poly(4096, _MANE, _TAIL), 'Hair', 'Hair'),
         'sr_azteca': (box((.23, .43, .05, .33)), 'Mane', 'Mane'), 'sr_parade': (box((.23, .43, .05, .33)), 'Mane', 'Mane'), 'nihili': (box((.29, .61, .785, .89)), 'Tail', 'Tail')}
PAD = 8

def load(p):
    b = open(p, 'rb').read(); n, k = struct.unpack_from('<II', b); V = array.array('f'); V.frombytes(b[8:8 + n * 32]); I = array.array('I'); I.frombytes(b[8 + n * 32:]); return [list(V[i * 8:i * 8 + 8]) for i in range(n)], list(I)

def islands(V, T, key):
    P = {}
    def f(a):
        while P.setdefault(a, a) != a: P[a] = P[P[a]]; a = P[a]
        return a
    for t in T:
        for v in t[1:]: P[f(key(t[0]))] = f(key(v))
    G = collections.defaultdict(list)
    for t in T: G[f(key(t[0]))].append(t)
    return list(G.values())

def cover(V, T, size, grow):       # which pixels the triangles need
    W, H = size; m = Image.new('L', (W * 4, H * 4)); d = ImageDraw.Draw(m)
    for t in T: d.polygon([(V[v][6] * W * 4, V[v][7] * H * 4) for v in t], fill=255, outline=255)
    return m.resize(size, Image.BOX).point(lambda x: 255 if x else 0).filter(ImageFilter.MaxFilter(grow * 2 + 1))

def fill(im, mask):       # everything outside the mask: the colours around it, running out softly
    a = im.convert('RGB').convert('RGBA'); a.putalpha(mask); L = [a.convert('RGBa')]
    while min(L[-1].size) > 1: L.append(L[-1].resize((max(1, L[-1].width // 2), max(1, L[-1].height // 2)), Image.BOX))
    out = L[-1].convert('RGBA'); out.putalpha(255)
    for x in L[-2::-1]: out = Image.alpha_composite(out.resize(x.size, Image.BILINEAR), x.convert('RGBA'))
    out = out.convert('RGB'); out.paste(im.convert('RGB'), (0, 0), mask); return out

def caps(V, body, hair, key):
    """closes the body where the hair was: triangles over every opening the hair leaves"""
    E = collections.defaultdict(list); H = {tuple(sorted((key(t[i]), key(t[i - 1])))) for t in hair for i in range(3)}
    for t in body:
        for i in range(3): E[tuple(sorted((key(t[i - 1]), key(t[i]))))].append((t[i - 1], t[i]))
    nxt = collections.defaultdict(list)
    for k, L in E.items():
        if len(L) == 1 and k in H: a, b = L[0]; nxt[key(b)].append((key(a), b))
    out = []; left = 0
    while any(nxt.values()):
        s = next(k for k, L in nxt.items() if L); at = s; R = []; seen = {}
        while nxt[at]:
            seen[at] = len(R); k, v = nxt[at].pop(); R.append((at, v)); at = k
            if at in seen:       # a closed ring
                j = seen[at]; Q = [v for _, v in R[j:]]; R = R[:j]; seen = {k: i for i, (k, _) in enumerate(R)}
                n = len(Q)
                if n < 3: continue
                P = [V[v][:3] for v in Q]; area = lambda a, b, c: math.sqrt(sum(x * x for x in (lambda u, w: (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]))([P[b][e] - P[a][e] for e in range(3)], [P[c][e] - P[a][e] for e in range(3)])))
                C = {(i, i + 1): (0, None) for i in range(n - 1)}
                for d in range(2, n):
                    for i in range(n - d): C[i, i + d] = min((C[i, m][0] + C[m, i + d][0] + area(i, m, i + d) + 1e-3 * math.dist(P[i], P[i + d]), m) for m in range(i + 1, i + d))
                todo = [(0, n - 1)]
                while todo:
                    i, j = todo.pop(); m = C[i, j][1]
                    if m is not None: out.append((Q[i], Q[m], Q[j])); todo += [(i, m), (m, j)]
        left += len(R)
    return out, left

def pack(B):       # rectangles into the smallest picture they fit in
    for W, H in ((256, 128), (256, 256), (512, 256), (512, 512)):
        x = y = row = 0; R = {}
        for i in sorted(range(len(B)), key=lambda i: -B[i][1]):
            w, h = B[i]
            if x + w > W: x = 0; y += row; row = 0
            if x + w > W or y + h > H: break
            R[i] = (x, y); x += w; row = max(row, h)
        else: return (W, H), [R[i] for i in range(len(B))]
    raise ValueError('no room')

def apply(cat, OUT):
    J = lambda *p: os.path.join(OUT, *p); cat['old'] = []; M = {m['id']: m for m in cat['models']}
    for id, (pick, style, end) in SPLIT.items():
        m = M.get(id)
        if not m: continue
        for d, x in (('models', '.bin'), (os.path.join('stencils', 'fit'), '.bin')):       # the original: the first time it is the model itself
            if os.path.exists(J(d, id + x)) and not os.path.exists(J(d, id + '-1' + x)): shutil.copyfile(J(d, id + x), J(d, id + '-1' + x))
        old = copy.deepcopy(m); old['id'] = id + '-1'; assert m['all'], id; old.pop('rig', None); old.pop('lend', None); cat['old'].append(old)
        V, I = load(J('models', id + '-1.bin')); fit = J('stencils', 'fit', id + '-1.bin'); F = open(fit, 'rb').read() if os.path.exists(fit) else None; none = bytes(12)
        F = [F[i:i + 12] for i in range(0, len(F), 12)] if F else [none] * (len(I) // 3); F += [none] * (len(I) // 3 - len(F))
        bp = next(p for p in m['parts'] if p['k'] == 'body'); T = lambda p: [tuple(I[a:a + 3]) for a in range(p['s'], p['s'] + p['c'], 3)]
        mid = lambda t: [sum(V[v][6 + c] for v in t) / 3 for c in (0, 1)]
        if hasattr(pick, 'whole'): hair = [t for g in islands(V, T(bp), lambda v: tuple(round(x, 4) for x in (*V[v][:3], *V[v][6:]))) if all(pick(*V[v][6:]) for t in g for v in t) for t in g]
        else: hair = [t for t in T(bp) if pick(*mid(t))]
        H = set(hair); body = [(t, F[bp['s'] // 3 + i]) for i, t in enumerate(T(bp)) if t not in H]
        place = lambda v: tuple(round(x, 4) for x in V[v][:3]); cap, left = caps(V, [t for t, _ in body], hair, place)
        # the picture of the hair
        size = Image.open(J('textures', m['body'][0]['t'] + '.png')).size; W, Hh = size
        G = {}
        for g in islands(V, hair, lambda v: tuple(round(x, 4) for x in V[v][6:])):       # pieces on the same spot of the picture share it
            u = [V[v][6] * W for t in g for v in t]; w = [V[v][7] * Hh for t in g for v in t]; r = (math.floor(min(u)) - PAD, math.floor(min(w)) - PAD, math.ceil(max(u)) + PAD, math.ceil(max(w)) + PAD); G.setdefault(r, []).extend(g)
        L = list(G); new, at = pack([(r[2] - r[0], r[3] - r[1]) for r in L]); mine = {}; V2 = [v[:] for v in V]; inbody = {v for t, _ in body for v in t} | {v for t in cap for v in t}; H2 = []
        for r, (x, y) in zip(L, at):
            for t in G[r]:
                q = []
                for v in t:
                    if v not in mine:
                        n = V[v][:]; n[6] = (V[v][6] * W - r[0] + x) / new[0]; n[7] = (V[v][7] * Hh - r[1] + y) / new[1]
                        if v in inbody: mine[v] = len(V2); V2.append(n)
                        else: mine[v] = v; V2[v] = n
                    q.append(mine[v])
                H2.append(tuple(q))
        # the mesh: body, what was there already, new hair
        I2 = []; F2 = []; parts = []
        for p in m['parts']:
            L2 = body + [(t, none) for t in cap] if p is bp else [(t, F[p['s'] // 3 + i]) for i, t in enumerate(T(p))]
            parts.append({**p, 's': len(I2), 'c': len(L2) * 3}); I2 += [v for t, _ in L2 for v in t]; F2 += [f for _, f in L2]
        y = len(m['styles']); parts.append(dict(s=len(I2), c=len(H2) * 3, k='hair', y=y, n=re.sub(r'(?i)[_-]?(body|0)$', '', bp['n']) + '_' + end)); I2 += [v for t in H2 for v in t]; F2 += [none] * len(H2)
        with open(J('models', id + '.bin'), 'wb') as f: f.write(struct.pack('<II', len(V2), len(I2))); f.write(array.array('f', [x for v in V2 for x in v]).tobytes()); f.write(array.array('I', I2).tobytes())
        if os.path.exists(fit): open(J('stencils', 'fit', id + '.bin'), 'wb').write(b''.join(F2))
        m['parts'] = parts; m['styles'] = m['styles'] + [style]; m['cut'] = dict(y=y, b=list(size), h=list(new))       # for taking imported one-piece pictures apart (ui/split.js)
        # the pictures
        keep = cover(V, [t for t, _ in body], size, 4); masks = [cover(V, G[r], size, 4) for r in L]; T2 = {}
        for e in list(m['body']):
            im = Image.open(J('textures', e['t'] + '.png')); assert im.size == size, id
            if im.mode in ('RGBA', 'LA', 'P') and im.convert('RGBA').getchannel('A').getextrema()[0] < 255: print('  see-through dots in', e['n'], 'made solid')
            c = Image.new('RGB', new); k = Image.new('L', new); src = im.convert('RGB')
            for r, a, mk in zip(L, at, masks): w = (r[2] - r[0], r[3] - r[1]); z = mk.crop(r); c.paste(src.crop(r), a, z); k.paste(z, a)
            tb = hashlib.md5(('body ' + e['t']).encode()).hexdigest()[:12] + e['t'][12:]; th = hashlib.md5(('hair ' + e['t']).encode()).hexdigest()[:12] + {128: '080', 256: '100', 512: '200'}[new[0]]
            fill(src, keep).save(J('textures', tb + '.png')); fill(c, k).save(J('textures', th + '.png')); cat['tex'][tb] = [*size, 0]; cat['tex'][th] = [*new, 0]; T2[e['t']] = tb, th
            h = {**{k: v for k, v in e.items() if k not in ('d', 'o', 'cut', 'i', 'ids', 'a')}, 't': th, 'n': re.sub(r'(?i)_?body$', '', e['n']) + '_' + end, 's': [y]}; m['hair'].append(h)
            if e['t'] in cat['fx']: cat['fx'][tb] = cat['fx'][e['t']]
            e['t'] = tb
        for w in m['whole']:
            b, h = T2[w['b']]; w['b'] = b; w['h'] = {**{str(k): v for k, v in w['h'].items()}, str(y): h}; w['s'] = w.get('s') if w.get('s') is not None else y; w['k'] = f"{b[:12]}_{zlib.crc32(repr(sorted(w['h'].items())).encode()):08x}"
        print('mane and tail of', id, len(H2), 'triangles, own picture', new, '| openings closed with', len(cap), 'left open', left, '| new points', len(V2) - len(V))
