"""Stencils end exactly at the edge of the Sims horse's coat layout. On our horses the seams run a little differently, so along belly and legs some triangles reach past that edge and
stayed empty. This carries the colours at the edge on outwards, everywhere no other part of the horse lies (hooves, ears, eyes keep what they have).
stencilpad.py <library> <out folder>    (run it on the original stencils only, not twice)"""
import sys, os, glob, struct
from collections import Counter, deque
from PIL import Image, ImageChops, ImageDraw, ImageFilter
LIB, OUT = sys.argv[1:3]; W, H = 2048, 1024; FAR = 72
P = sorted(glob.glob(os.path.join(LIB, 'stencils', '*.png'))); one = Image.new('L', (W, H), 1); count = Image.new('L', (W, H))
for f in glob.glob(os.path.join(LIB, 'stencils', 'fit', '*.bin')):       # how many horses have skin at every place of the layout
    with open(f, 'rb') as x: b = x.read()
    u = struct.unpack('<%dH' % (len(b) // 2), b); Q = [*zip(u[::2], u[1::2])]; C = Counter(Q); a = Image.new('L', (W, H)); d = ImageDraw.Draw(a)
    for t in range(0, len(Q), 3):
        q = Q[t:t + 3]
        if q[0] != (0, 0) and all(C[x] > 2 for x in q): d.polygon([(x / 65535 * W, y / 65535 * H) for x, y in q], fill=1)
    count = ImageChops.add(count, a)
skin = count.point(lambda v: 255 if v >= 25 else 0); away = ImageChops.invert(count.point(lambda v: 255 if v else 0).filter(ImageFilter.MaxFilter(25)))
drawn = Image.new('L', (W, H)); votes = Image.new('L', (W, H)); todo = []
for f in P:
    s = Image.open(f).convert('L').point(lambda v: 255 if v > 10 else 0)
    if ImageChops.multiply(s, away).histogram()[255] < 400: drawn = ImageChops.lighter(drawn, s); votes = ImageChops.add(votes, s.point(lambda v: 1 if v else 0)); todo.append(f)
body = drawn.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)); 
deep = body.filter(ImageFilter.MinFilter(21)); most = votes.filter(ImageFilter.MaxFilter(17))      # some stencils go a few points too far: the edge is where most of them end
edge = Image.frombytes('L', (W, H), bytes(255 if b and (d or v > .6 * m) else 0 for b, d, v, m in zip(body.tobytes(), deep.tobytes(), votes.tobytes(), most.tobytes()))); edge = edge.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
edge_b = edge.tobytes(); inner = edge.filter(ImageFilter.MinFilter(7)).tobytes(); B = body.tobytes()
K = ImageChops.multiply(skin, ImageChops.invert(body)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9)).tobytes()      # not the thin slivers along the edge
box = Image.new('L', (W, H)); ImageDraw.Draw(box).rectangle((1300, 380, 1560, 644), fill=255)      # the soles lie between the hind legs, with a margin round them
soles = ImageChops.multiply(ImageChops.multiply(Image.frombytes('L', (W, H), K), ImageChops.invert(body)), box).filter(ImageFilter.MaxFilter(21)).tobytes()
other = bytes(1 if (k and not b) or (o and not e) else 0 for k, b, o, e in zip(K, B, soles, edge_b)); N = W * H; src = [-1] * N; q = deque()
for i in range(N):
    if inner[i] or other[i]: src[i] = i; q.append(i)
near = []; dist = bytearray(N)
while q:                                       # the nearest place with a colour of its own
    i = q.popleft(); s = src[i]; x, y = i % W, i // W
    if dist[i] >= FAR: continue
    for j, ok in ((i - 1, x > 0), (i + 1, x < W - 1), (i - W, y > 0), (i + W, y < H - 1)):
        if ok and src[j] < 0: src[j] = s; dist[j] = dist[i] + 1; near.append((j, s)); q.append(j)
near = [(j, s) for j, s in near if not other[s] and not other[j]]
os.makedirs(OUT, exist_ok=True); print(len(P), 'stencils,', len(todo), 'end at the edge,', len(near), 'places filled')
rim = ImageChops.subtract(body, body.filter(ImageFilter.MinFilter(3))); Image.merge('RGB', (edge, skin, rim)).save(os.path.join(OUT, '_look.png'))
for f in P:
    n = os.path.basename(f)
    if f not in todo: continue
    im = Image.open(f).convert('L'); a = bytearray(im.tobytes()); b = bytes(a)
    for j, s in near:
        if b[s] > b[j]: a[j] = b[s]
    Image.frombytes('L', (W, H), bytes(a)).save(os.path.join(OUT, n), optimize=True)
