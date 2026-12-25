// Create A Horse - takes apart textures from before the oldest horses got a mane and tail of their own (build/split.py)
// Those pictures show body, mane and tail together. M = the model as it is now, O = the one-piece model (its id ends in -1),
// cut = {y: the new hair's style, b: size of the body picture in the game, h: size of the new hair picture}
const LUM = (p, i) => p[i] * .3 + p[i + 1] * .6 + p[i + 2] * .1;
const width = (M, kind) => M.lay[kind] && M.lay[kind].f > 1 ? M.lay[kind].f : 1;
const partOf = (M, cut) => M.info.parts.find(p => p.k === 'hair' && p.y === cut.y), bodies = M => M.info.parts.filter(p => p.k === 'body');
const where = (M, v) => [0, 1, 2].map(k => Math.round(M.V[v * 8 + k] * 2000)).join();
const corners = (M, t) => [M.I[t], M.I[t + 1], M.I[t + 2]];
// every triangle now -> the same triangle on the one-piece model
function pairs(M, O, L) {
  const S = new Map(); for (const p of O.info.parts) if (p.k === 'body') for (let t = p.s; t < p.s + p.c; t += 3) { const c = corners(O, t), k = c.map(v => where(O, v)).join('|'); if (!S.has(k)) S.set(k, []); S.get(k).push(c); }
  return L.map(({t, hair}) => { const c = corners(M, t), A = S.get(c.map(v => where(M, v)).join('|')) || []; if (hair || A.length < 2) return [c, A.length > 1 ? A.shift() : A[0] || null]; const i = A.findIndex(o => o.every((v, k) => Math.abs(O.T0[v * 2] - M.T0[c[k] * 2]) + Math.abs(O.T0[v * 2 + 1] - M.T0[c[k] * 2 + 1]) < 1e-3)); return [c, A[i < 0 ? 0 : i]]; });
}
// how wide the picture is, in pictures of the game: 1 = the game's own, else both sides have their place
export function widthOf(x, M, O, cut) { const r = x.w / x.h / (cut.b[0] / cut.b[1]); return [1, width(O, 'body'), width(M, 'body')].reduce((a, f) => Math.abs(Math.log(r / f)) < Math.abs(Math.log(r / a)) - 1e-6 ? f : a, 1); }
// does the picture show hair where the one-piece texture has it? Taken-apart body textures are smooth there
export function onePiece(x, M, O, cut) {
  const f = widthOf(x, M, O, cut), W = x.w / f, p = partOf(M, cut), L = []; for (let t = p.s; t < p.s + p.c; t += 3) L.push({t, hair: true}); let n = 0, sum = 0; const D = Math.max(1, Math.round(x.h / cut.b[1]));
  for (const [, o] of pairs(M, O, L)) if (o) for (let a = 1; a < 6; a++) for (let b = 1; a + b < 7; b++) { const w = [a / 7, b / 7, 1 - (a + b) / 7], X = Math.floor(o.reduce((s, v, k) => s + O.T0[v * 2] * w[k], 0) * W), Y = Math.floor(o.reduce((s, v, k) => s + O.T0[v * 2 + 1] * w[k], 0) * x.h); if (X < D || Y < D || X >= W - D || Y >= x.h - D) continue; const i = (Y * x.w + X) * 4, c = 2 * LUM(x.px, i); sum += Math.abs(c - LUM(x.px, i - 4 * D) - LUM(x.px, i + 4 * D)) + Math.abs(c - LUM(x.px, i - 4 * D * x.w) - LUM(x.px, i + 4 * D * x.w)); n++; }
  return {is: n > 0 && sum / n > LIMIT, v: n ? sum / n : 0};
}
export const LIMIT = 3;
// colours for the unused rest of the picture: what is around it, running out softly
function rest(P, D, W, H) {
  const L = [[Float32Array.from({length: W * H * 5}, (_, i) => { const j = i / 5 | 0, k = i % 5; return D[j] < 1e9 ? k < 4 ? P[j * 4 + k] : 1 : 0; }), W, H]];
  while (L.at(-1)[1] > 1 || L.at(-1)[2] > 1) { const [a, w, h] = L.at(-1), X = Math.max(1, w >> 1), Y = Math.max(1, h >> 1), b = new Float32Array(X * Y * 5); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 5, j = (Math.min(Y - 1, y >> 1) * X + Math.min(X - 1, x >> 1)) * 5; for (let k = 0; k < 5; k++) b[j + k] += a[i + k]; } for (let j = 4; j < b.length; j += 5) if (b[j] > 1) { for (let k = 0; k < 4; k++) b[j - 4 + k] /= b[j]; b[j] = 1; } L.push([b, X, Y]); }
  for (let l = L.length - 2; l >= 0; l--) { const [a, w, h] = L[l], [b, X, Y] = L[l + 1]; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 5; if (a[i + 4]) continue; const fx = Math.min(X - 1, Math.max(0, x / 2 - .25)), fy = Math.min(Y - 1, Math.max(0, y / 2 - .25)), x0 = Math.floor(fx), y0 = Math.floor(fy), x1 = Math.min(X - 1, x0 + 1), y1 = Math.min(Y - 1, y0 + 1), u = fx - x0, v = fy - y0; for (let k = 0; k < 4; k++) a[i + k] = (b[(y0 * X + x0) * 5 + k] * (1 - u) + b[(y0 * X + x1) * 5 + k] * u) * (1 - v) + (b[(y1 * X + x0) * 5 + k] * (1 - u) + b[(y1 * X + x1) * 5 + k] * u) * v; a[i + 4] = 1; } }
  const a = L[0][0]; for (let j = 0; j < W * H; j++) if (D[j] >= 1e9) for (let k = 0; k < 4; k++) P[j * 4 + k] = a[j * 5 + k] + .5;
}
function draw(x, f, M, O, T, W, H) {
  const P = new Uint8Array(W * H * 4), D = new Float32Array(W * H).fill(1e9), R = 6 * H / 512 + 2, s = x.px, w = x.w, h = x.h;
  for (const [c, o] of T) {
    if (!o) continue;       // a new triangle that closes the body under the hair: takes the colours around it
    // where the colours come from: the game's place, or the triangle's own place in a picture with both sides
    const src = o.map(v => f > 1 ? [O.V[v * 8 + 6], O.V[v * 8 + 7]] : [O.T0[v * 2], O.T0[v * 2 + 1]]);
    const A = c.map(v => [M.V[v * 8 + 6] * W, M.V[v * 8 + 7] * H]), S = src.map(q => [q[0] * w, q[1] * h]), d = (A[1][0] - A[0][0]) * (A[2][1] - A[0][1]) - (A[2][0] - A[0][0]) * (A[1][1] - A[0][1]); if (Math.abs(d) < 1e-3) continue;
    const e = [0, 1, 2].map(k => { const a = A[(k + 1) % 3], b = A[(k + 2) % 3], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return Math.abs(d) / l; });       // height over each side
    const lo = k => Math.floor(Math.min(...A.map(q => q[k])) - R), hi = k => Math.ceil(Math.max(...A.map(q => q[k])) + R);
    for (let y = Math.max(0, lo(1)); y < Math.min(H, hi(1)); y++) for (let X = Math.max(0, lo(0)); X < Math.min(W, hi(0)); X++) {
      const px = X + .5, py = y + .5, b = ((px - A[0][0]) * (A[2][1] - A[0][1]) - (A[2][0] - A[0][0]) * (py - A[0][1])) / d, g = ((A[1][0] - A[0][0]) * (py - A[0][1]) - (px - A[0][0]) * (A[1][1] - A[0][1])) / d, a = 1 - b - g, z = Math.max(0, -a * e[0], -b * e[1], -g * e[2]); const j = y * W + X; if (z > R || z >= D[j]) continue;
      const u = Math.min(w - 1, Math.max(0, S[0][0] * a + S[1][0] * b + S[2][0] * g - .5)), v = Math.min(h - 1, Math.max(0, S[0][1] * a + S[1][1] * b + S[2][1] * g - .5)), x0 = Math.floor(u + 1e-3), y0 = Math.floor(v + 1e-3), x1 = Math.min(w - 1, x0 + 1), y1 = Math.min(h - 1, y0 + 1), p = Math.max(0, u - x0), q = Math.max(0, v - y0); D[j] = z;
      for (let k = 0; k < 4; k++) P[j * 4 + k] = (s[(y0 * w + x0) * 4 + k] * (1 - p) + s[(y0 * w + x1) * 4 + k] * p) * (1 - q) + (s[(y1 * w + x0) * 4 + k] * (1 - p) + s[(y1 * w + x1) * 4 + k] * p) * q + .5;
    }
  }
  rest(P, D, W, H); return {px: P, w: W, h: H};
}
// one picture -> [body, hair], in the layout the app uses now
export function split(x, M, O, cut) {
  const f = widthOf(x, M, O, cut), hp = partOf(M, cut), tri = (L, hair) => L.flatMap(p => Array.from({length: p.c / 3}, (_, i) => ({t: p.s + i * 3, hair}))), k = x.h / cut.b[1], H = Math.max(1, Math.round(cut.h[1] * k));
  return [draw(x, f, M, O, pairs(M, O, tri(bodies(M), false)), Math.round(cut.b[0] * k * width(M, 'body')), x.h), draw(x, f, M, O, pairs(M, O, tri([hp], true)), Math.round(cut.h[0] * k * width(M, 'hair')), H)];
}
