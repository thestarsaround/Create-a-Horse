# Reads and writes the game's .scene and .csaheader files (2018 and later), every kind there is:
#   1 (2018), 2, 3 (2019-2023), and the 2025/2026 pack lists: one block: u32 records, u32 kind, records, data
#   5 (2025, 2026): a row of blocks, one per object: u32 length, u32 5, u32 records, u32 5, records, data
# A record is (hash of its name, value, type). Type 0x100 begins a group (its value is the number of the record it belongs to),
# 0x0aNN holds the value itself, the others say where in the data the value is.
import random, struct

NAME, CLASS, ID, FILE_ID, PARENT_ID, GUID = 0x098530B5, 0x0A28A794, 0x040034D4, 0x06D029F4, 0x0FA8A5A4, 0x06A98294
ACTORS, PARENTS = 0x067AB693, 0x005EEEA0
WHOLE = 50                                     # a file with one block that calls itself 5


def elf(s):
    h = 0
    for c in s.encode():
        h = ((h << 4) + c) & 0xFFFFFFFF; g = h & 0xF0000000
        if g: h ^= g >> 24
        h &= ~g & 0xFFFFFFFF
    return h


class Rec:
    __slots__ = 'h', 'v', 't', 'd'             # hash, value, type, data (bytes, for a value kept in the data)

    def __init__(s, h, v, t, d=None): s.h, s.v, s.t, s.d = h, v, t, d
    def __repr__(s): return '%08x %04x %s' % (s.h, s.t, '%08x' % s.v if s.d is None else '%d:%s' % (len(s.d), s.d[:40]))
    def copy(s): return Rec(s.h, s.v, s.t, s.d)
    @property
    def text(s): return s.d.split(b'\0')[0].decode('latin-1') if s.d is not None else ''
    @property
    def floats(s): return struct.unpack('<%df' % (len(s.d) // 4), s.d)


def pooled(t): return t != 0x100 and t >> 8 != 0x0A and t != 0


def read_block(d, o, n, end, only=None):
    pool, R = o + 12 * n, []; L = struct.iter_unpack('<III', d[o:pool])
    for h, v, t in L if only is None else [x for x in L if x[0] in only]:
        if pooled(t):
            p = pool + v; L, = struct.unpack_from('<I', d, p)
            if p + 4 + L > end: raise ValueError('This file is damaged')
            R.append(Rec(h, v, t, d[p + 4:p + 4 + L]))
        else: R.append(Rec(h, v, t))
    return R


def write_block(R):                            # the data keeps the order it had; new values come last
    pool, at = bytearray(), {}
    for r in sorted((r for r in R if r.d is not None), key=lambda r: 1 << 40 if r.v is None else r.v):
        at[id(r)] = len(pool); pool += struct.pack('<I', len(r.d)) + r.d
    return b''.join(struct.pack('<III', r.h, at[id(r)] if r.d is not None else r.v, r.t) for r in R) + bytes(pool)


def light(d, n, only):                         # the same without the data nobody asked for
    pool = 8 + 12 * n; R = []; blank = Rec(None, 0, 0)
    for i, (h, v, t) in enumerate(struct.iter_unpack('<III', d[8:pool])):
        if h in only or i < 6 or h == 0 and t == 0x100:
            if pooled(t): L, = struct.unpack_from('<I', d, pool + v); R.append(Rec(h, v, t, d[pool + v + 4:pool + v + 4 + L]))
            else: R.append(Rec(h, v, t))
        else: R.append(blank)
    return R


def load(d, only=None):                                   # -> kind, blocks
    a, b = struct.unpack_from('<II', d)
    if b < 5 or struct.unpack_from('<I', d, 12)[0] == 0xFFFFFFFF: return b if b < 5 else WHOLE, [read_block(d, 8, a, len(d)) if only is None else light(d, a, only)]
    B, o = [], 0
    while o < len(d):
        L, k, n, k2 = struct.unpack_from('<4I', d, o)
        if k != 5 or k2 != 5 or not L: raise ValueError('This file is damaged')
        B.append(read_block(d, o + 16, n, o + L, only)); o += L
    return 5, B


def save(k, B):
    if k != 5: return struct.pack('<II', len(B[0]), 5 if k == WHOLE else k) + write_block(B[0])
    o = bytearray()
    for R in B: x = write_block(R); x += bytes(-len(x) % 8); o += struct.pack('<4I', 16 + len(x), 5, len(R), 5) + x
    return bytes(o)


class Obj:                                     # one object: its records; the numbers in its groups count from its own first record
    def __init__(s, recs, parent=-1, base=0): s.r, s.parent, s.base = recs, parent, base

    def get(s, h): return next((r for r in s.r if r.h == h), None)
    def val(s, h, default=0):
        r = s.get(h)
        return default if r is None else r.v if r.d is None else r.text if r.t & 255 == 4 else r.d
    @property
    def cls(s): return s.val(CLASS)
    @property
    def id(s): return s.val(ID)
    @property
    def name(s): return s.val(NAME, '') or ''

    def put(s, h, value, after=None, t=None):  # set a value; a new one goes behind the record 'after'
        r = s.get(h); text = isinstance(value, str); raw = isinstance(value, bytes)
        if r is None:
            i = next((i for i, x in enumerate(s.r) if x.h == after), None) if after else None
            if i is None: raise KeyError(hex(h))
            r = Rec(h, 0, t or (0x0204 if text else 0x0A02)); s.insert(i + 1, r)
        if text: r.t, r.d, r.v = 0x0204, value.encode('latin-1', 'replace') + b'\0', None
        elif raw: r.d, r.v = value, None
        else: r.d, r.v = None, value & 0xFFFFFFFF
        return r

    def insert(s, i, rec):                     # groups behind it move up by one
        for r in s.r[1:]:
            if r.t == 0x100 and r.v is not None and s.base + i <= r.v < s.base + len(s.r): r.v += 1
        s.r.insert(i, rec)

    def kindless(s): return s.get(FILE_ID) is not None and s.get(PARENT_ID) is None

    def drop(s, rec):
        i = s.r.index(rec); del s.r[i]
        for r in s.r[1:]:
            if r.t == 0x100 and r.v is not None and s.base + i < r.v <= s.base + len(s.r): r.v -= 1

    def copy(s): return Obj([r.copy() for r in s.r], s.parent, s.base)


class Scene:
    """The objects of a scene as a tree. Objects keep their number; new ones come last."""

    def __init__(s, d, only=None):             # only: just to look, and only at these values (many times faster in the big files)
        s.kind, B = load(d, only); s.objs = []
        if s.kind == 5:
            s.objs = [Obj(R) for R in B]
            n = {o.val(FILE_ID): i for i, o in enumerate(s.objs)}
            for o in s.objs: o.parent = n.get(o.val(PARENT_ID), -1) if o.get(PARENT_ID) else -1
            return
        R = B[0]; top = next((i for i, r in enumerate(R[:6]) if r.h == ACTORS and r.t == 0x100), 0); s.top = top
        starts = [i for i, r in enumerate(R) if i and r.h == 0 and r.t == 0x100 and r.v == top]
        s.head = R[:starts[0]] if starts else R
        for a, b in zip(starts, starts[1:] + [len(R)]): s.objs.append(Obj(R[a:b], -1, a))
        if s.kind == 1:
            t = struct.unpack('<%di' % (len(s.objs)), s.head[1].d)
            for o, p in zip(s.objs, t): o.parent = p
        else:
            n = {o.val(FILE_ID): i for i, o in enumerate(s.objs) if o.get(FILE_ID)}
            for o in s.objs: o.parent = n.get(o.val(PARENT_ID), -1) if o.get(PARENT_ID) else -1

    def save(s):
        if s.kind == 5: return save(5, [o.r for o in s.objs])
        R = list(s.head); at = len(R)
        for o in s.objs:
            if o.base != at:                   # moved: its groups count from the start of the file
                d = at - o.base
                for r in o.r[1:]:
                    if r.t == 0x100 and r.v is not None and o.base <= r.v < o.base + len(o.r): r.v += d
                o.base = at
            R += o.r; at += len(o.r)
        if s.kind == 1: R[1].d = struct.pack('<%di' % len(s.objs), *(o.parent for o in s.objs))
        return save(s.kind, [R])

    def family(s, i):                          # an object and everything in it, as numbers
        F = {i}; L = [i]
        for j in range(i + 1, len(s.objs)):
            if s.objs[j].parent in F: F.add(j); L.append(j)
        return L

    def find(s, cls=None, id=None, name=None):
        return next((i for i, o in enumerate(s.objs) if (cls is None or o.cls == cls) and (id is None or o.id == id) and (name is None or o.name == name)), None)

    def add(s, objs, parent=-1, seed=''):
        """Add a family of objects (their parents are numbers in this list, -1 for the first). They get ids of their own."""
        first = len(s.objs); rnd = random.Random(seed or 'horse%d' % first); used = {o.val(FILE_ID) for o in s.objs}; new = {}
        end = sum(len(o.r) for o in s.objs) + (len(s.head) if s.kind != 5 else 0)
        for n, o in enumerate(objs):
            o = o.copy(); p = parent if o.parent < 0 else first + o.parent
            f = o.get(FILE_ID)
            if f is not None:
                i = rnd.randrange(1 << 20, 1 << 28)
                while i in used: i = rnd.randrange(1 << 20, 1 << 28)
                used.add(i); f.v = i
            if s.kind != 1:
                q = o.get(PARENT_ID)
                if p >= 0: o.put(PARENT_ID, s.objs[p].val(FILE_ID), after=CLASS)
                elif q is not None: o.drop(q)
            g = o.get(GUID)
            if g is not None: g.d, g.v = rnd.randbytes(16), None
            for r in o.r:
                if r.d is not None: r.v = None
            if s.kind != 5:
                o.r[0].v = s.top
                for r in o.r[1:]:
                    if r.t == 0x100 and o.base <= r.v < o.base + len(o.r): r.v += end - o.base
                o.base = end; end += len(o.r)
            o.parent = p; s.objs.append(o)
        return first

    def take(s, i):                            # a copy of a family, ready for add()
        L = s.family(i); n = {j: k for k, j in enumerate(L)}
        out = [s.objs[j].copy() for j in L]
        for o in out: o.parent = n.get(o.parent, -1)
        return out
