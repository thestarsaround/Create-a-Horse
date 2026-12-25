// Create A Horse - gives every side of a horse its own piece of the picture
// In the game many horses use one piece of the picture for the left and the right side (or for all four legs). Here the second one gets a place of its own,
// to the right of the original picture, turned over like a mirror image. The original picture keeps its place and size, so nothing looks different until it is painted.
// layout = {f: how many times wider the picture gets, page: the whole picture once more, turned over, rects: single pieces [from x, y, width, height, to x, y, turned over], in 1/64 of the picture}
export const LAYOUT = 1;   // written into saved paintings; paintings without it still have the game's layout
const U = 64;
const real = (V, I, t) => { const [a, b, c] = [0, 1, 2].map(k => I[t + k] * 8), d = (p, q) => [0, 1, 2].map(k => V[p + k] - V[q + k]), u = d(b, a), v = d(c, a); return Math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]); };   // size on the horse itself
function islands(V, I, parts, G) {
  const T = []; for (const p of parts) for (let t = p.s; t < p.s + p.c; t += 3) T.push(t); const n = T.length, par = new Int32Array(n), S = new Int8Array(n), E = new Map(), ids = new Map(), W = new Int32Array(V.length / 8).fill(-1);
  for (let i = 0; i < n; i++) par[i] = i; const f = x => { while (par[x] !== x) x = par[x] = par[par[x]]; return x; };
  const weld = v => { if (W[v] < 0) { const o = v * 8, k = [V[o] * 1e3, V[o + 1] * 1e3, V[o + 2] * 1e3, V[o + 6] * 8e3, V[o + 7] * 8e3].map(Math.round).join(); let q = ids.get(k); if (q === undefined) ids.set(k, q = ids.size); W[v] = q; } return W[v]; };
  for (let i = 0; i < n; i++) {
    const a = I[T[i]], b = I[T[i] + 1], c = I[T[i] + 2], u = (v, k) => V[v * 8 + 6 + k], A = (u(b, 0) - u(a, 0)) * (u(c, 1) - u(a, 1)) - (u(c, 0) - u(a, 0)) * (u(b, 1) - u(a, 1)); S[i] = Math.sign(A);
    const w = [weld(a), weld(b), weld(c)]; for (let k = 0; k < 3; k++) { const x = w[k], y = w[(k + 1) % 3], e = (Math.min(x, y) * 1048576 + Math.max(x, y)) * 4 + S[i] + 1, o = E.get(e); if (o === undefined) E.set(e, i); else par[f(i)] = f(o); }
  }
  const M = new Map(); for (let i = 0; i < n; i++) { const r = f(i); let j = M.get(r); if (!j) M.set(r, j = {t: [], s: S[i], x: 0, a: 0, r: 0, lo: [9, 9], hi: [-9, -9]}); j.t.push(T[i]); }
  for (const j of M.values()) {
    const C = new Set(); for (const t of j.t) {
      const x = [0, 1, 2].map(k => V[I[t + k] * 8 + 6]), y = [0, 1, 2].map(k => V[I[t + k] * 8 + 7]), D = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]); j.a += Math.abs(D); j.r += real(V, I, t); j.x += Math.abs(D) * (V[I[t] * 8] + V[I[t + 1] * 8] + V[I[t + 2] * 8]) / 3;
      const x0 = Math.min(...x), x1 = Math.max(...x), y0 = Math.min(...y), y1 = Math.max(...y); j.lo = [Math.min(j.lo[0], x0), Math.min(j.lo[1], y0)]; j.hi = [Math.max(j.hi[0], x1), Math.max(j.hi[1], y1)]; if (!D) continue;
      for (let r = Math.ceil(y0 * G - .5); r + .5 <= y1 * G; r++) for (let q = Math.ceil(x0 * G - .5); q + .5 <= x1 * G; q++) { const u = (q + .5) / G, v = (r + .5) / G, b = ((u - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (v - y[0])) / D, c = ((x[1] - x[0]) * (v - y[0]) - (u - x[0]) * (y[1] - y[0])) / D; if (b >= 0 && c >= 0 && b + c <= 1) C.add((r % G + G) % G * G + (q % G + G) % G); }
    } j.x /= j.a || 1; j.C = C;
  }
  return [...M.values()];
}
const over = (C, P) => { let n = 0; for (const c of C) if (P.has(c)) n++; return n; }, put = (C, P) => { for (const c of C) P.add(c); };
// pieces that would share a place with an earlier one: [on the turned-over copy, in a place of their own]
function body(V, I, parts) {
  const G = 512, J = islands(V, I, parts, G), eps = 1e-3; J.sort((a, b) => (a.x > eps) - (b.x > eps) || b.a - a.a); const P0 = new Set(), P1 = new Set(), second = [], extra = [], out = j => j.lo[0] < -.004 || j.lo[1] < -.004 || j.hi[0] > 1.004 || j.hi[1] > 1.004, few = j => Math.max(6, j.C.size * .04);
  // slivers that are next to nothing on the horse but run across the whole picture stay where they are
  const thin = J.reduce((s, j) => s + j.r, 0) / (J.reduce((s, j) => s + j.a, 0) || 1) * .02, twice = [];
  for (const j of J) { if (j.r < j.a * thin) continue; if (out(j)) extra.push(j); else if (over(j.C, P0) <= few(j)) put(j.C, P0); else twice.push(j); }
  for (const j of twice.sort((a, b) => b.a - a.a)) if (over(j.C, P1) <= few(j)) { put(j.C, P1); second.push(j); } else extra.push(j);
  const main = Math.sign(J.reduce((s, j) => s + (second.includes(j) || extra.includes(j) ? 0 : j.s * j.a), 0)) || 1; const paged = () => { const Q = new Set(); for (const c of P1) Q.add(Math.floor(c / G / G * U) * U + U - 1 - Math.floor(c % G / G * U)); return room(extra, main, Q); };
  let page = P1.size > P0.size * .45, R = page ? paged() : room([...second, ...extra], main); if (!page && R.w >= U) { page = true; R = paged(); } return {page, second: page ? second : [], R};
}
// finds a place for the single pieces, as far left as possible: in what is still free on the turned-over copy (used = its cells), then beside it
function room(L, main, used) {
  const B = L.map(j => { const x0 = Math.floor(j.lo[0] * U - .35), y0 = Math.floor(j.lo[1] * U - .35), x1 = Math.ceil(j.hi[0] * U + .35), y1 = Math.min(Math.ceil(j.hi[1] * U + .35), y0 + U); return {j, x: x0, y: y0, w: x1 - x0, h: y1 - y0, flip: j.s === -main ? 1 : 0}; }).sort((a, b) => b.w * b.h - a.w * a.h), O = new Set(); let w = used ? U : 0;
  for (const c of used || []) for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) { const x = c % U + a, y = Math.floor(c / U) + b; if (x >= 0 && y >= 0 && x < U && y < U) O.add(x * U + y); }
  for (const b of B) for (let x = 0, ok = false; !ok; x++) for (let y = 0; y + b.h <= U && !ok; y++) { ok = true; for (let i = 0; i < b.w && ok; i++) for (let k = 0; k < b.h; k++) if (O.has((x + i) * U + y + k)) { ok = false; break; } if (ok) { b.dx = x; b.dy = y; w = Math.max(w, x + b.w); for (let i = 0; i < b.w; i++) for (let k = 0; k < b.h; k++) O.add((x + i) * U + y + k); } }
  return {w, B};
}
// hair: locks reuse the same strands many times; only what the right side shares with the left gets a place of its own
function hair(V, I, parts) {
  const second = []; let q = 0; for (const p of parts) { const J = islands(V, I, [p], 256), L = new Set(), S = []; for (const j of J) if (j.x <= 1e-3) put(j.C, L); let a = 0; for (const j of J) if (j.x > 1e-3 && over(j.C, L) > Math.max(3, j.C.size * .04)) { S.push(j); a += over(j.C, L); } q = Math.max(q, a / Math.max(1, L.size)); second.push(...S); } return q >= .15 ? second : [];
}
// changes the corners of a model to the new layout. solo: pieces with a picture of their own (flowers and the like), which stay as they are. Returns {V, I, T0: the places on the game's own picture, lay: {body, hair}}
export function unfold(V, I, parts, solo = []) {
  const nv = V.length / 8, D = [], N = new Uint32Array(I), lay = {}, made = new Map(), add = (v, key, g) => { const k = v + key * 4194304; let n = made.get(k); if (n === undefined) { made.set(k, n = nv + D.length); D.push([v, g(V[v * 8 + 6], V[v * 8 + 7])]); } return n; }, scale = new Float32Array(nv).fill(1); let key = 0;
  for (const kind of ['body', 'hair']) {
    const L = parts.filter(p => p.k === kind); if (!L.length) continue; const s = kind === 'body' ? body(V, I, L.filter(p => !solo.includes(p))) : {second: hair(V, I, L), R: {w: 0, B: []}}; if (kind === 'hair') s.page = !!s.second.length;
    const f = kind === 'hair' ? 1 + !!s.page : 1 + s.R.w / U, base = 1; lay[kind] = {f, page: s.page, rects: s.R.B.map(b => [b.x, b.y, b.w, b.h, base * U + b.dx, b.dy, b.flip])}; if (f === 1) continue; key++;
    const go = (j, g) => { for (const t of j.t) for (let k = 0; k < 3; k++) N[t + k] = add(I[t + k], key, g); key++; };
    if (s.page) { const g = (u, v) => [(2 - u) / f, v]; for (const j of s.second) { go(j, g); key--; } key++; }
    s.R.B.forEach(b => go(b.j, (u, v) => [(base + (b.dx + (b.flip ? b.x + b.w - u * U : u * U - b.x)) / U) / f, (b.dy + v * U - b.y) / U]));
    for (const p of L) for (let i = p.s; i < p.s + p.c; i++) if (N[i] < nv) scale[N[i]] = f;
  }
  const O = new Float32Array((nv + D.length) * 8), T0 = new Float32Array((nv + D.length) * 2); O.set(V); for (let i = 0; i < nv; i++) { T0[i * 2] = V[i * 8 + 6]; T0[i * 2 + 1] = V[i * 8 + 7]; O[i * 8 + 6] /= scale[i]; }
  D.forEach(([v, q], i) => { const o = (nv + i) * 8; O.set(V.subarray(v * 8, v * 8 + 6), o); O[o + 6] = q[0]; O[o + 7] = q[1]; T0[(nv + i) * 2] = V[v * 8 + 6]; T0[(nv + i) * 2 + 1] = V[v * 8 + 7]; });
  return {V: O, I: N, T0, lay, src: D.map(d => d[0])};
}
