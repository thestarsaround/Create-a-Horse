# Makes the game's .pte (picture) and .pmt (material) files from ordinary pictures.
import io, math, os, struct, subprocess, tempfile, time
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
TEXCONV = next((p for p in (os.path.join(HERE, 'texconv.exe'), os.path.join(HERE, '..', '..', '..', '..', 'Image Converter', 'texconv.exe')) if os.path.exists(p)), '')


def word(t, key=True):
    b = t.encode('latin-1', 'replace'); k = (len(b) + 1) & 15 if key else 0
    return struct.pack('<HxB', len(b), k) + bytes((c - k) & 255 for c in b)


def sized(im, size):                           # Pillow's own resize drops the colours wherever the picture is see-through, and those are needed (effects, edges of hair)
    if im.size == tuple(size): return im
    a = im.getchannel('A').resize(size, Image.LANCZOS); o = im.convert('RGB').resize(size, Image.LANCZOS).convert('RGBA'); o.putalpha(a); return o


def dds(im, alpha, most):                      # DXT with every smaller size, as the game's own
    im = im.convert('RGBA'); w, h = (min(most, max(4, 1 << round_log(x))) for x in im.size)
    if not alpha: im.putalpha(255)
    im = sized(im, (w, h))
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, 'x.png'); im.save(p)
        r = subprocess.run([TEXCONV, '-nologo', '-dx9', '-f', 'BC3_UNORM' if alpha else 'BC1_UNORM', '-m', '0', '-sepalpha', '-y', '-o', t, p], capture_output=True, creationflags=0x08000000)
        q = next((os.path.join(t, f) for f in os.listdir(t) if f.lower().endswith('.dds')), None)
        if not q: raise ValueError('The picture could not be converted: ' + r.stdout.decode('utf8', 'replace')[-200:])
        with open(q, 'rb') as f: return w, h, f.read()


def round_log(x):
    n = max(2, x.bit_length() - 1)
    return n + (x > 1.5 * (1 << n))


def path(name): return 'Media\\Characters\\GameHorse\\HorseGear\\%s.tga' % name
def stamp(): return struct.pack('<Q', int(time.time() * 1e7) + 116444736000000000)


def pte(name, im, alpha, old=False, most=2048):
    w, h, d = dds(im, alpha, most)
    return (struct.pack('<II', 19 if old else 20, 10) + word(name) + struct.pack('<I', 4) + word(path(name)) + stamp()
            + struct.pack('<III', 0, w, h) + (b'DXT5' if alpha else b'DXT1') + bytes((0, 1, 1, 1, 32, 1, 0, 0, 32)) + struct.pack('<I', len(d)) + d)


def covered(im, lay):                          # which part of the picture is on the horse: between the pieces it may be empty
    if not lay: return None
    _, T, C = lay; w, h = (min(1024, x) for x in im.size); o = Image.new('L', (w, h), 0); d = ImageDraw.Draw(o)
    for i in range(0, len(C), 3):
        P = [(T[c * 2], T[c * 2 + 1]) for c in C[i:i + 3]]; x, y = (math.floor(min(p[k] for p in P) + 1e-4) for k in (0, 1)); d.polygon([((u - x) * w, (v - y) * h) for u, v in P], fill=255)
    return o


def clear(im, used=None):                      # does the picture have see-through places?
    if im.mode not in ('RGBA', 'LA', 'PA') and 'transparency' not in im.info: return False
    a = im.convert('RGBA').getchannel('A'); h = a.resize(used.size, Image.NEAREST).histogram(used) if used else a.histogram(); return sum(h[:200]) > sum(h) * (.01 if used else .002)


def holes(im, used, flagged):                  # is this coat cut out somewhere? flagged: some of its pieces are known to be (whiskers, feathers, wings). Never blended: the whole horse would shine through
    a = im.convert('RGBA').getchannel('A').resize(used.size, Image.NEAREST); h = a.histogram(used); n = sum(h) or 1
    return sum(h[:128]) > 30 if flagged else sum(h[:8]) > .01 * n


def pmt(name, hair, old=False, picture=None, mode=0):
    """hair: seen from both sides; mode: how the game draws it: 0 solid, 1 cut out"""
    return (struct.pack('<II', 19 if old else 20, 13) + word(name) + struct.pack('<I', 4) + word(path(name)) + stamp()
            + bytes((0xBE if hair else 0xBA, 0, 0, 0)) + struct.pack('<fI', 1, 1)
            + word(picture or name) + struct.pack('<I', mode) + bytes(16 if old else 20))


# ---- the game's effects: a copy of one of its own materials with that effect, with our pictures in it
SHADERS = {'shiny': ('GLShinyHorseShader',), 'metallic': ('GLMetallicHorseShader',), 'galaxy': ('GLGalaxyHorseShader', 'GLGalaxyHorseShader2'), 'fractured': ('GLFracturedHorseShader',), 'rune': ('GLRuneTraceShader',),
           'glow': ('GLEmissiveTex2_SkinMesh', 'GLEmissiveSkinByAlpha', 'GLEmissiveSkinByAlphaAndGlowVariable')}
SHARED = {'galaxy'}                            # its second picture is the game's own starry sky, not one drawn for the body


def texts(d, i, n):
    """n texts from i on -> [text], end"""
    out = []
    for _ in range(n):
        L, k = struct.unpack_from('<HxB', d, i); out.append(bytes((c + k) & 255 for c in d[i + 4:i + 4 + L]).decode('latin-1')); i += 4 + L
    return out, i


def taken(d):                                  # a .pmt -> its parts
    (name,), i = texts(d, 8, 1); i += 4; (file,), i = texts(d, i, 1); i += 8; end = i
    for j in range(i, min(len(d) - 8, i + 100)):   # flags, sometimes colours, then: number of pictures and their names
        n, L = struct.unpack_from('<IH', d, j)
        if 1 <= n <= 4 and 3 < L < 90 and d[j + 6] == 0:
            t, e = texts(d, j + 4, 1)
            if t[0].lower() == name.lower() or t[0].lower().replace('!', '') == name.lower() or all(31 < ord(c) < 127 for c in t[0]) and '_' in t[0]:
                pics, e = texts(d, j + 4, n)
                if all(all(31 < ord(c) < 127 for c in p) for p in pics): return dict(kind=d[:8], flags=d[end:j], pics=pics, rest=d[e:])
    return None


def effect(have, read, names, kind):
    """a material of this game with this effect. names: materials known to have one somewhere"""
    for n in names:
        f = n.lower() + '.pmt'
        if not have(f): continue
        d = read(f)
        for s in SHADERS[kind]:
            if not any(bytes((c - k) & 255 for c in s.encode()) in d for k in range(16)): continue
            m = taken(d)
            if m: return dict(m, shader=s, like=n)
    return None


def other_effect(files, have, read, kind):
    """the same for a game somebody built the effect into, under names of their own: its shader is there, so any material that uses it will do"""
    L = [s for s in SHADERS[kind] if have(s.lower() + '.psh')]
    if not L: return None
    return effect(have, read, (f[:-4] for f in files if f.endswith('.pmt') and not f.startswith('placedhorse')), kind)


def pmt_effect(name, m, hair, mode, extra=None, colour=None, strength=None):
    flags = bytearray(m['flags'])
    i = 0 if flags[0] else 4; flags[i] = flags[i] | 4 if hair else flags[i] & ~4         # 4: seen from both sides. The others say what follows, so the game reads nonsense (or crashes) if they change
    pics = [name] + [extra if extra and not i else p for i, p in enumerate(m['pics'][1:])]; rest = bytearray(m['rest']); rest[:4] = struct.pack('<I', mode)
    if len(flags) >= 4 + 17 * 4 and colour: struct.pack_into('<3f', flags, len(flags) - 4 - 16, *colour)       # the last of its four colours is the one of the glow
    i = rest.find(b'galaxyColor')
    if i > 0 and colour: struct.pack_into('<3f', rest, i + 15, *colour)
    return bytes(m['kind']) + word(name, struct.unpack('<I', m['kind'][:4])[0] < 20) + struct.pack('<I', 4) + word(path(name), struct.unpack('<I', m['kind'][:4])[0] < 20) + stamp() + bytes(flags) + struct.pack('<I', len(pics)) + b''.join(word(p) for p in pics) + bytes(rest)
