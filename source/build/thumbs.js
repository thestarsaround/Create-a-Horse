// Renders the icon of every preset with the app's own 3D view. Open http://127.0.0.1:<port>/?bare with the server in --dev,
// then run: (await import('/dev/thumbs.js')).run()
const {eng, cat, fromWhole, MODEL} = window.CAH; const S = 200, BG = [0, 0, 0, 0];
const state = window.THUMBS = {done: 0, total: 0, errors: [], finished: false};
// blank = true: only the blank horses
// pictures of the hair cards of the Model tab: m/<model>/<style>.webp
export async function hairs(ids, part = 0, of = 1) {
  eng.fullLight = false; const L = cat.models.filter((m, i) => !m.mixed && window.CAH.hairCards(m).length && (!ids || ids.includes(m.id)) && i % of === part); Object.assign(state, {done: 0, total: L.reduce((a, m) => a + window.CAH.hairCards(m).length, 0), errors: [], finished: false});
  for (const m of L) try { await model(m, false, true); } catch (e) { state.errors.push(m.id + ': ' + e.message); } state.finished = true; return state;
}
export async function run(ids, force, blank) {
  eng.fullLight = false;   // the icons keep their shading
  const L = cat.models.filter(m => (!ids || ids.includes(m.id)) && (!blank || m.blank || m.blanks)); Object.assign(state, {done: 0, total: L.reduce((a, m) => a + m.whole.length + m.body.length + m.hair.length, 0), errors: [], finished: false});
  for (const m of L) try { await model(m, blank); } catch (e) { state.errors.push(m.id + ': ' + e.message); } state.finished = true; return state;
}
async function model(m, blank, hairOnly) {
  const M = eng.mesh(await (await fetch(`lib/models/${m.id}.bin`)).arrayBuffer(), m), docs = new Map(), use = {};
  const get = t => { if (!docs.has(t)) docs.set(t, (async () => { const b = await createImageBitmap(await (await fetch(`lib/textures/${t.replace('blank:', '')}.png`)).blob(), {premultiplyAlpha: 'none', colorSpaceConversion: 'none'}); const k = Math.min(1, 1024 / Math.max(b.width, b.height)), s = k < 1 ? await createImageBitmap(b, {resizeWidth: Math.round(b.width * k), resizeHeight: Math.round(b.height * k), resizeQuality: 'medium', premultiplyAlpha: 'none', colorSpaceConversion: 'none'}) : b; const d = eng.coat(s, s.width, s.height, M, m.B[t] ? 'body' : 'hair', {}); if (t.startsWith('blank:')) eng.whiten(d); return d; })()); return docs.get(t); };
  const shot = async (as, refs, box, yaw) => { const D = await Promise.all(refs.map(t => t ? get(t) : null)); const L = m.parts.map((p, i) => ({s: p.s, c: p.c, kind: p.k, cut: p.k === 'hair' || p.a || p.cut || !!(refs[i] && (m.B[refs[i]] || {}).cut), glow: p.g || p.tr, back: p.k === 'body' && / bits\)$/.test(p.n), doc: D[i], on: !!D[i]})); eng.set({mesh: M, parts: L}); eng.ring = null; eng.frame(box || M.boxOf(L.some(p => p.on && !p.glow) ? L.filter(p => p.on && !p.glow) : L.filter(p => p.on)), 1, yaw ?? -1.12, m.id === 'feather' ? 1.2 : .12, 1.03); const px = eng.shot(S, S, BG); const r = await fetch(`dev/save?as=${as}&w=${S}&h=${S}`, {method: 'POST', body: px}); if (!r.ok) state.errors.push(as + ': ' + await r.text()); state.done++; };
  const J = [];
  if (hairOnly) { const w = m.whole.find(w => !w.blank) || m.whole[0], c = fromWhole(m, w); for (const x of window.CAH.hairCards(m)) J.push([`m/${m.id}/${x.y}.webp`, m.parts.map((p, i) => p.k !== 'hair' || !m.all && p.y !== x.y ? null : c.refs[i] ? c.refs[i].t : (m.hair.find(e => (e.s || []).includes(p.y)) || m.hair[0]).t)]); } else {
  for (const w of [m.blank, ...(m.blanks || []), ...(blank ? [] : m.whole)].filter(Boolean)) { if (w.p && w.p !== w.k && m.whole.some(x => x.k === w.p)) continue; const c = fromWhole(m, w), on = m.parts.map((p, i) => p.k === 'body' || m.all || p.y === c.style); J.push([`w/${m.id}/${w.p || w.k}.webp`, c.refs.map((r, i) => r && on[i] ? r.t : null)]); }
  if (!blank) {
  const own = m.whole[0] && m.whole[0].o || {};
  for (const e of m.body.filter(e => !e.t.startsWith('blank:'))) J.push([`b/${m.id}/${e.t}.webp`, m.parts.map((p, i) => p.k !== 'body' ? null : e.o ? (e.o.includes(i) ? e.t : null) : own[i] && !e.fx ? own[i] : e.t)]);
  for (const e of m.hair) { const s = e.s && e.s.length ? e.s : [0], first = m.all ? s : [e.f ?? s[0]]; J.push([`h/${m.id}/${e.t}.webp`, m.parts.map(p => p.k === 'hair' && first.includes(p.y) ? e.t : null)]); }
  }
  }
  // neighbours share pictures: keep them while needed, then free them
  for (const j of J) for (const t of new Set(j[1].filter(Boolean))) use[t] = (use[t] || 0) + 1;
  for (let i = 0; i < J.length; i++) { const j = J[i]; for (const x of J.slice(i + 1, i + 5)) for (const t of x[1]) if (t) get(t).catch(() => {}); await shot(...j); for (const t of new Set(j[1].filter(Boolean))) if (!--use[t]) { eng.freeDoc(await docs.get(t)); docs.delete(t); } }
  eng.scene = null; eng.freeMesh(M);
}
