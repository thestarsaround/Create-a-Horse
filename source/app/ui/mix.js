// The mane and tail of one horse on the body of another. A mixed model is called "<body>~<hair>" and works like any other model
import {unfold} from './unfold.js';
const kept = p => p.k === 'body' || /wing|floof/i.test(p.n), worn = p => p.k === 'hair' && !/wing|floof/i.test(p.n), corners = m => Math.max(...m.parts.map(p => p.s + p.c));
const NOHAIR = /^(foal|yulegoat|cow|stag|reindeer|moose|genbear|bouncy)/;             // hair is swapped between horses, donkeys and mules only; foals have a skeleton of their own
export const hasHair = m => !NOHAIR.test(m.id) && m.parts.some(worn), takesHair = m => !NOHAIR.test(m.id) && !/-1$/.test(m.id), bodyId = id => id.split('~')[0], hairId = id => id.split('~').pop();
// all models by name; mixed ones are made when somebody asks for them
export function models(L) {
  const T = Object.fromEntries(L.map(m => [m.id, m])); return new Proxy(T, {get(T, id) { if (typeof id !== 'string' || id in T || !id.includes('~')) return T[id]; const [b, h] = id.split('~').map(k => T[k]); if (!b || !h) return undefined; return T[id] = entry(b, h); }, ownKeys: T => Reflect.ownKeys(T).filter(k => !k.includes('~'))});
}
function entry(B, H) {
  const n = corners(B), {cut, ...b} = B, own = new Map(), k = B.parts.map((p, i) => kept(p) ? i : -1).filter(i => i >= 0), w = H.parts.map((p, i) => worn(p) ? i : -1).filter(i => i >= 0);
  const at = i => k.indexOf(i), body = B.body.map(e => e.o ? {...e, o: e.o.map(at).filter(i => i >= 0)} : e), whole = [B.blank, ...(B.blanks || []), ...B.whole].filter(Boolean).map(({no, ...w}) => w.o ? {...w, o: Object.fromEntries(Object.entries(w.o).filter(([i]) => at(+i) >= 0).map(([i, t]) => [at(+i), t]))} : w), first = w => w && whole.find(x => x.k === w.k);
  return {...b, id: B.id + '~' + H.id, base: B, from: H, k, w, all: H.all, styles: H.styles, parts: [...k.map(i => B.parts[i].k === 'hair' ? {...B.parts[i], all: 1, y: null} : B.parts[i]), ...w.map(i => ({...H.parts[i], s: H.parts[i].s + n}))], body, hair: H.hair,
    B: Object.fromEntries(body.map(e => [e.t, e])), H: {...B.H, ...H.H}, W: B.W, whole, start: first(B.start), start2: first(B.start2), blank: null, blanks: null, mixed: true};
}
// the pictures of a mixed horse: the body's from one horse, the hair's from the other. f, g: {refs, style ...} of a horse of each model
export const mixRefs = (m, body, hair) => [...m.k.map(i => body[i]), ...m.w.map(i => hair[i])];
// the same body with another horse's hair (H), or with its own again. f: the horse now, g: a horse of model H
export function dressed(T, f, H, g) {
  const base = f.m.base || f.m, m = H === base ? base : T[base.id + '~' + H.id], body = f.m.mixed ? Object.fromEntries(f.m.k.map((i, j) => [i, f.refs[j]])) : f.refs, hair = g.m.mixed ? Object.fromEntries(g.m.w.map((i, j) => [i, g.refs[g.m.k.length + j]])) : g.refs;
  return {m, refs: m.mixed ? mixRefs(m, body, hair) : base.parts.map((p, i) => kept(p) ? body[i] : hair[i])};
}
// what the engine draws: both shapes in one, the hair where the server fitted it on the body. shape(info, buf) -> {V, I, T0, lay, src} of one model
export function join(m, shape, bufB, bufH, moved, place) {
  const b = shape(m.base, bufB), h = shape(m.from, bufH), nb = b.V.length / 8 - b.src.length, nh = h.V.length / 8 - h.src.length, P = place(m.base, bufB, new Float32Array(moved)), N = nb + nh + b.src.length + h.src.length, V = new Float32Array(N * 8), T0 = new Float32Array(N * 2), src = new Uint32Array(b.src.length + h.src.length), I = new Uint32Array(b.I.length + h.I.length);
  const toB = i => i < nb ? i : i + nh, toH = i => i < nh ? i + nb : i + nb + b.src.length; for (const [x, to, own] of [[b, toB, false], [h, toH, true]]) for (let i = 0; i < x.V.length / 8; i++) { const j = to(i); V.set(x.V.subarray(i * 8, i * 8 + 8), j * 8); T0[j * 2] = x.T0[i * 2]; T0[j * 2 + 1] = x.T0[i * 2 + 1]; if (own) V.set(P.subarray((i < nh ? i : x.src[i - nh]) * 6, (i < nh ? i : x.src[i - nh]) * 6 + 6), j * 8); }
  b.src.forEach((v, i) => src[i] = v); h.src.forEach((v, i) => src[b.src.length + i] = v + nb); b.I.forEach((v, i) => I[i] = toB(v)); h.I.forEach((v, i) => I[b.I.length + i] = toH(v)); return {V, I, T0, lay: {body: b.lay.body, hair: h.lay.hair}, src};
}
