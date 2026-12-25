"""library/bends.json: how the game bends each skeleton in a turn (nine bones, pelvis to head), read from the newest game.
bends.py <game folder>"""
import os, sys, json, re, struct
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, '..', 'app'); LIB = os.path.join(HERE, '..', '..', 'library'); sys.path.insert(0, APP)
import horses
from scene import Scene
G = horses.Game(sys.argv[1]); D = defaultdict(Counter)
for b in G.breeds:
    n = re.fullmatch(r'fo_ghorse(\d+)_keypose', horses.base(b.val(horses.B_MODEL, '') or '').lower())
    if n: D['gh' + n[1]][tuple(None if b.get(h) is None else tuple(round(x, 4) for x in struct.unpack('<3f', b.get(h).d)) for h in horses.B_BEND)] += 1
R = {k: D[k].most_common(1)[0][0] for k in sorted(D, key=lambda k: int(k[2:]))}
for k in 'gh4', 'gh22': R.setdefault(k, R['gh3'])      # no breeds of their own any more; all horses of that age share one set
C = json.load(open(os.path.join(LIB, 'catalogue.json'), encoding='utf8'))['models']; out = {}
for m in C:                                    # the skeleton is the one whose turning animation the model plays; without such an animation it stays straight
    own = re.match(r'gh(?:orse)?(\d+)', m['id']); clip = next((c for c in [*(m.get('rig') or []), *(m.get('lend') or [])] if c.lower().endswith('_turnleft')), '')
    pre = clip.split('_')[0].lower(); q = re.match(r'gh(?:orse)?(\d+)', pre)
    k = 'gh' + own[1] if own and 'gh' + own[1] in R else 'gh' + q[1] if q and 'gh' + q[1] in R else None
    out[m['id']] = R[k] if k else None
    if '-v' in sys.argv: print(m['id'], pre, k)
import models                                  # how the back and neck of the first horses lie, for the games whose program turns it by itself
M = models.Model(LIB, next(m for m in C if m['id'] == 'gh22')); P = M.pose(next(c for c in M.clips() if c.endswith('_idle'))); out['axes'] = {b.name: [round(x, 5) for x in models.quat(g)] for b, g in zip(M.bones, P) if b.name in ('Spine1', *models.Model.TURNS)}
back = lambda q: (-q[0], -q[1], -q[2], q[3]); at = {b.name: i for i, b in enumerate(M.bones)}; out['reins'] = {'head': [round(x, 5) for x in models.quat(P[at['Head']])]}
for k in '12':                                 # and their reins: how each link lies as modelled, and when they stand (the first one in the world, the others on the link before)
    N = [at[n] for n in ('PonyTail' + k, *('PonyTail%s%d' % (k, i) for i in range(1, 5)), 'Bip001_Ponytail%s5' % k, 'Bip001_Ponytail%s6' % k)]
    out['reins'][k] = [[[round(x, 5) for x in models.quat(M.bones[i].g)], [round(x, 5) for x in (models.unit(models.mq(back(models.quat(P[M.bones[i].parent])), models.quat(P[i]))) if j else models.quat(P[i]))]] for j, i in enumerate(N)]
json.dump(out, open(os.path.join(LIB, 'bends.json'), 'w'), separators=(',', ':'))
