# cowfix.py : three points on the inside of the cow's right hind leg hung on the pelvis (with the udder) and pulled the leg out when it jumped: they get the bones of the same spot on its left leg. Run after rigs.py
import gzip, json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
from models import Model, unzip
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'library')
m = next(x for x in json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models'] if x['id'] == 'cow4'); M = Model(LIB, m); f = os.path.join(LIB, 'rigs', 'cow4.rig'); h, b, o = unzip(f); b = bytearray(b); n = len(M.V); N = [x.name for x in M.bones]
for k in range(n):
    p = M.V[k][0]
    if math.dist(p, (.14, .65, -.76)) > .02 or not any(N[i] == 'Bip001_Pelvis' and w > .9 for i, w in M.V[k][3]): continue
    L = min((j for j in range(n) if M.V[j][0][0] < -.05), key=lambda j: math.dist(M.V[j][0], (-p[0], p[1], p[2]))); print(k, p, 'like', L, M.V[L][0], [(N[i], round(w, 2)) for i, w in M.V[L][3]])
    R = min((j for j in range(n) if M.V[j][0][0] > .05 and not any(N[i] == 'Bip001_Pelvis' and w > .5 for i, w in M.V[j][3])), key=lambda j: math.dist(M.V[j][0], p))
    if any(N[i] == 'Bip001_Pelvis' and w > .5 for i, w in M.V[L][3]): print('left is the same: untouched'); continue
    print('   bones of', R, M.V[R][0], [(N[i], round(w, 2)) for i, w in M.V[R][3]])
    for at in (o, o + n * 4): b[at + k * 4:at + k * 4 + 4] = b[at + R * 4:at + R * 4 + 4]
with open(f, 'wb') as g: g.write(gzip.compress(bytes(b), 9, mtime=0))
