# library/specials.json: when the hooves touch the ground in each special animation, as the newest game has it (for the sounds and prints of the hooves), and which special gaits have a sound of their own.
# Run: python specials.py <client folder of the 2026 game>
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app')); sys.dont_write_bytecode = True
import fit
from horses import B_MODEL, Game, base
from scene import Scene

G = Game(sys.argv[1]); beats, loud = {}, {}
for b in G.breeds:
    f = base(b.val(B_MODEL, '') or '') + '.scene'
    if not G.packs.has(f): continue
    for name, L in fit.blocks(Scene(G.packs.read(f)).objs[0]):
        a = name.split('_', 1)[-1].lower()
        if a not in fit.TRICKS and a not in fit.GAITS: continue
        v = {}; E = []
        for r in L:
            if r.h == 0 and r.t == 0x100: v = {}
            elif r.h in fit.BEAT:
                v[r.h] = r.v
                if r.h == fit.BEAT[-1]: E.append([v.get(h, 0) for h in fit.BEAT])
        if E: beats[name.lower()] = E
        if a in fit.GAITS and b.val(fit.B_LOUD): loud[name.lower()] = 1
with open(os.path.join(HERE, '..', '..', 'library', 'specials.json'), 'w') as f: json.dump({'beats': beats, 'loud': sorted(loud)}, f, separators=(',', ':'))
print(len(beats), 'with hoof beats:', {k: len(v) for k, v in beats.items()}, '\nwith a sound of their own:', sorted(loud))
