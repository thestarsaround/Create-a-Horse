# Where the Star Rider's star hangs on every horse -> library/stars.json {id: [place, turn, width], all seen from the bone Head}. The mesh is two stars, one for each side of the head.
# As the game itself has it (its horses up to 62 bring their own place); on all others where the browband ends, as on the game's later horses.   Run: python stars.py "folder of a new game"
import json, math, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app'))
folder = os.path.abspath(sys.argv[1]); import models, fit, horses, place, tack
LIB = os.path.join(HERE, '..', '..', 'library'); HALF = .187


def native(P, g):
    f = next((f for f in ('fo_ghorse%s_keypose%s' % (g[2:], e) for e in ('.scene', '.pxo')) if P.has(f)), None)
    for o in horses.Scene(P.read(f)).objs if f else ():
        if o.name == 'StarRiderStar': return [[round(x, 5) for x in struct.unpack('<%df' % (len(o.get(h).d) // 4), o.get(h).d)] for h in (fit.POS, fit.TURN, fit.SCALE)]


def known(M, B, c):                            # the horses of the older games hold their heads all ways: there from the places in tack.HEADS and tack.BROW
    i = M.m['id']; more = [tack.BROW[x] if i in tack.BROW else () for x in ('gh22', i)]; z, y = tack.bent([*tack.HEADS['gh22'], *more[0]], [*tack.HEADS[i], *more[1]], .02)((1.27, 2.278)); E = []
    for s in (1, -1): E.append(c + s * (max((v[0][0] - c) * s for p in B for v in p.V if math.dist(v[0][1:], (y, z)) < .055) + .022))      # clear of either bridle
    return [(E[0] + E[1]) / 2, y, z], (E[0] - E[1]) / 2


def joint(M, p, c):                            # the bridle, the middle of the head -> the point between both ends of the browband, half the way from one to the other
    S = []
    for k in range(0, len(p.I), 3):
        t = [p.V[n][0] for n in p.I[k:k + 3]]; n = max(1, min(12, int(max(math.dist(t[0], t[1]), math.dist(t[1], t[2]), math.dist(t[0], t[2])) / .012)))
        S += [[(a * x + b * y + (n - a - b) * z) / n for x, y, z in zip(*t)] for a in range(n + 1) for b in range(n + 1 - a)]
    mid = [v for v in S if abs(v[0] - c) < .03]; crown = max(mid, key=lambda v: v[1]); mid = [v for v in mid if v[1] > crown[1] - .2 and v[2] > crown[2] + .05]; f = max(mid, key=lambda v: v[1])
    mid = [v for v in mid if math.dist(v, f) < .05]; y, z = (sum(v[k] for v in mid) / len(mid) for k in (1, 2)); E = []
    for s in (1, -1):
        L = [v for v in S if abs(v[1] - y) < .035 and crown[2] - .04 < v[2] < z]; w = max((v[0] - c) * s for v in L); L = [v for v in L if (v[0] - c) * s > w - .006]
        E.append((c + s * (w + .022), sum(v[1] for v in L) / len(L), sum(v[2] for v in L) / len(L)))
    a, b = E; return [(x + y) / 2 for x, y in zip(a, b)], (a[0] - b[0]) / 2


def main():
    P = place.Place(folder, LIB).game.packs; tack.start(); out = {}; none = []
    for i, m in tack.CAT.items():
        try: T = tack.stored(i)
        except Exception: continue
        p = next((p for p in T if p.name == 'HorseReins'), None); M = tack.horse(m); h = next((b for b in M.bones if b.name in ('Head', 'faceRig_Head')), None)
        if not p or not h: none.append(i); continue
        g = re.match(r'gh\d+(?=_|$)', i); s = g and h.name == 'Head' and native(P, {'gh22': 'gh3'}.get(g[0], g[0]))   # the old Jorvik Warmblood's file has the number 3
        if s: out[i] = s; continue
        try: q, w = known(M, [p for p in T if p.name in ('HorseReins', 'HorseReins2')], tack.Skull(M, tack.HEADS[i]).c) if i in tack.HEADS else joint(M, p, 0)
        except ValueError: none.append(i); continue
        world = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *q, 1]; there = models.mul(world, models.inv(h.g)); k = math.hypot(*there[:3])
        out[i] = [[round(x, 5) for x in there[12:15]], [round(x, 5) for x in models.quat([x / k if n % 4 < 3 and n < 12 else x for n, x in enumerate(there)])], [round(w / HALF, 4), 1.0, 1.0]]
    json.dump(out, open(os.path.join(LIB, 'stars.json'), 'w')); print(len(out), 'without:', none)


if __name__ == '__main__': main()
