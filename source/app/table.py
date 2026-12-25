# Data.ccx: the game's list of its files. The game closes itself when a file it loads does not match it, so ours are added.
# u32 version, (2025 and later: u32 5,) u32 files, then of each: name, u64 time, u32 crc of the download, u32 crc, u32 packed?, u64 size, u32 download size, u32 pack, u32 0, path
import os, shutil, struct, time, zlib

KEEP = '.before_placeahorse'                   # the game's own list, as it was before the first horse


def read(p):                                   # -> head (all before the first file), later kind?, files
    with open(p, 'rb') as f: d = f.read()
    v, = struct.unpack_from('<I', d); o = 8 if v <= 261 else 12; end = 0
    if v > 262: o = 16 + struct.unpack_from('<I', d, 8)[0]; end = 8          # 2026: the build's name and one more number
    if v > 262: o += 4
    n, = struct.unpack_from('<I', d, o - 4); head = d[:o - 4]; R = []
    for _ in range(n):
        L, = struct.unpack_from('<I', d, o); name = d[o + 4:o + 4 + L]; o += 4 + L; fix = d[o:o + 40]; o += 40
        L, = struct.unpack_from('<I', d, o); R.append((name, fix, d[o + 4:o + 4 + L + end])); o += 4 + L + end
    if o != len(d): raise ValueError('This Data.ccx is of a kind this tool does not know')
    return head, R


def write(p, head, R):
    end = 8 if struct.unpack_from('<I', head)[0] > 262 else 0
    with open(p + '.new', 'wb') as f:
        f.write(head + struct.pack('<I', len(R)) + b''.join(struct.pack('<I', len(n)) + n + x + struct.pack('<I', len(q) - end) + q for n, x, q in R))
    os.replace(p + '.new', p)


def update(p, files, packs):                   # {full name: bytes} of our packs, {full name: number of its pack}; none: the game's own list comes back
    if not files:
        if os.path.exists(p + KEEP): os.replace(p + KEEP, p)
        return
    if not os.path.exists(p + KEEP): shutil.copy2(p, p + KEEP)
    head, R = read(p + KEEP); v, = struct.unpack_from('<I', head); at = {n.lower(): i for i, (n, _, _) in enumerate(R)}; now = int(time.time() * 1e7) + 116444736000000000
    for full, d in files.items():
        n = full.rsplit('\\', 1)[-1].encode('latin-1'); c = zlib.crc32(d)
        fix = struct.pack('<QIIIQIII', now if v <= 261 else 0, c, c, 0, len(d), len(d) if v <= 261 else 0, packs[full], 0); i = at.get(n.lower())
        if i is None: R.append((n, fix, b'Data\\' + full.encode('latin-1') + bytes(8 if v > 262 else 0)))
        else: R[i] = R[i][0], fix, R[i][2]
    R.sort(key=lambda r: r[0].lower()); write(p, head, R)
