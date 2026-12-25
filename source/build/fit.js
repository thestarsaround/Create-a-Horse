// Lays the Sims 4 horse's coat layout over one of our horses, so its stencils land on the same body parts.
// fit(source, mesh, ranges) -> [u, v] for every corner of the mesh (both 0..65535). Everything is in the engine's space: the horse looks towards -z.
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], len = a => Math.hypot(...a);
function surface(V, I) {   // V = positions [[x,y,z]]
  const T = []; for (let i = 0; i < I.length; i += 3) { const a = V[I[i]], b = V[I[i + 1]], c = V[I[i + 2]], n = cross(sub(b, a), sub(c, a)), l = len(n); if (l > 1e-12) T.push({i, a, b, c, n: n.map(x => x / l), area: l}); }
  return T;
}
function grid(T, s) {
  const G = new Map(), k = (x, y, z) => (x + 512) * 1048576 + (y + 512) * 1024 + z + 512;
  T.forEach((t, j) => { const lo = [0, 1, 2].map(k => Math.floor(Math.min(t.a[k], t.b[k], t.c[k]) / s)), hi = [0, 1, 2].map(k => Math.floor(Math.max(t.a[k], t.b[k], t.c[k]) / s)); for (let x = lo[0]; x <= hi[0]; x++) for (let y = lo[1]; y <= hi[1]; y++) for (let z = lo[2]; z <= hi[2]; z++) { const q = k(x, y, z); let L = G.get(q); if (!L) G.set(q, L = []); L.push(j); } });
  let mark = new Int32Array(T.length), tick = 0;
  return (p, n, lim, max = 14) => { const c = p.map(x => Math.floor(x / s)); let best = null, bd = 1e9; tick++;
    for (let r = 0; r <= max; r++) { if (best && bd < (r - 1) * s) break; for (let x = c[0] - r; x <= c[0] + r; x++) for (let y = c[1] - r; y <= c[1] + r; y++) for (let z = c[2] - r; z <= c[2] + r; z++) { if (Math.max(Math.abs(x - c[0]), Math.abs(y - c[1]), Math.abs(z - c[2])) !== r) continue; const L = G.get(k(x, y, z)); if (L) for (const j of L) { if (mark[j] === tick) continue; mark[j] = tick; const t = T[j]; if (n && dot(n, t.n) < lim) continue; const h = near(p, t); if (h.d < bd) { bd = h.d; best = h; best.t = t; } } } }
    return best; };
}
function near(p, {a, b, c}) {   // closest point of a triangle, as weights
  const ab = sub(b, a), ac = sub(c, a), ap = sub(p, a), d1 = dot(ab, ap), d2 = dot(ac, ap); let w; const out = (x, y, z) => { const q = [0, 1, 2].map(k => a[k] * x + b[k] * y + c[k] * z); return {w: [x, y, z], q, d: len(sub(p, q))}; };
  if (d1 <= 0 && d2 <= 0) return out(1, 0, 0); const bp = sub(p, b), d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) return out(0, 1, 0); const vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) { w = d1 / (d1 - d3); return out(1 - w, w, 0); }
  const cp = sub(p, c), d5 = dot(ab, cp), d6 = dot(ac, cp); if (d6 >= 0 && d5 <= d6) return out(0, 0, 1); const vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) { w = d2 / (d2 - d6); return out(1 - w, 0, w); }
  const va = d3 * d6 - d5 * d4; if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { w = (d4 - d3) / (d4 - d3 + d5 - d6); return out(0, 1 - w, w); } const k = 1 / (va + vb + vc); return out(1 - vb * k - vc * k, vb * k, vc * k);
}
function plane(p, {a, b, c}) { const u = sub(b, a), v = sub(c, a), w = sub(p, a), uu = dot(u, u), uv = dot(u, v), vv = dot(v, v), wu = dot(w, u), wv = dot(w, v), D = uu * vv - uv * uv || 1e-12, x = (vv * wu - uv * wv) / D, y = (uu * wv - uv * wu) / D; return [1 - x - y, x, y]; }
// the same places on every horse: hooves, belly, back, rump, chest, nose, ears
export function marks(P, legs) {   // legs = the four legs of a horse that was modelled while walking
  const most = (L, f, s) => L.reduce((m, p) => s * f(p) > s * m ? f(p) : m, -s * 1e9), H = most(P.filter(p => Math.abs(p[0]) < .35), p => p[1], 1), low = P.filter(p => p[1] < .07 * H && Math.abs(p[0]) < .6), mz = (most(low, p => p[2], -1) + most(low, p => p[2], 1)) / 2, avg = L => [0, 1, 2].map(k => L.reduce((s, p) => s + p[k], 0) / Math.max(1, L.length)), M = {};
  for (const [n, sx, f] of [['fl', 1, 1], ['fr', -1, 1], ['hl', 1, 0], ['hr', -1, 0]]) { const L = low.filter(p => p[0] * sx > 0 && (p[2] < mz) === !!f); if (!L.length) return null; M[n] = avg(L); M[n][1] = 0; }
  let F = (M.fl[2] + M.fr[2]) / 2, B = (M.hl[2] + M.hr[2]) / 2; if (legs) { F = (legs.fl[3][2] + legs.fr[3][2]) / 2; B = most(P.filter(p => p[1] > .44 * H && p[1] < .68 * H), p => p[2], 1) - .11; } const at = t => F + (B - F) * t, band = (z, w = .07) => P.filter(p => Math.abs(p[2] - z) < w * (B - F) + .02 && Math.abs(p[0]) < .45), middle = (w, x) => band(at(.5), w).filter(p => Math.abs(p[0]) < x), tall = L => L.length && most(L, p => p[1], 1) - most(L, p => p[1], -1) > .35; let mid = middle(.07, .12); if (!tall(mid)) mid = middle(.14, .2); if (!tall(mid)) mid = middle(.2, .45);
  const top = L => L.reduce((a, p) => p[1] > a[1] ? p : a), bot = L => L.reduce((a, p) => p[1] < a[1] ? p : a); M.belly = bot(mid); M.back = top(mid); const yb = M.belly[1], yt = M.back[1], ym = (yb + yt) / 2;
  const core = P.filter(p => Math.abs(p[0]) < .2 && p[1] > yb && p[1] < yt); M.rump = core.filter(p => p[2] < B + .3 * (B - F)).reduce((a, p) => p[2] > a[2] ? p : a); M.chest = core.filter(p => p[1] < yb + .75 * (yt - yb) && p[2] > F - .34 * (B - F)).reduce((a, p) => p[2] < a[2] ? p : a);
  const wide = band(at(.5), .1); M.wl = wide.reduce((a, p) => p[0] > a[0] ? p : a); M.wr = wide.reduce((a, p) => p[0] < a[0] ? p : a); M.croup = top(band(at(.95)).filter(p => Math.abs(p[0]) < .12)); M.withers = top(band(at(.12)).filter(p => Math.abs(p[0]) < .12));
  const head = P.filter(p => Math.abs(p[0]) < .25 && p[1] > yb && p[2] < M.chest[2] + .1); M.nose = head.reduce((a, p) => p[2] - .35 * p[1] * 0 < a[2] ? p : a); M.ears = top(head);
  for (const n of ['belly', 'back', 'rump', 'chest', 'croup', 'withers', 'nose', 'ears']) M[n] = [0, M[n][1], M[n][2]]; for (const n of ['wl', 'wr']) M[n] = [M[n][0], ym, at(.5)];
  for (const n of ['fl', 'fr', 'hl', 'hr']) { const f = M[n], L = P.filter(p => Math.abs(p[1] - yb * .5) < .05 * H && p[0] * f[0] > 0 && (p[2] < (F + B) / 2) === (n[0] === 'f') && Math.abs(p[0]) < .5); if (L.length) M[n + 'k'] = avg(L).map((x, k) => k === 1 ? yb * .5 : x); }
  if (legs) for (const n in legs) { delete M[n]; delete M[n + 'k']; legs[n].forEach((p, i) => M[n + i] = p); }
  return M;
}
// each leg by itself: its middle at four heights
function legsOf(P, nb) {
  const top = .78, seen = new Set(), L = []; P.forEach((p, i) => { if (p[1] > top || seen.has(i)) return; const g = [], st = [i]; seen.add(i); while (st.length) { const q = st.pop(); g.push(P[q]); for (const n of nb[q]) if (!seen.has(n) && P[n][1] <= top) { seen.add(n); st.push(n); } } if (g.length >= 30) L.push(g); }); if (L.length !== 4) return null;
  const mid = g => [0, 1, 2].map(k => g.reduce((s, p) => s + p[k], 0) / g.length), out = {}; for (const [s, sx] of [['l', 1], ['r', -1]]) { const G = L.filter(g => mid(g)[0] * sx > 0).sort((a, b) => mid(a)[2] - mid(b)[2]); if (G.length !== 2) return null; G.forEach((g, i) => { out['fh'[i] + s] = [[0, .12], [.12, .3], [.4, .6], [.6, .78]].map(([a, b]) => mid(g.filter(p => p[1] >= a && p[1] <= b))); }); }
  return Object.values(out).flat(2).every(Number.isFinite) ? out : null;
}
function solve(A, b) { const n = A.length; for (let i = 0; i < n; i++) { let p = i; for (let j = i + 1; j < n; j++) if (Math.abs(A[j][i]) > Math.abs(A[p][i])) p = j; [A[i], A[p]] = [A[p], A[i]]; [b[i], b[p]] = [b[p], b[i]]; for (let j = i + 1; j < n; j++) { const f = A[j][i] / A[i][i]; if (f) { for (let k = i; k < n; k++) A[j][k] -= f * A[i][k]; for (let k = 0; k < 3; k++) b[j][k] -= f * b[i][k]; } } } for (let i = n - 1; i >= 0; i--) for (let k = 0; k < 3; k++) { let s = b[i][k]; for (let j = i + 1; j < n; j++) s -= A[i][j] * b[j][k]; b[i][k] = s / A[i][i]; } return b; }
function bend(A, B) {   // smooth bend that takes every point of A to its partner in B
  const n = A.length, M = [...Array(n + 4)].map((_, i) => [...Array(n + 4)].map((_, j) => i < n && j < n ? len(sub(A[i], A[j])) + (i === j ? 1e-4 : 0) : i < n ? (j === n ? 1 : A[i][j - n - 1]) : j < n ? (i === n ? 1 : A[j][i - n - 1]) : 0)), w = solve(M, [...B.map(p => [...p]), [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]]);
  return p => [0, 1, 2].map(k => w[n][k] + w[n + 1][k] * p[0] + w[n + 2][k] * p[1] + w[n + 3][k] * p[2] + A.reduce((s, a, i) => s + w[i][k] * len(sub(p, a)), 0));
}
export function fit(src, M, ranges) {
  const SV = [], SU = []; for (let i = 0; i < src.V.length; i += 8) { SV.push(src.V.slice(i, i + 3)); SU.push(src.V.slice(i + 6, i + 8)); } const ST = surface(SV, src.I), find = grid(ST, .06);
  const idx = []; for (const r of ranges) for (let i = r.s; i < r.s + r.c; i++) idx.push(i); const weld = new Map(), id = {}, P = [], N = []; for (const i of idx) { const v = M.I[i]; if (id[v] !== undefined) continue; const p = [M.V[v * 8], M.V[v * 8 + 1], M.V[v * 8 + 2]], k = p.map(x => Math.round(x * 2000)).join(); if (!weld.has(k)) { weld.set(k, P.length); P.push(p); N.push([0, 0, 0]); } const j = weld.get(k); id[v] = j; for (let a = 0; a < 3; a++) N[j][a] += M.V[v * 8 + 3 + a]; }
  const J = idx.map(i => id[M.I[i]]), adj = P.map(() => new Set()); for (let t = 0; t < J.length; t += 3) for (const [a, b] of [[0, 1], [1, 2], [2, 0]]) { adj[J[t + a]].add(J[t + b]); adj[J[t + b]].add(J[t + a]); } const nb = adj.map(s => [...s]);
  // which way do the triangles face?
  let turn = 0; for (let t = 0; t < J.length; t += 3) { const [a, b, c] = [P[J[t]], P[J[t + 1]], P[J[t + 2]]]; turn += dot(cross(sub(b, a), sub(c, a)), N[J[t]]); } turn = Math.sign(turn) || 1;
  const la = legsOf(P, nb), walks = la && (Math.abs(la.hl[0][2] - la.hr[0][2]) > .5 || Math.abs(la.fl[0][2] - la.fr[0][2]) > .5);
  let lb = null; if (walks) { const at = new Map(), Z = [], A = [], g = SV.map(p => { const k = p.map(x => Math.round(x * 2000)).join(); if (!at.has(k)) { at.set(k, Z.length); Z.push(p); A.push(new Set()); } return at.get(k); }); for (let i = 0; i < src.I.length; i += 3) { const t = [0, 1, 2].map(k => g[src.I[i + k]]); for (const x of t) for (const y of t) if (x !== y) A[x].add(y); } lb = legsOf(Z, A); }
  const a = marks(P, lb && la), b = marks(SV, lb); if (!a) return null; const K = Object.keys(a).filter(k => b[k]), f = bend(K.map(k => a[k]), K.map(k => b[k])), Q = P.map(f);
  const steps = 34; let err = 0; for (let s = 0; s < steps; s++) {
    const n = Q.map(() => [0, 0, 0]); for (let t = 0; t < J.length; t += 3) { const [x, y, z] = [J[t], J[t + 1], J[t + 2]], c = cross(sub(Q[y], Q[x]), sub(Q[z], Q[x])); for (const q of [x, y, z]) for (let k = 0; k < 3; k++) n[q][k] += c[k] * turn; } n.forEach(v => { const l = len(v) || 1; v[0] /= l; v[1] /= l; v[2] /= l; });
    let D = Q.map((q, i) => { const h = find(q, n[i], .25, 8); return h ? sub(h.q, q) : null; }); if (s === steps - 1) err = D.reduce((x, d) => x + (d ? len(d) : .3), 0) / D.length;
    const far = .5 - .35 * s / steps; D = D.map(d => d && len(d) < far ? d : null); let W = D.map(d => d ? 1 : 0); D = D.map(d => d || [0, 0, 0]);
    const R = Math.round(40 * (1 - s / steps)) + 2; for (let r = 0; r < R; r++) { const E = D.map((d, i) => { const o = [d[0] * W[i], d[1] * W[i], d[2] * W[i]]; let w = W[i]; for (const j of nb[i]) { w += W[j]; o[0] += D[j][0] * W[j]; o[1] += D[j][1] * W[j]; o[2] += D[j][2] * W[j]; } return w > 1e-6 ? [o[0] / w, o[1] / w, o[2] / w] : [0, 0, 0]; }); W = W.map((w, i) => { let s = w; for (const j of nb[i]) s += W[j]; return s / (nb[i].length + 1); }); D = E; }
    const g = s < 4 ? .6 : .8; Q.forEach((q, i) => { for (let k = 0; k < 3; k++) q[k] += D[i][k] * g; });
  }
  const n = Q.map(() => [0, 0, 0]), out = new Uint16Array(M.I.length * 2); for (let t = 0; t < J.length; t += 3) { const [x, y, z] = [J[t], J[t + 1], J[t + 2]], c = cross(sub(Q[y], Q[x]), sub(Q[z], Q[x])); for (const q of [x, y, z]) for (let k = 0; k < 3; k++) n[q][k] += c[k] * turn; }
  const uv = (t, w) => { const [A, B, C] = [0, 1, 2].map(k => SU[src.I[t.i + k]]); return [0, 1].map(k => A[k] * w[0] + B[k] * w[1] + C[k] * w[2]); }; let torn = 0;
  const V = Q.map((q, i) => { const l = len(n[i]) || 1, h = find(q, n[i].map(x => x / l), .1, 10) || find(q, null, 0, 14); return h && uv(h.t, h.w); });
  for (let t = 0; t < J.length; t += 3) { const C = [J[t], J[t + 1], J[t + 2]]; let U = C.map(j => V[j] || [0, 0]); const q = C.map(j => Q[j]), span = Math.max(...[[0, 1], [1, 2], [2, 0]].map(([a, b]) => Math.hypot((U[a][0] - U[b][0]) * 2, U[a][1] - U[b][1]))), size = Math.max(len(sub(q[0], q[1])), len(sub(q[1], q[2])), len(sub(q[2], q[0])));
    if (span > size * .62 + .012) { torn++; const m = [0, 1, 2].map(k => (q[0][k] + q[1][k] + q[2][k]) / 3), c = cross(sub(q[1], q[0]), sub(q[2], q[0])).map(x => x * turn), l = len(c) || 1, h = find(m, c.map(x => x / l), .1, 10) || find(m, null, 0, 14); if (h) { const mid = uv(h.t, h.w); U = q.map(p => { const x = uv(h.t, plane(p, h.t)), d = [x[0] - mid[0], x[1] - mid[1]], L = Math.hypot(d[0] * 2, d[1]), lim = size * .62 + .012; return L > lim ? mid.map((v, k) => v + d[k] * lim / L) : x; }); } }
    for (let k = 0; k < 3; k++) { const i = idx[t + k]; out[i * 2] = Math.round(Math.min(1, Math.max(0, U[k][0])) * 65535); out[i * 2 + 1] = Math.round(Math.min(1, Math.max(0, U[k][1])) * 65535); } }
  return {uv: out, err, torn: torn / (J.length / 3), points: P.length};
}
