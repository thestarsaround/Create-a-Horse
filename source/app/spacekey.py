"""Space on a standing horse, in the games of 2014 to 2016. Their program asks for Space only when the horse moves. A few bytes changed there, and a standing horse gets the
message the game already sends when a horse cannot jump; its script (OldGame.space) then does the trick. The program asks only while the player rides and types nothing.
The code is found by its shape, wherever it lies: addresses and places of values may differ from one built game to the next. What is put in is exactly as long as what was there
and holds all that is needed to take it back. A program in which the shape is not there exactly once stays as it is."""
import os, re, struct

# <x4> any 4 bytes, the same ones wherever <x4> stands again; <c!> a call, which has to be reckoned anew where it moves
KINDS = [
    # The game does not listen while somebody is close (<w4>), so that nobody is jumped into: that now counts for jumping only, not for a trick on the spot.
    # 2014: standing no longer ends it before the key is asked; before the jump a look at whether it stands, which has room behind the end
    ('83be<w4>00 0f859b000000 833d<u4>00 0f858e000000 8b86<s4> 85c0 0f8480000000 83f80a747b f30f1005<a4> 0f2f86<b4> 766a 0f2f86<d4> 7661 8b06 6838010000 6a00 8bce ff90<k4> 85c0 7515 8b06 6851010000 6a00 8bce ff90<k4> 85c0 7437 f686<j4>01 7412'
     '6a00 6a07 8bce <c!> 5f5e5b8be55dc3 83be<f4>00 7513 8b06 6a00 6a00 68<e4> 8bce ff90<r4> 5f5e5b8be55dc3 cccccccccccccccccccccccc',
     '8b86<s4> 90909090909090 833d<u4>00 0f858e000000 85c0 7409 83be<w4>00 7560 83f80a90747b f30f1005<a4> 0f2f86<b4> 766a 0f2f86<d4> 7661 8b06 6838010000 6a00 8bce ff90<k4> 85c0 7515 8b06 6851010000 6a00 8bce ff90<k4> 85c0 7437 f686<j4>01 7412'
     'eb33 6a00 6a07 8bce <c!> eb1f 909090 83be<f4>00 7513 8b06 6a00 6a00 68<e4> 8bce ff90<r4> 5f5e5b8be55dc3 83be<s4>00 74d4 ebc2 cc'),
    # 2016: the two looks at the state become one, the other finds room there
    ('8b55fc 83ba<x4>00 0f85f0000000 8b45fc 83b8<y4>00 0f85e0000000 8b4dfc 83b9<w4>00 0f85d0000000 833d<u4>00 0f85c3000000 8b55fc 83ba<s4>00 0f84b3000000 8b45fc 83b8<s4>0a 0f84a3000000 8b4dfc f30f1005<a4> 0f2f81<b4> 0f868b000000 8b55fc f30f1005<g4> 0f2f82<d4> 7677 6838010000 6a00 8b45fc 8b10 8b4dfc 8b82<k4> ffd0 85c0 751b'
     '6851010000 6a00 8b4dfc 8b11 8b4dfc 8b82<k4> ffd0 85c0 7441 8b4dfc 8b91<j4> 83e201 740e 6a00 6a07 8b4dfc <c!> eb25 8b45fc 83b8<f4>00 7519 6a00 6a00 68<e4> 8b4dfc 8b11 8b4dfc 8b82<r4> ffd0 8be55dc3',
     '8b4dfc 8b81<x4> 0b81<y4> 0f85eb000000 83b9<s4>00 7412 83b9<w4>00 0f85d5000000 9090909090 833d<u4>00 0f85c3000000 8b55fc 83ba<s4>0a 0f84b3000000 eb0e 83b9<s4>00 eb6c 9090909090 8b4dfc f30f1005<a4> 0f2f81<b4> 0f868b000000 8b55fc f30f1005<g4> 0f2f82<d4> 7677 6838010000 6a00 8b45fc 8b10 8b4dfc 8b82<k4> ffd0 85c0 751b'
     '6851010000 6a00 8b4dfc 8b11 8b4dfc 8b82<k4> ffd0 85c0 7441 8b4dfc eb8b 7415 f681<j4>01 740c 6a00 6a07 <c!> eb26 90 8b45fc 83b8<f4>00 7519 6a00 6a00 68<e4> 8b4dfc 8b11 8b4dfc 8b82<r4> ffd0 8be55dc3')]
TOKEN = re.compile(r'<(\w)4>|(<c!>)|([0-9a-f]{2})|\s+')


def shape(t):
    out, seen = [], set()
    for m in TOKEN.finditer(t):
        if m[1]: out.append(b'(?P=%s)' % m[1].encode() if m[1] in seen else b'(?P<%s>....)' % m[1].encode()); seen.add(m[1])
        elif m[2]: out.append(b'\xe8(?P<call>....)')
        elif m[3]: out.append(re.escape(bytes.fromhex(m[3])))
    return re.compile(b''.join(out), re.S)


def fill(t, m):
    """the other form, with the values of this program"""
    out = bytearray(); goal = struct.unpack('<i', m['call'])[0] + m.end('call') - m.start()
    for k in TOKEN.finditer(t):
        if k[1]: out += m[k[1]]
        elif k[2]: out += b'\xe8' + struct.pack('<i', goal - len(out) - 5)
        elif k[3]: out += bytes.fromhex(k[3])
    return bytes(out)


SHAPES = [(shape(a), shape(b), a, b) for a, b in KINDS]


def programs(client):
    """the game's program; some games start one with another name. Copies kept aside are not touched"""
    return [os.path.join(client, f) for f in sorted(os.listdir(client)) if re.match(r'pxstudioruntime.*\.exe$', f, re.I) and not re.search('orig|backup|bak|old|copy', f, re.I)]


def look(d):
    """-> (where, the other form of it, has it Space?) or None"""
    for a, b, was, now in SHAPES:
        A, B = list(a.finditer(d)), list(b.finditer(d))
        if len(A) + len(B) != 1: continue
        m = (A or B)[0]; new = fill(now if A else was, m)
        if len(new) == m.end() - m.start(): return m.start(), new, bool(B)
    return None


def known(p):
    with open(p, 'rb') as f: return look(f.read()) is not None


def put(client, on):
    """Space on or off -> how many programs of this game are so now"""
    n = 0
    for p in programs(client):
        with open(p, 'rb') as f: d = f.read()
        r = look(d)
        if not r: continue
        i, new, has = r; n += 1
        if has == on: continue
        t = os.stat(p)
        with open(p + '.new', 'wb') as f: f.write(d[:i] + new + d[i + len(new):])
        os.utime(p + '.new', ns=(t.st_atime_ns, t.st_mtime_ns)); os.replace(p + '.new', p)
    return n
