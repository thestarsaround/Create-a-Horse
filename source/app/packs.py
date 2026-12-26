# The game's files from 2018 on: client/PackFiles/p_00000000.csa and up, each with a list (.csaheader). A later pack wins.
# Our files are in packs of our own behind the game's (one, or more when there are many horses); the game's own packs are never changed.
import os, shutil, struct, time, zlib
import scene
from scene import Rec

OFFSET, SIZE, FILE, CRC, TIME, LOW, HIGH = 0x0B6EF964, 0x0B1A6E08, 0x01C65A88, 0x0C9A801D, 0x091E90E5, 0x00D36F75, 0x0E89DE15
KEEP = '.before_placeahorse'
MARK = 'PlaceAHorse.json'                      # what is placed; this file says that a pack is ours
MORE = 'PlaceAHorse%d.json'                    # the same in our second pack and on
FULL = 1 << 30                                 # so big one pack may get: 2026 closes itself at the start when one is too big for it (seen with 111 horses)


def loose(paths):
    """stops with PermissionError when another program (the running game) holds one of these files: before anything is changed, so that nothing is ever left half done"""
    for p in paths:
        if os.path.exists(p): os.rename(p, p)


class Packs:
    def sized(s, end): return sorted((f for f in s.files if f.endswith(end)), key=lambda f: -s.files[f][2])

    def __init__(s, client):
        s.dir = os.path.join(client, 'PackFiles'); s.files = {}; s.n = 0; s.own = None; s.ours = []; s.mine = {}
        while os.path.exists(s.path(s.n, 'csaheader')):
            L = s.list(s.n)
            if (MORE % (len(s.ours) + 1) if s.ours else MARK).lower() in L: s.ours.append(s.n); s.mine.update(L); s.own = s.ours[0]
            else: s.files.update(L)
            s.n += 1
        s.torn = [n for n in range(s.n, s.n + 9) if os.path.exists(s.path(n))]      # packs without their list: up to version 1.9 a horse removed while the game was running left one, and the game did not start any more
        if s.ours and s.ours != list(range(s.own, s.n)): raise ValueError('The game got new files behind the placed horses. Remove the horses first.')

    def header(s, n):                          # a list of the game as it came
        p = s.path(n, 'csaheader'); return p + KEEP if os.path.exists(p + KEEP) else p

    def once(s, files):
        """the newest games want every file in one pack only: what is in ours is taken off their lists (the packs stay as they are)"""
        mine = {f.rsplit('\\', 1)[-1].lower() for f in files}; go = {}
        for f in mine & set(s.files): go.setdefault(s.files[f][0], set()).add(f)
        for n in range(s.n):
            p = s.path(n, 'csaheader')
            if n in s.ours: continue
            if n not in go:
                if os.path.exists(p + KEEP): os.replace(p + KEEP, p)
                continue
            if not os.path.exists(p + KEEP): shutil.copy2(p, p + KEEP)
            with open(p + KEEP, 'rb') as h: kind, (R,) = scene.load(h.read())
            if kind == 1: os.replace(p + KEEP, p); continue         # 2018 takes the later one
            at = [i for i, r in enumerate(R) if i and r.h == 0 and r.t == 0x100] + [len(R)]; out = R[:at[0]]; new = {i: i for i in range(at[0])}; k = 0
            for a, b in zip(at, at[1:]):
                if any(r.h == FILE and r.text.rsplit('\\', 1)[-1].lower() in go[n] for r in R[a:b]): continue
                for i in range(a, b): new[i] = len(out); out.append(R[i])
                k += 1
            for r in out:
                if r.t == 0x100 and r.v in new: r.v = new[r.v]
            for r in out[:at[0]]:
                if r.h in (0x03598643, 0x0B65A8C5): r.v = k
            with open(p + '.new', 'wb') as h: h.write(scene.save(kind, [out]))
            os.replace(p + '.new', p)

    def path(s, n, e='csa'): return os.path.join(s.dir, 'p_%08d.%s' % (n, e))

    def list(s, n):                            # name -> pack, offset, size, full name
        with open(s.header(n), 'rb') as f: _, (R,) = scene.load(f.read())
        F, off, size = {}, 0, 0
        for r in R:
            if r.h == 0 and r.t == 0x100: off = size = 0
            elif r.h == OFFSET: off = r.v
            elif r.h == SIZE: size = r.v
            elif r.h == FILE: F[r.text.rsplit('\\', 1)[-1].lower()] = n, off, size, r.text
        return F

    def has(s, f): return f.lower() in s.files

    def read(s, f, mine=False):
        n, o, z, _ = (s.mine if mine else s.files)[f.lower()]
        with open(s.path(n), 'rb') as h: h.seek(o); return h.read(z)

    def write(s, files):
        """{name: bytes}: our packs hold exactly these; none at all takes them away -> the files as they were written, and s.at: the pack of each"""
        n = s.own if s.own is not None else s.n; s.at = {}; big = sum(map(len, files.values()))
        if big >= 1 << 32: raise ValueError('These are too many horses for one game: all of them together may take 4 GB, and they would take %.1f GB. Delete some horses, or some instances with their own textures, first.' % (big / (1 << 30)))      # the lists count places in a pack with 32 bits
        loose([s.path(i, e) for i in s.ours + s.torn for e in ('csa', 'csaheader')] + [s.path(i, 'csaheader') + e for i in range(s.n) for e in ('', KEEP)] + [os.path.join(s.dir, '..', 'Data.ccx')])
        s.once(files)
        parts, z = [{}] if files else [], 0
        for name in sorted(files, key=lambda f: (f != MARK, f.lower())):
            if z and z + len(files[name]) > FULL: parts.append({MORE % (len(parts) + 1): b'{}'}); z = 0
            parts[-1][name] = files[name]; z += len(files[name])
        new = [s.pack(n + i, p) for i, p in enumerate(parts)]
        for tmp in new:
            for e in '', 'header': os.replace(tmp + e + '.new', tmp + e)
        for i in reversed(s.ours[len(parts):]):
            for e in 'csa', 'csaheader':
                if os.path.exists(s.path(i, e)): os.remove(s.path(i, e))
        for i in s.torn:
            if i >= n + len(parts) and os.path.exists(s.path(i)): os.remove(s.path(i))
        s.torn = []
        s.ours = list(range(n, n + len(parts))); s.own = n if parts else None; s.n = n + len(parts); s.mine = {}
        for i in s.ours: s.mine.update(s.list(i))
        s.at = {name: n + i for i, p in enumerate(parts) for name in p}; return {name: d for p in parts for name, d in p.items()}

    def pack(s, n, files):                     # writes one of them beside its place, with .new at the end -> its path
        with open(s.path(0, 'csaheader'), 'rb') as f: kind, (R,) = scene.load(f.read())
        a = next(i for i, r in enumerate(R) if i and r.h == 0 and r.t == 0x100); head = [r.copy() for r in R[:a]]
        list_of = R[a].v; zero = kind == 1     # 2018 also writes the values that are 0
        for r in head:
            if r.h in (0x03598643, 0x0B65A8C5): r.v = len(files)
        now = int(time.time() * 1e7) + 116444736000000000; out = list(head); at = total = 0
        tmp = s.path(n) + '.new'
        with open(tmp, 'wb') as f:
            for name in sorted(files, key=str.lower):
                d = files[name]; f.write(d); total = zlib.crc32(d, total); out.append(Rec(0, list_of, 0x100))
                if at or zero: out.append(Rec(OFFSET, at, 0x0A02))
                out += [Rec(SIZE, len(d), 0x0A02), Rec(FILE, None, 0x0204, name.encode('latin-1') + b'\0'), Rec(CRC, zlib.crc32(d), 0x0A02)]

                out += [Rec(TIME, 0, 0x100), Rec(LOW, now & 0xFFFFFFFF, 0x0A02), Rec(HIGH, now >> 32, 0x0A02)]
                at += len(d)
        for r in head:                         # 2025 and later: checksum and size of the whole pack; the game closes itself when they are wrong
            if r.h == 0x054A5998: r.v = total
            elif r.h == 0x054B3205: r.v = at
        for i, r in enumerate(out):            # the group with the time belongs to its file's group
            if r.h == TIME: r.v = next(j for j in range(i, -1, -1) if out[j].h == 0 and out[j].t == 0x100)
        with open(s.path(n, 'csaheader') + '.new', 'wb') as f: f.write(scene.save(kind, [out]))
        return s.path(n)
