"""The game's special horse shaders: which coats and manes use them, their settings and their extra pictures.
   python fx.py   (needs the game packs, like library.py; writes fx.json and the pictures in fx/, which catalogue.py copies into the library)"""
import sys, os, json, struct, io, re, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pme import packs, read, names
from meshes import VERS
from PIL import Image

KIND = {'GLShinyHorseShader': 'shiny', 'GLMetallicHorseShader': 'metallic', 'GLGalaxyHorseShader': 'galaxy', 'GLGalaxyHorseShader2': 'galaxy', 'GLEmissiveTex2_SkinMesh': 'glow', 'GLCreatureFXShader': 'glow', 'GLEmissiveSkinByAlpha': 'glow', 'GLEmissiveSkinByAlphaAndGlowVariable': 'glow', 'GLEmissiveSkinByAlphaAndGlowVariable2': 'glow', 'GLCrystalSkin': 'shiny', 'GLFracturedHorseShader': 'fractured', 'GLRuneTraceShader': 'rune'}
USES_EXTRA = {'shiny', 'galaxy', 'fractured', 'rune', 'glow'}      # the metallic shader names a second picture but never reads it


def newest(n):
    for v in reversed(VERS):
        b = read(v, n)
        if b: return v, b
    return None, None


def material(b):
    """Diffuse, Ambient, Specular, Emissive of a .pmt; None where the file has no colour block"""
    i = 12 + struct.unpack_from('<I', b, 8)[0] + 4; L = struct.unpack_from('<I', b, i)[0]; i += 4 + L + 8 + 4; f = []
    while i + 8 <= len(b):
        n = struct.unpack_from('<I', b, i)[0]
        if 1 <= n <= 6 and struct.unpack_from('<I', b, i + 4)[0] < 200: break   # the list of picture names starts
        f.append(struct.unpack_from('<f', b, i)[0]); i += 4
    if len(f) < 17: return None
    f = f[len(f) - 17:len(f) - 1] if len(f) > 17 else f[1:17]
    return [round(x, 4) for x in f]


DONE = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', 'All SSO Data Files')); _conv = {}


def picture(name):
    for v in reversed(VERS):      # the game pictures converted to PNG next to the app (done/<version>/extracted or converted)
        if v not in _conv:
            _conv[v] = {f.lower(): os.path.join(r, f) for sub in ('converted', 'extracted') for r, _, F in os.walk(os.path.join(DONE, v, sub)) for f in F if f.lower().endswith('.png')}
        f = _conv[v].get(name.lower() + '.png')
        if f: return Image.open(f).convert('RGBA')
    v, b = newest(name.lower() + '.pte')
    if not b: return None
    d = b[b.index(b'DDS '):]
    try: return Image.open(io.BytesIO(d)).convert('RGBA')
    except Exception:      # kinds of DDS that Pillow cannot read
        tc = os.path.join(HERE, '..', '..', '..', '..', 'Image Converter', 'texconv.exe')
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'x.dds'); open(p, 'wb').write(d); subprocess.run([tc, '-ft', 'png', '-y', '-o', t, p], capture_output=True)
            return Image.open(os.path.join(t, 'x.png')).convert('RGBA')


def run():
    cat = json.load(open(os.path.join(HERE, '..', '..', 'library', 'catalogue.json'), encoding='utf8'))
    want = {e['n'].lower() for m in cat['models'] for k in ('body', 'hair') for e in m[k]}
    out, pics = {}, set(); os.makedirs(os.path.join(HERE, 'fx'), exist_ok=True)
    for n in sorted(want):
        v, b = newest(n + '.pmt')
        if not b: continue
        nm = [x for x in names(b) if not x.startswith('Media')]; sh = [x for x in nm if x in KIND]
        if not sh: continue
        k = KIND[sh[0]]; tex = nm[1:nm.index(sh[0])]; x = tex[1] if len(tex) > 1 and k in USES_EXTRA else None
        m = material(b); out[n] = dict(k=k, x=x, **(dict(D=m[0:4], A=m[4:8], S=m[8:12], E=m[12:16]) if m else {}))
        if k == 'glow': out[n]['A'] = [1. if x else .45, 1., 1., 1.]   # an emissive picture lights fully; a mane that glows by its own colours, gently
        if k == 'galaxy' and b.find(b'galaxyColor') > 0: out[n]['G'] = [round(v, 4) for v in struct.unpack_from('<3f', b, b.find(b'galaxyColor') + 15)]   # the colour of the shimmer
        if x and x not in pics:
            im = picture(x)
            if im is None: print('missing picture', x); out[n]['x'] = None; continue
            im.save(os.path.join(HERE, 'fx', x + '.png')); pics.add(x)
    json.dump(out, open(os.path.join(HERE, 'fx.json'), 'w'), indent=0)
    from collections import Counter
    print(Counter(v['k'] for v in out.values()), len(pics), 'pictures')


if __name__ == '__main__': run()
