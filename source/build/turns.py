"""Starshine Legacy's horses had no animation for turning on the spot. They get the steps of Star Stable's first horse (gh3), joint by joint:
the legs point where its legs point, back, neck and head move as much as its own do, and the hooves stay as far over the ground. Run by rigs.py at its end, or alone."""
import array, gzip, json, math, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
import models
from models import mq, unit, mat, quat, mul, inv, move
LIB = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'library')); LENDER = 'gh3'
WHO = {'concorde': 'sl_concorde', 'starshine': 'sl_starshine', 'meteor': 'sl_meteor', 'tincan': 'sl_tincan', 'khaan': 'sl_khaan'}      # set: one horse with that skeleton
LEGS = [('%sUpperArm', '%sShoulder'), ('%sLowerArm', '%sUpperArm'), ('%sHand', '%sLowerArm'), ('%sThumb', '%sHand')], [('%sUpperLeg', '%sUpperLeg'), ('%sLowerLeg', '%sLowerLeg'), ('%sFoot', 'Bip001_%s_HorseLink'), ('%sBigToe', '%sFoot')]      # what their knees and hocks are called with the later horses
BODY = {'Pelvis': 'Bip001_Pelvis', 'Spine1': 'Spine1', 'Spine2': 'Spine2', 'Spine3': 'Spine3', 'Neck': 'Neck', 'Neck1': 'Neck1', 'Neck2': 'Neck1', 'Head': 'Head', 'Tail': 'Tail', 'Tail1': 'Tail1', 'Tail2': 'Tail2', 'Tail3': 'Tail3', 'Tail5': 'Tail4', 'Tail6': 'Tail4', 'TailEnd': 'Tail4'}
STEPS = 20; conj = lambda q: (-q[0], -q[1], -q[2], q[3])


def around(a, b):                              # the turn that takes direction a to direction b
    a, b = ([x / (math.hypot(*v) or 1) for x in v] for v in (a, b)); return unit((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0], 1 + sum(x * y for x, y in zip(a, b))))


def bent(G, a, b, c, y):
    """bends a leg at its two upper joints until the joint over the hoof (c) is at height y"""
    A, B, C = (G[j][12:15] for j in (a, b, c)); T = [C[0], y, C[2]]; u, l = math.dist(A, B), math.dist(B, C); v = [t - x for t, x in zip(T, A)]; r = math.hypot(*v); far = max(abs(u - l) * 1.001, min(r, (u + l) * .9995)); v = [x / r for x in v]; T = [x + e * far for x, e in zip(A, v)]
    w = [x - z for x, z in zip(B, A)]; h = sum(x * e for x, e in zip(w, v)); w = [x - h * e for x, e in zip(w, v)]; n = math.hypot(*w) or 1; at = (u * u - l * l + far * far) / (2 * far); up = math.sqrt(max(0, u * u - at * at)); N = [x + e * at + o / n * up for x, e, o in zip(A, v, w)]
    G[a] = mat(unit(mq(around([x - z for x, z in zip(B, A)], [x - z for x, z in zip(N, A)]), quat(G[a]))), A); G[b] = mat(unit(mq(around([x - z for x, z in zip(C, B)], [x - z for x, z in zip(T, N)]), quat(G[b]))), N); G[c] = mat(quat(G[c]), T); return abs(T[1] - y)


def made(M, D, side):
    """-> length, [(bone, [turns], [places])] at STEPS + 1 moments, in the game's direction"""
    n = {b.name: i for i, b in enumerate(M.bones)}; d = {b.name: i for i, b in enumerate(D.bones)}; own = min((c for c in M.clips() if c.endswith('_idle') and c.count('_') == 1), key=len); clip = '%s_turn%s' % (LENDER, side)
    base = M.pose(own); calm = D.pose(LENDER + '_idle'); P = D.poses(clip, [i / STEPS for i in range(STEPS + 1)]); k = base[n['LUpperLeg']][13] / calm[d['LUpperLeg']][13]; legs = {}
    for L in LEGS:
        for s in 'LR':                         # left and right are the other way round with these
            t = 'RL'[s == 'R']; t = t if base[n[L[0][0] % s]][12] * calm[d[L[0][1] % t]][12] > 0 else s
            for j, (a, b) in enumerate(L): legs[n[a % s]] = d[b % t], (n[L[j + 1][0] % s], d[L[j + 1][1] % t]) if j < 3 else None
    out = []; miss = []
    for F in P:
        G = []
        for i, b in enumerate(M.bones):
            q0 = quat(base[i]); up = base[b.parent] if b.parent >= 0 else None
            if i in legs:
                j, nxt = legs[i]
                if nxt: a, c = nxt; q = mq(around([base[a][12 + x] - base[i][12 + x] for x in range(3)], [F[c][12 + x] - F[j][12 + x] for x in range(3)]), q0)
                else: q = mq(mq(quat(F[j]), conj(quat(calm[j]))), q0)
            elif b.name in BODY and BODY[b.name] in d: j = d[BODY[b.name]]; q = mq(mq(quat(F[j]), conj(quat(calm[j]))), q0)
            else: q = mq(quat(G[b.parent]), mq(conj(quat(up)), q0)) if up else q0
            p = move(move(base[i][12:15], inv(up)), G[b.parent]) if up else [base[i][12 + x] + (F[d['Pelvis']][12 + x] - calm[d['Pelvis']][12 + x]) * k for x in range(3)]
            G.append(mat(unit(q), p))
        for r in (n[L[0][0] % s] for L in LEGS for s in 'LR'):
            a = legs[r][1][0]; b = legs[a][1][0]; c = legs[b][1][0]; j = legs[c][0]; miss.append(bent(G, a, b, c, base[c][13] + (F[j][13] - calm[j][13]) * k))
        out.append(G)
    print('   feet off by at most %.3f' % max(miss))
    return D.length(clip), out


def stored(M, dur, out):
    """as in the library's files: every bone as its parent sees it; the first one the way the horse looks at rest"""
    T = []; blob = bytearray(array.array('f', [dur * i / STEPS for i in range(STEPS + 1)]).tobytes()); m = STEPS + 1
    for i, b in enumerate(M.bones):
        L = [mul(G[i], inv(G[b.parent])) if b.parent >= 0 else G[i] for G in out]; Q = [quat(x) for x in L]
        if b.parent < 0 and M.h['back']: Q = [mq((0, -1, 0, 0), q) for q in Q]; L = [[*x[:12], -x[12], x[13], -x[14], 1] for x in L]
        for a in range(1, m):
            if sum(x * y for x, y in zip(Q[a], Q[a - 1])) < 0: Q[a] = tuple(-x for x in Q[a])
        r = len(blob); blob += b''.join(struct.pack('<4h', *(max(-32767, min(32767, round(x * 32767))) for x in q)) for q in Q); t = len(blob); blob += b''.join(struct.pack('<3f', *x[12:15]) for x in L); T.append([b.old, [m, 0, r], [m, 0, t], 0])
    return T, bytes(blob)


def main():
    P = os.path.join(LIB, 'catalogue.json')
    with open(P, encoding='utf8') as f: cat = json.load(f)
    C = {m['id']: m for m in cat['models']}; D = models.Model(LIB, C[LENDER])
    for s, i in WHO.items():
        f = os.path.join(LIB, 'anims', s + '.anim')
        with gzip.open(f) as g: d = g.read()
        n = struct.unpack_from('<I', d)[0]; H = json.loads(d[4:4 + n]); body = bytearray(d[4 + n:]); new = ['%s_turn%s' % (s, x) for x in ('left', 'right')]
        if new[0] in H: print(s, 'has them already'); continue
        for x, c in zip(('left', 'right'), new): dur, out = made(models.Model(LIB, C[i]), D, x); T, b = stored(models.Model(LIB, C[i]), dur, out); body += bytes(-len(body) % 4); H[c] = [round(dur, 4), len(body), T]; body += b
        h = json.dumps(H, separators=(',', ':')).encode(); h += b' ' * (-len(h) % 4)
        with open(f + '.new', 'wb') as g: g.write(gzip.compress(struct.pack('<I', len(h)) + h + bytes(body), 9, mtime=0))
        os.replace(f + '.new', f)
        for m in cat['models']:
            if any(c.startswith(s + '_') for c in m.get('rig') or []): m['rig'] = sorted(set(m['rig']) | set(new)); print(m['id'], 'turns now')
    with open(P + '.new', 'w', encoding='utf8') as f: json.dump(cat, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(P + '.new', P)


if __name__ == '__main__': main()
