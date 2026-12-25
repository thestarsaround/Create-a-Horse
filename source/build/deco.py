# Hair decorations the game hangs on a horse's bones in a scene (flowers, mushrooms): placed once, in the
# rest pose, so they become plain pieces of the model. Halters, hats and other gear are left out by the caller.
import sys, os, re, struct, math, array
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pme, meshes

def skeleton(psm):
    """bone name -> its rest matrix (row vectors, translation in the last row)"""
    d = pme.read('2026', psm); B = {}
    for m in re.finditer(rb'[A-Za-z][A-Za-z0-9_ ]{2,62}', d[:200000]):
        s = m.start(); nm = m.group()
        if s < 4 or struct.unpack_from('<I', d, s - 4)[0] != len(nm): continue
        p = s + len(nm) + 8
        try: sc = struct.unpack_from('<3f', d, p + 12); M = struct.unpack_from('<16f', d, p + 40)
        except struct.error: continue
        if abs(M[15] - 1) > 1e-4 or abs(M[3]) > 1e-4 or any(abs(x) > 100 for x in sc): continue
        B[nm.decode()] = inv([list(M[r * 4:r * 4 + 4]) for r in range(4)])
    return B

def inv(M):
    n = 4; A = [row[:] + [float(i == j) for j in range(n)] for i, row in enumerate(M)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(A[r][c])); A[c], A[p] = A[p], A[c]; f = A[c][c]; A[c] = [x / f for x in A[c]]
        for r in range(n):
            if r != c: g = A[r][c]; A[r] = [x - g * y for x, y in zip(A[r], A[c])]
    return [row[n:] for row in A]

def mul(A, B): return [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

def trs(t, s, q, conj):
    x, y, z, w = q
    if conj: x, y, z = -x, -y, -z
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)],      # row-vector form of the rotation
         [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)],
         [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]]
    return [[R[i][j] * s[i] for j in range(3)] + [0] for i in range(3)] + [list(t) + [1]]

def nodes(scene, want):
    """(bone, mesh, position, scale, rotation) for every mesh in the scene whose name matches want"""
    d = pme.read('2026', 'scene\\' + scene + '.scene'); out = []; bone = None; i = 0; v3 = []; q = None
    while i < len(d) - 4:
        L = struct.unpack_from('<I', d, i)[0]
        if 3 <= L < 80 and i + 4 + L <= len(d) and re.fullmatch(rb'[A-Za-z0-9_ ./()&\-]+\0?', d[i + 4:i + 4 + L]):
            s = d[i + 4:i + 4 + L].rstrip(b'\0').decode(); i += 4 + L
            if re.fullmatch(r'Bip001_\w+|Tail\d*|PonyTail\d*', s): bone = s; v3 = []; q = None
            elif re.fullmatch(want, s) and bone and len(v3) >= 2 and q: out.append((bone, s, v3[-2], v3[-1], q)); v3 = []; q = None
            continue
        if L == 12: v3.append(struct.unpack_from('<3f', d, i + 4)); i += 16; continue
        if L == 16:
            v = struct.unpack_from('<4f', d, i + 4)
            if abs(sum(x * x for x in v) - 1) < .01: q = v
            i += 20; continue
        i += 1
    return out

def build(scene, psm, want, conj=False, flip=False):
    """-> {texture name: (V, I)} in the model's own space (flip: x and z turned, as meshes.load does)"""
    B = skeleton(psm); R = {}
    for bone, mesh, t, s, q in nodes(scene, want):
        P = meshes.pme(pme.read('2026', mesh.lower() + '.pme'))
        tex = [n for n in pme.names(pme.read('2026', mesh.lower() + '.pme')) if not n.startswith(('Media', mesh))]
        M = mul(trs(t, s, q, conj), B[bone])
        for p in P:
            V, I = R.setdefault(tex[0] if tex else mesh, (array.array('f'), array.array('I'))); base = len(V) // 8; v = p['v']
            for k in range(p['nv']):
                x, y, z = v[k * 8:k * 8 + 3]; nx, ny, nz = v[k * 8 + 3:k * 8 + 6]
                X = [x * M[0][j] + y * M[1][j] + z * M[2][j] + M[3][j] for j in range(3)]
                N = [nx * M[0][j] + ny * M[1][j] + nz * M[2][j] for j in range(3)]; l = math.sqrt(sum(a * a for a in N)) or 1; N = [a / l for a in N]
                if flip: X[0], X[2], N[0], N[2] = -X[0], -X[2], -N[0], -N[2]
                V.extend(X + N + [v[k * 8 + 6], v[k * 8 + 7]])
            I.extend(base + i for i in p['idx'])
    return R
