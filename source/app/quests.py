# Horses that are only for sale after a quest, the way the game does it with its Welsh Ponies and Fjords (2014 to 2023): the horse waits far
# below the ground, and the quest lifts it up. A finished quest says so again at every login, so the horse is there from then on.
# From 2025 on the game's scripts are compiled and no horse of its own waits for a quest any more.
import re, struct
import old, texts
from scene import CLASS, NAME, Rec, Scene

QUEST, DONE = 123, 'OnQuestStateCompleted'
GIVER, AGAIN = 0x0736B062, 0x099B90E4          # who gives it; whether it comes back every day, week or month
WHEN, SCRIPT, COUNT, HANDLERS, HAS = 0x030C23F5, 0x0B030B95, 0x0B65A8C5, 0x0B1F1493, 0x01FFCB44
SAME = {'E01_Quest_L01_C2105_013': 'Welsh Pony', 'E01_Quest_L08_C305_008': 'Fjord Horse'}      # what the game's own horses wait for
AWAY = -4000.0
U = struct.unpack_from


def works(G): return hasattr(G, 'raw') or not G.newest


# ---- the games until 2017: a quest is its flags, then what it does when something happens, then the rest
def handlers(b):
    """-> where their number stands, where they end, [(event, script, where the script begins, its end, how it is hidden)]"""
    for q in 12, 16, 24, 28:
        n = U('<I', b, q)[0]; i = q + 4; L = []
        if not 0 < n < 40: continue
        for _ in range(n):
            i += 4; two = []
            for _ in 0, 1:
                if i + 4 > len(b): break
                z, o, k = U('<HBB', b, i)
                if o or k > 16 or i + 4 + z > len(b): break
                two.append((bytes((c + k) & 255 for c in b[i + 4:i + 4 + z]).decode('latin-1'), i, i + 4 + z, k)); i += 4 + z
            if len(two) < 2 or not re.fullmatch(r'On\w+', two[0][0]): break
            L.append((two[0][0], *two[1]))
        else: return q, i, L
    return None


def quests_old(d):                             # [(name, where its fields begin, where they end)]
    K = [o for o in old.objects(d) if o[2] == QUEST and o[4].startswith('E01_')]; n = [o[0] for o in K[1:]] + [len(d)]
    return [(o[4], o[5], e) for o, e in zip(K, n)]


def seen(G):
    """{quest: (file, has it handlers already?, comes back?, who gives it)}, only those a horse can wait for"""
    if hasattr(G, '_quests'): return G._quests
    P = G.packs; out = {}; G._twins = {}         # (a few stand in two files)
    if hasattr(G, 'raw'):
        G._first = {}                          # flags -> where the number of handlers stands
        for f in sorted(P.files):
            if not f.endswith('.pxo') or not ('quest' in f or f in G.raw): continue
            d = P.read(f)
            if struct.pack('<I', QUEST) not in d: continue
            for n, a, e in quests_old(d):
                b = d[a:e]; h = handlers(b) if len(b) > 40 and b[6] & 1 else None
                if h: G._first.setdefault(b[4:6], h[0]); t = h[1] + 4
                elif b[6] & 1 or len(b) < 24: continue
                else: t = 16
                w = [x[2] for x in old.strings(b[t:t + 700], 0) if re.fullmatch(r'[A-Za-z]\w+', x[2])]; w = w[1] if len(w) > 1 else w[0] if w else ''; G._twins.setdefault(n, set()).add(f); out[n] = f, bool(h), bool(b[t] & 8), w, b[4:6]
        out = {n: x for n, x in out.items() if x[1] or x[4] in G._first}
    else:
        k = struct.pack('<III', CLASS, QUEST, 0x0A02)
        for f in sorted(P.files):
            if not f.endswith('.scene') or not (d := P.read(f)).count(k): continue
            for o in Scene(d, {CLASS, NAME, GIVER, AGAIN, HANDLERS}).objs:
                if o.cls == QUEST and o.name.startswith('E01_'): G._twins.setdefault(o.name, set()).add(f); out[o.name] = f, bool(o.get(HANDLERS)), bool(o.val(AGAIN)), o.get(GIVER).text if o.get(GIVER) and o.get(GIVER).d is not None else ''
    G._quests = out; return out


def listed(G):
    """for the window: the quests with a name, without those that come back (the horse would be gone again the next day)"""
    if hasattr(G, 'raw'): T = G.low
    else: T = {k.lower(): v for k, v in texts.get(G.packs.read('translationen.text'), lambda k: k.lower().startswith(b'e01_') and k.lower().endswith(b'_name')).items()} if G.packs.has('translationen.text') else {}
    say = lambda t: re.sub(r'\s+', ' ', re.sub(r'(?<=[a-z])(?=[A-Z0-9])|_', ' ', t)).strip(); out = []
    for n, (f, _, again, who, *_) in seen(G).items():
        t = re.sub(r'\s+', ' ', T.get(n.lower() + '_name', '')).strip(' \0')
        if t and not again: out.append(dict(id=n, name=t, by=say(who), like=SAME.get(n)))
    return sorted(out, key=lambda x: (not x['like'], x['name'].lower().strip('"\' '), x['id']))


def lock(G, F, placed):
    """F: our files, {name: bytes}. The quests of these horses get one line more; what the game does there stays"""
    L = [p for p in placed if p.get('quest') and p.get('pos') and not p.get('gone')]
    if not L: return
    P = G.packs; Q = seen(G); pxo = hasattr(G, 'raw'); full = lambda f: P.files[f] if pxo else P.files[f][3]; by = {}
    for p in L:
        for f in G._twins[p['quest']]: by.setdefault(f, {}).setdefault(p['quest'], []).append(say_old(p) if pxo else say_new(p))
    for f, want in by.items():
        d = F.get(full(f)) or P.read(f)
        if pxo:
            for n, a, e in reversed(quests_old(d)):
                if n in want: d = d[:a] + add_old(G, d[a:e], '\n'.join(want[n])) + d[e:]
        else:
            S = Scene(d)
            for o in S.objs:
                if o.cls == QUEST and o.name in want: add_new(o, '\n'.join(want[o.name]))
            d = S.save()
        F[full(f)] = d
    if pxo:                                    # numbers the scripts tell each other with
        n = [p['n'] for p in L if p.get('release') or p.get('not')]; w = G.lists['world']; d = F.get(full(w)) or P.read(w)
        if n: F[full(w)] = d[:4] + struct.pack('<I', U('<I', d, 4)[0] + 2 * len(n)) + d[8:] + b''.join(struct.pack('<III', 0xFFFFFFFF, 91, 0) + old.put('Placed%s%d' % (k, i)) + NUMBER for i in n for k in ('Quest', 'There'))


NUMBER = struct.pack('<12I', 1, 0x2001, 0, 0, 0, 0, 4, 1, 0, 0, 0, 0)      # as world.MARK_
up = lambda thing, y: 'global/%s.SetPositionY(%.3f);' % (thing, y)
ask = lambda x, v, b: 'if ( %s == %d )\n{\n\t%s\n}' % (x, v, b)


def say_new(p):
    t = 'PlacedHorse%d' % p['n']; y = up(t, p['pos'][1]); r = 'global/Network.GetNetworkReleaseVersion()'
    return ask(r, int(p['release']), y) if p.get('release') else '\n'.join([y] + [ask(r, x, up(t, AWAY)) for x in p.get('not') or []])


# Until 2017 no script can ask for the release. The events of the release say it with a number, before or after the quest.
def mark(p, k): return 'global/GlobalSpaceObjects/Placed%s%d' % (k, p['n'])


def say_old(p):
    t = 'GlobalSpaceObjects/PlacedHorse%d' % p['n']; y = up(t, p['pos'][1])
    if p.get('release'): return mark(p, 'Quest') + '.SetDataInt(1);\n' + ask(mark(p, 'There') + '.GetDataInt()', 1, y)
    return '\n'.join([y] + ([ask(mark(p, 'There') + '.GetDataInt()', 1, up(t, AWAY))] if p.get('not') else []))


def events_old(p):
    """what the events of the release do for a horse that also waits for a quest"""
    t = 'GlobalSpaceObjects/PlacedHorse%d' % p['n']; m = mark(p, 'There') + '.SetDataInt(1);\n'
    if p.get('release'): return [('PlacedHorse%d' % p['n'], t, [int(p['release'])], m + ask(mark(p, 'Quest') + '.GetDataInt()', 1, up(t, p['pos'][1])))]
    return [('PlacedHorse%d_%d' % (p['n'], x), t, [x], m + up(t, AWAY)) for x in p.get('not') or []]


def add_old(G, b, t):
    if not b[6] & 1: q = G._first[b[4:6]]; return b[:6] + bytes([b[6] | 1]) + b[7:12] + bytes(q - 12) + struct.pack('<II', 1, 0) + old.put(DONE) + old.put(t) + b[12:]
    q, e, L = handlers(b); h = next((x for x in L if x[0] == DONE), None)
    if h: return b[:h[2]] + old.put((h[1].rstrip() + '\n' + t).lstrip(), h[4] or 7) + b[h[3]:]
    return b[:q] + struct.pack('<II', len(L) + 1, 0) + old.put(DONE) + old.put(t) + b[q + 4:]


def add_new(o, t):
    text = lambda x: x.encode('latin-1') + b'\0'; R = o.r; i = next((i for i, r in enumerate(R) if r.h == HANDLERS), None)
    if i is None:
        k = next((k for k, r in enumerate(R) if r.h == 0x03CC7DF9), len(R)); g = [Rec(0x03E04624, 0, 0x100), Rec(0x0D9B6D25, 0, 0x0A04), Rec(HANDLERS, 0, 0x100), Rec(COUNT, 1, 0x0A02), Rec(0, 0, 0x100), Rec(WHEN, None, 0x0204, text(DONE)), Rec(SCRIPT, None, 0x0204, text(t))]
        for j, r in enumerate(g): o.insert(k + j, r)
        g[0].v = o.base + (R[k + 7].v - o.base if len(R) > k + 7 and R[k + 7].t == 0x100 else 0); g[2].v = o.base + k; g[4].v = o.base + k + 2
        if o.get(HAS): o.put(HAS, 1)
        return
    if i + 1 == len(R) or R[i + 1].h != COUNT: o.insert(i + 1, Rec(COUNT, 0, 0x0A02))      # an empty list, without its number
    j = i + 2
    while j + 1 < len(R) and R[j].h == 0 and R[j].t == 0x100 and R[j].v == o.base + i:
        s = next((s for s in range(j + 1, len(R)) if R[s].h == SCRIPT or R[s].t == 0x100), None)
        if R[j + 1].h == WHEN and R[j + 1].text == DONE and s and R[s].h == SCRIPT: R[s].d = text((R[s].text.rstrip() + '\n' + t).lstrip()); R[s].t = 0x0204; R[s].v = None; return
        j = next((k for k in range(j + 1, len(R)) if R[k].t == 0x100), len(R))
    R[i + 1].v += 1
    for k, r in enumerate((Rec(0, 0, 0x100), Rec(WHEN, None, 0x0204, text(DONE)), Rec(SCRIPT, None, 0x0204, text(t)))): o.insert(i + 2 + k, r)
    R[i + 2].v = o.base + i
