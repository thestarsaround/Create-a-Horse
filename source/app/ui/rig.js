// Create a Horse - the horse as a game model: body, mane, skeleton and animations in one .glb file (only for the export; the app never plays them)
const lib = async f => { const r = await fetch('pics/' + f); if (!r.ok) throw new Error('A file of this horse is missing: ' + f); return r; };
async function open(f) { const b = await new Response((await lib(f)).body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), n = new DataView(b).getUint32(0, true); return {h: JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))), b, o: 4 + n}; }
const mulq = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
const setOf = c => c.split('_')[0];

// m: the model's entry, M: its mesh in the app, L: [{name, png, parts: [{s, c}], cut, body, glow}], or null for the skeleton alone; anims: with the animations; game: for textures in the game's own layout
// The game counts left and right the other way round than .glb files do, so everything is turned over left to right when it is written: V3 places and directions, Q4 turns, M4 matrices
const V3 = v => [-v[0], v[1], v[2]], Q4 = q => [q[0], -q[1], -q[2], q[3]], M4 = m => m.map((v, i) => i === 1 || i === 2 || i === 4 || i === 8 || i === 12 ? -v : v);
const over = (a, w) => { for (let j = 0; j < a.length; j += w) if (w === 4) { a[j + 1] = -a[j + 1]; a[j + 2] = -a[j + 2]; } else a[j] = -a[j]; return a; };
export async function glb(title, m, M, L, anims, game) {
  const R = await open(`rigs/${(m.base || m).id}.rig`), B = R.h.bones, bins = []; let size = 0;
  const J = {asset: {version: '2.0', generator: 'Create a Horse'}, scene: 0, scenes: [{name: title, nodes: [0]}], nodes: [], buffers: [], bufferViews: [], accessors: [], skins: [], animations: []};
  const view = (a, target) => { const u = new Uint8Array(a.buffer || a, a.byteOffset || 0, a.byteLength), pad = -u.length & 3; J.bufferViews.push({buffer: 0, byteOffset: size, byteLength: u.length, ...(target ? {target} : {})}); bins.push(u); if (pad) bins.push(new Uint8Array(pad)); size += u.length + pad; return J.bufferViews.length - 1; };
  const acc = (bufferView, componentType, count, type, o = {}) => J.accessors.push({bufferView, componentType, count, type, ...o}) - 1;
  // the skeleton: node 0 turns the horse to look forward (+Z), the bones follow
  const at = {}, kids = B.map(() => []), top = []; B.forEach(([, p], i) => p < 0 ? top.push(i + 1) : kids[p].push(i + 1));
  at.back = R.h.back;
  J.nodes.push({name: title, children: [...top], ...(at.back ? {rotation: [0, 1, 0, 0]} : {})}); B.forEach(([name, , translation, rotation, scale], i) => J.nodes.push({name, translation: V3(translation), rotation: Q4(rotation), ...(scale.some(x => Math.abs(x - 1) > 1e-4) ? {scale} : {}), ...(kids[i].length ? {children: kids[i]} : {})}));
  J.skins.push({name: 'Skeleton', inverseBindMatrices: acc(view(new Float32Array(B.flatMap(b => M4(b[5])))), 5126, B.length, 'MAT4'), skeleton: top[0], joints: B.map((_, i) => i + 1)});
  if (L) {
    const mix = m.mixed && await (await fetch('skin?id=' + encodeURIComponent(m.id))).arrayBuffer();       // another horse's hair on this body: where it hangs on the bones comes ready from the app
    const raw = mix || await (await lib(`models/${m.id}.bin`)).arrayBuffer(), nv = mix ? mix.byteLength / 32 : new Uint32Array(raw, 0, 1)[0], V = mix ? null : new Float32Array(raw, 8, nv * 8), W = new Uint8Array(mix || R.b, mix ? 0 : R.o), f = mix ? 1 : R.h.turn ? -1 : 1, H = mix ? new Float32Array(mix, nv * 8, nv * 6) : R.h.pts && new Float32Array(R.b, R.o + nv * 8, nv * 6), prim = [];       // H: the oldest horses lie differently on their skeleton than in the app
    if (!mix && R.b.byteLength - R.o !== nv * (R.h.pts ? 32 : 8)) throw new Error('The skeleton does not fit this model.');
    J.images = []; J.textures = []; J.materials = []; J.samplers = [{magFilter: 9729, minFilter: 9987, wrapS: 10497, wrapT: 10497}];
    for (const x of L) {
      const ids = new Map(), I = []; for (const p of x.parts) for (let i = p.s; i < p.s + p.c; i++) { const t = (i - p.s) % 3, k = M.I[i + (t === 1 ? 1 : t === 2 ? -1 : 0)]; let n = ids.get(k); if (n === undefined) ids.set(k, n = ids.size); I.push(n); }
      const n = ids.size, P = new Float32Array(n * 3), N = new Float32Array(n * 3), T = new Float32Array(n * 2), Q = new Uint8Array(n * 4), Y = new Uint8Array(n * 4), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; if (!n) continue;
      for (const [k, i] of ids) {
        const s = k < nv ? k : M.src[k - nv], o = H ? s * 6 : s * 8, U = H || V, l = Math.hypot(U[o + 3], U[o + 4], U[o + 5]) || 1;
        P.set([-U[o] * f, U[o + 1], U[o + 2] * f], i * 3); if (l === 1 && !U[o + 3] && !U[o + 4] && !U[o + 5]) N[i * 3 + 1] = 1; else N.set([-U[o + 3] * f / l, U[o + 4] / l, U[o + 5] * f / l], i * 3);
        T.set(game ? [M.T0[k * 2], M.T0[k * 2 + 1]] : [M.V[k * 8 + 6], M.V[k * 8 + 7]], i * 2); Q.set(W.subarray(s * 4, s * 4 + 4), i * 4); Y.set(W.subarray(nv * 4 + s * 4, nv * 4 + s * 4 + 4), i * 4); for (let j = 0; j < 3; j++) { lo[j] = Math.min(lo[j], P[i * 3 + j]); hi[j] = Math.max(hi[j], P[i * 3 + j]); }
      }
      J.images.push({name: x.name, mimeType: 'image/png', bufferView: view(new Uint8Array(await x.png.arrayBuffer()))}); J.textures.push({sampler: 0, source: J.images.length - 1}); const t = {index: J.textures.length - 1};
      J.materials.push({name: x.name, doubleSided: !x.body || !!x.cut, pbrMetallicRoughness: {baseColorTexture: t, metallicFactor: 0, roughnessFactor: .85}, ...(x.glow ? {alphaMode: 'BLEND', emissiveTexture: t, emissiveFactor: [1, 1, 1]} : x.cut ? {alphaMode: 'MASK', alphaCutoff: .5} : {})});
      const A = 34962; prim.push({attributes: {POSITION: acc(view(P, A), 5126, n, 'VEC3', {min: lo, max: hi}), NORMAL: acc(view(N, A), 5126, n, 'VEC3'), TEXCOORD_0: acc(view(T, A), 5126, n, 'VEC2'), JOINTS_0: acc(view(Q, A), 5121, n, 'VEC4'), WEIGHTS_0: acc(view(Y, A), 5121, n, 'VEC4', {normalized: true})}, indices: acc(view(new Uint32Array(I), 34963), 5125, I.length, 'SCALAR'), material: J.materials.length - 1});
    }
    J.meshes = prim.map((p, i) => ({name: J.materials[i].name, primitives: [p]})); J.meshes.forEach((x, i) => { J.nodes.push({name: x.name, mesh: i, skin: 0}); J.scenes[0].nodes.push(J.nodes.length - 1); });
  }
  const list = []; if (anims) {
    const node = new Map(B.map((b, i) => [b[0], i + 1])), packs = new Map(), lend = R.h.lend, used = new Set();
    for (const c of [...m.rig, ...m.lend || []]) {
      const s = setOf(c), own = m.rig.includes(c); if (!packs.has(s)) packs.set(s, await open(`anims/${s}.anim`)); const F = packs.get(s), [dur, off, tracks] = F.h[c], base = F.o + off, A = {name: c.slice(s.length + 1), channels: [], samplers: []}, times = new Map(); let far = 0; if (used.has(A.name)) A.name = c; used.add(A.name);
      const time = (n, o) => { const k = o + ':' + n; if (!times.has(k)) { const t = new Float32Array(F.b.slice(base + o, base + o + n * 4)); times.set(k, acc(view(t), 5126, n, 'SCALAR', {min: [t[0]], max: [t[n - 1]]})); } return times.get(k); };
      for (const [bone, r, t, z] of tracks) {
        const i = node.get(bone), x = own ? null : lend.fix[bone]; if (!i || !own && !x) continue;
        for (const [path, k, w] of [['rotation', r, 4], ['translation', t, 3], ['scale', z, 3]]) {
          if (!k || !own && (path === 'scale' || path === 'translation' && bone === lend.bone)) continue; const [n, to, o] = k; let a = w === 4 ? new Int16Array(F.b.slice(base + o, base + o + n * 8)) : new Float32Array(F.b.slice(base + o, base + o + n * 12));
          if (x && w === 4) { for (let j = 0; j < n * 4; j += 4) { const v = mulq(mulq(x[0], [a[j], a[j + 1], a[j + 2], a[j + 3]].map(e => e / 32767)), x[1]), l = Math.hypot(...v) || 1; for (let e = 0; e < 4; e++) a[j + e] = Math.round(v[e] / l * 32767); } }
          if (x && w === 3) { const rest = B[i - 1][2], c2 = x[0]; for (let j = 0; j < n * 3; j += 3) { const v = mulq(mulq(c2, [a[j] - x[2][0], a[j + 1] - x[2][1], a[j + 2] - x[2][2], 0]), [-c2[0], -c2[1], -c2[2], c2[3]]); for (let e = 0; e < 3; e++) a[j + e] = rest[e] + v[e] * lend.k; } }
          if (path !== 'scale') over(a, w);
          if (path === 'translation') far = Math.max(far, Math.hypot(a[n * 3 - 3] - a[0], a[n * 3 - 2] - a[1], a[n * 3 - 1] - a[2]));
          A.samplers.push({input: time(n, to), output: acc(view(a), w === 4 ? 5122 : 5126, n, w === 4 ? 'VEC4' : 'VEC3', w === 4 ? {normalized: true} : {}), interpolation: 'LINEAR'}); A.channels.push({sampler: A.samplers.length - 1, target: {node: i, path}});
        }
      }
      if (!own && A.channels.length) {       // borrowed: the root follows the ground of this animal (rigs.py, fitted)
        const [t, v] = lend.root[c]; far = Math.hypot(...[0, 1, 2].map(j => v[v.length - 3 + j] - v[j])); A.samplers.push({input: acc(view(new Float32Array(t)), 5126, t.length, 'SCALAR', {min: [Math.fround(t[0])], max: [Math.fround(t[t.length - 1])]}), output: acc(view(over(new Float32Array(v), 3)), 5126, t.length, 'VEC3'), interpolation: 'LINEAR'}); A.channels.push({sampler: A.samplers.length - 1, target: {node: node.get(lend.bone), path: 'translation'}});
      }
      if (A.channels.length) { J.animations.push(A); list.push([A.name, dur, own, far]); }
    }
  }
  if (!J.animations.length) delete J.animations; J.buffers.push({byteLength: size});
  const j = new TextEncoder().encode(JSON.stringify(J)), pad = -j.length & 3, H = (n, t) => new Uint32Array([n, t]);
  return {blob: new Blob([new Uint32Array([0x46546C67, 2, 28 + j.length + pad + size]), H(j.length + pad, 0x4E4F534A), j, ' '.repeat(pad), H(size, 0x4E4942), ...bins], {type: 'model/gltf-binary'}), list, bones: B.map(b => b[0])};
}
