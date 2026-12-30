// "Only after a quest" and "Delete everything" for the game's own horses (dev server, a COPY of a game with horses of questlock.py in it): import('/dev/testquest.js').then(m => m.run('<...>/client'))
export async function run(root) {
  const R = [], ok = (n, v, x = '') => R.push((v ? 'ok   ' : 'BAD  ') + n + (v ? '' : ' ' + JSON.stringify(x))), $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)], w = ms => new Promise(r => setTimeout(r, ms)), until = async (f, s = 60) => { for (let i = 0; i < s * 10 && !f(); i++) await w(100); return !!f(); }, P = window.PAH;
  const press = t => $$('#dlg button').find(b => b.textContent.startsWith(t)).click();
  if (!P.G || P.G.path !== root) { await (await fetch('do/find?' + new URLSearchParams({path: root}), {method: 'POST'})).json(); await P.openGame(root); }
  if ($('#dlg').open) $('#dlg').close();
  ok('the card is there', !$('#cQuest').hidden);
  if (!P.G.quests) { ok('not in this game, and it says why', $('#quest').disabled && /2014 to 2023/.test($('#questT').textContent)); ok('nothing is sent', !P.quest); return R; }
  if ($('#quest').checked) $('#quest').click();
  $('#quest').click(); await until(() => $('#dlg .quests button')); ok('a list opens', $$('#dlg .quests button').length > 100); ok('not ticked before one is chosen', !$('#quest').checked);
  press('Cancel'); ok('cancelled: no quest', !$('#quest').checked && !P.quest && $('#questB').hidden);
  $('#quest').click(); await until(() => $('#dlg .quests button')); const f = $('#dlg input[type=search]'); f.value = 'zzqqxx'; f.oninput(); ok('nothing found is said', !$$('#dlg .quests button').length && /No quest/.test($('#dlg').innerText));
  f.value = 'fjord'; f.oninput(); const b = $$('#dlg .quests button'); ok('search finds the Fjords', b.length && b.every(x => /fjord/i.test(x.innerText)), b.length);
  const n = b[0].querySelector('b').textContent; b[0].click(); ok('chosen', $('#quest').checked && P.quest.name === n && /^E01_/.test(P.quest.id) && $('#questT').textContent.includes(n) && !$('#dlg').open, P.quest);
  $('#questB').click(); await until(() => $('#dlg .quests button')); press('Cancel'); ok('choosing another and cancelling keeps it', P.quest.name === n);
  const q = P.G.placed.find(p => p.quest), free = P.G.placed.find(p => !p.quest && !p.market);
  await P.edit(q.n); { const h = (await P.horse()).h; ok('edit shows its quest, and it is sent', h.quest && h.quest.id === q.quest.id, h.quest); }; await P.endEdit(); ok('and afterwards the earlier one is back', P.quest && P.quest.name === n, P.quest);
  await P.edit(free.n); ok('a horse without one', !P.quest && !$('#quest').checked); await P.endEdit(); $('#quest').click(); ok('ticked off', !P.quest && !$('#quest').checked);
  await P.placedUI('mine'); await until(() => $('#dlg .world .li')); ok('Manage horses names the quest', $('#dlg').innerText.includes(`After the quest “${q.quest.name}”`)); P.placeUI(q); ok('so does placing', $('#dlg').innerText.includes('finished the quest')); $('#dlg').close();
  P.placedUI('world'); await until(() => $$('#dlg button').some(b => b.textContent === 'Delete all')); const all = $$('#dlg button').find(b => b.textContent === 'Delete all'), before = $$('#dlg .world .li').length; ok('Delete all is there', all && !all.disabled);
  all.click(); const t = $('#dlg').innerText; ok('all but the starter', /Delete everything except the starter horse/.test(t), t); ok('gentle choice first', $('#dlg input[value=world]').checked);
  $('#dlg input[value=erase]').click(); press('Delete'); await w(200); const u = $('#dlg').innerText; ok('asks once more', /Only the starter horse and the horses you made stay/.test(u) && /cannot be undone/.test(u), u);
  press('Cancel'); await until(() => $('#dlg .world .li')); ok('cancel: nothing deleted', before > 5 && $$('#dlg .world .li').length === before, [before, $$('#dlg .world .li').length]);
  $('#dlg').close(); return R;
}
