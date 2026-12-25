# Bones that the body's file of a horse leaves without a place at rest although reins hang on them: from the skeleton file the game has of the same horse -> library/rests.json {id: {bone: matrix}}
# Run: python rests.py <client folder of 2026>      (then tack.py for the same horses)
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import models
from packs import Packs
LIB = os.path.join(HERE, '..', '..', 'library'); FROM = {'gh84': 'gh84_twh_tennesseewalker_skinmesh.psm', 'gh84_magicalwitchpi': 'gh84_twh_tennesseewalker_skinmesh.psm'}
P = Packs(sys.argv[1]); out = {}
for i, f in FROM.items():
    r = models._bones(P.read(f)); L = r if hasattr(r[0], 'name') else next(x for x in r if isinstance(x, list)); have = {b.old: b.ibm for b in L if max(map(abs, b.ibm[12:15])) > 1e-5}
    h = models.unzip(os.path.join(LIB, 'rigs', i + '.rig'))[0]; out[i] = {b[0]: [round(x, 6) for x in have[b[0]]] for b in h['bones'] if b[1] >= 0 and max(map(abs, b[5][12:15])) < 1e-5 and b[0] in have}; print(i, 'back' if h['back'] else '', sorted(out[i]))
json.dump(out, open(os.path.join(LIB, 'rests.json'), 'w'), separators=(',', ':'))
