// magic horses on the place page (dev server): import('/dev/testplace.js').then(m => m.run())
export async function run() {
  const P = window.PAH, {MODEL, forms, fromWhole} = P, R = [], ok = (n, v) => R.push((v ? 'ok   ' : 'BAD  ') + n), $ = s => document.querySelector(s), coat = (m, n) => m.whole.find(w => (m.B[w.b] || {}).n === n), name = f => f && (f.m.B[f.whole.b] || {}).n;
  const has = Object.values(MODEL).filter(m => !m.mixed && !m.blank).flatMap(m => m.whole.filter(w => P.mate(m, w)).map(w => m.B[w.b].n)), magic = m => m.whole.filter(w => (m.B[w.b] || {}).magic);
  ok('coats with a magic coat: ' + has.length, has.length > 60); ok('a magic coat has none', !Object.values(MODEL).some(m => magic(m).some(w => P.mate(m, w))));
  const pick = async (id, n, real = true) => { await P.form(0); const m = MODEL[id]; await P.take(fromWhole(m, n ? coat(m, n) : m.start, real), true); };
  await pick('gh55', 'GH55_Body_01'); ok('Kampos brings his magic form', name(forms[1]) === 'GH55_Body_01_Magic' && $('#magic').checked && !$('#forms').hidden); ok('with the blue mane', forms[1].refs.some(r => r && r.n === 'GH55_HairUnique_01_Magic') && !forms[1].refs.some(r => r && r.n === 'GH55_HairUnique_01'));
  await pick('gh106'); ok('a Quarter Horse after it has none', !forms[1] && !$('#magic').checked);
  await pick('gh17old', 'Horse17Body_03'); ok('Nixie brings hers', name(forms[1]) === 'Horse17Body'); { const w = P.pickModel(MODEL.gh106); for (let i = 0; i < 50 && !$('#dlg').open; i++) await new Promise(r => setTimeout(r, 50)); ok('asks before textures are lost', $('#dlg').open); [...$('#dlg').querySelectorAll('button')].find(b => b.textContent === 'Change model').click(); await w; } ok('gone with another model', !forms[1]);
  await pick('gh80', 'GH80MagicMummy_Body_01'); ok('Pharaoh: another model', forms[1] && forms[1].m.id === 'gh80_magicmummy');
  await pick('gh55', 'GH55_Body_01_Magic'); ok('the magic coat itself stays alone', !forms[1]);
  await pick('gh106'); $('#magic').checked = true; await $('#magic').onchange({target: $('#magic')}); const own = forms[1]; await pick('gh73'); ok('a magic form chosen by hand stays', own && forms[1] === own); forms.forEach(f => f && (f.sold = true)); await pick('gh106'); ok('not after the horse is in the game', !forms[1]);
  return R;
}
