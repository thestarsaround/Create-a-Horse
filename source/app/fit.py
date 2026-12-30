# Puts a model of the library into a game: takes the scene of one of that game's own horses (with everything the game hangs on a
# horse: rider's place, footsteps, breath, helpers) and gives it our skeleton, shape and animations. Saddles, bridles and blankets
# of that horse are fitted to the new body.
import copy, json, math, os, re, struct
import models
from scene import CLASS, FILE_ID, NAME, PARENT_ID, Obj, Rec, elf

BONE, SKELETON, ANIM, MESH, NUM, NUM2, POS, TURN, HOOK = 34, 33, 0x05A409F5, 0x0F355D25, 0x06988E84, 0x07EFC2E4, 0x049AC8CE, 0x04B2C82E, 0x030C23F5
SCALE = 0x0687B785
SKIP = re.compile(r'(?i)^(horsebody|horsehair|gh_?hair|gh\d+|gh_eyegloss|horsemane|horsetail|ghorse|body|hair)')
NEAR = {'Bip001_Pelvis': 'Pelvis', 'Spine': 'Bip001_Pelvis', 'Spine1': 'Spine', 'Spine2': 'Spine1', 'Spine3': 'Spine2', 'Spine4': 'Spine3', 'Neck': 'Spine3', 'Neck1': 'Neck', 'Neck2': 'Neck1', 'Neck3': 'Neck2', 'Neck4': 'Neck3', 'Head': 'Neck2',
        'SaddleJoint': 'Spine2', 'Bip001_L_Stirrup': 'SaddleJoint', 'Bip001_R_Stirrup': 'SaddleJoint', 'Tail': 'Bip001_Pelvis', 'Tail1': 'Tail', 'Tail2': 'Tail1', 'Tail3': 'Tail2', 'Bip001_Jaw': 'Head', 'Jaw': 'Head',
        **{s + a: s + b for s in 'LR' for a, b in (('BigToe3', 'BigToe2'), ('BigToe2', 'BigToe1'), ('BigToe1', 'BigToe'), ('BigToe', 'Foot'), ('Foot', 'LowerLeg'), ('LowerLeg', 'UpperLeg'), ('Thumb2', 'Thumb1'), ('Thumb1', 'Thumb'), ('Thumb', 'Hand'),
                                                   ('Hand', 'LowerArm'), ('LowerArm', 'UpperArm'), ('UpperArm', 'Shoulder'))}, 'LShoulder': 'Spine3', 'RShoulder': 'Spine3', 'LUpperLeg': 'Bip001_Pelvis', 'RUpperLeg': 'Bip001_Pelvis'}
BODY = re.compile('(?i)horsebody|ghorse|body')
SAME = {'idle01': 'idle_01', 'run': 'fastgallop', 'pet': 'pat', 'dismount_right': 'dismountright', 'mount_right': 'mountright'}
ELSE = {'keypose': 'idle', 'fastgallop': 'gallop', 'ultrafastgallop': 'fastgallop', 'jump_ultrafastgallop': 'jump_fastgallop', 'jump_fastgallop': 'jump_gallop', 'jump_gallop': 'jump', 'jump_canter': 'jump', 'jump': 'jump_gallop', 'jumpcanter': 'jump_canter',
        'jumpfastgallop': 'jump_fastgallop', 'jumpgallop': 'jump_gallop', 'wavelong': 'wave', 'wave': 'dance', 'dance': 'rearing', 'tolt': 'trot', 'dismountright': 'dismount', 'mountright': 'mount', 'dismount': 'dismountright', 'mount': 'mountright', 'pat': 'idle_01', 'groom': 'idle', 'hoofpick': 'idle',
        'feed': 'idle', 'rearing': 'rearinglong', 'rearinglong': 'rearingpesade', 'rearingpesade': 'rearinglong_02', 'rearinglong_02': 'rearingvictory', 'rearingvictory': 'rearinghowl', 'rearinghowl': 'rearingbucking', 'rearingbucking': 'rearing', 'rearingshort': 'rearing', 'trottrailwalk': 'trot',
        'reverse': 'walk', 'turnleft': 'walk', 'turnright': 'walk', 'stop': 'idle', 'break': 'stop', 'norider_idle': 'idle', 'walk': 'trot', 'canter': 'gallop', 'gallop': 'canter', 'trot': 'canter'}


# the bouncy horse only hops
HOP = {**dict.fromkeys(('walk', 'trot', 'tolt', 'turnleft', 'turnright'), 'bounce'), **dict.fromkeys(('canter', 'gallop', 'fastgallop', 'ultrafastgallop'), 'bouncefast'), 'reverse': 'bouncereverse', 'rearing': 'bouncerearing', 'idle': 'bounceidle', 'stop': 'bounceidle', 'break': 'bounceidle'}
# the same bone under other names
ALSO = {n: L for L in (('Bip001_Pelvis', 'spine_pelvis_C_JNT'), ('Bip001_Jaw', 'Jaw', 'jaw_mandible_C_JNT', 'faceRig_jaw', 'Bip001_LowerJaw')) for n in L}


def there(name, have):
    n = name
    for _ in range(12):
        for a in ALSO.get(n, (n,)):
            if a in have: return a
        n = NEAR.get(n, NEAR.get(ALSO.get(n, ('',))[0]))
        if n is None: return None
    return None


def named(S, M):
    """bones that things of the donor's scene name (straps, reins): the body must have them"""
    bones = {o.name for o in S.objs if o.cls == BONE}
    return sorted({r.text for o in S.objs for r in o.r if r.t == 0x204 and r.d and r.h != NAME and r.text in bones})


# What some breeds can do and others not: a trick (Space while standing) and a gait (Shift from the walk). A breed names its trick and says whether it has the gait; from 2025 on the game only plays the names it knows
TRICKS = {n.lower(): n for n in ('SpecialMove', 'SpecialPiaffe', 'SpecialMoveCourbette', 'SpecialTrickBow', 'SpecialTrickDoublespin', 'SpecialTrickRoar', 'SpecialTrickEnglishBucking', 'SpecialTrickBray', 'SpecialTrickFeather', 'SpecialTrickSpanishWalk', 'SpecialTrickHug', 'SpecialTrickKick', 'SpecialClassicFino',
                                 'SpecialTrickEnglishBow', 'SpecialTrickStandOnBack', 'SpecialTrickSpinLeft', 'SpecialCanterPirouetteLight', 'SpecialTrickGrazing', 'SpecialCanterPirouetteRight', 'SpecialSpin', 'SpecialBow', 'SpecialCanterPirouette', 'RearingSpecial', 'SpecialBucking', 'Rearing_02', 'SpecialTrickSit')}
GAITS = {n.lower(): n for n in ('Tolt', 'ToltBouncy', 'ToltSlowGait', 'BouncyEarsWalk', 'SpecialPleasureGait', 'ToltPassage', 'SpecialGaitTempi', 'SpecialGaitJog', 'SpecialGaitTempiOnes')}
BEAT = 0x0AD0A985, 0x0E73033E, 0x0D2D2665, 0x0D567CA5      # a hoof on the ground: when, how long, which, in what way
B_LOUD, COUNTED, BEATS = 0x0CF6B345, 0x0B65A8C5, 0x091E1A9F


def blocks(o):
    """the animations in a horse's scene: [(name, its records)]"""
    at = [i - 1 for i, r in enumerate(o.r) if r.h == ANIM and '_' in (r.text or '')]; return [(o.r[a + 1].text, o.r[a:b]) for a, b in zip(at, at[1:] + [next((i for i in range(at[-1] + 1, len(o.r)) if o.r[i].t == 0x100 and o.r[i].h not in (0, BEATS, 0x0EC03D09)), len(o.r))] if at else [])]


def special(m, know):
    """what this model does in a game -> {'trick': (name there, clip), 'gait': ...}. know: the names that game plays, None: any"""
    out = {}; own = {c.split('_', 1)[-1].lower(): c for c in m.get('rig') or []}
    for k, names, usual in ('trick', TRICKS, 'SpecialMove'), ('gait', GAITS, 'Tolt'):
        a = next((a for a in names if a in own), None); L = know[k]
        if a and L != (): out[k] = names[a] if L is None or names[a] in L else usual, own[a]
    return out


def teach(o, M, know):
    """the animations only this horse has go into the borrowed scene, those only the other horse had leave it -> {name in the scene: clip}"""
    L = blocks(o); act = lambda n: n.split('_', 1)[1].lower(); have = {act(c) for c in M.clips()}; mine = special(M.m, know); pre = L[0][0].split('_')[0]; out = {}
    names = {n.lower() for n, _ in mine.values()}; count = next(i for i, r in enumerate(o.r) if r is L[0][1][0]) - 1
    with open(os.path.join(M.lib, 'specials.json')) as f: beats = json.load(f)['beats']
    for n, R in L:
        if (act(n) in TRICKS or act(n) in GAITS) and act(n) not in names:
            for r in R: o.drop(r)
            o.r[count].v -= 1
    L = blocks(o)
    for k, (name, clip) in mine.items():
        old = next((n for n, _ in L if act(n) == name.lower()), None)
        if old: out[old] = clip; continue
        R = next((R for want in (('rearing', 'rearinglong', 'rearingpesade') if k == 'trick' else ('tolt', 'trot')) for n, R in L if act(n) == want), None)
        if R is None: continue
        at = next(i for i, r in enumerate(o.r) if r is R[0]) + len(R); first = o.base + at; new = []; full = any(r.h in BEAT for _, q in L for r in q); inside = False
        for r in R:                            # the same settings as the rearing or the trot, but the hooves of this animation
            if r.h == BEATS: inside = True; new.append(Rec(r.h, first, 0x100)); g = first + len(new) - 1; E = beats.get(clip) if full else None; new += [Rec(COUNTED, len(E), 0x0A02)] if E else []; new += [x for e in E or () for x in (Rec(0, g, 0x100), Rec(BEAT[0], e[0], 0x0A03), Rec(BEAT[1], e[1], 0x0A03), Rec(BEAT[2], e[2], 0x0A02), Rec(BEAT[3], e[3], 0x0A04))]; continue
            if inside and r.h in (COUNTED, 0, *BEAT): continue
            c = r.copy(); new.append(c)
            if r.t == 0x100 and r.h: c.v = first
            elif r.h == ANIM: c.d, c.v = ('%s_%s' % (pre, name)).encode() + b'\0', None
        for i, r in enumerate(new): o.insert(at + i, r)
        o.r[count].v += 1; out['%s_%s' % (pre, name)] = clip; L = blocks(o)
    return out


def animations(M, tag, wanted):
    """{name in the donor's scene: (name for ours, clip)}"""
    act = lambda c: SAME.get(c.split('_', 1)[1].lower(), c.split('_', 1)[1].lower()); have = {}
    for c in M.clips(): have[act(c)] = c
    calm = have.get('idle') or have.get('bounceidle') or next((c for a, c in have.items() if 'idle' in a), None) or next(iter(have.values())); out = {}
    for w in wanted:
        pre, _, a = w.partition('_'); k = SAME.get(a.lower(), a.lower()); seen = set()
        if 'bounceidle' in have and k in HOP: k = HOP[k]
        while k not in have and k in ELSE and k not in seen: seen.add(k); k = ELSE[k]
        if k not in have and re.match(r'(norider_)?idle_\d', k): k = 'idle'
        if k == 'break' and getattr(M, 'halts', False) and k in have and 'stop' in have and M.travels(have[k]) > .6: k = 'stop'      # newer breeds trot on for two seconds; older games stop at once, and their own horses with them
        c = have.get(k, calm); out[w] = '%s_%s' % (tag, re.sub('(?i)mount_right$', lambda x: x[0].replace('_', ''), a)), c      # the oldest donor calls it Dismount_Right: the games ask for DismountRight, and its riders got off without the horse's own animation
    return out


PARTS, COUNT, P_MATERIAL, P_NUMBER, P_SHOWN, P_NAME = 0x0A5D7CEF, 0x0B65A8C5, 0x07658775, 0x0AB04943, 0x0B0C7785, 0x0E8235C8


def shown(o, parts, on):
    """the scene keeps a list, one entry for each part of the mesh in its order: which are to be seen before the horse is dressed"""
    i = next((k for k, x in enumerate(o.r) if x.h == PARTS), None)
    if i is None: return
    old = any(x.h == P_NUMBER for x in o.r[i:i + 8]); t = next((x.t for x in o.r[i:] if x.h == P_SHOWN), 0x0A01 if old else 0x0A0E); i += 2; group = o.r[i].v
    while o.r[i].h in (0, P_MATERIAL, P_NUMBER, P_SHOWN, P_NAME): o.drop(o.r[i])
    L = []
    for n in parts:
        L.append(Rec(0, None, 0x100))
        if old: L += [Rec(P_MATERIAL, 0, 0x0A04), Rec(P_NUMBER, 0, 0x0A02), Rec(P_SHOWN, int(n in on), t)]
        else: L += [Rec(P_SHOWN, 1, t)] * (n in on) + [Rec(P_NAME, elf(n.lower()), 0x0A02)]
    for k, x in enumerate(L): o.insert(i + k, x)
    for x in L:
        if x.t == 0x100: x.v = group
    o.r[i - 1].v = len(parts)


def heads(S, M, lib, donor):
    """star, decoration, hearts and breath of the borrowed scene, put on this horse's head as they lie on the donor's; the star where the game has it on this very horse, or else where its browband ends"""
    with open(os.path.join(lib, 'heads.json')) as f: H = json.load(f)
    a, b = H.get('gh22' if donor == 'gh3' else donor), H.get(M.m['id']); at = {x.name: x for x in M.bones}; n = next((x for x in ('Head', 'faceRig_Head') if x in at), None); O = S.objs
    k = next((i for i, o in enumerate(O) if o.cls == BONE and o.name == n), None)
    with open(os.path.join(lib, 'stars.json')) as f: own = json.load(f); own = own.get(M.m['id']) or own.get(M.m['id'].split('_')[0])
    for o in O:
        if own and k is not None and o.name == 'StarRiderStar' and o.get(POS):
            o.parent = k; big = getattr(M, 'grown', 1)      # older games get some horses bigger instead of a size in their scene
            for h, v in zip((POS, TURN, SCALE), ([x * big for x in own[0]], own[1], [own[2][0] * big, *own[2][1:]])):
                if o.get(h): o.put(h, struct.pack('<%df' % len(v), *v))
    if not a or not b or not n: return
    def frame(h):                              # where the head is, and its axes: across, up from the face, along the face; as long as from there to the eyes
        l = math.sqrt(h[2][1] ** 2 + h[2][2] ** 2); y, z = h[2][1] / l, h[2][2] / l; return [l, 0, 0, 0, 0, z * l, -y * l, 0, 0, y * l, z * l, 0, *h[-1 if len(h) > 3 else 0], 1]
    A, B = frame(a), frame(b); go = models.mul(models.inv(A), B); w = models.mat(a[1], a[0]); g = at[n].g; there_ = models.mul(models.mul(w, go), models.inv(g))
    j = next((i for i, o in enumerate(O) if o.cls == BONE and o.name == there('Head', at)), k)      # some call the head otherwise: the scene hung these things on the neck
    if k is None or j == k and max(abs(x - y) for x, y in zip(there_[:12], (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0))) < .3: return      # the very same kind of head
    turned = models.quat([x / B[0] * A[0] if i % 4 < 3 and i < 12 else x for i, x in enumerate(there_)])
    for o in O:
        if o.parent != j or o.cls in (BONE, SKELETON) or o.name in (M.seat or {}) or not o.get(POS) or own and o.name == 'StarRiderStar': continue
        if j != k: o.parent = k
        p = models.move(struct.unpack('<3f', o.get(POS).d[:12]), there_)
        o.put(POS, struct.pack('<3f', *p))
        if o.get(TURN): o.put(TURN, struct.pack('<4f', *models.unit(models.mq(turned, struct.unpack('<4f', o.get(TURN).d[:16])))))


def scene(S, M, name, tag, same=False, know={'trick': (), 'gait': ()}):
    """S: the donor's Scene, changed in place; same: it is the very horse; know: see special. -> {animation: clip} that it needs"""
    O = S.objs; root = O[0]; pet = set()
    for i, o in enumerate(O):
        if i and (o.cls == SKELETON or o.parent in pet): pet.add(i)
    taught = teach(root, M, know)
    use = animations(M, tag, list(dict.fromkeys(r.text for r in root.r if r.h == ANIM and '_' in r.text)))
    use.update({n: ('%s_%s' % (tag, n.split('_', 1)[1]), c) for n, c in taught.items()})
    for r in root.r:
        if r.h == ANIM and r.text in use: r.d, r.v = use[r.text][0].encode() + b'\0', None
        elif r.h == HOOK and r.d and re.match(r'\w+_\w+(Start|End|Stop)$', r.text): r.d, r.v = (tag + '_' + r.text.split('_', 1)[1]).encode() + b'\0', None
    names = [p.name for p in M.parts]; shown(root, names, {'HorseBody', next((n for n in names if 'hair' in n.lower()), '')})
    root.put(MESH, name); num = dict(zip((b.name for b in M.bones), M.numbers())); at = {b.name: b for b in M.bones}; skel = [i for i, o in enumerate(O) if o.cls == BONE and i not in pet]
    every = len(skel) > 40; pattern = O[skel[0]].copy()     # some games have an object for every bone
    flat = all(O[i].parent <= 0 for i in skel)     # and the newer ones hang each of them right on the horse: one under the other, the rider would be moved and turned twice
    def dress(o, b):
        o.put(NAME, b.name)
        for h in NUM, NUM2:
            if o.get(h): o.put(h, num[b.name])
        if o.get(NUM2) is None and o.get(NUM) is None: o.put(NUM, num[b.name], after=NAME)
        if o.get(POS): o.put(POS, struct.pack('<3f', *b.t))
        if o.get(TURN): o.put(TURN, struct.pack('<4f', *b.q))
    new, place, mine = [], {}, {}                     # new list, old number -> new number, bone name -> new number
    def put(o, parent): new.append((o, parent)); return len(new) - 1
    place[0] = put(root, -1)
    if every:
        first = {O[i].name: O[i] for i in reversed(skel)}; idx = {}
        for i, b in enumerate(M.bones):
            if b.parent < 0: idx[i] = 0; mine[b.name] = 0; continue
            o = first.get(b.name) or pattern; o = o.copy(); dress(o, b); o.fresh = b.name not in first; idx[i] = mine[b.name] = put(o, 0 if flat else idx[b.parent])
    dead = set()
    for i, o in enumerate(O):
        if not i: continue
        if o.parent in dead or o.name == 'RigMirror': dead.add(i); continue      # RigMirror: today's horses wear tack of its own beside them, which follows their bones. Ours carry theirs, and would wear both: one pair of reins hung to the ground
        if i in skel:
            n = there(o.name, at)
            if every: place[i] = mine.get(n, 0) if n else 0; continue
            kids = any(O[j].parent == i for j in range(i + 1, len(O)))
            if not n or not kids and n != o.name: dead.add(i); continue
            if n in mine: place[i] = mine[n]; continue
            dress(o, at[n]); place[i] = mine[n] = put(o, place.get(o.parent, 0) if at[n].parent >= 0 and not flat else 0)
        else: place[i] = put(o, place[o.parent] if o.parent >= 0 else -1)
    if M.seat:                                 # always, as older games had other bones for the same horse: the rider sits where this very horse has its place in the games, not where the donor had it
        gone = {k for k, (o, p) in enumerate(new) if o.name in ('LfootPos', 'RfootPos') and o.name not in M.seat and 'PlayerPosition' in M.seat}      # the bear and the like have no places for the feet
        for n in dict.fromkeys(M.seat[o.name][0] for o, p in new if o.name in M.seat and p >= 0 and new[p][0].cls in (BONE, SKELETON)):
            if n in mine or n not in at: continue          # newer games have only some bones as objects: the one the rider sits on comes along
            o = pattern.copy(); dress(o, at[n]); o.fresh = True; r = next((k for k, (x, _) in enumerate(new) if x.cls == BONE and k not in gone), 0); up = 0 if flat or r == 0 else r
            new.insert(r + 1, (o, up)); new[:] = [(x, p + (p > r) if k != r + 1 else p) for k, (x, p) in enumerate(new)]; mine.update({k: v + (v > r) for k, v in mine.items()}); mine[n] = r + 1; gone = {k + (k > r) for k in gone}
        if gone: to = {}; keep = [k for k in range(len(new)) if k not in gone]; to = {k: i for i, k in enumerate(keep)}; new[:] = [(new[k][0], to.get(new[k][1], -1)) for k in keep]; mine = {n: to[v] for n, v in mine.items() if v in to}
        for k, (o, p) in enumerate(new):
            if o.name not in M.seat or not o.get(POS) and not o.get(SCALE) or p < 0 or new[p][0].cls not in (BONE, SKELETON): continue
            n, t, q = M.seat[o.name]
            if mine.get(n, k) < k: p = mine[n]; new[k] = o, p
            if new[p][0].name != n: continue
            for h, v in (POS, t), (TURN, q):          # the games leave out what is zero or not turned
                like = o.get(h) or next((x.get(h) for x, _ in new if x.get(h)), None)
                if not like: continue
                if not o.get(h):
                    i = next(i for i, r in enumerate(o.r) if r.h == (SCALE if o.get(SCALE) else POS)) + (h == TURN); o.insert(i, like.copy() if hasattr(like, 'copy') else copy.copy(like))
                o.put(h, struct.pack('<%df' % len(v), *v))
    if getattr(M, 'size', 1) != 1 and not same:
        root.put(SCALE, struct.pack('<3f', *[M.size] * 3))
        for o, p in new:
            if o.name == 'PlayerPosition' and o.get(SCALE): o.put(SCALE, struct.pack('<3f', *[1 / M.size] * 3))      # but not the rider
    if hasattr(M, 'grown'):                    # big already by itself
        for o in [root, *(o for o, _ in new if o.name == 'PlayerPosition')]:
            if o.get(SCALE): o.put(SCALE, struct.pack('<3f', 1, 1, 1))
    S.objs = []; end = len(S.head) if S.kind != 5 else 0; used = {o.val(FILE_ID) for o, _ in new}
    for k, (o, p) in enumerate(new):                  # as Scene.add, but the game's own objects keep their numbers
        f = o.get(FILE_ID)
        if f is not None and getattr(o, 'fresh', False):
            v = (0x01234567 + k * 7919) & 0x0FFFFFFF
            while v in used: v += 1
            used.add(v); f.v = v
        if S.kind != 1:
            if p >= 0: o.put(PARENT_ID, S.objs[p].val(FILE_ID), after=CLASS)
            elif o.get(PARENT_ID): o.drop(o.get(PARENT_ID))
        if S.kind != 5:
            o.r[0].v = S.top
            for r in o.r[1:]:
                if r.t == 0x100 and o.base <= r.v < o.base + len(o.r): r.v += end - o.base
            o.base = end; end += len(o.r)
        o.parent = p; S.objs.append(o)
    return {n: c for n, c in use.values()}


# ---- gear
class Cloud:
    def __init__(s, P, size=.09):
        s.P, s.z, s.g = P, size, {}
        for i, p in enumerate(P): s.g.setdefault(tuple(math.floor(c / size) for c in p[0]), []).append(i)

    def near(s, p, n, k):                      # the k nearest points that look about the same way
        o = tuple(math.floor(c / s.z) for c in p)
        for r in range(1, 7):
            L = []
            for a in range(-r, r + 1):
                for b in range(-r, r + 1):
                    for c in range(-r, r + 1):
                        for i in s.g.get((o[0] + a, o[1] + b, o[2] + c), ()):
                            q = s.P[i]
                            if n is None or q[1][0] * n[0] + q[1][1] * n[1] + q[1][2] * n[2] > .2: L.append((math.dist(p, q[0]), i))
            if len(L) >= k: return sorted(L)[:k]
        return sorted(L)[:k]


LEGS = [[s + n for n in L] for s in 'LR' for L in (('UpperArm', 'LowerArm', 'Hand', 'Thumb', 'Thumb1'), ('UpperLeg', 'LowerLeg', 'Foot', 'BigToe', 'BigToe1', 'BigToe2', 'BigToe3'))]
NO_TACK = {'stag', 'moose', 'genbear', 'cow4', 'yulegoat', 'bouncy'}      # these are never given saddles or bridles


class Legs:
    """legs with joints in other places: what is at a height of one horse's leg goes to the same height of the other's"""
    def __init__(s, D, A):                     # places of the bones, by name
        s.k = {}; top = lambda X: next((X[n][1] for n in ('Bip001_Pelvis', 'spine_pelvis_C_JNT', 'Spine1', 'Spine2') if n in X), 1) or 1; s.r = top(A) / top(D); s.D, s.A = D, A
        for L in LEGS:
            a, b = [n for n in L if n in A], [n for n in L if n in D]; line = lambda X, N: sorted((X[n] for n in N if X[n][1] < .75 * top(X)), key=lambda p: p[1])
            if len(a) > 1 and len(b) > 1 and line(A, a) and line(D, b):
                for n in b: s.k[n] = line(D, b), line(A, a), min(a, key=lambda m: abs(A[m][1] - D[n][1] * s.r))

    def __call__(s, n, p):
        F, T, _ = s.k[n]; y = p[1] * s.r
        def on(L, y):
            if y <= L[0][1]: return L[0]
            for a, b in zip(L, L[1:]):
                if y <= b[1]: f = (y - a[1]) / (b[1] - a[1] or 1); return [u + (v - u) * f for u, v in zip(a, b)]
            return L[-1]
        a, b = on(F, p[1]), on(T, y); return [p[0] - a[0] + b[0], y, p[2] - a[2] + b[2]]


def around(a, b):                              # the turn that takes direction a to direction b
    a, b = models.unit(a), models.unit(b); q = models.unit((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0], 1.000001 + sum(x * y for x, y in zip(a, b)))); c = (-q[0], -q[1], -q[2], q[3])
    return lambda v: models.mq(models.mq(q, (*v, 0)), c)[:3]


def gear(M, donor, same):
    """M: our model (with its body as first part). donor: (bones, parts) of the game's horse, its body included.
    same: the same kind of horse, nothing to fit"""
    B, P = donor; num = {b.name: i for i, b in enumerate(M.bones)}; A = {b.name: b.g[12:15] for b in M.bones}; D = {b.name: b.g[12:15] for b in B}; body0 = [v for p in P if BODY.match(p.name) for v in p.V]; to = {}
    ahead = lambda X, g: 1 if X.get(there('Head', X), g)[2] > X.get(there('Tail', X), g)[2] else -1
    f = ahead(A, (0, 0, 0)) * ahead(D, (0, 0, 0)); D = {n: (p[0] * f, p[1], p[2] * f) for n, p in D.items()}; side = lambda v: ((v[0] * f, v[1], v[2] * f))      # both look the same way
    def middle(V, n, names, at): P_ = [v[0] for v in V if v[3] and names[max(v[3], key=lambda t: t[1])[0]] == n]; return [sum(p[c] for p in P_) / len(P_) - at[c] for c in range(3)] if P_ else None
    tilt = (1, 0); head = there('Head', A); size = 1.0       # how the head is held, and how big it is
    if head and 'Head' in D:
        a = middle(M.parts[0].V, head, [b.name for b in M.bones], A[head]); b = middle([(side(v[0]), 0, 0, v[3]) for v in body0], 'Head', [b.name for b in B], D['Head'])
        if a and b: la, lb = math.hypot(a[1], a[2]), math.hypot(b[1], b[2]); w = math.atan2(a[1], a[2]) - math.atan2(b[1], b[2]); tilt = math.cos(w), math.sin(w); size = max(.6, min(1.6, la / lb))
    far = there('Spine2', D) or B[0].name; near = there('Spine2', A) or M.bones[0].name; legs = Legs(D, A); trunk = {'SaddleJoint', 'Bip001_L_Stirrup', 'Bip001_R_Stirrup'}
    for i, b in enumerate(B):
        j = i; n = None
        while j >= 0 and n is None: n = there(B[j].name, num); j = B[j].parent if n is None else j
        n = n or M.bones[0].name; o = B[max(j, 0)].name; up = j; inhead = False
        while up >= 0 and not inhead: inhead = B[up].name == 'Head'; up = B[up].parent
        if inhead and head: to[i] = num[n], 'Head', head, True
        elif o in legs.k: to[i] = num[legs.k[o][2]], o, None, False
        else: q = 'Spine2' if o in trunk and 'Spine2' in D else o; to[i] = num[n], q, there(q, A) or n, False
    def moved(v):
        p, q = [0, 0, 0], [0, 0, 0]; w = {}; x0, n0 = side(v[0]), side(v[1])
        for b, x in v[3]:
            n, o, m, h = to[b]; w[n] = w.get(n, 0) + x; c = n0
            if m is None:
                a = legs(o, x0)
                for k in range(3): p[k] += a[k] * x; q[k] += c[k] * x
                continue
            a = [x0[c_] - D[o][c_] for c_ in range(3)]
            if h:
                a = [a[0] * size, (a[1] * tilt[0] + a[2] * tilt[1]) * size, (a[2] * tilt[0] - a[1] * tilt[1]) * size]; c = (c[0], c[1] * tilt[0] + c[2] * tilt[1], c[2] * tilt[0] - c[1] * tilt[1])
            for k in range(3): p[k] += (a[k] + A[m][k]) * x; q[k] += c[k] * x
        l = math.sqrt(sum(x * x for x in q)) or 1; return tuple(p), tuple(x / l for x in q), v[2], list(w.items())
    # the reins hang on a row of bones of their own, which the animations take to the rider's hands; animals without them get the reins laid back to the saddle
    rope = re.compile('(?i)(bip001_)?ponytail'); rein = {i for i, b in enumerate(B) if rope.match(b.name)}; row = {}; plain = moved
    for i in rein:
        kid = next((j for j in rein if B[j].parent == i), None); a, b = (B[i].name, B[kid].name) if kid is not None else (B[B[i].parent].name, B[i].name)
        if a in D and b in D and a in A and b in A: row[i] = B[i].name, around([D[b][c] - D[a][c] for c in range(3)], [A[b][c] - A[a][c] for c in range(3)])
    bits = {k: next((B[i].name for i in rein if B[i].name.lower() == 'ponytail%d' % k), None) for k in (1, 2)}; low = min((D[B[i].name][1] for i in rein), default=0)
    def moved(v):
        w = sum(x for b, x in v[3] if b in rein)
        if w < .5: return plain((v[0], v[1], v[2], [(b, x / (1 - w)) for b, x in v[3] if b not in rein] if w < .99 else v[3]))
        x0 = side(v[0]); n0 = side(v[1]); L = [(b, x / w) for b, x in v[3] if b in rein]
        if all(b in row for b, _ in L):
            p = [0, 0, 0]; q = [0, 0, 0]
            for b, x in L:
                n, R = row[b]; a = R([x0[c] - D[n][c] for c in range(3)]); c_ = R(n0)
                for c in range(3): p[c] += (a[c] + A[n][c]) * x; q[c] += c_[c] * x
            return tuple(p), tuple(q), v[2], [(num[row[b][0]], x) for b, x in L]
        k = 1 if x0[0] > 0 else 2; o = D.get(bits[k]) or D['Head']; t = max(0, min(1, (o[1] - x0[1]) / max(.1, o[1] - low))); a = plain((side(o), v[1], v[2], [(next(i for i, b in enumerate(B) if b.name == 'Head'), 1)]))[0] if 'Head' in D else (0, 0, 0)
        e = (.16 * (1 if k == 1 else -1), A[near][1] + .22 * abs(A[near][1]), A[near][2] + .12); p = [a[c] + (e[c] - a[c]) * t for c in range(3)]; p[1] -= .5 * t * (1 - t); f_ = there('Neck', num) or near; h = num[head or near]
        return tuple(p[c] + (x0[c] - o[c]) * (1 if c == 0 else 0) for c in range(3)), n0, v[2], [(h, max(0, 1 - 2 * t)), (num[f_], 1 - abs(1 - 2 * t)), (num[near], max(0, 2 * t - 1))]
    if same:                                   # the same skeleton: exactly as it was
        T = {i: models.mul(b.ibm, M.bones[to[i][0]].g) for i, b in enumerate(B)}
        def moved(v):
            p, q, w = [0, 0, 0], [0, 0, 0], {}
            for b, x in v[3]:
                a, c = models.move(v[0], T[b]), models.turn(v[1], T[b]); w[to[b][0]] = w.get(to[b][0], 0) + x
                for k in range(3): p[k] += a[k] * x; q[k] += c[k] * x
            l = math.sqrt(sum(x * x for x in q)) or 1; return tuple(p), tuple(x / l for x in q), v[2], list(w.items())
    body = [moved(v) for v in body0]; mine = Cloud(M.parts[0].V); theirs = Cloud(body) if body and not same else None; out = []; S = {}; W = {}; G = 40
    key = lambda p: tuple(round(c * G) for c in p)
    def gap(k):                                # how far our body lies from the donor's just there
        p = [c / G for c in k]; d = [0, 0, 0]; t = 0
        for e, i in theirs.near(p, None, 6):
            if i not in S:
                q = body[i]; H = mine.near(q[0], q[1], 3); z = sum(1 / (x + .01) for x, _ in H); S[i] = [sum((mine.P[j][0][c] - q[0][c]) / (x + .01) for x, j in H) / z for c in range(3)] if H else [0, 0, 0]
            w = 1 / (e + .02); t += w
            for c in range(3): d[c] += S[i][c] * w
        return [x / t for x in d] if t else [0, 0, 0]
    for p in P:
        if SKIP.match(p.name): continue
        V = [moved(v) for v in p.V]
        if theirs:
            K = {key(v[0]) for v in V}
            for k in K:
                if k not in W: W[k] = gap(k)
            free = [any(b in rein for b, _ in v[3]) for v in p.V]; stiff = 'saddle' in p.name.lower(); L = list(K); even = Cloud([(tuple(c / G for c in k), None) for k in L], .08); E = {}
            for k in L: n = even.near([c / G for c in k], None, 60 if stiff else 16); E[k] = [sum(W[L[i]][c] for _, i in n) / len(n) for c in range(3)]
            R = []
            for v, loose in zip(V, free):
                if loose: R.append(v); continue
                q = tuple(a + b for a, b in zip(v[0], E[key(v[0])])); n = mine.near(q, None, 1)
                if n:                          # and never inside the body
                    b = mine.P[n[0][1]]; h = sum((q[c] - b[0][c]) * b[1][c] for c in range(3)); least = .012 if stiff else .006
                    if h < least: q = tuple(q[c] + b[1][c] * (least - h) for c in range(3))
                R.append((q, *v[1:]))
            V = R
        out.append(models.Part(p.name, V, p.I))
    return out


def topline(body, z):                          # how high the back is at this place
    return max((v[0][1] for v in body.V if abs(v[0][0]) < .08 and abs(v[0][2] - z) < .12), default=None)


def resting(M):
    """how the horse holds each part of its head when it just stands there: {bone: matrix that takes the part, as modelled, to its place on the head}"""
    n = next((i for i, b in enumerate(M.bones) if b.name == 'Head'), None); L = [c for c in M.clips() if re.search('(?i)_idle(_?01)?$', c)]
    if n is None or not L: return {}
    G = M.pose(min(L, key=len)); back = models.mul(models.inv(G[n]), M.bones[n].g); out = {}
    for i, b in enumerate(M.bones):
        j = b.parent
        while j >= 0 and j != n: j = M.bones[j].parent
        if j == n: out[i] = models.mul(models.mul(b.ibm, G[i]), back)
    return out


def onto(M, X):
    """the parts of another horse X, moved to the skeleton of M: its back comes under the saddle of M, its head into the bridle, its feet on
    the ground, with X's own shape. M's animations move it, so mouth and eyes are taken as X itself holds them when it rests"""
    num = {b.name: i for i, b in enumerate(M.bones)}; to = {}; A = {b.name: b.g[12:15] for b in M.bones}; D = {b.name: b.g[12:15] for b in X.bones}; legs = Legs(D, A)
    a, d = (next((S[n] for n in ('SaddleJoint', 'Spine2', 'Spine1') if n in S), (0, 1.5, 0)) for S in (A, D)); ya, yd = topline(M.parts[0], a[2]), topline(X.parts[0], d[2])
    T = [0, ya - yd if ya and yd else a[1] - d[1], a[2] - d[2]]; high = D.get('Spine2', d)[1]; legs.r = (high + T[1]) / high
    neck = [n for n in ('Neck', 'Neck1', 'Neck2', 'Neck3', 'Neck4') if n in D]; ah, dh = (S.get(there('Head', S)) for S in (A, D)); H = [ah[c] - dh[c] for c in range(3)] if ah and dh else T
    go = {n: [T[c] + (H[c] - T[c]) * (k + 1) / (len(neck) + 1) for c in range(3)] for k, n in enumerate(neck)}; go['Head'] = H; rest, hold = resting(X), resting(M)
    for i, b in enumerate(X.bones):
        j = i; n = None
        while j >= 0 and n is None: n = there(X.bones[j].name, num); j = X.bones[j].parent if n is None else j
        o = X.bones[max(j, 0)].name; n = n or M.bones[0].name; up = i
        while up >= 0 and X.bones[up].name not in go: up = X.bones[up].parent
        if o in legs.k: to[i] = num[legs.k[o][2]], o, None, None
        else: k = num[n]; R = rest.get(i); R = R and (models.mul(R, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *H, 1])); to[i] = k, o, go[X.bones[up].name] if up >= 0 else T, models.mul(R, models.inv(hold[k])) if R and k in hold else R
    out = []
    for p in X.parts:
        V = []
        for a, n, t, w in p.V:
            q = [0, 0, 0]; u = [0, 0, 0]; z = {}
            for b, x in w:
                k, o, m, R = to[b]; z[k] = z.get(k, 0) + x; e, f = (models.move(a, R), models.turn(n, R)) if R else (legs(o, a) if m is None else [a[c] + m[c] for c in range(3)], n)
                for c in range(3): q[c] += e[c] * x; u[c] += f[c] * x
            V.append((tuple(q), models_unit3(u), t, list(z.items())))
        out.append(models.Part(p.name, V, p.I))
    return out


def clear(parts, body, pads=.009, saddles=.017, bridles=0):
    """lifts blankets, and then saddles, off the body wherever they sink into it (also between their corner points)"""
    P = [(v[0], v[1]) for v in body.V]
    for i in range(0, len(body.I), 3):         # points on the faces too, so that a coarse body counts as smooth
        a, b, c = (body.V[k] for k in body.I[i:i + 3])
        for w in ((1 / 3, 1 / 3, 1 / 3), (.5, .5, 0), (0, .5, .5), (.5, 0, .5)): P.append((tuple(a[0][k] * w[0] + b[0][k] * w[1] + c[0][k] * w[2] for k in range(3)), models_unit3([a[1][k] * w[0] + b[1][k] * w[1] + c[1][k] * w[2] for k in range(3)])))
    C = Cloud(P, .03); known = {}
    def lack(q, least):                        # how much is missing here, and which way is out
        q = tuple(q); n = known.get(q)
        if n is None: n = known[q] = C.near(q, None, 4)       # what did not move needs no second look
        if not n or n[0][0] > .15: return 0, (0, 0, 0)
        t = sum(1 / (d + .004) for d, _ in n); h = sum(sum((q[k] - P[i][0][k]) * P[i][1][k] for k in range(3)) / (d + .004) for d, i in n) / t
        return max(0, least - h), models_unit3([sum(P[i][1][k] / (d + .004) for d, i in n) for k in range(3)])
    for p in parts:
        low = p.name.lower(); least = pads if 'blanket' in low else saddles if 'saddle' in low and 'bag' not in low else bridles if 'rein' in low else 0
        if not least: continue
        for turn in range(5):
            Q = [v[0] for v in p.V]; need = {}
            def ask(q, L):
                d, n = lack(q, least)
                if d > .0005:
                    for k in L:
                        if d > need.get(k, (0,))[0]: need[k] = d, n
            for k, q in enumerate(Q): ask(q, (k,))
            for i in range(0, len(p.I), 3):
                T = p.I[i:i + 3]; ask([sum(Q[k][c] for k in T) / 3 for c in range(3)], T)
                for a, b in ((0, 1), (1, 2), (2, 0)): ask([(Q[T[a]][c] + Q[T[b]][c]) / 2 for c in range(3)], (T[a], T[b]))
            if not need: break
            R = .07; N = Cloud([(Q[k], None) for k in need], R); K = list(need); V = []       # what lies close by moves along, so that nothing gets creased or thin
            for v in p.V:
                o = tuple(math.floor(c / R) for c in v[0]); best = 0; dr = [0, 0, 0]
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        for c in (-1, 0, 1):
                            for i in N.g.get((o[0] + a, o[1] + b, o[2] + c), ()):
                                f = 1 - math.dist(v[0], N.P[i][0]) / R
                                if f > 0:
                                    d, n = need[K[i]]; best = max(best, d * min(1, f * 1.6))
                                    for k in range(3): dr[k] += n[k] * f * d
                n = models_unit3(dr) if best else (0, 0, 0); V.append((tuple(v[0][k] + n[k] * best for k in range(3)), *v[1:]))
            p.V = V
    return parts


def models_unit3(v): l = math.sqrt(sum(x * x for x in v)) or 1; return tuple(x / l for x in v)
