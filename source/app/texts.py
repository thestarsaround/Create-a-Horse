# Text\TranslationXX.text (2018 and later): u32 kind, u32 0, u32, u32 texts, then of each: key, how it is kept, UTF-16 text.
# Letters are moved along by a number that comes from their count.
import struct

KINDS = 'BGDEDKENESFIFRHUITNLNOPLRUSV'         # not every version has all of them


def split(d):                                  # -> head, [(key, middle, raw text)]
    kind, zero, x, n = struct.unpack_from('<4I', d); o = 16; R = []; long = None
    for _ in range(n):
        L, k = struct.unpack_from('<HxB', d, o); key = bytes((c + k) & 255 for c in d[o + 4:o + 4 + L]); o += 4 + L
        if long is None: long = d[o + 14:o + 16] == b'\0\0' and d[o + 12:o + 14] == b'\5\0'
        m = 24 if long else 15; size, = struct.unpack_from('<I', d, o + 8)
        R.append((key, d[o:o + m], d[o + m:o + m + size], k)); o += m + size
    if o != len(d): raise ValueError('These texts are of a kind this tool does not know')
    return d[:12], R


def join(head, R):
    out = [head, struct.pack('<I', len(R))]
    for key, m, raw, k in R: out += [struct.pack('<HxB', len(key), k), bytes((c - k) & 255 for c in key), m, raw]
    return b''.join(out)


def plain(raw):
    n = next((j for j in range(0, len(raw) - 1, 2) if raw[j] == 0 == raw[j + 1]), len(raw)) // 2; k = (2 * n + 1) & 15
    return bytes((c + k) & 255 for c in raw[:2 * n]).decode('utf-16-le', 'replace')


def hidden(t):
    b = t.encode('utf-16-le'); k = (len(b) + 1) & 15
    return bytes((c - k) & 255 for c in b) + b'\0\0'


def put(d, new):                               # {key: text} -> the file with them in it
    head, R = split(d); at = {r[0].lower(): i for i, r in enumerate(R)}
    for key, text in new.items():
        key = key.encode('latin-1', 'replace'); raw = hidden(text); m = R[0][1]; m = m[:8] + struct.pack('<I', len(raw)) + m[12:]
        rec = key, m, raw, (len(key) + 1) & 15 if any(r[3] for r in R[:50]) else 0; i = at.get(key.lower())
        if i is None: R.append(rec)
        else: R[i] = R[i][0], m, raw, R[i][3]
    return join(head, R)


def get(d, want=None):
    return {r[0].decode('latin-1'): plain(r[2]) for r in split(d)[1] if want is None or want(r[0])}
