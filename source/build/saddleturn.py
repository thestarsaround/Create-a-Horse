# saddleturn.py : after rigs.py. A borrowed clip must begin with the rider's seat as the horse holds it when it stands.
# Khaan's and Nihili's skeletons keep the saddle bone the other way round than their own clips do, so the rider sat backwards while getting on and off.
import os, sys, json, gzip, struct
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, '..', 'app'); sys.path.insert(0, APP)
import models
from models import mq, unit
LIB = os.path.join(HERE, '..', '..', 'library')
inv = lambda q: (-q[0], -q[1], -q[2], q[3])
def spin(q, v): return mq(mq(q, (*v, 0)), inv(q))[:3]

def first(F, clip, bone):                      # turn and place of a bone at the start of a clip, as the file has it
    h, b, o = F; T = next(t for t in h[clip][2] if t[0] == bone); o += h[clip][1]
    return unit(struct.unpack_from('<4h', b, o + T[1][2])), struct.unpack_from('<3f', b, o + T[2][2]) if T[2] else None

def mend(m, bone='SaddleJoint'):
    p = os.path.join(LIB, 'rigs', m['id'] + '.rig'); h, b, o = models.unzip(p); L = h.get('lend') or {}; f = (L.get('fix') or {}).get(bone)
    if not f: return
    M = models.Model(LIB, m); clip = next(c for c in m['lend'] if c.endswith('_mount')); idle = M.idle(); F = lambda c: models.unzip(os.path.join(LIB, 'anims', c.split('_')[0] + '.anim'))
    if idle not in m['rig']: return
    q1, t1 = first(F(idle), idle, bone); q0, t0 = first(F(clip), clip, bone)
    now = unit(mq(mq(f[0], q0), f[1])); c = abs(sum(x * y for x, y in zip(now, q1)))
    if c > .97: return                         # (under 28 degrees: it is how the horse moves)
    f[1] = [round(x, 6) for x in unit(mq(f[1], mq(inv(now), q1)))]
    if t0 and t1: r = M.rest[bone]; d = spin(inv(f[0]), [(t1[j] - r[j]) / L['k'] for j in range(3)]); f[2] = [round(t0[j] - d[j], 6) for j in range(3)]
    write(p, h, b[o:]); print('turned', m['id'], clip)

def write(p, h, tail):
    j = json.dumps(h, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    with open(p, 'wb') as F: F.write(gzip.compress(struct.pack('<I', len(j)) + j + tail, 9, mtime=0))

def stand(m):
    """the borrowed clips of getting on and off begin where the horse stands: it does not slide under the rider"""
    p = os.path.join(LIB, 'rigs', m['id'] + '.rig'); h, b, o = models.unzip(p); L = h.get('lend') or {}; R = L.get('root') or {}; M = models.Model(LIB, m); idle = M.idle()
    if not idle: return
    k = next(i for i, x in enumerate(M.bones) if x.old == L['bone']); at = M.pose(idle)[k]; s = (-1 if h['back'] else 1) / getattr(M, 'grown', 1); done = []
    for c in m['lend']:
        if c.lower().split('_', 1)[-1].replace('_', '') not in ('mount', 'mountright', 'dismount', 'dismountright') or c not in R: continue
        P = M.poses(c, (0, 1)); e = P[1 if 'dismount' not in c.lower() else 0][k]; dx, dz = (at[12] - e[12]) * s, (at[14] - e[14]) * s      # standing: at the end of getting on, at the start of getting off
        if (dx * dx + dz * dz) ** .5 < .02: continue
        v = R[c][1]; R[c][1] = [round(x + (dx, 0, dz)[i % 3], 5) for i, x in enumerate(v)]; done.append((c, round(dx, 2), round(dz, 2)))
    if done: write(p, h, b[o:]); print('moved', m['id'], done)

if __name__ == '__main__':
    for m in json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models']:
        if m.get('lend') and any(c.endswith('_mount') for c in m['lend']) and os.path.exists(os.path.join(LIB, 'rigs', m['id'] + '.rig')): mend(m); stand(m)

    # the Yule Goat's saddle bone sways and stands askew (6 cm to the right, 10 degrees round): the rider sits on the spine instead, in the middle and straight ahead
    f = os.path.join(LIB, 'seats.json'); S = json.load(open(f, encoding='utf8')); s = S['yulegoat']['PlayerPosition']
    if s[0] == 'SaddleJoint':
        from models import mul, mat, inv as back, quat
        M = models.Model(LIB, next(m for m in json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models'] if m['id'] == 'yulegoat')); at = {b.name: i for i, b in enumerate(M.bones)}
        P = M.poses(next(c for c in M.clips() if c.endswith('_idle') and 'norider' not in c), [k / 12 for k in range(12)]); W = [mul(mat(s[2], s[1]), G[at['SaddleJoint']]) for G in P]; X = [G[at['Spine2']] for G in P]
        y, z = (sum(w[k] for w in W) / len(W) for k in (13, 14)); G = min(X, key=lambda g: abs(g[12])); m = mul(mat((0, 0, 0, 1), (0, y, z)), back(G)); S['yulegoat']['PlayerPosition'] = ['Spine2', [round(v, 5) for v in m[12:15]], [round(v, 5) for v in quat(m)]]
        json.dump(S, open(f, 'w', encoding='utf8')); print('yulegoat', s, '->', S['yulegoat']['PlayerPosition'])

    # the moose's own ride file has the rider 2.3 cm to the right of the line of its back: into the middle
    S = json.load(open(f, encoding='utf8')); s = S['moose']['PlayerPosition']
    if s[1] == [-0.00655, -0.18927, 0.01926]:
        from models import mul, mat, inv as back
        M = models.Model(LIB, next(m for m in json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models'] if m['id'] == 'moose')); G = M.pose(M.idle())[next(i for i, b in enumerate(M.bones) if b.name == s[0])]
        w = mul(mat(s[2], s[1]), G); w[12] -= .023 / S['moose']['size']; s[1] = [round(v, 5) for v in mul(w, back(G))[12:15]]
        json.dump(S, open(f, 'w', encoding='utf8'), separators=(',', ':')); print('moose', s)
