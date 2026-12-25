"""Makes a normal font file from the lettering of Star Stable (Headline.pfo + Headline.pte): the letters are traced, the spacing is the game's own.
   python gamefont.py <folder with the two files> <font.ttf>"""
import struct, sys
from PIL import Image, ImageFilter
D, OUT = sys.argv[1:3]; UPM = 2048; Z = 4
b = open(D + '/Headline.pte', 'rb').read(); i = b.index(b'DDS '); h, w = struct.unpack_from('<2I', b, i + 12)
A = Image.frombytes('RGBA', (w, h), b[i + 128:i + 128 + w * h * 4], 'raw', 'BGRA').getchannel('A')
p = open(D + '/Headline.pfo', 'rb').read(); j = p.index(struct.pack('<4f', 1, 1, 1, 1)); n = struct.unpack_from('<H', p, j + 16)[0]
M = struct.unpack_from(f'<{n}H', p, j + 18); k = j + 18 + n * 2 + 6; G = [struct.unpack_from('<4f4h', p, k + 24 * q) for q in range(min(max(M) + 1, (len(p) - k) // 24))]

def cell(g): return [round(g[0] * w), round(g[1] * h), round(g[2] * w), round(g[3] * h)]
def span(ch):
    c = A.crop(cell(G[M[ord(ch)]])); L = [y for y in range(c.height) if max(c.crop((0, y, c.width, y + 1)).tobytes()) > 127]; return L[0], L[-1] + 1
top, BASE = span('H'); CAP = BASE - top; K = UPM * .70 / CAP; TIGHT = 3.6       # capitals are 0.7 of the font size, as in most screen fonts

def trace(c):
    """outline where the letter is half covered (marching squares), in pixels of the cell"""
    W, H = c.width + 4, c.height + 4; q = Image.new('F', (W, H)); q.paste(c.convert('F'), (2, 2)); q = q.resize((W * Z, H * Z), Image.BICUBIC); W *= Z; H *= Z; v = struct.unpack(f'{W * H}f', q.tobytes()); N = {}
    def pt(x0, y0, x1, y1):
        a, e = v[y0 * W + x0], v[y1 * W + x1]; t = (127.5 - a) / (e - a); return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
    for y in range(H - 1):
        r, s = v[y * W:y * W + W], v[y * W + W:y * W + 2 * W]
        if max(r) < 127.5 and max(s) < 127.5: continue
        for x in range(W - 1):
            m = (r[x] > 127.5) | (r[x + 1] > 127.5) << 1 | (s[x + 1] > 127.5) << 2 | (s[x] > 127.5) << 3
            if m in (0, 15): continue
            T, R, B, L = ('h', x, y), ('v', x + 1, y), ('h', x, y + 1), ('v', x, y)
            for a, e in {1: [(L, T)], 2: [(T, R)], 3: [(L, R)], 4: [(R, B)], 5: [(L, T), (R, B)], 6: [(T, B)], 7: [(L, B)], 8: [(B, L)], 9: [(B, T)], 10: [(T, R), (B, L)], 11: [(B, R)], 12: [(R, L)], 13: [(R, T)], 14: [(T, L)]}[m]: N[a] = e
    out = []
    while N:
        s = next(iter(N)); P = []; a = s
        while a in N:
            o, x, y = a; P.append(pt(x, y, x + 1, y) if o == 'h' else pt(x, y, x, y + 1)); a = N.pop(a)
        P = [((x + .5) / Z - 2, (y + .5) / Z - 2) for x, y in P]; ar = sum(P[q - 1][0] * P[q][1] - P[q][0] * P[q - 1][1] for q in range(len(P))) / 2
        if len(P) > 12:
            for _ in range(3): P = [((P[q - 1][0] + 2 * P[q][0] + P[(q + 1) % len(P)][0]) / 4, (P[q - 1][1] + 2 * P[q][1] + P[(q + 1) % len(P)][1]) / 4) for q in range(len(P))]
        if len(P) > 5 and abs(ar) > .4: out.append(thin(P))
    return out
def thin(P, tol=.045):
    """leave out the points that a straight line replaces anyway"""
    f = max(range(len(P)), key=lambda q: (P[q][0] - P[0][0]) ** 2 + (P[q][1] - P[0][1]) ** 2)
    def dp(L):
        (x0, y0), (x1, y1) = L[0], L[-1]; d = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5 or 1e-9; m, at = 0, 0
        for q in range(1, len(L) - 1):
            e = abs((L[q][0] - x0) * (y1 - y0) - (L[q][1] - y0) * (x1 - x0)) / d
            if e > m: m, at = e, q
        return dp(L[:at + 1])[:-1] + dp(L[at:]) if m > tol else [L[0], L[-1]]
    return dp(P[:f + 1])[:-1] + dp(P[f:] + [P[0]])[:-1]

chars = [c for c in range(32, n) if M[c] and M[c] < len(G)]; glyf = b''; loca = [0]; hm = []; box = []; pts = cnts = 0
def add(C, adv):
    global glyf, pts, cnts
    C = [[(round(x), round(y)) for x, y in c] for c in C]; C = [[q for t, q in enumerate(c) if q != c[t - 1]] for c in C]; C = [c for c in C if len(c) > 2]
    if C:
        X = [x for c in C for x, _ in c]; Y = [y for c in C for _, y in c]; bb = (min(X), min(Y), max(X), max(Y)); e = []; t = -1
        for c in C: t += len(c); e.append(t)
        d = struct.pack('>5h', len(C), *bb) + struct.pack(f'>{len(e)}H', *e) + b'\0\0' + b'\1' * len(X); z = lambda V: b''.join(struct.pack('>h', a - o) for a, o in zip(V, [0] + V)); d += z(X) + z(Y); glyf += d + b'\0' * (-len(d) % 4); box.append(bb); pts = max(pts, len(X)); cnts = max(cnts, len(C)); hm.append((adv, bb[0]))
    else: hm.append((adv, 0))
    loca.append(len(glyf))
# the game leaves room for an outline around every letter: take it off, the same on both sides
gH = G[M[ord('H')]]; xs = [x for o in trace(A.crop(cell(gH))) for x, _ in o]; SHIFT = (gH[6] - TIGHT - (max(xs) - min(xs))) / 2 - min(xs) - gH[4]
add([], UPM // 2); ids = {}
for c in chars:
    g = G[M[c]]; x0, y0, x1, y1 = cell(g); bear, wid, adv = g[4:7]; C = [] if c in (32, 160) else trace(A.crop((x0, y0, x1, y1))); ids[c] = len(hm)
    add([[((x + bear + SHIFT) * K, (BASE - y) * K) for x, y in o] for o in C], max(0, round((adv - TIGHT * (c not in (32, 160))) * K)))
if 32 in ids: ids.setdefault(160, ids[32])
NG = len(hm); bb = [f(q[t] for q in box) for t, f in enumerate((min, min, max, max))]; ASC, DESC = round(UPM * 1.0), round(UPM * .30)
seg = []
for c in sorted(ids):
    if seg and c == seg[-1][1] + 1 and ids[c] - c == seg[-1][2]: seg[-1][1] = c
    else: seg.append([c, c, ids[c] - c])
seg.append([0xffff, 0xffff, 1]); s = len(seg); r = 2 ** (s.bit_length() - 1) * 2; H = lambda V: struct.pack(f'>{len(V)}H', *[x & 0xffff for x in V])
sub = H([s * 2, r, s.bit_length() - 1, s * 2 - r]) + H([x[1] for x in seg]) + H([0]) + H([x[0] for x in seg]) + H([x[2] for x in seg]) + H([0] * s); sub = H([4, len(sub) + 6, 0]) + sub
NM = {1: 'Star Stable Lettering', 2: 'Bold', 3: 'Star Stable Lettering traced', 4: 'Star Stable Lettering Bold', 5: 'Version 1.0', 6: 'StarStableLettering-Bold'}; st = b''; rec = b''
for a, t in NM.items(): t = t.encode('utf-16-be'); rec += H([3, 1, 0x409, a, len(t), len(st)]); st += t
T = {'OS/2': struct.pack('>HhHHH', 4, sum(a for a, _ in hm) // NG, 700, 5, 0) + struct.pack('>10h', 1331, 1433, 0, 287, 1331, 1433, 0, 983, 102, 530) + struct.pack('>h', 0) + b'\0' * 10 + struct.pack('>4I', 0x200002ff, 0, 0, 0) + b'CAH ' + H([0x20, min(ids), max(ids)]) + struct.pack('>3h', ASC, -DESC, 0) + H([ASC, DESC]) + struct.pack('>2I', 0x97, 0) + struct.pack('>2h', 1000, round(UPM * .7)) + H([0, 32, 1]),
 'cmap': H([0, 1, 3, 1]) + struct.pack('>I', 12) + sub, 'glyf': glyf, 'loca': struct.pack(f'>{len(loca)}I', *loca), 'hmtx': b''.join(struct.pack('>Hh', *x) for x in hm),
 'head': struct.pack('>IIIIHHQQ4hHHhhh', 0x10000, 0x10000, 0, 0x5F0F3CF5, 3, UPM, 3600000000, 3600000000, *bb, 1, 8, 2, 1, 0),
 'hhea': struct.pack('>I3h', 0x10000, ASC, -DESC, 0) + H([max(a for a, _ in hm)]) + struct.pack('>11h', bb[0], 0, bb[2], 1, 0, 0, 0, 0, 0, 0, 0) + H([NG]), 'maxp': struct.pack('>I', 0x10000) + H([NG, pts, cnts, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0]), 'name': H([0, len(NM), 6 + 12 * len(NM)]) + rec + st, 'post': struct.pack('>IihhI4I', 0x30000, 0, -200, 100, 0, 0, 0, 0, 0)}
ck = lambda d: sum(struct.unpack(f'>{len(d + bytes(-len(d) % 4)) // 4}I', d + bytes(-len(d) % 4))) & 0xffffffff
def build():
    m = len(T); r = 2 ** (m.bit_length() - 1) * 16; o = struct.pack('>I', 0x10000) + H([m, r, m.bit_length() - 1, m * 16 - r]); body = b''; at = 12 + 16 * m
    for t in sorted(T): d = T[t]; o += t.encode() + struct.pack('>3I', ck(d), at + len(body), len(d)); body += d + bytes(-len(d) % 4)
    return o + body
f = build(); T['head'] = T['head'][:8] + struct.pack('>I', (0xB1B0AFBA - ck(f)) & 0xffffffff) + T['head'][12:]; open(OUT, 'wb').write(build())
print(len(chars), 'letters,', len(build()) // 1024, 'KB, capitals', CAP, 'px; most points', pts, '| A n g:', [G[M[ord(c)]][4:] for c in 'Ang'])
