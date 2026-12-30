// Create a Horse - presets, tools, layers, import and export
import {Engine, BLENDS} from './engine.js';
import {engineOn, lost} from './gfx.js';
import {LAYOUT} from './unfold.js';
import {onePiece, split, widthOf} from './split.js';
import {glb} from './rig.js';
import {models, hasHair, takesHair, bodyId, dressed} from './mix.js';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const el = (t, o = {}, ...k) => { const e = document.createElement(t); for (const n in o) if (n.startsWith('on')) e[n] = o[n]; else if (n in e && n !== 'list') e[n] = o[n]; else e.setAttribute(n, o[n]); e.append(...k.filter(x => x != null)); return e; };
const icon = n => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.innerHTML = `<use href="#i-${n}"/>`; return s; };
let tt; function toast(t, bad, ms) { const e = $('#toast'); e.textContent = t; e.className = 'on' + (bad ? ' bad' : ''); clearTimeout(tt); tt = setTimeout(() => e.className = '', ms || (bad ? 6000 : 2800)); }
const fail = e => { console.error(e); if (!lost()) toast(e.message || String(e), true); };
const store = {get(k, d) { try { return JSON.parse(localStorage['cah.' + k]) ?? d; } catch { return d; } }, set(k, v) { const s = JSON.stringify(v); try { localStorage['cah.' + k] = s; } catch {} if (s !== undefined) { toKeep[k] = s; clearTimeout(keepT); keepT = setTimeout(keepNow, 150); } }};
// settings also go to a file straight away, so they are there again after closing
// the version that ran here last: a number, 0 for one from before this was kept, null when the app is new here
const lastRan = store.get('ver', store.get('sides', 0) ? 0 : null);
let toKeep = {}, keepT; const keepNow = () => { clearTimeout(keepT); if (!Object.keys(toKeep).length) return; const b = JSON.stringify(toKeep); toKeep = {}; return fetch('set', {method: 'POST', body: b, keepalive: b.length < 60000}).catch(() => {}); }; addEventListener('pagehide', keepNow);
let busyN = 0; async function busy(p) { busyN++; const t = setTimeout(() => $('#busy').hidden = false, 150); try { return await p; } finally { clearTimeout(t); if (!--busyN) $('#busy').hidden = true; } }
async function post(path, body) { const r = await fetch(path, {method: 'POST', body}); if (!r.ok) throw new Error(await r.text() || 'Something went wrong.'); return r; }

const eng = engineOn($('#view'), toast, () => { try { dirty = false; } catch {} }), cat = await (await fetch('pics/catalogue.json')).json(), MODEL = models([...cat.models, ...(cat.old || [])]);
for (const m of Object.values(MODEL)) { m.B = Object.fromEntries(m.body.map(e => [e.t, e])); m.H = Object.fromEntries(m.hair.map(e => [e.t, e])); m.W = Object.fromEntries(m.whole.map(e => [e.k, e])); }

// a blank horse at the start of every group of models: the group's first ordinary horse (picture 01, never a magic one), all in white
const BLANK = 'blank:';
// where the first horse is not the best one: its mane is part of the body, say
const BLANKOF = {'0/Tin-Can': 'Tincan_Body3'}, BLANKTOO = {stag: ['GEN_Stag_01']};
{ const G = new Map(); for (const m of cat.models) { const k = m.gen + '/' + m.name; if (!G.has(k)) G.set(k, []); G.get(k).push(m); }
  for (const [key, L] of G) { let best = null; for (const m of L) for (const w of m.whole) { const e = m.B[w.b], bad = (e.n === BLANKOF[key] ? -99 : 0) + (e.magic || /magic/i.test(m.id + e.n) ? 8 : 0) + (e.mg ? 4 : 0) + (/mannequin/i.test(e.n + (e.nm || '')) ? 2 : 0) + ([e.n, ...(e.a || [])].some(n => /(^|\D)0?1$/.test(n)) ? 0 : 1); if (!best || bad < best.bad) best = {m, w, e, bad}; }
    const too = L.flatMap(m => (BLANKTOO[m.id] || []).map(n => ({m, w: m.whole.find(w => m.B[w.b].n === n), k: n}))).filter(x => x.w && x.w !== best.w); for (const {m, w, k: extra} of [best, ...too]) { const copy = (T, t, n) => { const b = BLANK + t; if (T[t] && !T[b]) { const {i, ids, nid, a, d, nms, magic, mg, np, fx, ...r} = T[t]; T[b] = {...r, t: b, n, nm: 'Blank'}; cat.tex[b] = cat.tex[t]; } return b; };
    const h = {}; if (!w.bare) m.styles.forEach((_, i) => { const t = hairFor(m, w.h, i); if (t) h[i] = copy(m.H, t, `Blank ${m.name} hair`); }); const B = {k: extra ? 'blank-' + extra : 'blank', blank: 1, b: copy(m.B, w.b, `Blank ${m.name} body`), h, s: w.s, ...(w.bare ? {bare: 1} : {}), ...(w.no ? {no: w.no} : {})};
    if (w.o) B.o = Object.fromEntries(Object.entries(w.o).map(([i, t]) => [i, t && copy(m.parts[i].k === 'body' ? m.B : m.H, t, `Blank ${m.name} ${m.parts[i].k}`)])); if (extra) (m.blanks ||= []).push(B); else m.blank = B; } } }

// ---------- the current horse. refs[i] = picture on part i of the model (shared by all parts that use it)
// ref = {t: picture id | null for imported, n: name, kind, doc}
let cur = null, loadN = 0; const meshes = new Map(), undo = [], redo = [], docs = new Set();
const bytes = async u => { const r = await fetch(u); if (!r.ok) throw new Error(await r.text() || 'This model is missing from the library folder.'); return r.arrayBuffer(); }, bin = m => bytes(`pics/models/${m.id}.bin`), shapeOf = async m => { if (!m.mixed) return eng.mesh(await bin(m), m); const [b, h, p] = await Promise.all([bin(m.base), bin(m.from), bytes('mix?m=' + m.id)]); return eng.mesh(b, m, [h, p]); };
async function mesh(id) { let m = meshes.get(id); if (m) { meshes.delete(id); meshes.set(id, m); return m; } const info = MODEL[id]; m = await shapeOf(info); meshes.set(id, m); for (const [k, x] of meshes) if (meshes.size > 5 && k !== id && !(cur && cur.m.id === k)) { eng.freeMesh(x); meshes.delete(k); } return m; }
async function bitmap(src) { return createImageBitmap(src, {premultiplyAlpha: 'none', colorSpaceConversion: 'none'}); }
async function docOf(ref, m = cur.m) { if (ref.doc) return ref.doc; return ref.wait ||= (async () => { const b = await bitmap(await (await fetch(`pics/textures/${ref.t.replace(BLANK, '')}.png`)).blob()); const M = await mesh(m.id), d = eng.coat(b, b.width, b.height, M, ref.kind, {name: ref.n, fx: (cat.fx || {})[ref.t] || null}); b.close(); if (ref.t.startsWith(BLANK)) eng.whiten(d); docs.add(d); ref.doc = d; if (d.fx && d.fx.x) fxPic(d.fx.x); ref.wait = null; return d; })(); }
const styleOf = (c, i) => c.m.parts[i].k === 'hair' && !c.m.all ? c.m.parts[i].y : null;
// flowers, mushrooms and the like that a horse wears in its own hairstyle: they would float beside the others
const cards = m => m.blank || m.blanks ? [m.blank, ...(m.blanks || []), ...m.whole].filter(Boolean) : m.whole, cardOf = c => cards(c.m).find(w => c.whole === w.k) || (c.entry ? cards(c.m).find(w => w.b === c.entry.t) : null);
const wornFor = c => { const w = cardOf(c); return w && w.o ? w : null; };
const partsOn = c => { const w = wornFor(c); return c.m.parts.map((p, i) => !!c.refs[i] && (p.k === 'body' ? !(w && w.o[i] && c.style !== (w.s ?? 0) && !/^(Horse)?Body/.test(p.n)) : c.m.all || p.all || p.y === c.style)); };
// a magic form only has the hairstyles the game gives it
const stylesOf = c => { if (c.m.mixed) return c.m.styles.map((_, i) => i).filter(i => c.m.parts.some((p, k) => p.k === 'hair' && p.y === i && c.refs[k])); const w = cardOf(c); return c.m.styles.map((_, i) => i).filter(i => !(w && (c.entry && c.entry.magic || (w.no || []).includes(i))) || String(i) in w.h || i === c.style); };
function nameOf(m, t, kind) { const e = (kind === 'body' ? m.B : m.H)[t] || m.B[t] || m.H[t]; return e ? e.n : 'texture'; }
function hairFor(m, h, i) { if (h[i]) return h[i]; const e = m.hair.find(e => !e.fx && e.s && e.s.includes(i) && Object.values(h).some(t => m.H[t] && m.H[t].b === e.b)) || m.hair.find(e => !e.fx && e.s && e.s.includes(i)); return e ? e.t : null; }
function fromWhole(m, w) {
  const R = {}, ref = (t, kind) => t ? R[kind + t] ||= {t, n: nameOf(m, t, kind), kind, doc: null} : null; const own = w.o || {}, S = m.styles.map((_, i) => w.bare ? null : hairFor(m, w.h, i));
  return {m, style: w.s ?? 0, refs: m.parts.map((p, i) => p.k === 'body' ? ref(i in own ? own[i] : w.b, 'body') : ref(i in own ? own[i] : S[p.y], 'hair')), entry: coat(m, w) || m.body[0], hairEntry: null, whole: w.k};
}
const clone = c => ({...c, refs: [...c.refs]});
// the game's effects (shine, metallic, galaxy, cracks, runes) come with some coats and manes; each has its own switch
const FXN = {glow: ['Glow', 'Parts that light up, as in the game'], shiny: ['Shine', "The game's shiny-coat effect"], metallic: ['Metallic', "The game's metallic effect"], galaxy: ['Galaxy', 'The moving, starry shimmer of the game'], fractured: ['Cracks', 'Glowing cracks, as in the game'], rune: ['Runes', 'Runes that light up, as in the game']};
// the first year whose game has the effect: in older versions a horse shows without it
const FXY = {metallic: 2018, galaxy: 2018, fractured: 2018, shiny: 2019, rune: 2019, glow: 2023}, fxSince = k => FXY[k] + ' and up';
function fxPic(x) { if (x in eng.fxTex) return; eng.fxTex[x] = null; fetch(`pics/fx/${x}.png`).then(r => { if (!r.ok) throw 0; return r.blob(); }).then(bitmap).then(b => { eng.fxTex[x] = eng.upload(b, b.width, b.height); b.close(); eng.dirty = true; }).catch(() => {}); }
function fxUI() { if (!cur) return; const have = [...new Set(active().map(d => d.fx && d.fx.k).filter(Boolean))]; $('#fxList').hidden = !have.length;
  $('#fxList').replaceChildren(...have.map(k => el('label', {className: 'check', title: FXN[k][1]}, el('input', {type: 'checkbox', checked: eng.fxOn[k] !== false, 'data-fx': k, onchange: e => { eng.fxOn[k] = e.target.checked; store.set('fx2', eng.fxOn); eng.dirty = true; }}), ' ', el('span', {}, FXN[k][0], el('small', {textContent: fxSince(k)}))))); }
// effects the user puts on a texture: only the game's own. Metallic and Galaxy fit any horse; the others use a picture drawn for one body, so they are offered on horses with that body only
let FXUSE = null;
function fxChoices(d) {
  if (!FXUSE) { FXUSE = {}; for (const m of cat.models) for (const kind of ['body', 'hair']) for (const e of m[kind]) if ((cat.fx || {})[e.t]) (FXUSE[e.t] ||= []).push({m, kind, e}); }
  const kind = kindOf(d), seen = new Set(), L = [];
  for (const [t, U] of Object.entries(FXUSE)) { const fx = cat.fx[t], any = fx.k === 'metallic' || fx.k === 'galaxy', u = any ? U[0] : U.find(u => u.m === (cur.m.mixed ? kind === 'body' ? cur.m.base : cur.m.from : cur.m) && u.kind === kind && (kind === 'body' || !u.e.s || u.e.s.includes(cur.style))); if (!u || !FXN[fx.k]) continue; const key = JSON.stringify(fx); if (seen.has(key)) continue; seen.add(key); L.push({fx, key, t: FXN[fx.k][0] + ' like ' + (u.e.nm || u.e.b || u.m.name)}); }
  L.sort((a, b) => a.t.localeCompare(b.t)); const n = {}; for (const x of L) { n[x.t] = (n[x.t] || 0) + 1; if (n[x.t] > 1) x.t += ' ' + n[x.t]; } return L;
}
function fxAddUI() {
  const A = active(), two = k => A.filter(x => kindOf(x) === k).length > 1;
  $('#fxAdd').replaceChildren(...A.map(d => { const k = kindOf(d), C = fxChoices(d), r = cur.refs.find(r => r && r.doc === d), game = r && r.t ? (cat.fx || {})[r.t] || null : null, now = d.fxMine ? (d.fx ? (({c, ...r}) => JSON.stringify(r))(d.fx) : 'none') : game ? 'game' : 'none';
    const G = [], O = [el('option', {value: 'none', textContent: 'No effect'})]; if (game) O.push(el('option', {value: 'game', textContent: 'As in the game: ' + FXN[game.k][0]})); const by = {}; C.forEach(c => { const o = el('option', {value: c.key, textContent: c.t}), k = c.fx.k; if (!by[k]) G.push(by[k] = el('optgroup', {label: `${FXN[k][0]}, ${fxSince(k)}`})); by[k].append(o); O.push(o); }); if (d.fxMine && d.fx && !C.some(c => c.key === now)) O.push(el('option', {value: now, textContent: FXN[d.fx.k][0] + ' from your painting'}));
    O.forEach(o => o.selected = o.value === now);
    return el('div', {className: 'fxone'}, el('label', {className: 'fxrow', title: 'Effects of the game you can add. They are saved with the painting.'}, el('span', {textContent: (k === 'body' ? 'Coat' : 'Mane') + (two(k) && r ? ': ' + r.n : '')}), el('select', {'aria-label': (k === 'body' ? 'Coat' : 'Mane') + ' effect', onchange: e => { const v = e.target.value; setFx(d, v === 'game' ? 'game' : v === 'none' ? null : (C.find(c => c.key === v) || {fx: d.fx}).fx, game); }}, ...O.filter(o => !o.parentNode), ...G)),
      d.fx && FXY[d.fx.k] ? el('small', {className: 'fxsince', textContent: 'Shows in ' + fxSince(d.fx.k)}) : null,
      d.fx ? el('div', {className: 'fxbtns'}, el('button', {className: 'fxpaint', title: 'Give the effect the colour picked under Colour', textContent: 'My colour', onclick: e => { e.preventDefault(); recolourFx(d); }}),
      el('button', {className: 'fxpaint', title: 'Paint where the effect shows, with any brush. The eraser takes it away. Delete the "Effect area" layer to have it on the whole ' + (k === 'body' ? 'coat' : 'mane') + ' again.', textContent: d.layers.some(l => l.fa) ? 'Paint more' : 'Paint it on', onclick: e => { e.preventDefault(); paintFx(d); }})) : null); }));
}
function recolourFx(d) { const fo = d.fx, fm = d.fxMine; d.fx = {...d.fx, c: [...color]}; d.fxMine = true; d.painted = true; push({k: 'fx', d, fo, fm}); lod = d; refresh(); toast('The effect now has your colour'); }
function paintFx(d) { lod = d; const i = d.layers.findIndex(l => l.fa); if (i >= 0) { d.active = i; d.layers[i].on = true; } else { if (d.layers.length >= 12) return toast('12 layers is the most one texture can have', true); layered(d => { const l = eng.layer(d, 'Effect area'); l.fa = true; }); toast('Paint where the effect should show. The pink shows where it is.'); } if (!(i >= 0 ? ['brush', 'fill', 'soft'] : ['brush', 'fill']).includes(opt.tool)) tool('brush'); refresh();
}
function setFx(d, v, game) { const fo = d.fx, fm = d.fxMine; if (v === 'game') { d.fx = game; d.fxMine = false; } else { d.fx = v ? {...JSON.parse(JSON.stringify(v)), c: [...color]} : null; d.fxMine = true; d.painted = true; } if (d.fx && d.fx.x) fxPic(d.fx.x); if (d.fx && eng.fxOn[d.fx.k] === false) { eng.fxOn[d.fx.k] = true; store.set('fx2', eng.fxOn); } push({k: 'fx', d, fo, fm}); lod = d; refresh(); }
let camHome = '';   // the view a newly opened horse starts with
async function show(next, quiet) {
  dropLine(); const n = ++loadN, M = await busy(mesh(next.m.id)), on = partsOn(next); await busy(Promise.all([...new Set(next.refs.filter((r, i) => r && on[i]))].map(r => docOf(r, next.m)))); if (n !== loadN) return false;
  const other = !cur || cur.m !== next.m, was = lod && kindOf(lod), left = cur; cur = next; eng.set({mesh: M, parts: next.m.parts.map((p, i) => ({s: p.s, c: p.c, kind: p.k, cut: p.k === 'hair' || p.a || p.cut || !!(on[i] && (next.m.B[next.refs[i].t] || {}).cut), glow: p.g || p.tr, back: p.k === 'body' && / bits\)$/.test(p.n), doc: on[i] ? next.refs[i].doc : null, on: on[i], ref: next.refs[i]}))});
  if (other && !quiet) { for (const k of ['body', 'hair']) eng.show[k] = true; camera('side'); camHome = JSON.stringify(eng.cam); } if (!lod || !active().includes(lod)) lod = active().find(d => kindOf(d) === was) || active()[0] || null; eng.flat.doc = lod; gc(left); refresh(); selUI(); fitted().catch(fail); return true;   // the flat view stays on the coat or the hair
}
const active = () => [...new Set(eng.scene ? eng.scene.parts.filter(p => p.on && p.doc).map(p => p.doc) : [])].sort((a, b) => (kindOf(a) === 'hair') - (kindOf(b) === 'hair'));
const kindOf = d => (eng.scene.parts.find(p => p.doc === d) || {}).kind || 'body';
async function change(next) { if (eng.st) return; const old = cur; try { if (await show(next) && old) push({k: 'horse', c: old}); } catch (e) { fail(e); } }
// keeps memory in check: unpainted pictures of past horses are read again from the disk when needed
function gc(left) { const used = new Set(), painted = new Set(); for (const r of cur.refs) if (r && r.doc) used.add(r.doc); const keep = c => c.refs.forEach(r => { if (r && r.doc) { const d = r.doc; if (!r.t || d.painted || d.fxMine || d.layers.length || d.tune.some(x => x)) painted.add(d); else if (!used.has(d)) r.doc = null; } }); if (left) keep(left); for (const h of [...undo, ...redo]) { if (h.k === 'horse') keep(h.c); else used.add(h.d); } for (const d of [...docs]) if (!used.has(d) && !painted.has(d) && !d.hold) { eng.freeDoc(d); docs.delete(d); } }

// ---------- undo
const size = h => h.old ? h.old.w * h.old.h * 4 : h.k === 'morph' ? h.x.length * h.d.w * h.d.h * 4 : 0;
function drop(h) { if (h.k === 'stroke') eng.free(h.old); else if (h.k === 'morph') h.x.forEach(x => eng.free(x)); }
function push(h) { undo.push(h); redo.splice(0).forEach(drop); let s = undo.reduce((a, x) => a + size(x), 0); while (undo.length > 60 || s > 9e8) { const x = undo.shift(); s -= size(x); drop(x); } dirty = true; gc(); buttons(); }
let dirty = false, told = false;
setInterval(() => { const v = !!(dirty && cur && cur.refs.some(r => r && r.doc && r.doc.painted)); if (v !== told) { told = v; fetch('unsaved?v=' + (v ? 1 : 0), {method: 'POST'}).catch(() => {}); } }, 700);
// things done with one click (same g) are undone with one click
async function step(from, to) { const g = from.at(-1)?.g; let n; do { n = from.length; await once(from, to); if (g && from.length < n) to.at(-1).g = g; } while (g && from.length < n && from.at(-1)?.g === g); }
async function once(from, to) {
  if (eng.st || !from.length) return; const h = from.pop();
  if (h.k === 'stroke') { const x = h.l.x; h.l.x = h.old; h.old = x; to.push(h); eng.compose(h.d); lod = h.d; }
  else if (h.k === 'morph') { eng.swapMorph(h); to.push(h); lod = h.d; }
  else if (h.k === 'fx') { const a = h.d.fx, b = h.d.fxMine; h.d.fx = h.fo; h.d.fxMine = h.fm; h.fo = a; h.fm = b; if (h.d.fx && h.d.fx.x) fxPic(h.d.fx.x); to.push(h); lod = h.d; }
  else if (h.k === 'layers') { const s = snap(h.d); restore(h.d, h.s); to.push({k: 'layers', d: h.d, s}); lod = h.d; }
  else { const c = cur; if (!await show(h.c, h.c.m === cur.m)) return from.push(h); to.push({k: 'horse', c}); }
  if (!active().includes(lod)) lod = active()[0]; eng.flat.doc = lod; refresh(); eng.dirty = true;
}
const snap = d => ({a: d.active, t: [...d.tune], L: d.layers.map(l => ({l, name: l.name, op: l.op, mode: l.mode, on: l.on, pic: l.pic}))});
function restore(d, s) { d.trash = [...(d.trash || []), ...d.layers]; d.layers = s.L.map(({l, ...p}) => Object.assign(l, p)); d.trash = d.trash.filter(l => !d.layers.includes(l)); d.active = s.a; d.tune = [...s.t]; for (const l of d.layers) if (l.pic && l.shown !== l.pic) eng.decal(d, l); eng.compose(d); }
let pend = null; function before(d) { if (!pend || pend.d !== d) pend = {k: 'layers', d, s: snap(d)}; } function after() { if (pend) { const p = pend; pend = null; push(p); } }
function layered(f) { if (!lod) return; before(lod); f(lod); eng.compose(lod); after(); refresh(); }
function buttons() { $('#undo').disabled = !undo.length; $('#redo').disabled = !redo.length; }

// ---------- presets on the left
let tab = 'whole', lod = null; const thumbs = {whole: (m, w) => `pics/thumbs/w/${m.id}/${w.p || w.k}.webp`, body: (m, e) => `pics/thumbs/b/${m.id}/${e.t}.webp`, hair: (m, e) => `pics/thumbs/h/${m.id}/${e.t}.webp`, shape: (m, x) => `pics/thumbs/m/${m.id}/${x.y}.webp`};
const opened = new Set(), openSec = new Set(), shutRange = new Set();   // every heading and group starts closed; only the lists of sale IDs start open
const coat = (m, w) => w.br && m.body.find(e => e.t === w.b && e.b === w.br) || m.B[w.b];   // a coat sold as several breeds has a card for each
function info(m, x, whole = tab === 'whole') { return x.e && x.k ? x.e : whole ? coat(m, x) : x; }
// the lines on a little card, also used for the big title: breed, name, game, ID
const facts = e => [el('b', {textContent: e.b}), e.nm ? el('span', {textContent: e.nm}) : null, el('span', {textContent: games(e).join(', ')}), e.nid ? el('span', {className: 'id', textContent: e.nid === 1 ? 'No ID' : e.nid}) : null, e.i ? el('span', {className: 'id', textContent: 'ID ' + (e.ids || [e.i]).join(', ')}) : null, e.fx ? el('span', {textContent: 'Effect map'}) : null].filter(Boolean);
function title() { const m = cur.m, e = cur.entry && cur.libId ? {...cur.entry, nm: cur.label} : cur.entry, j = cur.libId && MINE_L.find(j => j.id === cur.libId); $('#title').replaceChildren(...(e ? facts(e) : [el('b', {textContent: cur.label || m.name})]), cur.m.mixed ? el('span', {textContent: `Hair of ${cur.m.from.name}`}) : '', j ? el('div', {className: 'tacts'},
  el('button', {className: 'pill' + (cur.locked ? '' : ' pale'), 'aria-pressed': !cur.locked, title: cur.locked ? 'Unlock this horse to paint on it' : 'Lock it again', textContent: cur.locked ? 'Edit' : 'Editing', onclick: () => { cur.locked = !cur.locked; refresh(); }}),
  el('button', {className: 'pill pale', title: 'Make a copy of this horse in My horses', textContent: 'Duplicate', onclick: () => dupMine(j)}), el('button', {className: 'pill pale', title: 'Give this horse another name', textContent: 'Rename', onclick: () => renameMine(j)}), el('button', {className: 'pill pale', title: 'Take it out of My horses', textContent: 'Remove', onclick: () => removeMine(j)})) : '');
  for (const id of ['#tools', '#cColor', '#cBrush', '#cLayers', '#cTune', '#cSten', '#fxAdd']) { const x = $(id); if (x) x.inert = !!cur.locked; } $('#right').classList.toggle('locked', !!cur.locked); }
// a horse from My horses opens locked, so it cannot be changed by accident
function locked() { if (!cur || !cur.locked) return false; toast('This horse is locked. Click "Edit" under its name to change it.'); return true; }
function card(m, x) {
  if (x.mine) return mineCard(m, x);
  if (tab === 'shape') return el('button', {className: 'c', title: `${x.e.nm} of the ${m.name}\nOn the body you have now`, 'data-k': x.k, 'data-m': m.id, onclick: () => takeHair(m, x.y)}, el('img', {src: thumbs.shape(m, x), loading: 'lazy', alt: '', decoding: 'async'}), ...facts(x.e));
  const e = info(m, x), sz = cat.tex[e.t], h = tab === 'whole' && Object.values(x.h)[0], tip = [e.nm, e.b, e.i && 'Sale ID ' + (e.ids || [e.i]).join(', '), e.d && e.d.join(', ') !== e.b && 'Sold as: ' + e.d.join(', '), 'Texture: ' + e.n, h && 'Hair: ' + nameOf(m, h, 'hair'), `${sz[0]} × ${sz[1]} pixels`, e.a && 'Same picture as: ' + e.a.join(', ')].filter(Boolean).join('\n');
  return el('button', {className: 'c', title: tip, 'data-k': x.k || x.t, 'data-m': m.id, onclick: () => take(m, x, tab)}, el('img', {src: thumbs[tab](m, x), loading: 'lazy', alt: '', decoding: 'async'}), ...facts(e));
}
// sorting and filtering
const GENS = [...new Set(cat.models.map(m => m.gen).filter(Boolean))].sort((a, b) => a - b), NAT = new Intl.Collator('en', {numeric: true, sensitivity: 'base'}).compare, family = v => v < 4 ? 'Starshine Legacy' : v < 8 ? 'Season Riders' : 'Star Stable Online', breeds = e => e.d || [e.b], FAM = ['Starshine Legacy', 'Season Riders', 'Star Stable Online'], noGen = m => /characters|foals/.test(m.game) ? 'Other' : m.game.startsWith('SSO') ? m.game.replace('SSO · ', '').replace(/^./, c => c.toUpperCase()) : m.game, genName = m => m.gen ? 'Generation ' + m.gen : noGen(m);
// the games of a horse: the one given to it by hand, or every game it was found in
const games = e => e.g ? [e.g] : [...new Set(cat.versions.map((_, v) => v).filter(v => e.z >> v & 1).map(family))], gameRank = g => FAM.indexOf(g);
const genOrder = [...GENS.map(g => 'Generation ' + g), ...new Set(cat.models.filter(m => !m.gen).map(noGen).sort((a, b) => /Legacy|Riders/.test(b) - /Legacy|Riders/.test(a)))];
const filter = {kinds: new Set(), game: '', gen: '', breed: '', model: '', name: ''}, FIELDS = ['game', 'gen', 'breed', 'model', 'name'], filtering = () => filter.kinds.size + FIELDS.filter(k => filter[k]).length;
// a horse can have several names: each can be filtered by itself, and sorting by name uses the first (or the one filtered for)
const names = e => e.nms || (e.nm ? [e.nm] : []), oneName = e => /^=/.test(filter.name) ? filter.name.slice(1) : names(e)[0] || null;
// two 3D models can be listed under one name: they share a group and one line in the filter
const sameModel = (a, b) => a.name === b.name && a.gen === b.gen;
function passes(m, e) {
  if (filter.model && !sameModel(m, MODEL[filter.model]) || filter.gen && (m.gen || '-') !== filter.gen || filter.breed && !breeds(e).includes(filter.breed) || filter.name && !(filter.name === '+' ? e.nm : filter.name === '-' ? !e.nm : names(e).includes(filter.name.slice(1))) || filter.kinds.size && ![...filter.kinds].some(k => e[k])) return false;
  return !filter.game || games(e).includes(filter.game);
}
// every way of sorting gives the same thing: headings (or none), groups under them, pictures in each group
const AZ = ['A to Z', 'Z to A'], AGE = ['Oldest first', 'Newest first'], SORTS = {gen: ['Generation', AGE], model: ['Model', AZ], breed: ['Breed', AZ], name: ['Name', AZ], id: ['Horse sale ID', ['Lowest first', 'Highest first']], game: ['Game', AGE]};
const order = [{by: 'gen', down: false}, {by: 'model', down: false}, {by: 'breed', down: false}], oneBreed = e => filter.breed || breeds(e)[0];
// what each way of sorting compares, and what it calls its groups; things without a generation, name or sale ID stay last in both directions
const VALUE = {gen: x => x.m.gen ? GENS.indexOf(x.m.gen) : null, model: x => x.m.name, breed: x => oneBreed(x.e), name: x => oneName(x.e), id: x => x.e.i || null, game: x => gameRank(games(x.e)[0])}, HEAD = {gen: x => genName(x.m), model: x => x.m.name, breed: x => oneBreed(x.e), name: x => oneName(x.e) || 'No name', game: x => games(x.e)[0], id: x => { const n = x.e.i && Math.floor((x.e.i - 1) / 100) * 100; return x.e.i ? `Sale ID ${n + 1} to ${n + 100}` : 'No sale ID'; }};
const compare = ({by, down}) => (a, b) => { const x = VALUE[by](a), y = VALUE[by](b); if (x == null || y == null) return (x == null) - (y == null) || (by === 'gen' ? genOrder.indexOf(genName(a.m)) - genOrder.indexOf(genName(b.m)) : 0); return (typeof x === 'string' ? NAT(x, y) : x - y) * (down ? -1 : 1); };
// first sort: headings, second: the groups under them, third: the order inside a group.
// Whatever is left over follows the lines on the card from top to bottom, A to Z: breed, name, game, ID
const LINES = [['breed', x => x.e.b], ['name', x => x.e.nm || null], ['game', x => games(x.e).join(', ')], ['id', x => x.e.i || null], ['model', x => x.m.name]];
const compareLine = f => (a, b) => { const x = f(a) || null, y = f(b) || null; return x == null || y == null ? (x == null) - (y == null) : typeof x === 'string' ? NAT(x, y) : x - y; };
function arrange(H) {
  const keys = order.filter(o => o.by), K = [...keys.map(compare), ...LINES.filter(([by]) => !keys.some(o => o.by === by)).map(l => compareLine(l[1]))], out = new Map(); const at = keys[0].by === 'id' || !keys[1] ? 0 : 1; if (keys[at].by !== 'id') K.splice(at + 1, 0, (a, b) => !!b.x.blank - !!a.x.blank); H.sort((a, b) => { for (const f of K) { const d = f(a, b); if (d) return d; } return 0; });
  const by = keys[at].by, sub = by !== 'id' && keys[at + 1] && keys[at + 1].by !== 'id' ? keys[at + 1].by : '', used = keys.slice(0, at + 1).map(o => o.by);
  for (const x of H) { const h = at ? HEAD[keys[0].by](x) : '', k = HEAD[by](x); let S = out.get(h); if (!S) out.set(h, S = new Map()); let g = S.get(k); if (!g) S.set(k, g = {k: `${used}/${h}/${k}`, name: k, small: '', range: !at && by === 'id' && !!x.e.i, sub: sub && (x => x.x.blank ? 'Blank' : HEAD[sub](x)), L: []}); g.L.push(x); }
  for (const S of out.values()) for (const g of S.values()) { if (by === 'model' && !used.includes('gen')) { const m = g.L[0].m; g.small = m.gen ? `Generation ${m.gen}` : m.game.replace('SSO · ', ''); } if (by === 'breed' && !used.includes('model')) { const M = [...new Set(g.L.map(x => x.m.name))]; g.small = M.length > 2 ? M.length + ' models' : M.join(', '); } if (g.sub && new Set(g.L.map(g.sub)).size < 2) g.sub = ''; }
  return out;
}
function list() {
  const q = $('#q').value.trim().toLowerCase().split(/\s+/).filter(Boolean), box = $('#list'), out = document.createDocumentFragment(), H = [], n = filtering();
  for (const {m, x, e} of libMode ? MINE_L.map(mineItem).filter(Boolean) : cat.models.flatMap(m => (tab === 'whole' ? cards(m) : tab === 'shape' ? hairCards(m) : m[tab]).filter(x => !x.hide).map(x => ({m, x, e: info(m, x)})))) {
    { if (!passes(m, e)) continue; if (q.length) { const s = `${m.name} ${e.nm || ''} ${games(e).join(' ')} ${e.nid === 'NPC' ? 'NPC' : ''} ${e.b} ${(e.d || []).join(' ')} ${(e.ids || [e.i || '']).join(' ')} ${e.n} ${(e.a || []).join(' ')}`.toLowerCase(); if (!q.every(w => /^\d{1,4}$/.test(w) ? new RegExp(`(^|\\D)0*${w}(\\D|$)`).test(s) : s.includes(w))) continue; } H.push({m, x, e}); }
  }
  const total = H.length, A = total ? arrange(H) : new Map(), groups = [...A.values()].reduce((t, S) => t + S.size, 0), auto = libMode || q.length || n && groups <= 3;
  for (const [h, S] of A) {
    const hide = h && !openSec.has(h) && !auto && !n, G = []; let sec = null;
    if (h) out.append(sec = el('button', {className: 'sec' + (hide ? ' shut' : ''), title: 'Open or close this heading', onclick: () => { const no = sec.classList.toggle('shut'); openSec[no ? 'delete' : 'add'](h); sec.setAttribute('aria-expanded', !no); G.forEach(s => s.hidden = no); }}, el('span', {textContent: h}), icon('up'))), sec.setAttribute('aria-expanded', !hide);
    for (const g of S.values()) {
      const no = !(opened.has(g.k) || auto || g.range && !shutRange.has(g.k)), s = el('section', {className: 'group' + (no ? ' shut' : ''), 'data-g': g.k, hidden: !!hide}), head = g.small ? 60 : 44, size = no => s.style.containIntrinsicHeight = no ? head + 'px' : `auto ${Math.ceil(g.L.length / 3) * 165 + head}px`; size(no); s.models = new Set(g.L.map(x => x.m.id)); s.items = g.L;
      const fill = () => { if (!s.querySelector('.cards')) s.append(el('div', {className: 'cards'}, ...g.L.flatMap((y, i) => { const c = card(y.m, y.x), t = g.sub && g.sub(y); return t && (!i || g.sub(g.L[i - 1]) !== t) ? [el('h4', {className: 'sub', textContent: t}), c] : [c]; }))); };
      const b = el('button', {className: 'ghead', title: 'Open or close this group', onclick: () => { const no = s.classList.toggle('shut'); opened[no ? 'delete' : 'add'](g.k); if (g.range) shutRange[no ? 'add' : 'delete'](g.k); b.setAttribute('aria-expanded', !no); size(no); if (!no) { fill(); mark(); } }}, el('b', {textContent: g.name}), el('em', {textContent: g.L.length}), icon('up'), g.small ? el('small', {textContent: g.small}) : null); b.setAttribute('aria-expanded', !no);
      s.append(b); if (!no) fill(); G.push(s); out.append(s);
    }
  }
  if (!total) out.append(el('p', {className: 'none', textContent: libMode && !MINE_L.length ? 'No horses here yet. Click "Save painting" and the horse you are working on is kept here.' : n ? 'Nothing matches these filters. Clear them, or take one away.' : q.length ? 'Nothing found. Try a breed, a horse ID or part of a texture name.' : 'Nothing to show.'}));
  $('#fbtn').textContent = n ? `Filter (${n})` : 'Filter'; $('#fbtn').classList.toggle('on', n > 0); $('#found').hidden = !n; $('#found span').textContent = `${total} ${tab === 'whole' ? 'horse' : tab === 'shape' ? 'hairstyle' : tab === 'body' ? 'body texture' : 'hair texture'}${total === 1 ? '' : 's'}`; box.replaceChildren(out); mark();
}
function mark() { if (!cur) return; $$('.c.on').forEach(c => c.classList.remove('on')); const on = partsOn(cur), T = new Set(cur.refs.filter((r, i) => r && r.t && on[i] && (tab === 'whole' || cur.m.parts[i].k === tab)).map(r => r.t)), has = (k, t) => libMode ? k === 'mine:' + cur.libId : tab === 'shape' ? k === `shape:${(cur.m.from || cur.m).id}:${cur.m.all ? 0 : cur.style}` : tab === 'whole' ? k === cur.whole : T.has(t); const of = tab === 'hair' || tab === 'shape' ? cur.m.from || cur.m : cur.m.base || cur.m, here = new Set((cur.m[tab] || []).map(x => x.t).filter(t => T.has(t))), mine = (m, t) => libMode || m === of.id || tab !== 'whole' && tab !== 'shape' && !here.has(t);   // a texture of another model is marked there
  for (const c of $$('.c')) if (has(c.dataset.k, c.dataset.k) && mine(c.dataset.m, c.dataset.k)) c.classList.add('on'); 
  // the group holding this horse, or its model's group when no card is exactly this horse (a new mix, an imported picture)
  const all = $$('.group'); let now = all.filter(g => g.items.some(({m, x}) => has(x.k, x.t) && mine(m.id, x.t))); if (!now.length) now = all.filter(g => g.models.has(of.id) && [...g.models].every(id => sameModel(MODEL[id], of)));
  let sec = null; for (const e of $('#list').children) if (e.classList.contains('sec')) { sec = e; e.classList.remove('now'); } else if (e.classList.contains('group')) { const on = now.includes(e); e.classList.toggle('now', on); if (on && sec) sec.classList.add('now'); }
 }
function reveal() { const c = ['.c.on', '.group.now', '.sec.now'].flatMap($$).find(e => e.offsetParent); if (!c) return; c.scrollIntoView({block: 'center'}); requestAnimationFrame(() => c.scrollIntoView({block: 'center'})); }
// all white without shadows would be one white patch, so the shadows come on for the blank horse, and go off again with the next one
let shadeOwn = false; function shade(on) { const b = $('#light'); if (on ? b.checked : shadeOwn && !b.checked) b.click(); else on = shadeOwn && on; shadeOwn = on; }
function take(m, x, kind) {
  if (kind === 'whole') { shade(!!x.blank); const c = fromWhole(m, x); if (cur && cur.m.mixed && !cur.libId && takesHair(m)) { Object.assign(c, dressed(MODEL, c, cur.m.from, cur)); c.style = cur.style; } return change(c); }   // hair chosen by itself stays on the next body
  if (locked()) return; let c;
  c = clone(cur); c.whole = ''; const ref = {t: x.t, n: x.n, kind, doc: null};
  if (cur.m.mixed && m === (kind === 'body' ? cur.m.base : cur.m.from)) m = cur.m;
  if (m !== cur.m) {   // made for another model: it goes on this one all the same, on the whole body or on every hairstyle; wings, eyes and the like keep their own
    const M = cur.m, P = M.parts.map((p, i) => i).filter(i => M.parts[i].k === kind && !M.parts[i].g && !M.parts[i].a && !(kind === 'body' && M.body.some(e => e.o && e.o.includes(i))));
    const to = P.length ? P : M.parts.map((p, i) => i).filter(i => M.parts[i].k === kind); if (!to.length) return toast('The hair of this model is part of its coat.');
    for (const i of to) c.refs[i] = ref; c[kind === 'body' ? 'entry' : 'hairEntry'] = x; return change(c);
  }
  if (kind === 'body') { m.parts.forEach((p, i) => { if (p.k === 'body' && (x.o ? x.o.includes(i) : !m.body.some(e => e.o && e.o.includes(i)))) c.refs[i] = ref; }); c.entry = x; }
  else {
    const S = x.s && x.s.length ? x.s : m.styles.map((_, i) => i), w = (m.from || m).whole.find(w => Object.values(w.h).includes(x.t)), R = {}; m.parts.forEach((p, i) => { if (p.k !== 'hair') return; if (S.includes(p.y)) c.refs[i] = ref; else if (!m.all && w && w.h[p.y]) c.refs[i] = R[w.h[p.y]] ||= {t: w.h[p.y], n: nameOf(m, w.h[p.y], 'hair'), kind: 'hair', doc: null}; });
    if (!m.all && (x.f != null || !S.includes(c.style))) c.style = x.f ?? S[0]; c.hairEntry = x;
  }
  change(c);
}
// two main tabs, Model and Texture, each with its own Body and Hair
const TABS = {model: ['whole', 'shape'], texture: ['body', 'hair']}, lastOf = {model: 'whole', texture: 'body'}, mainOf = t => TABS.model.includes(t) ? 'model' : 'texture';
function openTab(t) { tab = t; const g = mainOf(t); lastOf[g] = t; $$('#mainTabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.main === g)); $$('#subTabs button').forEach((b, i) => { b.dataset.tab = TABS[g][i]; b.setAttribute('aria-selected', b.dataset.tab === t); }); }
$$('#mainTabs button').forEach(b => b.onclick = () => { openTab(lastOf[b.dataset.main]); list(); reveal(); }); $$('#subTabs button').forEach(b => b.onclick = () => { openTab(b.dataset.tab); list(); reveal(); });
// a mane as a model of its own: every hairstyle of every horse, for any body
const HAIRS = new Map(); function hairCards(m) { if (!HAIRS.has(m)) { const e = m.body.find(e => !e.fx) || m.body[0], {i, ids, nid, a, fx, nms, np, d, ...r} = e, all = [...new Set(m.body.flatMap(breeds))], Y = [...new Set(m.parts.filter(p => p.k === 'hair').map(p => p.y))].sort((a, b) => a - b); HAIRS.set(m, !hasHair(m) ? [] : (m.all ? [0] : Y).map(y => ({k: `shape:${m.id}:${y}`, y, e: {...r, b: m.name, nm: m.all ? /magic/i.test(m.id) && e.nm || 'Hair' : m.styles[y], d: all, n: m.name + ' ' + m.styles[y]}}))); } return HAIRS.get(m); }
function takeHair(H, y) {
  if (!cur || locked()) return; const base = cur.m.base || cur.m, own = (cur.m.from || cur.m) === H; if (!takesHair(base)) return toast('Only horses, donkeys and mules can wear other hair.');
  const c = clone(cur), g = fromWhole(H, H.whole.find(w => !w.bare && (H.all || (w.s ?? 0) === y)) || H.whole.find(w => !w.bare) || H.whole[0]), full = H.parts.map((p, i) => g.refs[i] || (p.k === 'hair' && p.y === y && !H.all ? (t => t ? {t, n: nameOf(H, t, 'hair'), kind: 'hair', doc: null} : null)(hairFor(H, {}, y)) : null));
  if (!own) Object.assign(c, dressed(MODEL, cur, H, {m: H, refs: full})); else if (!H.all && !c.refs.some((r, i) => r && c.m.parts[i].k === 'hair' && c.m.parts[i].y === y)) c.refs = c.refs.map((r, i) => c.m.parts[i].k === 'hair' && c.m.parts[i].y === y ? full[cur.m.mixed ? cur.m.w[i - cur.m.k.length] : i] : r);
  c.style = H.all ? 0 : y; c.hairEntry = null; change(c);
}
{ const O = (value, textContent) => el('option', {value, textContent}), set = (id, all, groups) => $(id).append(O('', all), ...groups.filter(g => g[1].length).map(([label, L]) => label ? el('optgroup', {label}, ...L) : L).flat());
  const E = cat.models.flatMap(m => m.body.map(e => [m, e])), names = new Map(); for (const [m, e] of E) for (const b of breeds(e)) { const k = e.mg ? 1 : m.gen || m.game === 'Season Riders' ? 0 : 2; names.set(b, Math.min(names.get(b) ?? 9, /mannequin|Test horse/.test(b) ? 2 : k)); }
  const some = k => [...names].filter(x => x[1] === k).map(x => x[0]).sort(NAT).map(b => O(b, b));
  const every = cat.models.flatMap(m => [...m.body, ...m.hair]), played = [...new Set(every.flatMap(games))], named = [...new Set(every.flatMap(e => e.nms || e.nm || []))].sort(NAT);
  set('#fGame', 'All games', [['', FAM.filter(g => played.includes(g)).map(g => O(g, g))]]);
  set('#fName', 'Any name', [['', [...(named.length ? [O('+', 'Has a name')] : []), O('-', 'No name')]], ['Names', named.map(n => O('=' + n, n))]]); $$('.kinds button').forEach(b => b.hidden = !every.some(e => e[b.dataset.kind]));
  set('#fGen', 'All generations', [['', [...GENS.map(g => O(g, 'Generation ' + g)), ...(cat.models.some(m => !m.gen) ? [O('-', 'No generation')] : [])]]]); set('#fBreed', 'All breeds', [['Breeds', some(0)], ['Magic horses', some(1)], ['Characters and others', some(2)]]);
  set('#fModel', 'All models', genOrder.map(g => [g, cat.models.filter((m, i) => genName(m) === g && cat.models.findIndex(n => sameModel(n, m)) === i).sort((a, b) => NAT(a.name, b.name)).map(m => O(m.id, m.name))])); }
const relist = () => { list(); $('#list').scrollTop = 0; };
// one field holds every sort as a tag: click turns it around, x takes it away, dragging changes the order; + adds one that is not used yet
let dragged = null;
function bars() {
  $('#sortField').replaceChildren(...order.map(o => {
    const [name, dirs] = SORTS[o.by], off = `Stop sorting by ${name.toLowerCase()}`, t = el('div', {className: 'srt' + (o.down ? ' down' : ''), draggable: true}, el('button', {title: `${dirs[+o.down]}. Click to turn it around, drag to change the order.`, onclick: () => { o.down = !o.down; bars(); relist(); }}, name, icon('up')), order.length > 1 ? el('button', {title: off, textContent: '\u00d7', onclick: () => sortBy(order.filter(p => p !== o))}) : null);
    t.dataset.by = o.by;
    t.ondragstart = e => { dragged = o; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', name); };
    t.ondragend = () => { dragged = null; $$('.srt').forEach(x => x.classList.remove('over')); };
    t.ondragover = e => { if (dragged) { e.preventDefault(); e.stopPropagation(); t.classList.toggle('over', dragged !== o); } };
    t.ondragleave = () => t.classList.remove('over');
    t.ondrop = e => { if (!dragged) return; e.preventDefault(); e.stopPropagation(); const L = order.slice(), from = L.indexOf(dragged), to = L.indexOf(o); dragged = null; if (from !== to) { L.splice(to, 0, ...L.splice(from, 1)); sortBy(L); } };
    return t;
  }));
  const left = Object.keys(SORTS).filter(k => !order.some(o => o.by === k)), A = $('#sortAdd'); A.replaceChildren(el('option', {value: '', textContent: 'Also sort by\u2026', hidden: true}), ...left.map(k => el('option', {value: k, textContent: SORTS[k][0] + '\u2003\u2003\u2003'}))); A.value = ''; A.disabled = !left.length; $('#sortPlus').classList.toggle('full', !left.length);
}
function sortBy(L) { order.splice(0, order.length, ...L.map(o => ({by: o.by, down: !!o.down}))); bars(); relist(); }
$('#sortAdd').onchange = () => { const by = $('#sortAdd').value; if (by) sortBy([...order, {by, down: false}]); }; bars();
for (const [id, k] of [['#fGame', 'game'], ['#fGen', 'gen'], ['#fBreed', 'breed'], ['#fModel', 'model'], ['#fName', 'name']]) $(id).onchange = () => { filter[k] = $(id).value; relist(); };
$$('.kinds button').forEach(b => b.onclick = () => { const on = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', on); filter.kinds[on ? 'add' : 'delete'](b.dataset.kind); relist(); });
$('#fbtn').onclick = () => { const no = $('#filters').hidden = !$('#filters').hidden; $('#fbtn').setAttribute('aria-expanded', !no); };
$('#fclear').onclick = () => { filter.kinds.clear(); for (const k of FIELDS) filter[k] = ''; $$('#filters select').forEach(s => s.value = ''); $$('.kinds button').forEach(b => b.setAttribute('aria-pressed', false)); relist(); $('#fbtn').focus(); };
let qt; $('#q').oninput = () => { clearTimeout(qt); qt = setTimeout(() => { list(); $('#list').scrollTop = 0; }, 160); }; 

// ---------- My horses: the horses the user saved, shown in the left bar in place of the presets, sorted and filtered the same way
let libMode = false, MINE_L = [], tabWas = 'whole';
async function loadMine() { MINE_L = await (await fetch('mine/list')).json(); if (libMode) list(); }
// horses whose mane and tail were part of the body before: paintings saved then open with the one-piece model they were made on
const madeOn = (id, t) => { const m = MODEL[id], o = MODEL[id + '-1'], k = String(t || '').replace(BLANK, ''); return m && o && !m.B[k] && o.B[k] ? o : m; };
function mineItem(j) { const m = madeOn(j.m, j.e); if (!m) return null; const b = j.e && (m.body.find(e => e.t === j.e && e.b === j.br) || m.B[j.e]); return {m, x: {k: 'mine:' + j.id, mine: j}, e: {...(b || {b: j.br || m.name, z: 0}), nm: j.name, nms: undefined, a: undefined, n: j.name}}; }
function mineCard(m, x) {
  const j = x.mine, e = mineItem(j).e;
  return el('button', {className: 'c mine', title: [j.name, e.b, 'Model: ' + m.name, 'Saved ' + new Date(j.changed).toLocaleString()].join('\n'), 'data-k': 'mine:' + j.id, 'data-m': m.id, onclick: () => openMine(j), oncontextmenu: e => { e.preventDefault(); mineMenu(j, e); }}, el('img', {src: `mine/${j.id}.webp?v=${j.changed}`, loading: 'lazy', alt: '', decoding: 'async'}), ...facts(e),
  );
}
// right click on a saved horse: the same four things as under its name
function mineMenu(j, e) {
  const M = $('#menu'), it = (t, f) => el('button', {role: 'menuitem', textContent: t, onclick: () => { shutMenu(); f(); }}); M.replaceChildren(it('Edit', async () => { if (!(cur && cur.libId === j.id)) await openMine(j); if (cur && cur.libId === j.id) { cur.locked = false; refresh(); } }), it('Duplicate', () => dupMine(j)), it('Rename', () => renameMine(j)), it('Remove', () => removeMine(j)));
  M.hidden = false; const r = e.currentTarget.getBoundingClientRect(), x = e.clientX || r.left + 20, y = e.clientY || r.top + 20; M.style.left = Math.min(x, innerWidth - M.offsetWidth - 8) + 'px'; M.style.top = Math.min(y, innerHeight - M.offsetHeight - 8) + 'px'; M.firstChild.focus();
}
const shutMenu = () => $('#menu').hidden = true; addEventListener('pointerdown', e => { if (!e.target.closest('#menu')) shutMenu(); }, true); addEventListener('blur', shutMenu); addEventListener('resize', shutMenu); $('#list').addEventListener('scroll', shutMenu);
$('#menu').onkeydown = e => { const B = [...$('#menu').children], i = B.indexOf(document.activeElement); if (e.key === 'Escape') shutMenu(); else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') B[(i + (e.key === 'ArrowDown' ? 1 : B.length - 1)) % B.length].focus(); else return; e.preventDefault(); e.stopPropagation(); };
function library(on) { libMode = on; $('#libBtn').setAttribute('aria-pressed', on); $('#left').classList.toggle('lib', on); $$('.tabs').forEach(t => t.hidden = on); $('#libHead').hidden = !on; if (on) { tabWas = tab; tab = 'whole'; } else openTab(tabWas); list(); reveal(); }
$('#libBtn').onclick = async () => { try { if (!libMode) await loadMine(); library(!libMode); } catch (e) { fail(e); } }; $('#libClose').onclick = () => library(false);
async function openMine(j) { try { const b = await (await fetch(`mine/${j.id}.horse`)).blob(); await openP(new File([b], j.name + '.horse'), j); } catch (e) { fail(e); } }
async function dupMine(j) { try { const n = await (await post('mine/copy?id=' + j.id)).json(); await loadMine(); if (!libMode) library(true); toast(`Made "${n.name}"`); } catch (e) { fail(e); } }
function renameMine(j) { const i = el('input', {className: 'txt', value: j.name, spellcheck: false, 'aria-label': 'Name', maxLength: 80}), go = async () => { const v = i.value.trim(); close(); if (!v || v === j.name) return; try { await post('mine/rename?id=' + j.id + '&name=' + encodeURIComponent(v)); if (cur && cur.libId === j.id) { cur.label = v; title(); } await loadMine(); } catch (e) { fail(e); } };
  i.onkeydown = e => { if (e.key === 'Enter') go(); }; dialog(el('h2', {textContent: 'Rename'}), i, row(btn('Cancel', close), btn('Rename', go, 'pill'))); setTimeout(() => i.select(), 50); }
function removeMine(j) { dialog(el('h2', {textContent: 'Remove this horse?'}), el('p', {textContent: `"${j.name}" leaves My horses. It is not erased: it goes to the "Removed" folder inside the My horses folder (Documents › Create a Horse).`}), row(btn('Cancel', close), btn('Remove', async () => { close(); try { await post('mine/remove?id=' + j.id); if (cur && cur.libId === j.id) { cur.libId = null; cur.locked = false; } await loadMine(); refresh(); toast(`"${j.name}" removed`); } catch (e) { fail(e); } }, 'pill'))); }
// the little card picture, made like the presets' ones
async function libThumb() { const S = 200, L = eng.scene.parts, on = L.filter(p => p.on && !p.glow), keep = {...eng.cam, at: [...eng.cam.at]}; eng.frame(eng.scene.mesh.boxOf(on.length ? on : L.filter(p => p.on)), 1, -1.12, .12, 1.03); const px = eng.shot(S, S, [0, 0, 0, 0]); Object.assign(eng.cam, keep); eng.dirty = true;
  const c = new OffscreenCanvas(S, S); c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(px.buffer, px.byteOffset, px.length), S, S), 0, 0); return c.convertToBlob({type: 'image/webp', quality: .9}); }

// ---------- colour
let hsv = [.07, .55, .4], color = [0, 0, 0]; const PAL = ['17120f', '3a2216', '6b3a20', '8f4c25', 'b5713a', 'd9b27a', 'efe0c3', 'ffffff', '9b9893', '54555a', '2b1a12', '4d2c1a', 'c08a55', 'a98a68', 'd9a79a', '7a4a44', 'ea578e', '7749de', '58b9f1', '58bb80'];
const toRgb = ([h, s, v]) => [5, 3, 1].map(n => { const k = (n + h * 6) % 6; return v - v * s * Math.max(0, Math.min(k, 4 - k, 1)); }), hexOf = c => c.map(x => Math.round(x * 255).toString(16).padStart(2, '0')).join('');
function toHsv([r, g, b]) { const v = Math.max(r, g, b), d = v - Math.min(r, g, b); let h = d ? v === r ? (g - b) / d : v === g ? 2 + (b - r) / d : 4 + (r - g) / d : hsv[0] * 6; return [((h / 6) % 1 + 1) % 1, v ? d / v : 0, v]; }
function setColor(rgb, keep) { color = rgb; if (!keep) hsv = toHsv(rgb); const [h, s, v] = hsv, c = $('#sv canvas').getContext('2d'), W = 240, K = 140; const a = c.createLinearGradient(0, 0, W, 0); a.addColorStop(0, '#fff'); a.addColorStop(1, `hsl(${h * 360} 100% 50%)`); c.fillStyle = a; c.fillRect(0, 0, W, K); const b = c.createLinearGradient(0, 0, 0, K); b.addColorStop(0, '#0000'); b.addColorStop(1, '#000'); c.fillStyle = b; c.fillRect(0, 0, W, K); $('#sv i').style.cssText = `left:${s * 100}%;top:${(1 - v) * 100}%`; $('#hue i').style.left = h * 100 + '%'; const x = hexOf(rgb); $('#hex').value = '#' + x; $('#chip').style.background = '#' + x; store.set('color', rgb); }
const parse = t => { const m = /^#?([0-9a-f]{6}|[0-9a-f]{3})$/i.exec(t.trim()); if (!m) return null; const h = m[1].length === 3 ? [...m[1]].map(x => x + x).join('') : m[1]; return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255); };
const drag = (e, f) => { const go = x => { const r = e.getBoundingClientRect(); f(Math.min(1, Math.max(0, (x.clientX - r.left) / r.width)), Math.min(1, Math.max(0, (x.clientY - r.top) / r.height))); }; e.onpointerdown = x => { e.setPointerCapture(x.pointerId); go(x); e.onpointermove = go; }; e.onpointerup = e.onpointercancel = () => e.onpointermove = null; };
drag($('#sv'), (x, y) => { hsv = [hsv[0], x, 1 - y]; setColor(toRgb(hsv), true); }); drag($('#hue'), x => { hsv = [Math.min(x, .9999), hsv[1], hsv[2]]; setColor(toRgb(hsv), true); });
$('#hex').onchange = e => { const c = parse(e.target.value); if (c) setColor(c); else { setColor(color, true); toast('A colour code looks like #8F4C25', true); } };
const swatch = h => el('button', {title: '#' + h, style: 'background:#' + h, onclick: () => { setColor(parse(h)); if (opt.tool === 'eraser' || opt.tool === 'soft' || opt.tool === 'morph' || opt.tool === 'pick') tool('brush'); }}); $('#pal').append(...PAL.map(swatch)); let recent = store.get('recent', []); const recents = () => $('#recent').replaceChildren(...recent.map(swatch)); recents();
function used() { const h = hexOf(color); if (recent[0] === h) return; recent = [h, ...recent.filter(x => x !== h)].slice(0, 10); store.set('recent', recent); recents(); }
$('#screenPick').onclick = async () => { if (!window.EyeDropper) return tool('pick'); try { setColor(parse((await new EyeDropper().open()).sRGBHex)); } catch {} };

// ---------- tools
const opt = Object.assign({tool: 'brush', size: 52, hard: 55, op: 100, tol: 35, type: 0, grain: 100, sym: false, ang: 0, rnd: null, kind: 'round', brush: '', stamp: ''}, store.get('opt', {})), TYPES = ['Smooth', 'Fur', 'Flecks', 'Dapples', 'Patches'];
const radius = () => .004 * Math.pow(130, (opt.size - 1) / 99);
function tool(t) { if (t === 'turn') t = 'move'; if (t !== 'lasso') dropLine(); opt.tool = t; $$('#tools button[data-tool]').forEach(b => b.setAttribute('aria-pressed', b.dataset.tool === t)); $('#rSize').hidden = t === 'fill' || t === 'lasso'; if (t === 'pick' && !$('#screenPick').hidden) $('#screenPick').setAttribute('aria-pressed', true); else $('#screenPick').removeAttribute('aria-pressed'); $('#rTol').hidden = t !== 'fill'; tipUI(); $('#cBrush h3').textContent = {brush: 'Brush', eraser: 'Eraser', soft: 'Blend', morph: 'Morph', fill: 'Fill', lasso: 'Lasso'}[t] || 'Brush'; $('#view').style.cursor = t === 'pick' || t === 'lasso' ? 'crosshair' : t === 'move' ? 'grab' : 'default'; eng.ring = null; eng.dirty = true; store.set('opt', opt); }
$$('#tools button[data-tool]').forEach(b => b.onclick = () => tool(b.dataset.tool));
function slider(id, k, f = x => x) { const i = $(id), o = i.nextElementSibling; i.value = opt[k]; o.textContent = f(opt[k]); i.oninput = () => { opt[k] = +i.value; o.textContent = f(opt[k]); store.set('opt', opt); }; return i; }
slider('#size', 'size'); slider('#hard', 'hard'); slider('#op', 'op', x => x + '%'); slider('#tol', 'tol'); slider('#grain', 'grain', x => (x / 100).toFixed(1)); slider('#ang', 'ang', x => x + '°');
$('#types').append(...TYPES.map((n, i) => { const c = el('canvas', {width: 34, height: 34}), x = c.getContext('2d'); x.fillStyle = '#b98558'; x.fillRect(0, 0, 34, 34); x.fillStyle = '#3a2216'; let s = 7; const r = () => (s = s * 16807 % 2147483647) / 2147483647; if (!i) { x.beginPath(); x.arc(17, 17, 11, 0, 7); x.fill(); } else for (let k = 0; k < [0, 60, 26, 9, 5][i]; k++) { const a = r() * 34, b = r() * 34; x.beginPath(); if (i === 1) x.fillRect(a, b, 1.2, 7); else x.ellipse(a, b, [0, 0, 1.2, 3.6, 7][i] * (.7 + r() * .6), [0, 0, 1.2, 3.2, 4.5][i], r() * 3, 0, 7); x.fill(); } return el('button', {'aria-pressed': false, 'data-type': i, title: ['Plain colour', 'Fine hairs', 'Small flecks and roan', 'Round dapples', 'Pinto patches'][i], onclick: () => kind(i)}, c, n); }).filter((b, i) => i !== 1));   // the numbers stay as the painting code knows them; 1 (fur) is not offered
function kind(i) { if (i === 1 || !TYPES[i]) i = 0; opt.type = i; $$('#types button').forEach(b => b.setAttribute('aria-pressed', +b.dataset.type === i)); tipUI(); store.set('opt', opt); }
// picture brushes, stamps and stencils (library/brushes.json)
const SET = await fetch('pics/brushes.json').then(r => r.ok ? r.json() : null).catch(() => null) || {tips: [], stencils: []}, TIP = Object.fromEntries(SET.tips.map(t => [t.k, t])), STEN = Object.fromEntries(SET.stencils.map(t => [t.k, t]));
const groupsOf = L => [...new Set(L.map(t => t.c))], tipsOf = k => SET.tips.filter(t => !t.s === (k === 'brush')); let turnBy = 0;
// the picture in use, or null for the round brush and for tools without one
const tipNow = () => opt.kind === 'round' || !['brush', 'eraser', 'soft'].includes(opt.tool) ? null : TIP[opt[opt.kind]] || null;
async function greyTex(path) { const r = await fetch(path); if (!r.ok) throw new Error('This picture is missing from the library folder.'); const b = await bitmap(await r.blob()), x = eng.tipTex(b); b.close(); return x; }
async function pickTip(k) { const t = TIP[k]; if (!t) return; opt[t.s ? 'stamp' : 'brush'] = k; store.set('opt', opt); tipUI(); try { t.x = await (t.x || (t.x = greyTex(`pics/brushes/${k}.png`))); } catch (e) { t.x = null; fail(e); } eng.dirty = true; }
const spins = t => !t.s && (opt.rnd ?? !!t.r), angleNow = t => opt.ang * Math.PI / 180 + (spins(t) ? turnBy : 0);
function tipUI() {
  const none = opt.tool === 'lasso' || opt.tool === 'morph', fill = opt.tool === 'fill' || none, k = fill ? 'round' : opt.kind; $('#lassoBox').hidden = opt.tool !== 'lasso'; const t = k !== 'round' && TIP[opt[k]]; $('#tipKinds').hidden = fill || !SET.tips.length; $$('#tipKinds button').forEach(b => b.setAttribute('aria-pressed', b.dataset.kind === k)); $('#tipBox').hidden = k === 'round'; $('#types').hidden = k !== 'round' || none; $('#rHard').hidden = fill || k !== 'round'; $('#rGrain').hidden = k !== 'round' || !opt.type || none; $('#rAng').hidden = k === 'round'; $('#rRnd').hidden = k !== 'brush'; if (t) $('#rnd').checked = spins(t);
  if (k !== 'round') { const L = tipsOf(k), C = $('#tipCat'); if (C.dataset.kind !== k) { C.dataset.kind = k; C.replaceChildren(...groupsOf(L).map(c => el('option', {value: c, textContent: c}))); C.value = (t || L[0]).c; $('#tipGrid').replaceChildren(); } const G = $('#tipGrid'), g = k + C.value; if (G.dataset.g !== g || !G.children.length) { G.dataset.g = g; G.replaceChildren(...L.filter(x => x.c === C.value).map(x => el('button', {title: x.n, 'data-k': x.k, onclick: () => { if (!['brush', 'eraser', 'soft'].includes(opt.tool)) tool('brush'); pickTip(x.k); }}, el('img', {src: `pics/brushes/${x.k}.png`, alt: x.n, loading: 'lazy'})))); } for (const b of G.children) b.setAttribute('aria-pressed', b.dataset.k === opt[k]); }
  eng.ring = null; eng.dirty = true;
}
$$('#tipKinds button').forEach(b => b.onclick = () => { opt.kind = b.dataset.kind; store.set('opt', opt); if (opt.kind !== 'round') pickTip(TIP[opt[opt.kind]] ? opt[opt.kind] : tipsOf(opt.kind)[0].k); tipUI(); }); $('#tipCat').onchange = () => tipUI(); $('#rnd').onchange = e => { opt.rnd = e.target.checked; store.set('opt', opt); eng.dirty = true; };
// lasso: lines drawn on the view, or on the flat picture
let sten = null, stenN = 0, lassoMode = 0; const lassoModes = m => { lassoMode = m; $$('#lMode2 button').forEach(b => b.setAttribute('aria-pressed', +b.dataset.lm === m)); }, selUI = () => { const on = !!(eng.sels && eng.sels.size); for (const i of ['#selFill', '#selInv', '#selOff']) $(i).disabled = !on; $('#selClose').hidden = !on && !sten; }; $$('#lMode2 button').forEach(b => b.onclick = () => lassoModes(+b.dataset.lm)); lassoModes(0); selUI();
// the line being drawn: L = its points, C = which of them were clicked, mode = new, add or take away
let line = null; const near = (x, y) => line && line.C.length > 2 && Math.hypot(x - line.L[0][0], y - line.L[0][1]) < 13;
function drawLasso(x, y) {
  const S = $('#lasso'), P = line ? line.L : [], d = P.length ? 'M' + [...P, ...(x === undefined ? [] : [[x, y]])].map(p => p.map(Math.round).join(' ')).join('L') : '', shut = x !== undefined && near(x, y); for (const p of $$('#lasso path')) p.setAttribute('d', d);
  $('#lasso g').replaceChildren(...(line ? line.C.map((n, i) => { const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); c.setAttribute('cx', P[n][0]); c.setAttribute('cy', P[n][1]); c.setAttribute('r', i ? 3 : shut ? 9 : 6.5); if (!i) c.setAttribute('class', shut ? 'first shut' : 'first'); return c; }) : [])); S.classList.toggle('on', !!line);
}
function dropLine() { if (!line) return; line = null; if (act && act.k === 'lasso') act = null; drawLasso(); }
function backLine() { if (!line) return; line.C.pop(); if (!line.C.length) return dropLine(); line.L.length = line.C.at(-1) + 1; drawLasso(); }
function endLine() { const l = line; dropLine(); if (l) lassoed(l.L, l.mode); }
function lassoDown(x, y, e) {
  if (near(x, y)) return endLine(); if (!line) line = {L: [], C: [], mode: e.shiftKey ? 1 : e.ctrlKey ? 2 : lassoMode}; const q = line.L.at(-1); if (!q || Math.hypot(x - q[0], y - q[1]) > 2) { line.L.push([x, y]); line.C.push(line.L.length - 1); } act = {k: 'lasso', far: 0}; drawLasso(x, y);
}
// holding the button and moving draws freely; letting go makes the next point, or closes the line when it is back at the first one
function lassoDrag(x, y) { const q = line.L.at(-1), d = Math.hypot(x - q[0], y - q[1]); if (d < 3) return; act.far += d; line.L.push([x, y]); drawLasso(); }
function lassoUp(a, x, y) { if (!line || a.far < 8) return; const p = line.L[0]; if (a.far > 40 && Math.hypot(x - p[0], y - p[1]) < 13) return endLine(); line.C.push(line.L.length - 1); drawLasso(x, y); }
function lassoed(L, mode) {
  const X = L.map(p => p[0]), Y = L.map(p => p[1]), big = Math.max(Math.max(...X) - Math.min(...X), Math.max(...Y) - Math.min(...Y)) > 5; if (!big) return;
  const f = eng.flat.on, d = eng.flat.doc, w = f ? Math.min(2048, d.w) : V.clientWidth, h = f ? Math.round(w * d.h / d.w) : V.clientHeight, c = new OffscreenCanvas(w, h), x = c.getContext('2d'); x.fillStyle = '#000'; x.fillRect(0, 0, w, h); x.fillStyle = '#fff'; x.beginPath(); for (const p of L) { const q = f ? eng.flatUV(d, ...p) : [p[0] / w, p[1] / h]; x.lineTo(q[0] * w, q[1] * h); } x.fill(); eng.select(c, mode, f ? d : null); selUI();
}
// the selection (lasso, stencil or both) stays until it is closed
function closeSel() { eng.deselect(); if (sten || $('#cSten [aria-pressed=true]')) setSten(''); selUI(); }
$('#selClose').onclick = closeSel;
$('#selOff').onclick = () => { eng.deselect(); selUI(); }; $('#selInv').onclick = () => eng.invertSel();
$('#selFill').onclick = () => { if (eng.st) return; const g = {}, n0 = undo.at(-1); const D = [...(eng.sels || [])].filter(d => !d.sel.none && active().includes(d) && eng.live().some(p => p.doc === d)); for (const d of D) { const l = d.layers[d.active]; if (l && (!l.on || !l.op)) { toast('This layer is hidden. Show it first, or pick another layer.', true); continue; } if (!room(d)) continue; const was = fresh(d) ? snap(d) : null; used(); done(eng.fill(d, {tool: 0, color, op: opt.op / 100, hard: 1, type: 0, size: 1}, [0, 0, 0], 1), was); } for (let i = undo.length - 1; i >= 0 && undo[i] !== n0; i--) undo[i].g = g; stenShow(false); };
// stencils: paint only lands where the stencil is
async function setSten(k) {
  const t = STEN[k], n = ++stenN; sten = null; eng.setStencil(null); if (t) try { t.x = await (t.x || (t.x = greyTex(`pics/stencils/${k}.png`))); if (n !== stenN) return; sten = t; await fitted(); if (n !== stenN) return; eng.setStencil({key: k, img: t.x, inv: $('#sInv').checked, show: true}); $('#sShow').checked = true; if (cur && !eng.scene.mesh.sims) toast('Stencils do not fit this animal', true); } catch (e) { t.x = null; fail(e); } stenUI();
}
// how the stencils lie on this horse
const NOSTEN = new Set('feather mechhorse statue otsstatue plastic bouncy cow3 cow4 stag stagantlers moose genbear bear reindeer yulegoat'.split(' '));   // not horses
async function fitted() { const M = eng.scene && eng.scene.mesh; if (cur) $('#cSten').hidden = !SET.stencils.length || NOSTEN.has(bodyId(cur.m.id)); selUI(); if (!sten || !M || M.sims !== undefined) return; const r = await fetch(`pics/stencils/fit/${bodyId(M.id)}.bin`); M.sims = r.ok && !NOSTEN.has(bodyId(M.id)) ? new Uint16Array(await r.arrayBuffer()) : null; eng.dirty = true; }
function stenUI() {
  const C = $('#sCat'), G = $('#sGrid'); $('#cSten').hidden = !SET.stencils.length || !!cur && NOSTEN.has(bodyId(cur.m.id)); if (!C.options.length) C.append(el('option', {value: '', textContent: 'Choose a kind…'}), ...groupsOf(SET.stencils).map(c => el('option', {value: c, textContent: c}))); if (G.dataset.g !== C.value) { G.dataset.g = C.value; G.replaceChildren(...SET.stencils.filter(x => x.c === C.value).map(x => el('button', {title: x.n, 'data-k': x.k, onclick: () => setSten(sten && sten.k === x.k ? '' : x.k)}, el('img', {src: `pics/stencils/icons/${x.k}.webp`, alt: '', loading: 'lazy'}), x.n))); }
  G.hidden = !C.value; for (const b of G.children) b.setAttribute('aria-pressed', !!sten && b.dataset.k === sten.k); $('#sOf').textContent = sten ? sten.n : ''; $('#sOpt').hidden = !sten; selUI();
}
function stenShow(v) { if (!eng.sten) return; eng.sten.show = v; $('#sShow').checked = v; eng.dirty = true; }
$('#sCat').onchange = stenUI; $('#sInv').onchange = e => { if (eng.sten) eng.setStencil({...eng.sten, inv: e.target.checked}); }; $('#sShow').onchange = e => stenShow(e.target.checked);
$('#sFill').onclick = () => { const size = d => eng.live().reduce((n, p) => n + (p.doc === d ? p.c : 0), 0), d = cur && eng.show.body && active().filter(d => kindOf(d) === 'body').sort((a, b) => size(b) - size(a))[0]; if (!d || !sten || eng.st) return; if (!eng.mask(d)) return toast('Stencils do not fit this animal', true); choose(d); const l = d.layers[d.active]; if (l && (!l.on || !l.op)) return toast('This layer is hidden. Show it first, or pick another layer.', true); if (!room(d)) return; const was = fresh(d) ? snap(d) : null; used(); done(eng.fill(d, {tool: 0, color, op: opt.op / 100, hard: 1, type: 0, size: 1}, [0, 0, 0], 1), was); stenShow(false); };
if (SET.by) $('#by').textContent = `Brushes, stamps and stencils made by ${SET.by} for The Sims 4`; stenUI(); if (opt.kind !== 'round') pickTip(TIP[opt[opt.kind]] ? opt[opt.kind] : tipsOf(opt.kind)[0].k);
 kind(opt.type); if (!store.get('sides', 0)) { opt.sym = false; store.set('sides', 1); store.set('opt', opt); } eng.sym = $('#sym').checked = opt.sym; $('#sym').onchange = e => { opt.sym = eng.sym = e.target.checked; eng.dirty = true; store.set('opt', opt); }; eng.fullLight = $('#light').checked = true; $('#light').onchange = e => { eng.fullLight = e.target.checked; eng.dirty = true; };

// ---------- view
function camera(v) { if (!eng.scene) return; const M = eng.scene.mesh, a = $('#view').clientWidth / Math.max(1, $('#view').clientHeight - 130), b = M.box; let box = b; if (v === 'face') { const s = b.hi.map((x, i) => x - b.lo[i]); box = {lo: [b.lo[0], b.lo[1] + s[1] * .62, b.lo[2]], hi: [b.hi[0], b.hi[1], b.lo[2] + s[2] * .3]}; } const Y = {side: -1.2, side2: 1.2, front: 0, back: Math.PI, face: -.9}[v]; eng.frame(box, a, Y, v === 'face' ? .08 : .1); eng.cam.dist *= $('#view').clientHeight / Math.max(1, $('#view').clientHeight - 130); eng.cam.at[1] -= v === 'face' ? 0 : .06; eng.ring = null; }
$$('#cams button').forEach(b => b.onclick = () => camera(b.dataset.cam));
$('#mirror').onclick = e => { eng.mirror = !eng.mirror; e.currentTarget.setAttribute('aria-pressed', eng.mirror); eng.ring = null; eng.stale = eng.dirty = true; };
function shows() { for (const [k, id] of [['body', '#showBody'], ['hair', '#showHair']]) { const b = $(id), on = eng.show[k]; b.setAttribute('aria-pressed', on); b.title = (on ? 'Hide the ' : 'Show the ') + k; b.querySelector('use').setAttribute('href', on ? '#i-eye' : '#i-off'); } eng.stale = eng.dirty = true; eng.ring = null; }
$('#showBody').onclick = () => { eng.show.body = !eng.show.body; if (!eng.show.body) eng.show.hair = true; shows(); }; $('#showHair').onclick = () => { eng.show.hair = !eng.show.hair; if (!eng.show.hair) eng.show.body = true; shows(); };
$$('[data-mode]').forEach(b => b.onclick = () => { eng.flat.on = b.dataset.mode === 'flat'; eng.flat.z = 1; eng.flat.x = eng.flat.y = 0; eng.flat.doc = lod; eng.ring = null; refresh(); });
const pickKind = k => { const d = active().find(d => kindOf(d) === k); if (d) { lod = eng.flat.doc = d; refresh(); } }; $('#flatBody').onclick = () => pickKind('body'); $('#flatHair').onclick = () => { const H = active().filter(d => kindOf(d) === 'hair'); if (H.length) { lod = eng.flat.doc = H[(H.indexOf(lod) + 1) % H.length]; refresh(); } };
$('#wire').onclick = e => { eng.flat.wire = !eng.flat.wire; e.target.setAttribute('aria-pressed', eng.flat.wire); eng.dirty = true; }; $('#alpha').onclick = e => { eng.flat.alpha = !eng.flat.alpha; e.target.setAttribute('aria-pressed', eng.flat.alpha); eng.dirty = true; };

function refresh() {
  eng.dirty = true; if (!cur) return; const f = eng.flat.on, A = active(); title();
  $$('[data-mode]').forEach(b => b.setAttribute('aria-pressed', (b.dataset.mode === 'flat') === f)); $('#cams').hidden = f; $('#flats').hidden = !f; $('#shows').hidden = f; $('#flatHair').hidden = !A.some(d => kindOf(d) === 'hair'); if (lod) { $('#flatBody').setAttribute('aria-pressed', kindOf(lod) === 'body'); $('#flatHair').setAttribute('aria-pressed', kindOf(lod) === 'hair'); } $('#showHair').hidden = !cur.m.parts.some(p => p.k === 'hair'); shows();
  const sty = $('#styles'), had = sty.childElementCount; sty.replaceChildren(...(f || cur.m.all || stylesOf(cur).length < 2 || !cur.refs.some((r, i) => r && cur.m.parts[i].k === 'hair') ? [] : [el('span', {textContent: 'Hairstyle'}), ...stylesOf(cur).map(i => [cur.m.styles[i], i]).map(([s, i]) => el('button', {textContent: s, 'aria-pressed': i === cur.style, onclick: () => { if (i !== cur.style) change({...clone(cur), style: i}); }}))])); sty.hidden = !sty.childElementCount;
  if (had && sty.hidden) { const st = $('#stage').style; st.opacity = .999; requestAnimationFrame(() => requestAnimationFrame(() => { st.opacity = ''; eng.stale = eng.dirty = true; })); }   // the whole view is drawn anew: some graphics cards leave a crumb of the buttons behind
  layersUI(); buttons(); mark(); fxUI(); fxAddUI();
}

// ---------- layers
function layersUI() {
  const d = lod; if (!d) return; const what = `(${kindOf(d)})`; $('#lOf').textContent = $('#tOf').textContent = what;
  $('#layers').replaceChildren(...d.layers.map((l, i) => el('div', {className: 'ly' + (i === d.active ? ' on' : ''), onclick: () => { if (d.active !== i) { d.active = i; layersUI(); } }}, el('button', {className: 'ic', title: l.on ? 'Hide this layer' : 'Show this layer', onclick: e => { e.stopPropagation(); layered(() => l.on = !l.on); }}, icon(l.on ? 'eye' : 'off')), el('input', {value: l.name, readOnly: i !== d.active, 'aria-label': 'Layer name', onchange: e => { l.name = e.target.value || 'Layer'; }}))).reverse(), el('div', {className: 'ly fix', textContent: 'Original coat'}));
  const l = d.layers[d.active]; picUI(l); $('#lProps').hidden = !l; $('#lDel').disabled = !l; $('#lUp').disabled = !l || d.active >= d.layers.length - 1; $('#lDown').disabled = !l || d.active < 1; if (l) { $('#lOp').value = l.op * 100; $('#lOp').nextElementSibling.textContent = Math.round(l.op * 100) + '%'; $('#lMode').value = l.mode; } d.tune.forEach((v, i) => { const x = $('#t' + i); x.value = v * 100; x.nextElementSibling.textContent = x.value; });
}
$('#lMode').append(...BLENDS.map((b, i) => el('option', {value: i, textContent: b, hidden: i === 1}))); $('#lAdd').onclick = () => { if (lod && lod.layers.length >= 12) return toast('12 layers is the most one texture can have', true); layered(d => eng.layer(d, 'Paint ' + (d.layers.length + 1))); }; $('#lDel').onclick = () => layered(d => { (d.trash ||= []).push(...d.layers.splice(d.active, 1)); d.active = Math.max(0, Math.min(d.active, d.layers.length - 1)); });
const move = s => layered(d => { const [l] = d.layers.splice(d.active, 1); d.active += s; d.layers.splice(d.active, 0, l); }); $('#lUp').onclick = () => move(1); $('#lDown').onclick = () => move(-1); $('#lMode').onchange = e => layered(d => d.layers[d.active].mode = +e.target.value);
function live(i, f) { i.oninput = () => { if (!lod) return; before(lod); f(lod, +i.value / 100); i.nextElementSibling.textContent = i.value + (i.id === 'lOp' ? '%' : ''); eng.compose(lod); }; i.onchange = after; } live($('#lOp'), (d, v) => d.layers[d.active].op = v); [0, 1, 2, 3].forEach(k => live($('#t' + k), (d, v) => d.tune[k] = v)); $('#tReset').onclick = () => { if (lod && lod.tune.some(x => x)) layered(d => d.tune = [0, 0, 0, 0]); };

// ---------- pictures lying on the horse: a layer that keeps its picture and its place, so it can be moved, resized and turned at any time
const picOn = () => { const l = cur && lod && lod.layers[lod.active]; return l && l.pic && !cur.locked ? l : null; }, fresh = d => !d.layers.length || !!d.layers[d.active].pic;   // fresh: paint needs a new layer first
const room = d => d.layers.length < 12 || !fresh(d) || (toast('12 layers is the most one texture can have', true), false);
function setPic(l, at) { l.pic = {img: l.pic.img, at: {...l.pic.at, ...at}}; eng.decal(lod, l); eng.compose(lod); }
function picUI(l = picOn()) { const on = !!l && l === picOn(); $('#picProps').hidden = !on; if (!on) return; const a = l.pic.at; $('#picSize').value = Math.log10(a.s / .5) * 100; $('#picTurn').value = Math.round(a.a * 180 / Math.PI); $('#picSay').textContent = eng.flat.on ? 'Go to "3D horse" to move this picture with the mouse.' : 'Drag the picture to move it, pull a corner to resize it or the middle of a side to stretch it. To paint over it, add a new layer.'; }
const picS = s => Math.max(.04, Math.min(6, s));
for (const [id, f] of [['#picSize', v => ({s: picS(.5 * Math.pow(10, v / 100))})], ['#picTurn', v => ({a: v * Math.PI / 180})]]) { $(id).oninput = e => { const l = picOn(); if (!l) return; before(lod); setPic(l, f(+e.target.value)); }; $(id).onchange = after; }
for (const [id, k] of [['#picFlip', 'f'], ['#picFlipV', 'v']]) $(id).onclick = () => { const l = picOn(); if (l) { before(lod); setPic(l, {[k]: -(l.pic.at[k] || 1)}); after(); } }; $('#picFlat').onclick = () => { if (picOn()) { layered(d => d.layers[d.active].pic = null); toast('This is a paint layer now'); } };
$('#picFind').onclick = () => { const l = picOn(); if (!l) return; if (eng.flat.on) $('[data-mode="3d"]').click(); const z = l.pic.at.z; eng.cam.pitch = Math.asin(Math.max(-.99, Math.min(.99, z[1]))); eng.cam.yaw = Math.atan2(-z[0], -z[2]); eng.stale = eng.dirty = true; };
// the frame round the picture, as it lies on the horse seen from here: four corners, the middles of the sides (top, right, bottom, left; null where there is no room), the knob to turn it. null when it looks away
function picFrame() {
  const l = picOn(); if (!l || !l.on || !l.op || eng.flat.on || float || line || ['lasso', 'pick', 'morph'].includes(opt.tool) || !eng.show[kindOf(lod)]) return null; const {img, at} = l.pic, e = eng.axes(); if (at.z.reduce((s, v, i) => s + v * e.z[i], 0) < .15) return null;
  const {ax, ay} = eng.picAxes(at), [w, h] = eng.picSize(img, at), P = (a, b) => eng.onView(at.c.map((v, i) => v + ax[i] * at.f * a * w / 2 + ay[i] * (at.v || 1) * b * h / 2)), C = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(q => P(...q)), m = P(0, 0), t = P(0, 1), k = Math.hypot(t[0] - m[0], t[1] - m[1]) || 1; return {l, C, M: sides(C), m, t, knob: [t[0] + (t[0] - m[0]) / k * 28, t[1] + (t[1] - m[1]) / k * 28]};
}
const sides = C => C.map((p, i) => { const q = C[(i + 1) % 4]; return Math.hypot(p[0] - q[0], p[1] - q[1]) < 44 ? null : [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]; });
// the arrow for pulling something away from its middle in this direction
const arrow = (x, y) => ['ew-resize', 'nwse-resize', 'ns-resize', 'nesw-resize'][Math.round((Math.atan2(y, x) + Math.PI) / (Math.PI / 4)) % 4];
// what of the frame is under the pointer: 'turn', 'size', 'side' (n: which one), 'move' or nothing
function picHit(x, y) {
  if (held.has('Space') || held.has('Alt')) return null; const F = picFrame(); if (!F) return null; const near = (p, r) => Math.hypot(p[0] - x, p[1] - y) < r; if (near(F.knob, 14)) return {F, k: 'turn'}; if (F.C.some(p => near(p, 13))) return {F, k: 'size'}; { const n = F.M.findIndex(p => p && near(p, 12)); if (n >= 0) return {F, k: 'side', n}; }
  let s = 0; F.C.forEach((p, i) => { const q = F.C[(i + 1) % 4]; s += Math.sign((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])); }); return Math.abs(s) === 4 ? {F, k: 'move'} : null;
}
let picWas = ''; function picDraw() { const F = picFrame(), s = F ? framed(F).map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ') : ''; if (s === picWas) return; picWas = s; const b = $('#picBox'); b.toggleAttribute('hidden', !F); if (F) frameTo(b, F); }
const framed = F => [...F.C, F.t, F.knob, ...F.M.filter(p => p)];
function frameTo(b, F) { b.querySelector('polygon').setAttribute('points', F.C.map(p => p[0] + ',' + p[1]).join(' ')); const L = b.querySelector('line'); L.setAttribute('x1', F.t[0]); L.setAttribute('y1', F.t[1]); L.setAttribute('x2', F.knob[0]); L.setAttribute('y2', F.knob[1]); b.querySelectorAll('circle').forEach((c, i) => { const p = i < 4 ? F.C[i] : F.knob; c.setAttribute('cx', p[0]); c.setAttribute('cy', p[1]); }); b.querySelectorAll('rect').forEach((c, i) => { const p = F.M[i]; c.toggleAttribute('hidden', !p); if (!p) return; const q = F.C[i], a = Math.atan2(F.C[(i + 1) % 4][1] - q[1], F.C[(i + 1) % 4][0] - q[0]) * 180 / Math.PI; c.setAttribute('transform', `translate(${p[0]} ${p[1]}) rotate(${a})`); }); }
// how a picture of size s lies at this point of the view: flat on the horse like a sticker, upright as seen from here. null beside the horse
function lieOn(kind, X, Y, s) {
  const h = eng.pickOn(kind, X, Y); if (!h) return null; const e = eng.axes(), dot = (a, b) => a.reduce((t, v, i) => t + v * b[i], 0), unit = v => { const l = Math.hypot(...v) || 1; return v.map(x => x / l); }, off = (v, z) => { const k = dot(v, z); return v.map((x, i) => x - z[i] * k); }, r = Math.max(6, Math.min(260, s * .4 / eng.onView(h.p)[2])), n = [...h.n];
  for (let i = 1; i < 4; i++) for (let j = 0; j < 10; j++) { const a = (j + i / 3) * Math.PI / 5, q = eng.pickOn(kind, X + Math.cos(a) * r * i / 3, Y + Math.sin(a) * r * i / 3); if (q && Math.hypot(...q.p.map((v, k) => v - h.p[k])) < s * .6 + .04) q.n.forEach((v, k) => n[k] += v); }
  let z = unit(n); if (dot(z, e.z) < .3) z = unit(z.map((v, i) => v + e.z[i] * .5)); const y = unit(off(e.y, z)), x = unit(off(off(e.x, z), y)); return {c: h.p, x, y, z};
}
// moved, resized or turned with the mouse: worked out once for every picture on the screen
function picStep() {
  if (!act || act.k !== 'pic' || !act.now) return; const [x, y] = act.now, a = act, at = a.l.pic.at; a.now = null; before(lod);
  if (a.do === 'move') { const X = x - a.off[0], Y = y - a.off[1], h = lieOn(a.kind, X, Y, at.s), e = eng.axes(); if (h) setPic(a.l, h); else { const [px, py, k] = eng.onView(at.c); setPic(a.l, {c: at.c.map((v, i) => v + (e.x[i] * (X - px) - e.y[i] * (Y - py)) * k)}); } }
  else { const v = a.flat(x, y); if (a.do === 'size') setPic(a.l, {s: picS(a.at.s * Math.hypot(...v) / a.d0)}); else if (a.do === 'side') setPic(a.l, stretched(a, v)); else { let r = a.at.a + Math.atan2(v[1], v[0]) - a.r0; if (held.has('Shift')) r = Math.round(r / (Math.PI / 12)) * Math.PI / 12; setPic(a.l, {a: Math.atan2(Math.sin(r), Math.cos(r))}); } }
  picUI();
}
// one side goes along with the mouse, the one across from it stays where it is. v: the pointer in the plane of the picture, in cm to the right and down
function stretched(a, v) {
  const {at, n, v0} = a, img = a.l.pic.img, c = Math.cos(at.a), s = Math.sin(at.a), up = !(n % 2), g = n === 1 || n === 2 ? 1 : -1, d = (up ? -v[0] * s + v[1] * c + v0[0] * s - v0[1] * c : v[0] * c + v[1] * s - v0[0] * c - v0[1] * s) * .01 * g, was = eng.picSize(img, at)[up ? 1 : 0], now = Math.max(.02, Math.min(8, was + d)), m = (now - was) / 2 * g, k = up ? 'h' : 'w';
  const e = at.x.map((x, i) => up ? -(x * s + at.y[i] * c) : x * c - at.y[i] * s); return {[k]: (at[k] || 1) * now / was, c: at.c.map((x, i) => x + e[i] * m)};
}
function picDown(x, y, p) { const {F, k} = p, m = F.m, u = eng.onView(F.l.pic.at.c.map((v, i) => v + F.l.pic.at.x[i] * .01)), w = eng.onView(F.l.pic.at.c.map((v, i) => v + F.l.pic.at.y[i] * .01)); const [ux, uy, wx, wy] = [u[0] - m[0], u[1] - m[1], m[0] - w[0], m[1] - w[1]], D = ux * wy - uy * wx || 1e-9, flat = (X, Y) => [((X - m[0]) * wy - (Y - m[1]) * wx) / D, ((Y - m[1]) * ux - (X - m[0]) * uy) / D], v = flat(x, y);   // flat: from the view to the plane the picture lies in
  eng.ring = null; eng.dirty = true; act = {k: 'pic', do: k, n: p.n, v0: v, l: F.l, kind: kindOf(lod), at: F.l.pic.at, m, off: [x - m[0], y - m[1]], flat, d0: Math.hypot(...v) || 1, r0: Math.atan2(v[1], v[0]), last: [x, y]}; }
// a new picture lies in the middle of what can be seen of the horse
function addPic(name, src, d, nth = 0) {
  if (d.layers.length >= 12) { toast('12 layers is the most one texture can have', true); return false; } const kind = kindOf(d), k = Math.min(1, 2048 / Math.max(src.w, src.h)), w = Math.max(1, Math.round(src.w * k)), h = Math.max(1, Math.round(src.h * k)); let q = src.px;
  if (k < 1) { const a = new OffscreenCanvas(src.w, src.h), b = new OffscreenCanvas(w, h), g = b.getContext('2d'); a.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(q.buffer, q.byteOffset, src.w * src.h * 4), src.w, src.h), 0, 0); g.imageSmoothingQuality = 'high'; g.drawImage(a, 0, 0, w, h); q = g.getImageData(0, 0, w, h).data; }
  const px = new Uint8Array(w * h * 4); for (let i = 0; i < px.length; i += 4) { const a = q[i + 3]; for (let j = 0; j < 3; j++) px[i + j] = q[i + j] * a / 255 + .5; px[i + 3] = a; }
  const W = V.clientWidth, H = V.clientHeight; let best = null; for (let y = 20; y < H; y += 14) for (let x = 20; x < W; x += 14) { const n = eng.pickOn(kind, x, y); if (n) { const r = Math.hypot(x - W / 2 - nth * 40, y - H * .45 - nth * 30); if (!best || r < best.r) best = {r, p: n.p, x, y}; } }
  if (!best) { camera('side'); const n = eng.scene.mesh.boxOf(eng.scene.parts.filter(p => p.doc === d)); best = {p: n.lo.map((v, i) => (v + n.hi[i]) / 2)}; } const e = eng.axes(), s = snap(d), l = eng.layer(d, name); l.pic = {img: {w, h, px}, at: {c: best.p, x: e.x, y: e.y, z: e.z, s: .5, a: 0, f: 1, ...(best.r ? lieOn(kind, best.x, best.y, .5) : {})}}; eng.decal(d, l); d.painted = true; cur.edited = true; eng.compose(d); push({k: 'layers', d, s}); lod = eng.flat.doc = d; return true;
}
async function placePics(L) { if (eng.flat.on) $('[data-mode="3d"]').click(); if (['lasso', 'pick', 'morph', 'eraser'].includes(opt.tool)) tool('brush'); const g = {}; let n = 0; for (const x of L) { if (!eng.show[kindOf(x.d)]) { eng.show[kindOf(x.d)] = true; shows(); } if (addPic(clean(x.n), x, x.d, n)) { undo.at(-1).g = g; n++; } } refresh(); if (n) toast(n > 1 ? `${n} pictures are on the horse. Pick one in Layers to move it.` : 'Drag the picture where you want it'); }

// ---------- painting
const V = $('#view'); let act = null, held = new Set();
const at = e => { const r = V.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
function spot(x, y) { if (!eng.flat.on) return eng.pick(x, y); const d = eng.flat.doc; if (!d) return null; const uv = eng.flatUV(d, x, y); return uv[0] < 0 || uv[1] < 0 || uv[0] > 1 || uv[1] > 1 ? null : {part: {doc: d, kind: kindOf(d)}, p: [uv[0], uv[1], 0], uv}; }
const brushR = e => (eng.flat.on ? radius() * .2 : radius()) * (e && e.pointerType === 'pen' ? .25 + .75 * e.pressure : 1);
function ring(h) { const t = opt.tool; eng.ring = h && (t === 'brush' || t === 'eraser' || t === 'soft' || t === 'morph') && !held.has('Alt') ? eng.flat.on ? {flat: true, uv: h.uv, r: brushR()} : {p: h.p, r: brushR(), doc: h.part.doc} : null; const T = eng.ring && tipNow(); if (T && T.x && T.x.t) { const a = angleNow(T), g = eng.ring; g.tip = T.x; g.letters = T.l; g.color = t === 'brush' ? color : [1, 1, 1]; if (g.flat) g.rt = [Math.cos(a), Math.sin(a)]; else { g.ru = eng.upright(h.n, a); g.rr = crossOf(h.n, g.ru); } } eng.dirty = true; }
const crossOf = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
// one print of a picture brush or stamp
function print(h, r) { const a = angleNow(act.tip); eng.add({p: h.p, n: h.n, r, u: eng.flat.on ? [Math.cos(a), Math.sin(a), 0] : eng.upright(h.n, a)}); act.q = h.p; turnBy = Math.random() * 6.2832; }
function choose(d) { if (lod !== d) { lod = eng.flat.doc = d; layersUI(); } }
function grab(h) { const c = eng.pixel(h.part.doc, ...h.uv); setColor([c[0], c[1], c[2]].map(x => x / 255)); }
// morph: the place under the pointer goes along with it. Past the edge of the horse the drag simply goes on, so a mane can be pulled longer
function pulled(e) {
  const [x, y] = at(e), L = act.last, f = eng.flat.on, k = f ? act.d.h / act.d.w : 1, r = brushR(e), n = Math.max(1, Math.ceil(Math.hypot(x - L[0], y - L[1]) / 5)), len = v => Math.hypot(v[0], v[1] * k, v[2]);
  for (let i = 1; i <= n; i++) {
    const X = L[0] + (x - L[0]) * i / n, Y = L[1] + (y - L[1]) * i / n; let h = f ? {p: [...eng.flatUV(act.d, X, Y), 0]} : eng.pick(X, Y);
    if (!f && (!h || h.part.doc !== act.d)) { const a = eng.axes(), E = eng.mats(1, 1).eye, z = E.reduce((s, v, j) => s + (v - act.q.p[j]) * a.z[j], 0) * 2 * Math.tan(.275) / V.clientHeight, dx = X - act.at[0], dy = Y - act.at[1]; h = {p: act.q.p.map((v, j) => v + (a.x[j] * dx - a.y[j] * dy) * z), n: act.q.n}; }
    const v = h.p.map((c, j) => c - act.q.p[j]), l = len(v); if (l < r * .06) continue; if (l <= r * 2 + .1) { const m = Math.ceil(l / (r * .25)), s = opt.op / 100 / m; for (let j = 1; j <= m; j++) eng.add({p: act.q.p.map((c, b) => c + v[b] * j / m), v: v.map(c => c * s), n: h.n, r}); } act.q = h; act.at = [X, Y];
  }
  act.last = [x, y];
}
function stroke(e) { if (act.q && act.morph) return pulled(e); const [x, y] = at(e), L = act.last, n = Math.max(1, Math.ceil(Math.hypot(x - L[0], y - L[1]) / 5)), r = brushR(e); for (let i = 1; i <= n; i++) { const h = spot(L[0] + (x - L[0]) * i / n, L[1] + (y - L[1]) * i / n); if (!h || h.part.doc !== act.d) { eng.cut(); act.p = null; continue; } if (act.tip) { const k = act.d.h / act.d.w, f = eng.flat.on; if (act.tip.s ? i === n : !act.q || Math.hypot(h.p[0] - act.q[0], (h.p[1] - act.q[1]) * (f ? k : 1), h.p[2] - act.q[2]) >= act.tip.d * r) print(h, r); continue; } if (act.p && Math.hypot(...h.p.map((v, k) => v - act.p[k])) > r * 2 + .1) eng.cut(); eng.add({p: h.p, n: h.n, r}); act.p = h.p; } act.last = [x, y]; }
V.onpointerdown = e => {
  if (!cur || act) return; V.setPointerCapture(e.pointerId); if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); const [x, y] = at(e), h = e.button ? null : spot(x, y), t = held.has('Space') ? 'move' : e.altKey ? 'pick' : opt.tool, flat = eng.flat.on;
  const rc = e.button === 2 && !float && !line && {x, y, t: performance.now()};   // a right click that does not become a drag
  if (line && e.button === 2) { dropLine(); return closeSel(); }
  if (line && (e.button || t !== 'lasso')) return;   // the line would no longer fit if the horse moved
  if (float) return act = {k: flat || e.button ? 'pan' : 'turn', last: [x, y]};   // while a copied piece is loose, the horse can be turned under it
  if (!e.button && t === 'lasso') return lassoDown(x, y, e);
  if (!e.button && t === 'eraser' && picHit(x, y)) { toast('To erase parts of this picture, click "Turn into paint" under Layers first.'); return act = null; }
  { const p = !e.button && picHit(x, y); if (p) return picDown(x, y, p); }
  if (cur.locked && !e.button && t !== 'move' && t !== 'pick') { locked(); return act = {k: flat ? 'pan' : 'turn', last: [x, y]}; }   // a locked horse only turns
  if (e.button === 2 && !e.shiftKey && !flat) act = {k: 'turn', last: [x, y]}; else if (e.button || t === 'move' || !h) act = {k: 'pan', last: [x, y]};
  else if (t === 'pick') { grab(h); act = {k: 'pick'}; }
  else if (t === 'morph') { const d = h.part.doc; choose(d); act = {k: 'paint', morph: true, d, q: h, at: [x, y], last: [x, y]}; eng.beginMorph(d, {both: h.part.kind === 'hair', flat}); stenShow(false); }
  else { const d = h.part.doc; choose(d); const l = d.layers[d.active]; if (l && (!l.on || !l.op)) { toast('This layer is hidden. Show it first, or pick another layer.', true); return act = null; }
    const o = {tool: {brush: 0, eraser: 1, soft: 2}[t] ?? 0, color, op: opt.op / 100, hard: opt.hard / 100, type: opt.type, size: opt.grain / 100, both: h.part.kind === 'hair', flat};
    if (t === 'eraser' && fresh(d)) { toast(d.layers.length ? 'To erase parts of this picture, click "Turn into paint" under Layers first.' : 'There is no paint here to erase yet.'); return act = null; }
    if (!room(d)) return act = null; if (fresh(d)) act = {first: snap(d)}; if (t !== 'eraser' && t !== 'soft') used();
    if (t === 'fill') { const c = eng.pixel(d, ...h.uv), was = act && act.first, u = eng.fill(d, o, [c[0], c[1], c[2]].map(v => v / 255), opt.tol / 100); done(u, was); return act = null; }
    const T = tipNow(); if (T) { if (!T.x || !T.x.t) { pickTip(T.k); toast('One moment, this brush is still loading'); return act = null; } Object.assign(o, {tip: T.x, letters: T.l, single: T.s}); } act = {k: 'paint', d, last: [x, y], p: h.p, first: act && act.first, tip: T}; eng.begin(d, o); if (T) print(h, brushR(e)); else eng.add({p: h.p, n: h.n, r: brushR(e)}); stenShow(false); }
  if (rc && act) act.rc = rc; if (act.k === 'turn' || act.k === 'pan') V.style.cursor = 'grabbing'; if (act.k !== 'paint') { eng.ring = null; eng.dirty = true; }
};
V.onpointermove = e => {
  const [x, y] = at(e); if (!act && line) return drawLasso(x, y); if (!act) { if (cur && !eng.st && !float) { const p = picHit(x, y); if (p) { ring(null); V.style.cursor = p.k === 'move' ? 'move' : p.k === 'turn' ? 'grab' : p.k === 'side' ? arrow(p.F.M[p.n][0] - p.F.M[(p.n + 2) % 4][0], p.F.M[p.n][1] - p.F.M[(p.n + 2) % 4][1]) : arrow(x - p.F.m[0], y - p.F.m[1]); return; } const h = spot(x, y); ring(h); V.style.cursor = !h || opt.tool === 'move' || held.has('Space') ? 'grab' : opt.tool === 'pick' ? 'crosshair' : 'default'; if (opt.tool === 'lasso' && !held.has('Space')) V.style.cursor = 'crosshair'; } return; }
  if (act.k === 'pic') { act.now = [x, y]; return; }
  if (act.k === 'paint') { const C = e.getCoalescedEvents ? e.getCoalescedEvents() : []; for (const c of C.length ? C : [e]) stroke(c); const h = spot(x, y); ring(h && h.part.doc === act.d ? h : null); return; } if (act.k === 'pick') { const h = spot(x, y); if (h) grab(h); return; } if (act.k === 'lasso') return lassoDrag(x, y);
  if (act.rc) { if (Math.hypot(x - act.rc.x, y - act.rc.y) < (performance.now() - act.rc.t < 350 ? 14 : 5)) return; act.rc = null; }
  const dx = x - act.last[0], dy = y - act.last[1]; act.last = [x, y]; if (eng.flat.on) { eng.flat.x += dx; eng.flat.y += dy; } else if (act.k === 'turn') { eng.cam.yaw += (eng.mirror ? -dx : dx) * .0085; eng.cam.pitch = Math.max(-1.45, Math.min(1.45, eng.cam.pitch + dy * .0085)); } else { const a = eng.axes(), k = eng.cam.dist * .56 / V.clientHeight; for (let i = 0; i < 3; i++) eng.cam.at[i] += (-a.x[i] * dx + a.y[i] * dy) * k; } eng.stale = eng.dirty = true;
};
function done(u, first) { if (!u) return; if (u.k) push(u); else if (first) { const l = u.l; eng.free(u.old); push({k: 'layers', d: u.d, s: first}); void l; } else push({k: 'stroke', d: u.d, l: u.l, old: u.old}); cur.edited = true; layersUI(); }
V.onpointerup = V.onpointercancel = e => { if (!act) return; if (act.k === 'pic') { try { picStep(); } finally { act = null; } if (pend) cur.edited = true; return after(); } const a = act; act = null; if (a.k === 'lasso') return lassoUp(a, ...at(e)); if (a.k === 'paint') done(eng.end(), a.first); if (a.k === 'pick' && opt.tool === 'pick') tool('brush'); if (a.k === 'turn' || a.k === 'pan') tool(opt.tool); if (a.rc && e.type === 'pointerup') rightClick(); };
// right click: closes the selection when there is one; otherwise brush and colour picker take turns
function rightClick() { if (!$('#selClose').hidden || (eng.sels && eng.sels.size)) return closeSel(); if (cur.locked) return; if (opt.tool === 'brush') tool('pick'); else if (opt.tool === 'pick') tool('brush'); }
V.ondblclick = () => { if (line && line.C.length > 2) endLine(); }; new ResizeObserver(dropLine).observe(V);
V.onpointerleave = () => { if (!act) { eng.ring = null; eng.dirty = true; } }; V.oncontextmenu = e => e.preventDefault();
V.addEventListener('wheel', e => { e.preventDefault(); if (act || line) return; const s = Math.max(-1, Math.min(1, e.deltaY / 100)); if (e.shiftKey && tipNow()) { const i = $('#ang'), k = Math.sign(e.deltaY || e.deltaX) * 5; i.value = ((+i.value + k + 540) % 360) - 180; i.oninput(); const [x, y] = at(e); return ring(spot(x, y)); } if (e.ctrlKey) return sized(-s * 3); if (eng.flat.on) { const [x, y] = at(e), d = eng.flat.doc, uv = eng.flatUV(d, x, y); eng.flat.z = Math.max(.4, Math.min(30, eng.flat.z * Math.pow(1.18, -s))); const b = eng.flatBox(d); eng.flat.x += x - (b.x + uv[0] * b.w); eng.flat.y += y - (b.y + uv[1] * b.h); } else eng.cam.dist = Math.max(.25, Math.min(30, eng.cam.dist * Math.pow(1.13, s))); eng.ring = null; eng.stale = eng.dirty = true; }, {passive: false});
const sized = d => { const i = $('#size'); i.value = +i.value + d; i.oninput(); if (eng.ring) { eng.ring.r = brushR(); eng.dirty = true; } };
addEventListener('keydown', e => {
  const typing = e.target.matches('input:not([type=range]):not([type=checkbox]),select,textarea') || $('#dlg').open; held.add(e.code === 'Space' ? 'Space' : e.key); if (e.key === 'Alt') { e.preventDefault(); eng.ring = null; eng.dirty = true; } const k = e.key.toLowerCase();
  if (e.ctrlKey && !typing) { const f = {z: () => e.shiftKey ? step(redo, undo) : step(undo, redo), y: () => step(redo, undo), s: saveP, e: exportUI, o: () => $('#fileP').click(), c: copySel, v: pasteSel}[k]; if (f) { e.preventDefault(); f(); } return; } if (typing || e.ctrlKey || e.altKey) return;
  const t = {b: 'brush', e: 'eraser', s: 'soft', m: 'morph', f: 'fill', i: 'pick', h: 'move', l: 'lasso'}[k]; if (float && (e.key === 'Escape' || e.key === 'Enter')) { e.preventDefault(); return e.key === 'Enter' ? land() : dropFloat(); } if (line && ['Escape', 'Enter', 'Backspace'].includes(e.key)) { e.preventDefault(); return e.key === 'Escape' ? dropLine() : e.key === 'Backspace' ? backLine() : line.C.length > 2 && endLine(); } if (e.key === 'Escape' && !$('#selClose').hidden) closeSel(); if (t) tool(t); else if (k === '[') sized(-3); else if (k === ']') sized(3); else if (e.code === 'Space' && e.target === document.body) e.preventDefault();
});
addEventListener('keyup', e => held.delete(e.code === 'Space' ? 'Space' : e.key)); addEventListener('blur', () => held.clear()); $('#undo').onclick = () => step(undo, redo); $('#redo').onclick = () => step(redo, undo); addEventListener('beforeunload', e => { if (dirty && cur && cur.refs.some(r => r && r.doc && r.doc.painted)) e.preventDefault(); });

// ---------- copy and paste: what the lasso holds, from one horse to another, on the 3D horse and on the flat texture
let clip = null, float = null;
function copySel() {
  if (!cur || eng.st) return; if (line) return toast('Close the line first: click the round point where it began.', true);
  const D = [...(eng.sels || [])].filter(d => d.sel && !d.sel.none && eng.live().some(p => p.doc === d) && (!eng.flat.on || d === eng.flat.doc)); if (!D.length) return toast('Draw around a part with the lasso first, then copy it.', true);
  if (clip) clip.items.forEach(i => eng.free(i.x)); clip = {m: cur.m.id, style: cur.style, flat: eng.flat.on, cam: JSON.stringify(eng.cam), items: D.map(d => ({kind: kindOf(d), part: eng.scene.parts.findIndex(p => p.doc === d), w: d.w, h: d.h, x: eng.cutout(d)})), P: [], box: null};
  const S = []; if (!clip.flat) { const C = new Map(D.map((d, i) => [d, clip.items[i].x])); for (const kind of ['body', 'hair']) if (clip.items.some(i => i.kind === kind)) S.push({kind, ...eng.seen(kind, C)}); }
  else { const d = D[0], x = eng.cutout(d, kindOf(d) === 'hair'); S.push({kind: kindOf(d), w: d.w, h: d.h, px: eng.read(x)}); eng.free(x); }
  let a = 1e9, b = 1e9, c = -1, e = -1; for (const s of S) for (let y = 0, i = 3; y < s.h; y++) for (let x = 0; x < s.w; x++, i += 4) if (s.px[i] > 3) { if (x < a) a = x; if (x > c) c = x; if (y < b) b = y; if (y > e) e = y; }
  if (c < 0) { clip.items.forEach(i => eng.free(i.x)); clip = null; return toast('Turn the horse so you can see the selected part, then copy it.', true); }
  a = Math.max(0, a - 1); b = Math.max(0, b - 1); c = Math.min(S[0].w - 1, c + 1); e = Math.min(S[0].h - 1, e + 1); const w = c - a + 1, h = e - b + 1; clip.box = {x: a, y: b, w, h, W: S[0].w, H: S[0].h, k: S[0].k || 1};
  clip.P = S.map(s => { const px = new Uint8Array(w * h * 4); for (let y = 0; y < h; y++) px.set(s.px.subarray(((b + y) * s.w + a) * 4, ((b + y) * s.w + a + w) * 4), y * w * 4); return {kind: s.kind, px}; });
  $('#lPaste').disabled = false; toast('Copied. Open any horse and press Ctrl+V to paste it.');
}
// the piece first lies loose over the horse: it can be moved, resized and turned before it is put down
function pasteSel() {
  if (!cur || eng.st) return; if (!clip) return toast('Nothing copied yet. Draw around a part with the lasso and press Ctrl+C.', true); if (locked()) return; dropLine(); dropFloat(); const f = eng.flat.on, b = clip.box, W = V.clientWidth, H = V.clientHeight;
  if (!f && !clip.flat && clip.m !== cur.m.id && JSON.stringify(eng.cam) === camHome) { Object.assign(eng.cam, JSON.parse(clip.cam)); eng.stale = eng.dirty = true; }   // seen from the same side as where it was copied
  const c = el('canvas', {className: 'float', width: b.w, height: b.h, title: 'Drag to move it, turn the mouse wheel to resize it, hold Shift with the wheel to turn it'}), g = c.getContext('2d'); for (const p of clip.P) { const o = new Uint8ClampedArray(p.px.length); for (let i = 0; i < o.length; i += 4) { const q = p.px[i + 3]; if (q) { o[i] = p.px[i] * 255 / q; o[i + 1] = p.px[i + 1] * 255 / q; o[i + 2] = p.px[i + 2] * 255 / q; o[i + 3] = q; } } const t = new OffscreenCanvas(b.w, b.h); t.getContext('2d').putImageData(new ImageData(o, b.w, b.h), 0, 0); g.drawImage(t, 0, 0); }
  float = {c, x: W / 2, y: H * .45, s: Math.min(W * .4 / b.w, H * .4 / b.h), a: 0, m: 1, n: 1, w: 1, h: 1}; if (!f && !clip.flat) Object.assign(float, {x: (b.x + b.w / 2) / b.k, y: (b.y + b.h / 2) / b.k, s: 1 / b.k});
  if (f && clip.flat) { const q = eng.flatBox(eng.flat.doc), k = q.h / b.H; Object.assign(float, {x: q.x + (b.x + b.w / 2) * k, y: q.y + (b.y + b.h / 2) * k, s: k}); }
  float.x = Math.max(20, Math.min(W - 20, float.x)); float.y = Math.max(20, Math.min(H - 20, float.y)); float.s0 = float.s;
  let last = null; c.onpointerdown = e => { if (e.button) return; c.setPointerCapture(e.pointerId); last = [e.clientX, e.clientY]; }; c.onpointermove = e => { if (!last) return; float.x += e.clientX - last[0]; float.y += e.clientY - last[1]; last = [e.clientX, e.clientY]; floatAt(); }; c.onpointerup = c.onpointercancel = () => last = null; c.ondblclick = land; c.oncontextmenu = e => e.preventDefault();
  c.addEventListener('wheel', e => { e.preventDefault(); const k = Math.sign(e.deltaY || e.deltaX); if (e.shiftKey) float.a += k * 5; else float.s = Math.max(float.s0 / 5, Math.min(float.s0 * 5, float.s * Math.pow(1.08, -k))); floatAt(); }, {passive: false});
  $('#view').after(c); $('#floatBox').removeAttribute('hidden'); $('#pSame').hidden = !sameSpot().length; $('#pasteBar').hidden = false; eng.ring = null; eng.dirty = true; floatAt();
}
function floatAt() { const f = float; f.a = ((f.a + 540) % 360) - 180; f.c.style.transform = `translate(${f.x - clip.box.w / 2}px,${f.y - clip.box.h / 2}px) rotate(${f.a}deg) scale(${f.s * f.m * f.w},${f.s * f.n * f.h})`; frameTo($('#floatBox'), floatFrame()); $('#pSize').value = Math.log(f.s / f.s0) / Math.log(5) * 100; $('#pTurn').value = f.a; }
// the frame round the loose piece, on the screen
function floatFrame() {
  const f = float, r = f.a * Math.PI / 180, c = Math.cos(r), s = Math.sin(r), w = clip.box.w * f.s * f.w / 2, h = clip.box.h * f.s * f.h / 2, P = (x, y) => [f.x + x * c - y * s, f.y + x * s + y * c], C = [[-w, -h], [w, -h], [w, h], [-w, h]].map(p => P(...p)); return {C, M: sides(C), m: [f.x, f.y], t: P(0, -h), knob: P(0, -h - 28)};
}
{ const b = $('#floatBox'); let g = null; const K = [...b.querySelectorAll('circle,rect')];
  K.forEach(k => { const i = K.filter(x => x.tagName === k.tagName).indexOf(k), what = k.tagName === 'rect' ? 'side' : i < 4 ? 'size' : 'turn';
    k.onpointerenter = () => { if (!float || g) return; const F = floatFrame(), q = F.C[i % 4], p = F.M[i % 4], o = F.M[(i + 2) % 4]; k.style.cursor = what === 'turn' ? 'grab' : what === 'size' ? arrow(q[0] - float.x, q[1] - float.y) : p ? arrow(p[0] - o[0], p[1] - o[1]) : ''; };
    k.onpointerdown = e => { if (e.button || !float) return; e.preventDefault(); k.setPointerCapture(e.pointerId); const [x, y] = at(e); g = {x, y, f: {...float}}; };
    k.onpointermove = e => { if (!g || !float) return; const [x, y] = at(e), o = g.f, f = float;
      if (what === 'turn') { let a = o.a + (Math.atan2(y - o.y, x - o.x) - Math.atan2(g.y - o.y, g.x - o.x)) * 180 / Math.PI; if (e.shiftKey) a = Math.round(a / 15) * 15; f.a = a; }
      else if (what === 'size') f.s = floatS(o.s * Math.hypot(x - o.x, y - o.y) / Math.max(1, Math.hypot(g.x - o.x, g.y - o.y)));
      else { const r = o.a * Math.PI / 180, up = !(i % 2), d = i === 1 || i === 2 ? 1 : -1, ex = up ? -Math.sin(r) : Math.cos(r), ey = up ? Math.cos(r) : Math.sin(r), n = up ? 'h' : 'w', was = clip.box[n] * o.s * o[n], now = Math.max(6, Math.min(6000, was + ((x - g.x) * ex + (y - g.y) * ey) * d)), m = (now - was) / 2 * d; f[n] = o[n] * now / was; f.x = o.x + ex * m; f.y = o.y + ey * m; }   // the side across from it stays where it is
      floatAt(); };
    k.onpointerup = k.onpointercancel = () => { g = null; }; }); }
const floatS = s => Math.max(float.s0 / 5, Math.min(float.s0 * 5, s));
function dropFloat() { if (!float) return; float.c.remove(); $('#floatBox').setAttribute('hidden', ''); float = null; $('#pasteBar').hidden = true; }
$('#pSize').oninput = e => { float.s = float.s0 * Math.pow(5, e.target.value / 100); floatAt(); }; $('#pTurn').oninput = e => { float.a = +e.target.value; floatAt(); }; $('#pFlip').onclick = () => { float.m = -float.m; floatAt(); }; $('#pFlipV').onclick = () => { float.n = -float.n; floatAt(); }; $('#pPut').onclick = () => land(); $('#pOff').onclick = dropFloat; $('#pSame').onclick = () => landSame(); $('#lCopy').onclick = copySel; $('#lPaste').onclick = pasteSel;
// where a copied picture has the very same layout: the same model, and for a mane the same hairstyle
const sameSpot = () => !clip || clip.m !== cur.m.id ? [] : clip.items.map(i => { const p = eng.scene.parts[i.part]; return p && p.on && p.doc && eng.show[p.kind] && (i.kind === 'body' || cur.m.all || clip.style === cur.style) && (!eng.flat.on || p.doc === eng.flat.doc) ? [p.doc, i.x] : null; }).filter(Boolean);
// new paint goes on a layer of its own; everything pasted at once is undone at once
function laid(L) { const g = {}; let n = 0; for (const [d, x] of L) { if (eng.clear(x)) { eng.free(x); continue; } if (d.layers.length >= 12) { eng.free(x); toast('12 layers is the most one texture can have', true); continue; } const s = snap(d), l = eng.layer(d, 'Pasted'); eng.free(l.x); l.x = x; d.painted = true; eng.compose(d); push({k: 'layers', d, s, g}); if (!n++) lod = eng.flat.doc = d; } if (n) { cur.edited = true; dropFloat(); eng.deselect(); selUI(); refresh(); toast('Pasted on a new layer'); } return n; }
function landSame() { if (locked()) return; laid(sameSpot().map(([d, x]) => [d, eng.scaled(x, d.w, d.h)])); }
function land() {
  if (!float || eng.st || locked()) return; const f = float, b = clip.box, r = f.a * Math.PI / 180, c = Math.cos(r), s = Math.sin(r), kx = f.m / f.s / f.w / b.w, ky = f.n / f.s / f.h / b.h, mx = [c * kx, s * kx, .5 - (c * f.x + s * f.y) * kx], my = [-s * ky, c * ky, .5 - (-s * f.x + c * f.y) * ky];
  const have = eng.flat.on ? [kindOf(eng.flat.doc)] : ['body', 'hair'].filter(k => eng.live().some(p => p.kind === k)), out = new Map();
  for (const p of clip.P) { if (eng.flat.on && clip.P.length > 1 && p.kind !== have[0]) continue; const img = eng.upload(p.px, b.w, b.h); for (const t of [eng.gl.TEXTURE_WRAP_S, eng.gl.TEXTURE_WRAP_T]) eng.gl.texParameteri(eng.gl.TEXTURE_2D, t, eng.gl.CLAMP_TO_EDGE);
    for (const [d, x] of eng.land(img, mx, my, eng.flat.on ? eng.flat.doc : null, have.includes(p.kind) ? [p.kind] : have)) { if (!out.has(d)) out.set(d, []); out.get(d).push(x); } eng.free(img); }
  if (!laid([...out].flatMap(([d, X]) => X.map(x => [d, x])))) toast('The piece does not touch this horse. Drag it over the horse first.', true);
}

// ---------- dialogs and files
const dlg = $('#dlg'); function dialog(...k) { dlg.replaceChildren(...k.filter(x => x != null)); if (!dlg.open) dlg.showModal(); } const row = (...b) => el('div', {className: 'row'}, ...b), btn = (t, f, c = 'pill pale') => el('button', {className: c, textContent: t, onclick: f}), close = () => dlg.close();
function radios(name, L, v) { return el('div', {className: 'opts'}, ...L.map(([val, t, d]) => el('label', {}, el('input', {type: 'radio', name, value: val, checked: val === v}), el('b', {textContent: t}), d))); } const picked = n => dlg.querySelector(`input[name=${n}]:checked`).value;
function preview(px, w, h) { const c = el('canvas', {width: 128, height: Math.max(1, Math.round(128 * h / w))}), x = c.getContext('2d'); if (px instanceof ImageBitmap) x.drawImage(px, 0, 0, c.width, c.height); else { const t = new OffscreenCanvas(w, h); t.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(px.buffer, px.byteOffset, w * h * 4), w, h), 0, 0); x.imageSmoothingQuality = 'high'; x.drawImage(t, 0, 0, c.width, c.height); } return c; }
// where files go: the Windows "Save as" window, or the Downloads folder if that is not available
// the app opens the normal Windows dialogs itself; the result writes one file to the chosen place
async function ask(names, kind, many) { const r = await post(`ask?folder=${many ? 1 : 0}&kind=${encodeURIComponent(kind)}`, JSON.stringify(names)); if (r.status === 204) return null; const p = await r.json(); return async (n, b) => { await post(`write?id=${p.id}&name=${encodeURIComponent(n)}`, b); return p.names[n]; }; }
async function saver(name, kind) { const w = await ask([name], kind, false); return w && (b => w(name, b)); }
function down(n, b) { const a = el('a', {href: URL.createObjectURL(b instanceof Blob ? b : new Blob([b])), download: n}); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); }
const pixels = d => eng.read(eng.picture(d)), clean = s => s.replace(/[\\/:*?"<>|]+/g, '_').replace(/\.(png|dds|tga|jpe?g|webp|bmp)$/i, '');
// the picture of a texture. game: in the game's own layout, where both sides of the horse share one piece (the left part of ours, see unfold.js)
const pictureOf = (d, game) => { const px = pixels(d), l = game && layFor(d); if (!l) return {w: d.w, h: d.h, px}; const w = Math.round(d.w / l.f), o = new Uint8Array(w * d.h * 4); for (let y = 0; y < d.h; y++) o.set(px.subarray(y * d.w * 4, (y * d.w + w) * 4), y * w * 4); return {w, h: d.h, px: o}; };
const encode = async (fmt, kind, d, game) => { const p = pictureOf(d, game); return (await post(`encode?fmt=${fmt}&kind=${kind}&w=${p.w}&h=${p.h}`, p.px)).blob(); };
async function pack(L) { const E = new TextEncoder(), B = await Promise.all(L.map(([n, b]) => new Blob([b]))), j = E.encode(JSON.stringify(L.map(([n], i) => [n, B[i].size]))); return new Blob([new Uint32Array([j.length]), j, ...B]); }
function unpack(b) { const n = new DataView(b).getUint32(0, true), L = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))); let o = 4 + n; return L.map(([name, s]) => { const f = new File([b.slice(o, o + s)], name.split('/').pop()); o += s; return f; }); }

// ---------- export
function exportUI() {
  if (!cur) return; const A = active(), n = {}; const L = A.map(d => { const p = eng.scene.parts.find(p => p.doc === d); let name = clean(p.ref.n); if (n[name]) name += '_' + ++n[name]; else n[name] = 1; return {d, name, kind: p.kind}; });
  const rows = L.map(x => el('div', {className: 'pic'}, el('input', {type: 'checkbox', checked: true, 'aria-label': 'Export this texture', onchange: e => { x.off = !e.target.checked; go.disabled = L.every(x => x.off); shown(); }}), preview(pixels(x.d), x.d.w, x.d.h), el('div', {}, el('b', {textContent: x.kind === 'body' ? 'Body' : 'Hair'}), el('input', {className: 'txt', value: x.name, spellcheck: false, 'aria-label': 'File name', oninput: e => x.name = e.target.value}), el('small', {textContent: `${x.d.w} × ${x.d.h} pixels`}))));
  const kinds = el('p', {hidden: true});
  const fm = radios('fmt', [['png', 'PNG', 'Works everywhere, exact colours'], ['obj', 'OBJ', 'Horse + textures for Procreate or Blender'], ['horse', 'Whole horse (ZIP)', 'Everything to move this horse to another computer or friend']], ['png', 'obj', 'horse'].includes(store.get('fmt', 'png')) ? store.get('fmt', 'png') : 'png'); fm.onchange = () => { const h = picked('fmt') === 'horse'; pics.hidden = h; fxBox.hidden = h || !FXP.length; store.set('fmt', picked('fmt')); shown(); };
  const FXP = [...new Set(A.map(d => d.fx && d.fx.x).filter(Boolean))], fxBox = el('label', {className: 'check', hidden: !FXP.length, title: 'The extra pictures the game uses for this horse\'s effects, saved as PNG next to the textures'}, el('input', {type: 'checkbox', id: 'fxOut', checked: store.get('fxOut', false), onchange: e => store.set('fxOut', e.target.checked)}), ' Also save the effect pictures (' + FXP.join(', ') + ')');
  // only for horses that can be ridden (m.rig)
  const tick = (id, t, d, n) => el('label', {className: 'check', title: d}, el('input', {type: 'checkbox', id, checked: store.get(id, false), onchange: e => store.set(id, e.target.checked)}), ' ' + t + (n ? ' (' + n + ')' : ''));
  const rigBox = el('div', {hidden: !cur.m.rig}, tick('rigM', 'Add the 3D model', 'Body and mane with their textures and skeleton in one file, for putting the horse into a game'), tick('rigA', 'Add the animations', 'Walk, gallop, jump, mount and all the others', cur.m.rig && cur.m.rig.length + (cur.m.lend || []).length));
  const pics = el('div', {className: 'pics'}, ...rows);
  // the game's own layout, where both sides share one piece: an extra to switch on, only offered for horses that have it and off each time, as paint gets lost
  const game = () => !layBox.hidden && $('#layG').checked, layT = el('p', {className: 'warn', id: 'layT'}), layBox = el('div', {id: 'layB', onchange: () => shown()}, el('label', {className: 'check', title: 'The original size and layout: both sides of the horse share one part of the texture'}, el('input', {type: 'checkbox', id: 'layG'}), ' Mirrored, like in the game'), layT);
  const shown = () => { const h = picked('fmt') === 'horse', T = L.filter(x => (h || !x.off) && layFor(x.d)), full = T.some(x => x.kind === 'body' && layFor(x.d).page); layBox.hidden = !T.length; const g = game(); layT.hidden = !g;
    layT.textContent = `${full ? 'The horse' : 'Some parts of the horse'} will be mirrored: the right side is used for the left side too. Anything you painted only on the left side${full ? '' : ' of those parts'} will be lost in the exported ${h ? 'textures. The painting inside the zip keeps everything.' : 'files. To keep it, save your painting too.'}`;
    L.forEach((x, i) => { if (!!x.game === g) return; x.game = g; const p = pictureOf(x.d, g); rows[i].querySelector('canvas').replaceWith(preview(p.px, p.w, p.h)); rows[i].querySelector('small').textContent = `${p.w} × ${p.h} pixels`; }); };
  const go = btn('Export', async () => { const f = picked('fmt'), G = game(), k = '', o = {game: G, ...(cur.m.rig ? {model: $('#rigM').checked, anims: $('#rigA').checked} : {})}, S = L.filter(x => !x.off).map(x => ({...x, name: clean(x.name.trim()) || x.kind})), E = FXP.length && $('#fxOut').checked ? await Promise.all(FXP.map(async x => [x + '.png', await (await fetch(`pics/fx/${x}.png`)).blob()])) : []; try {
    if (f === 'horse') { const base = clean(called()), w = await saver(base + '.zip', 'Whole horse'); if (!w) return; await busy((async () => w(await horseZip(base, o)))()); close(); dirty = false; return toast('Horse saved as a zip'); }
    if (f === 'obj') { const base = clean(called()), w = await saver(base + '.zip', 'OBJ for Procreate'); if (!w) return; await busy((async () => w(await objZip(base, S, [...E, ...await model3d(base, o)], G)))()); close(); if (!G) dirty = false; return toast('Saved. Open the zip in Procreate, or unpack it for Blender.'); }
    const more = await busy(model3d(clean(called()), o, false)); if (S.length === 1 && !E.length && !more.length) { const w = await saver(S[0].name + '.' + f, f.toUpperCase() + ' picture'); if (!w) return; await busy((async () => w(await encode(f, k, S[0].d, G)))()); } else { const N = new Set(); S.forEach(x => { let n = x.name, i = 2; while (N.has(n.toLowerCase())) n = x.name + '_' + i++; N.add(n.toLowerCase()); x.name = n; }); const w = await ask([...S.map(x => x.name + '.' + f), ...E.map(e => e[0]), ...more.map(e => e[0])], '', true); if (!w) return; await busy((async () => { for (const x of S) await w(x.name + '.' + f, await encode(f, k, x.d, G)); for (const [n, b] of [...E, ...more]) await w(n, b); })()); }
    close(); if (!G) dirty = false; toast((S.length === 1 ? 'Texture saved' : `${S.length} textures saved`) + (E.length ? `, with ${E.length} effect picture${E.length > 1 ? 's' : ''}` : '') + (more.length ? (E.length ? ' and ' : ', with ') + (o.model ? 'the 3D model' : 'the animations') : '')); } catch (e) { fail(e); } }, 'pill');
  dialog(el('h2', {textContent: 'Export'}), el('p', {textContent: 'Choose what to save and which kind of file.'}), pics, fm, layBox, rigBox, fxBox, row(btn('Cancel', close), go)); fm.onchange();
}
// the whole horse in one zip: the painting file (model, coat, mane, layers, effects), its textures as PNG and a picture of it
async function horseZip(base, o = {}) {
  const A = active(), N = {}, tex = []; for (const d of A) { const p = eng.scene.parts.find(p => p.doc === d); let n = clean(p.ref.n) || p.kind; if (N[n]) n += '_' + ++N[n]; else N[n] = 1; tex.push(['textures/' + n + '.png', await encode('png', '', d, o.game)]); }
  const W = 1200, H = 800, px = eng.shot(W, H, [1, 1, 1, 0]), c = new OffscreenCanvas(W, H); c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(px.buffer, px.byteOffset, px.length), W, H), 0, 0);
  return (await post('zip', await pack([[base + '.horse', await horseBlob()], [base + '.png', await c.convertToBlob({type: 'image/png'})], ...tex, ...await model3d(base, o)]))).blob();
}
// the 3D model with its skeleton, and the animations, for any of the exports: [[file name, file]]. o: {model, anims}; fx: with the pictures of its effects
async function model3d(base, o = {}, fx = true) {
  if (!cur.m.rig || !o.model && !o.anims) return []; const A = active(), N = {}, P = eng.scene.parts.filter(p => p.on), L = [];
  for (const d of A) { const parts = P.filter(p => p.doc === d); if (!parts.length) continue; let n = clean(parts[0].ref.n) || parts[0].kind; if (N[n]) n += '_' + ++N[n]; else N[n] = 1; L.push({d, name: n, png: o.model && await encode('png', '', d, o.game), parts, body: parts.some(p => p.kind === 'body'), cut: parts.some(p => p.cut), glow: parts.every(p => p.glow)}); }
  const g = await glb(base, cur.m, eng.scene.mesh, o.model ? L : null, o.anims, o.game), file = base + (o.model ? '' : ' animations') + '.glb', out = [[file, g.blob], ['Read me (3D model).txt', modelNote(file, g, L, o, fx)]];
  if (fx) for (const x of new Set(A.map(d => d.fx && d.fx.x).filter(Boolean))) out.push([`effects/${x}.png`, await (await fetch(`pics/fx/${x}.png`)).blob()]); return out;
}
function modelNote(file, g, L, o, fx) {
  const T = [file, '', o.model ? `The whole horse in one file: ${L.map(x => x.name).join(', ')}, with ${g.bones.length} bones${o.anims ? ' and the animations' : ''}. The textures are inside.` : `The skeleton (${g.bones.length} bones) and the animations, without the horse itself.`, '',
    'HOW TO OPEN IT', 'Blender: File > Import > glTF 2.0', 'Unreal Engine and Godot: drag the file into the project', 'Unity: add the free package "glTFast" first, then drag the file into the project', '',
    'GOOD TO KNOW', 'Size: 1 unit = 1 metre. Up is +Y and the horse looks towards +Z.', `Saddle and rider belong on the bone "${g.bones.find(n => n === 'SaddleJoint') || g.bones.find(n => /^PlayerAttach/.test(n)) || 'Spine1'}"${g.bones.includes('Head') ? ', bridle and hats on "Head"' : ''}.`, 'In most animations that go somewhere, the horse moves forward by itself ("root motion"): the list below says how far. Where it says nothing, it stays on the spot and the game has to move it.', 'Mane and tail textures are see-through: use the picture\'s alpha as a cut-out and show both sides.', ...(fx && L.some(x => x.d.fx && x.d.fx.x) ? ['The "effects" folder has the extra pictures of this horse\'s effect (glow, galaxy and so on). The effect itself has to be made in the game you put the horse in.'] : [])];
  if (g.list.length) { T.push('', 'ANIMATIONS (seconds)', ...g.list.map(([n, s, own, far]) => `${n}  ${s.toFixed(2)}${far > .3 ? `, moves ${far.toFixed(1)} m` : ''}${own ? '' : '  *'}`)); if (g.list.some(x => !x[2])) T.push('', '* made for the horse with the closest skeleton and fitted to this one'); } return T.join('\r\n') + '\r\n';
}
// the horse as it stands: one material per texture, pictures next to it. Left and right are swapped, as other programs count them the other way round than the game (see mats in engine.js)
async function objZip(base, S, E = [], game = false) {
  const M = eng.scene.mesh, o = [`# Create a Horse: ${base}`, `mtllib ${base}.mtl`], mt = [], map = new Map(), P = eng.scene.parts.filter(p => p.on && S.some(x => x.d === p.doc)), f = x => +x.toFixed(6);
  for (const p of P) for (let i = p.s; i < p.s + p.c; i++) { const k = M.I[i]; if (!map.has(k)) { map.set(k, map.size + 1); const j = k * 8; o.push(`v ${f(-M.V[j])} ${f(M.V[j + 1])} ${f(M.V[j + 2])}`, `vt ${f(game ? M.T0[k * 2] : M.V[j + 6])} ${f(1 - (game ? M.T0[k * 2 + 1] : M.V[j + 7]))}`, `vn ${f(-M.V[j + 3])} ${f(M.V[j + 4])} ${f(M.V[j + 5])}`); } }
  const files = []; for (const x of S) { const n = x.name.replace(/\s+/g, '_'); o.push(`o ${n}`, `usemtl ${n}`); mt.push(`newmtl ${n}\nKd 1 1 1\nKa 0 0 0\nillum 1\nmap_Kd ${n}.png\n`); for (const p of P) if (p.doc === x.d) for (let i = p.s; i < p.s + p.c; i += 3) o.push('f ' + [0, 2, 1].map(j => { const v = map.get(M.I[i + j]); return `${v}/${v}/${v}`; }).join(' ')); files.push([n + '.png', await encode('png', '', x.d, game)]); }
  return (await post('zip', await pack([[base + '.obj', o.join('\n') + '\n'], [base + '.mtl', mt.join('\n')], ...files, ...E]))).blob();
}

// ---------- import
const IMG = /\.(png|jpe?g|webp|bmp)$/i; $('#import').onclick = () => $('#file').click(); $('#file').onchange = e => { const F = [...e.target.files]; e.target.value = ''; importFiles(F); }; $('#export').onclick = exportUI;
async function importFiles(F) {
  if (!F.length || !cur) return; try {
    if (!F.some(f => /\.(horse|zip)$/i.test(f.name)) && locked()) return;
    if (F.length === 1 && /\.horse$/i.test(F[0].name)) return openP(F[0]); const all = []; for (const f of F) if (/\.zip$/i.test(f.name)) all.push(...unpack(await (await busy(post('unzip', f))).arrayBuffer())); else all.push(f); const hz = all.find(f => /\.horse$/i.test(f.name)); if (hz) return openP(hz);
    const obj = all.find(f => /\.obj$/i.test(f.name)), mtl = all.find(f => /\.mtl$/i.test(f.name)), I = all.filter(f => IMG.test(f.name)); let use = {}, note = '';
    if (obj) { const t = await obj.text(), m = mtl ? await mtl.text() : ''; let c = ''; const mats = {}; for (const l of m.split(/\r?\n/)) { let x; if (x = /^\s*newmtl\s+(.+)/i.exec(l)) c = x[1].trim(); else if (x = /^\s*map_Kd\s+(.+)/i.exec(l)) mats[c] = x[1].trim().split(/[\\/]/).pop().toLowerCase(); } for (const k in mats) use[mats[k]] = k;
      if (!I.length) return dialog(el('h2', {textContent: 'One more file needed'}), el('p', {textContent: 'An OBJ file only holds the shape of the horse. The painting is in a picture saved next to it.'}), el('p', {textContent: 'Click "Choose again" and select the OBJ together with its picture (PNG). You can also pick the whole zip that Procreate makes.'}), row(btn('Cancel', close), btn('Choose again', () => { close(); $('#file').click(); }, 'pill')));
      if (fits(t) < .6) note = 'This OBJ is a different horse model from the one you have open, so its texture may not line up. Open the matching model on the left first for the best result.'; }
    if (!I.length) throw new Error('Choose a PNG, JPG or OBJ file, or a horse zip.'); const L = []; for (const f of I) { const r = await busy(post('decode?name=' + encodeURIComponent(f.name), f)), [w, h] = r.headers.get('X-Size').split(' ').map(Number); if (w > eng.maxTex || h > eng.maxTex) throw new Error(`${f.name} is too big (${w} × ${h}).`); L.push({n: f.name, w, h, px: new Uint8Array(await r.arrayBuffer()), mat: use[f.name.toLowerCase()] || ''}); } const O = cur.m.cut && MODEL[cur.m.id + '-1'] ? await mesh(cur.m.id + '-1') : null; importUI(L, note, O);
  } catch (e) { fail(e); }
}
// how much of the OBJ's texture layout matches the open model
function fits(t) { return Math.max(fit1(t, true), fit1(t, false)); }
function fit1(t, game) { const M = eng.scene.mesh, S = new Set(), q = (u, v) => Math.round(u * 400) + ',' + Math.round(v * 400); for (let i = 0; i < M.V.length; i += 8) S.add(game ? q(M.T0[i / 4], 1 - M.T0[i / 4 + 1]) : q(M.V[i + 6], 1 - M.V[i + 7])); let n = 0, k = 0; for (const m of t.matchAll(/^vt\s+(\S+)\s+(\S+)/gm)) { n++; const u = +m[1], v = +m[2]; if ([-1, 0, 1].some(a => [-1, 0, 1].some(b => S.has(q(u + a / 400, v + b / 400))))) k++; } return n ? k / n : 0; }
// is this picture in the game's own layout, where both sides of the horse share one piece? Its shape tells: here such a texture is wider
const layFor = d => eng.layOf(eng.scene.mesh, kindOf(d)), oneSided = (x, d) => { const l = layFor(d); if (!l) return false; const r = Math.log(x.w / x.h), now = Math.log(d.w / d.h); return Math.abs(r - now + Math.log(l.f)) < Math.abs(r - now); };
function importUI(L, note, O) {
  const T = [], A = active(), seen = new Set(); for (const d of A) { const p = eng.scene.parts.find(p => p.doc === d), same = A.filter(x => kindOf(x) === p.kind).length > 1; T.push({d, kind: p.kind, t: (p.kind === 'body' ? 'Body' : 'Hair') + (same ? `: ${p.ref.n}` : '')}); }
  for (const x of L) { const s = (x.n + ' ' + x.mat).toLowerCase(), full = T.find(t => s.includes(clean(eng.scene.parts.find(p => p.doc === t.d).ref.n).toLowerCase())); let a = 0; for (let i = 3; i < x.px.length; i += 4 * 97) if (x.px[i] < 40) a++; const hair = /hair|mane|tail/.test(s) || !/body|coat|skin/.test(s) && a * 388 / x.px.length > .12; const g = full || T.find(t => (t.kind === 'hair') === hair && !seen.has(t.d)) || T.find(t => (t.kind === 'hair') === hair) || T[0]; x.to = T.indexOf(g); seen.add(g.d); }
  const S = el('div', {className: 'sides'}), sides = () => { if (picked('how') === 'pic') { C.hidden = S.hidden = true; return; } const P = O ? L.filter(x => x.to >= 0 && T[x.to].kind === 'body') : [], on = P.length && picked('split') === 'yes'; C.hidden = !P.length; const N = L.filter(x => x.to >= 0 && !(on && P.includes(x)) && oneSided(x, T[x.to].d)); S.hidden = !N.length; if (!N.length) return; const full = N.some(x => layFor(T[x.to].d).page); $('#sidesT').textContent = full ? 'This texture is mirrored: the game uses one half for both sides of the horse. Here each side has its own.' : 'Some parts of this texture are mirrored: the game uses one piece for both sides. Here each side has its own.'; };
  // a texture from before this horse had a mane and tail of its own: body and hair in one picture
  const C = el('div', {className: 'sides', id: 'splitB', onchange: () => sides()}), whole = !!O && L.some(x => x.to >= 0 && T[x.to].kind === 'body' && onePiece(x, eng.scene.mesh, O, cur.m.cut).is);
  C.append(el('p', {className: 'warn', textContent: whole ? 'This texture has the body, mane and tail in one picture. Here the hair has its own texture.' : 'This looks like a texture for the body only.'}), radios('split', [['yes', 'Separate the hair', 'Makes a body and a hair texture'], ['no', 'Body only', 'Leaves the hair as it is']], whole ? 'yes' : 'no'));
  S.append(el('p', {className: 'warn', id: 'sidesT'}), radios('sides', [['both', 'Convert it', 'Shows on both sides'], ['one', 'Leave it as it is', 'Shows on one side only']], 'both'));
  // a photo or logo rarely has the shape of the horse's texture
  const loose = !note && L.every(x => { const d = (T[x.to] || T[0]).d, l = layFor(d), r = x.w / x.h, off = v => Math.abs(Math.log(r / v)) > .06; return !x.mat && off(d.w / d.h) && (!l || off(d.w / d.h / l.f)); }); if (loose) for (const x of L) if (!/hair|mane|tail/i.test(x.n)) x.to = Math.max(0, T.findIndex(t => t.kind === 'body'));
  dialog(el('h2', {textContent: 'Import'}), el('p', {textContent: `Onto: ${cur.m.name}`}), note ? el('p', {className: 'warn', textContent: note}) : null, el('div', {className: 'pics'}, ...L.map(x => el('div', {className: 'pic'}, preview(x.px, x.w, x.h), el('div', {}, el('b', {textContent: x.n}), el('small', {textContent: `${x.w} × ${x.h} pixels`})), el('select', {'aria-label': 'Where it goes', onchange: e => { x.to = +e.target.value; sides(); }}, ...T.map((t, i) => el('option', {value: i, textContent: t.t, selected: i === x.to})), el('option', {value: -1, textContent: 'Skip this picture'}))))),
    radios('how', [['new', 'As the coat', 'Replaces the current texture'], ['layer', 'As a layer', 'On top of the current texture'], ['pic', 'As a picture', 'Put it anywhere on the horse, move and resize it']], loose ? 'pic' : 'new'), O ? C : null, S, row(btn('Cancel', close), btn('Import', async () => { const how = picked('how'), side = picked('sides'), cut = O && picked('split') === 'yes'; close(); let P = L.filter(x => x.to >= 0).map(x => ({...x, d: T[x.to].d})); if (how === 'pic') return placePics(P).catch(fail); if (cut) try { P = await busy((async () => { await new Promise(r => setTimeout(r, 30)); return apart(P, O); })()); } catch (e) { return fail(e); } put(P, how, side).catch(fail); }, 'pill'))); sides();
}
// body textures with the hair on them -> a body and a hair texture each. Hair that comes with its own picture is kept
function apart(L, O) {
  const cut = cur.m.cut, r = cur.refs[cur.m.parts.findIndex(p => p.k === 'hair' && p.y === cut.y)], h = r && r.doc;
  return L.flatMap(x => { if (kindOf(x.d) !== 'body') return [x]; const [b, m] = split(x, eng.scene.mesh, O, cut), n = clean(x.n); return [{...x, ...b, n}, ...(h && !L.some(y => y.d === h) ? [{...x, ...m, n: n + ' ' + cur.m.styles[cut.y].toLowerCase(), d: h, half: true}] : [])]; });
}
async function put(L, how, side = 'both') {
  if (!L.length) return; const M = eng.scene.mesh; if (how === 'layer') { for (const x of L) { const old = oneSided(x, x.d), W = old ? Math.round(x.d.w / layFor(x.d).f) : x.d.w, H = x.d.h, c = new OffscreenCanvas(x.w, x.h); c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(x.px.buffer), x.w, x.h), 0, 0); const b = new OffscreenCanvas(W, H), g = b.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(c, 0, 0, W, H); const s = snap(x.d), l = eng.layer(x.d, clean(x.n)), full = l.x; if (old) l.x = eng.tex(W, H); fillLayer(l, g.getImageData(0, 0, W, H).data); if (old) { const t = l.x; l.x = side === 'both' ? eng.widen(t, M, kindOf(x.d)) : eng.halfOver(t, null, M, kindOf(x.d)); eng.free(t); eng.free(full); } x.d.painted = true; eng.compose(x.d); push({k: 'layers', d: x.d, s}); lod = x.d; } refresh(); return toast(L.some(x => x.half) ? 'Added as new layers: body and hair' : 'Added as a new layer'); }
  const c = clone(cur); for (const x of L) { const k = kindOf(x.d), old = oneSided(x, x.d), o = {name: x.n}, d = old && side === 'both' ? eng.coat(x.px, x.w, x.h, M, k, o) : eng.doc(x.px, x.w, x.h, o); if (old && side !== 'both') { const t = d.base; d.base = eng.halfOver(t, x.d, M, k); d.w = d.base.w; eng.free(t); } d.painted = true; docs.add(d); const r = {t: null, n: clean(x.n), kind: k, doc: d}, was = cur.refs.find(r => r && r.doc === x.d); c.refs = c.refs.map(y => y === was ? r : y); lod = d; } c.whole = ''; c.label = clean(L[0].n); c.entry = null; await change(c); toast(L.some(x => x.half) ? 'Imported, body and hair separated' : L.length > 1 ? `${L.length} textures imported` : 'Texture imported');
}
function fillLayer(l, px) { const gl = eng.gl, o = new Uint8Array(px.length); for (let i = 0; i < px.length; i += 4) { const a = px[i + 3]; o[i] = px[i] * a / 255 + .5; o[i + 1] = px[i + 1] * a / 255 + .5; o[i + 2] = px[i + 2] * a / 255 + .5; o[i + 3] = a; } raw(l, o); void gl; }
function raw(l, o) { const gl = eng.gl; gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, l.x.t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, l.x.w, l.x.h, gl.RGBA, gl.UNSIGNED_BYTE, o); }
let dragN = 0; addEventListener('dragenter', e => { e.preventDefault(); if (e.dataTransfer.types.includes('Files')) { dragN++; $('#drop').hidden = false; } }); addEventListener('dragleave', () => { if (--dragN <= 0) { dragN = 0; $('#drop').hidden = true; } }); addEventListener('dragover', e => e.preventDefault()); addEventListener('drop', e => { e.preventDefault(); dragN = 0; $('#drop').hidden = true; importFiles([...e.dataTransfer.files]); });

// ---------- save and open a painting with its layers: "HORSE1" + length + description + packed pixels
// what a saved file is called: the horse's own name, else its breed
const called = () => cur.label || (cur.entry ? cur.entry.nm || cur.entry.b : cur.m.name);
async function horseBlob() {
    const R = [...new Set(cur.refs.filter(Boolean))], data = [], pics = []; const J = {lay: LAYOUT, m: cur.m.id, style: cur.style, label: cur.label || (cur.entry && (cur.entry.nm || cur.entry.b)), e: cur.entry && cur.entry.t, br: cur.entry && cur.entry.b, parts: cur.refs.map(r => r ? R.indexOf(r) : -1), refs: R.map(r => { const o = {t: r.t, n: r.n, kind: r.kind}, d = r.doc; if (d && (!r.t || d.morphed || d.layers.length || d.tune.some(x => x))) { o.w = d.w; o.h = d.h; o.tune = d.tune; o.active = d.active; o.own = !r.t; o.morphed = !!(r.t && d.morphed); if (!r.t || d.morphed) data.push(eng.read(d.base)); o.layers = d.layers.map(l => { data.push(eng.read(l.x)); if (l.pic && !pics.includes(l.pic.img)) pics.push(l.pic.img); return {name: l.name, op: l.op, mode: l.mode, on: l.on, fa: l.fa || undefined, pic: l.pic ? {...l.pic.at, i: pics.indexOf(l.pic.img)} : undefined}; }); } if (d && d.fxMine) { o.fxMine = 1; o.fx = d.fx || null; } return o; })};
    if (pics.length) { J.pics = pics.map(p => [p.w, p.h]); data.push(...pics.map(p => p.px)); }   // at the very end: older versions of the app do not read that far
    const j = new TextEncoder().encode(JSON.stringify(J)), z = await new Response(new Blob(data).stream().pipeThrough(new CompressionStream('gzip'))).blob(); return new Blob(['HORSE1', new Uint8Array(new Uint32Array([j.length]).buffer), j, z]);
}
async function saveP() { if (!cur) return; try { const c = cur; await busy((async () => { const name = called(), j = await (await post('mine/put' + (c.libId ? '?id=' + c.libId : ''), await pack([['horse', await horseBlob()], ['webp', await libThumb()], ['json', JSON.stringify({name, m: c.m.id, e: c.entry && c.entry.t, br: c.entry && c.entry.b})]]))).json(); c.libId = j.id; c.label = j.name; await loadMine(); })()); dirty = false; title(); mark(); toast('Saved to My horses'); } catch (e) { fail(e); } }
async function openP(f, lib) {
  try { let b = await f.arrayBuffer(); if (new TextDecoder().decode(new Uint8Array(b, 0, 2)) === 'PK') { const h = unpack(await (await busy(post('unzip', f))).arrayBuffer()).find(x => /\.horse$/i.test(x.name)); if (!h) throw new Error('There is no horse in this zip. Use Import for textures.'); b = await h.arrayBuffer(); }
    if (new TextDecoder().decode(new Uint8Array(b, 0, 6)) !== 'HORSE1') throw new Error('This is not a Create a Horse painting.'); const n = new DataView(b).getUint32(6, true), J = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 10, n))), m = J.parts.length !== (MODEL[J.m] || {parts: J.parts}).parts.length && MODEL[J.m + '-1'] || MODEL[J.m]; if (!m) throw new Error('This painting uses a horse this version of the app does not have.');
    await busy((async () => { const z = new Uint8Array(await new Response(new Blob([b.slice(10 + n)]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()); let o = 0; const next = s => z.slice(o, o += s), R = [], PL = []; const M = await mesh(m.id); for (const x of J.refs) { const old = !J.lay, wide = (t, mip) => { const q = old ? eng.widen(t, M, x.kind, mip) : t; if (q !== t) eng.free(t); return q; }; const r = {t: x.t, n: x.n, kind: x.kind, doc: null}; R.push(r); const eff = d => { d.hold = true; d.fx = x.fx || null; d.fxMine = true; d.painted = true; if (d.fx && d.fx.x) fxPic(d.fx.x); }, mine = x.own && x.layers; if (x.fxMine && !mine) eff(r.doc || await docOf(r, m)); if (!x.layers) continue; const s = x.w * x.h * 4; let d; if (x.own && !r.doc) { d = old ? eng.coat(next(s), x.w, x.h, M, x.kind, {name: x.n}) : eng.doc(next(s), x.w, x.h, {name: x.n}); docs.add(d); r.doc = d; if (x.fxMine) eff(d); } else d = await docOf(r, m); d.hold = true; if (x.morphed) { eng.free(d.base); d.base = wide(eng.upload(next(s), x.w, x.h), true); d.morphed = true; } for (const l of x.layers) { d.active = d.layers.length - 1; const n = Object.assign(eng.layer(d, l.name), l); if (old) { eng.free(n.x); n.x = eng.tex(x.w, x.h); } raw(n, next(s)); if (old) n.x = wide(n.x); if (n.pic) PL.push(n); } d.active = x.active; d.tune = x.tune; d.painted = true; eng.compose(d); }
      const I = (J.pics || []).map(([w, h]) => ({w, h, px: next(w * h * 4)})); for (const l of PL) { const {i, ...at} = l.pic; l.pic = l.shown = I[i] ? {img: I[i], at: eng.picOld(at)} : null; }
      shade(String(J.e).startsWith(BLANK)); await change({m, style: J.style, refs: J.parts.map(i => i < 0 ? null : R[i]), entry: m.body.find(e => e.t === J.e && e.b === J.br) || m.B[J.e] || cat.models.flatMap(o => o.body).find(e => e.t === J.e && e.b === J.br) || null, label: lib ? lib.name : J.label, whole: '', libId: lib ? lib.id : null, locked: !!lib}); R.forEach(r => r.doc && (r.doc.hold = false)); })()); dirty = false; mark(); toast(lib ? `${lib.name} opened` : 'Painting opened'); } catch (e) { fail(e); }
}
// dark mode
{ const b = $('#theme'), set = v => { document.documentElement.dataset.theme = v ? 'dark' : ''; b.setAttribute('aria-checked', v); b.title = v ? 'Switch to light mode' : 'Switch to dark mode'; }; set(store.get('dark', false)); b.onclick = () => { const v = b.getAttribute('aria-checked') !== 'true'; store.set('dark', v); set(v); keepNow(); }; addEventListener('storage', e => { if (e.key === 'cah.dark') set(store.get('dark', false)); }); }
$('#keep').onclick = saveP; $('#open').onclick = () => $('#fileP').click(); $('#fileP').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) openP(f); };

// ---------- "Add to game": a page of its own that lies over this one and gets the horse as it is now
let sale = null, sold = null; const state = () => [cur, undo.length, undo.at(-1), cur && cur.style, cur && cur.label];
async function pageOf(q = '') {
  if (!sale) { sale = el('iframe', {id: 'sale', title: 'Add to game', src: 'place.html' + q}); document.body.append(sale); if (q) return sale; for (let i = 0; !(sale.contentWindow.PAH && sale.contentWindow.PAH.ready); i++) { if (i > 600) { sale.remove(); sale = null; throw new Error('This page did not open. Please try again.'); } await new Promise(r => setTimeout(r, 50)); } }
  return sale;
}
// a horse of the game that is being changed ("Edit" in Manage horses) is painted on here; the horse that was here before comes back afterwards
let visitor = null;
async function guest(blob, name) {
  dropLine(); dropFloat(); if (eng.st) return; if (!visitor) { const now = state(); visitor = {before: cur, dirty, sold: !!sold && !now.some((x, i) => x !== sold[i])}; } visitor.name = name; const was = cur; await openP(new File([blob], name)); if (cur === was) { if (visitor.before === cur) visitor = null; throw new Error('This horse could not be opened for painting.'); }
  visitor.state = state(); $('#sell').textContent = 'Back to editing'; $('#sell').title = `Takes your painting to ${name}, where you save the changes`; paint(); toast(`Paint on ${name}, then click "Back to editing".`, false, 6000);
}
async function guestGone() { const v = visitor; if (!v) return; visitor = null; $('#sell').textContent = SELL[0]; $('#sell').title = SELL[1]; if (v.before) await change(v.before); dirty = v.dirty; sold = v.sold ? state() : null; }
async function sell() {
  if (visitor) { if (!cur || eng.st) return; dropLine(); dropFloat(); try { await busy((async () => { const P = sale.contentWindow.PAH; sale.hidden = false; if (state().some((x, i) => x !== visitor.state[i])) await P.openHorse(new File([await horseBlob()], visitor.name), [], visitor.name); })()); sale.contentWindow.focus(); document.documentElement.classList.add('selling'); await guestGone(); } catch (e) { sale.hidden = true; fail(e); } return; }
  if (!cur || eng.st) return; if (/^foal/.test(cur.m.id)) return toast('Foals cannot be sold in the game. Choose a grown horse.', true); dropLine(); dropFloat();
  try { await busy((async () => {
    await pageOf();
    const P = sale.contentWindow.PAH, now = state(); sale.hidden = false; if (!sold || now.some((x, i) => x !== sold[i])) { if (P.at) await P.form(0); const name = called(); await P.openHorse(new File([await horseBlob()], name), [], name); sold = now; }
  })()); sale.contentWindow.focus(); document.documentElement.classList.add('selling'); } catch (e) { if (sale) sale.hidden = true; fail(e); }
}
function paint() { if (sale) sale.hidden = true; document.documentElement.classList.remove('selling'); eng.stale = eng.dirty = true; $('#view').focus(); }
const SELL = [$('#sell').textContent, $('#sell').title]; $('#sell').onclick = sell;
$$('#paneBar button').forEach(b => b.onclick = () => { document.documentElement.dataset.pane = b.dataset.pane; $$('#paneBar button').forEach(x => x.setAttribute('aria-pressed', x === b)); });
// ---------- the little window in the game: the program tells what it is now (full, mini or bubble)
// it shows only the horses in the game ("Manage horses" of the page above); what was open before comes back with the whole window
let win = {state: 'full'}, wasOpen = null, toEdit = 0; function editWhole(n) { toEdit = n; askWin('full'); }
function manage(on) {
  if (on) { if (!wasOpen) wasOpen = {hidden: !sale || sale.hidden}; const had = sale; pageOf('?manage').then(s => { s.hidden = false; if (had && s.contentWindow.PAH) s.contentWindow.PAH.manage(true); }).catch(fail); }
  else if (wasOpen) { if (sale) { sale.hidden = wasOpen.hidden; const P = sale.contentWindow.PAH; if (P && P.manage) P.manage(false); else { sale.remove(); sale = sold = null; } } wasOpen = null; }
}
function winState(v) { const was = win.state; win = v; const D = document.documentElement; for (const k of ['mini', 'bubble']) D.classList.toggle(k, v.state === k); $('#toMini').hidden = v.state !== 'full' || !v.ready; $('#toFull').hidden = v.state !== 'mini'; if (was !== v.state) { if (v.state === 'mini' && was === 'full') manage(true); if (v.state === 'full') { manage(false); if (toEdit && sale) { const n = toEdit; toEdit = 0; if (visitor) toast('Finish the horse you are changing first.', true); else { sale.hidden = false; document.documentElement.classList.add('selling'); sale.contentWindow.PAH.edit(n); } } } eng.stale = eng.dirty = true; if (v.state !== 'bubble') setTimeout(() => camera('side'), 120); } }
const askWin = (what, q = '') => fetch(`win?do=${what}${q}`, {method: 'POST'}).catch(() => {}); $('#toMini').onclick = () => askWin('mini'); $('#toFull').onclick = () => askWin('full');
{ const b = $('#bubble'); let d = null; b.onpointerdown = e => { b.setPointerCapture(e.pointerId); d = {x: e.screenX, y: e.screenY, far: 0}; }; b.onpointermove = e => { if (!d) return; const k = devicePixelRatio, x = Math.round((e.screenX - d.x) * k), y = Math.round((e.screenY - d.y) * k); if (!x && !y || (d.far += Math.abs(x) + Math.abs(y)) < 5) return; d.x = e.screenX; d.y = e.screenY; askWin('drag', `&x=${x}&y=${y}`); }; b.onpointerup = () => { if (d && d.far < 5) askWin('mini'); d = null; }; b.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') askWin('mini'); }; }

// ---------- updates: fetched by the app itself, put in place when it closes
{ const box = $('#newV'); let told = 0; const began = Date.now(), look = async () => { try { const u = await (await fetch('update')).json(); $('.brand').title = 'Version ' + u.mine; if (u.state === 'ready' && told !== u.version && !$('#upd').open && !(u.auto && Date.now() - began < 21000)) { told = u.version; box.querySelector('span').textContent = u.news || 'It is put in place when you close the app.'; box.hidden = false; } } catch { } }; look(); setInterval(look, 20000);
  $('#newNo').onclick = () => { box.hidden = true; }; $('#newGo').onclick = () => { fetch('restart', {method: 'POST'}).catch(() => 0); }; }
// after an update: says so once, in the middle of the screen
async function updated() {
  if (win.state !== 'full' || dlg.open || $('#upd').open || (sale && !sale.hidden)) return setTimeout(updated, 1500); let u; try { u = await (await fetch('update')).json(); } catch { return; }
  if (lastRan === null || u.own <= lastRan) { if (u.own !== lastRan) store.set('ver', u.own); return; }
  const L = (u.whatsnew || []).filter(x => x.v > lastRan), points = x => el('ul', {className: 'news'}, ...x.news.map(t => el('li', {textContent: t})));      // everything since the app was last opened, the newest first
  dialog(el('h2', {textContent: 'Create a Horse was updated'}), el('p', {textContent: `You now have version ${u.mine}.` + (L.length > 1 ? ` This is what the last ${L.length} updates added:` : '')}), L.length === 1 ? el('p', {}, el('b', {textContent: 'What\'s new'})) : null, L.length ? el('div', {className: 'newsAll'}, ...L.flatMap(x => L.length > 1 ? [el('h3', {textContent: `Version ${x.name}`}), points(x)] : [points(x)])) : null, row(btn('OK', close, 'pill'))); dlg.querySelector('.pill').focus(); store.set('ver', u.own); keepNow();
}
// ---------- start
window.CAH = {guest, guestGone, editWhole, get visitor() { return visitor; }, sell, paint, win: winState, get sale() { return sale; }, askWin, takeHair, hairCards, openTab, hasHair, splitter: {onePiece, split, widthOf}, mesh, library, loadMine, get mineList() { return MINE_L; }, openMine, dupMine, horseBlob, horseZip, model3d, pictureOf, setFx, fxChoices, coat, kindOf, eng, cat, MODEL, fromWhole, show, take, change, partsOn, docOf, importFiles, put, encode, pixels, objZip, active, saveP, openP, undo, redo, gc, opt, get cur() { return cur; }, get lod() { return lod; }, addPic, placePics, choose, picFrame, picHit, setPic, setSten, pickTip, SET, tool, lassoed, copySel, pasteSel, land, landSame, cards, oneSided, get clip() { return clip; }, get float() { return float; }, get line() { return line; }, NOSTEN, order, sortBy};
Object.assign(eng.fxOn, {glow: false}, store.get('fx2', {})); delete eng.fxOn.gloss; setColor(store.get('color', [.42, .23, .13])); tool(opt.tool === 'pick' ? 'brush' : opt.tool); const loop = () => { try { if (!lost() && !(sale && !sale.hidden) && win.state !== 'bubble') { picStep(); eng.render(); picDraw(); } } catch (e) { fail(e); } requestAnimationFrame(loop); }; requestAnimationFrame(loop);
if (!new URLSearchParams(location.search).has('bare')) { setTimeout(updated, 600); const m = MODEL[store.get('last', 'gh22')] || MODEL.gh22 || cat.models[0]; try { await show(fromWhole(m, m.whole[0])); } catch (e) { fail(e); } list(); }
