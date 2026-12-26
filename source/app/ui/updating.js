// a new version found right after the start: how far it is, then the app closes and opens again with it
const box = document.getElementById('upd'), bar = box.querySelector('progress'), say = document.getElementById('updSay'), $t = Date.now(), wait = ms => new Promise(r => setTimeout(r, ms)); let no = false;
const MB = n => n < 1048576 ? '1 MB' : Math.round(n / 1048576) + ' MB', later = () => { no = true; box.close(); };
document.getElementById('updNo').onclick = later; box.addEventListener('cancel', e => { e.preventDefault(); if (!document.getElementById('updNo').disabled) later(); });
while (!no && (box.open || Date.now() - $t < 20000)) {      // found later than that, somebody is at work already: then only the small note comes
  let u; try { u = await (await fetch('update')).json(); } catch { await wait(500); continue; }
  if (no || !u.auto || u.state !== 'loading' && u.state !== 'ready') { if (box.open) box.close(); if (!u.auto) break; await wait(400); continue; }
  if (!box.open) { if (u.unsaved || document.documentElement.matches('.mini,.bubble')) break; document.getElementById('updV').textContent = u.name ? `Version ${u.name}` : 'A new version'; box.showModal(); }
  if (u.state === 'ready') {
    bar.value = 1; say.textContent = 'Done. The app closes and opens again now.'; document.getElementById('updNo').disabled = true; await wait(900);
    fetch('restart', {method: 'POST'}).catch(() => 0); await wait(12000); box.close(); break;      // still here: it was told to stay open
  }
  const part = u.size ? Math.min(u.got / u.size, 1) : 0; bar.value = part; say.textContent = part < 1 ? `${MB(u.got)} of ${MB(u.size)}` : 'Checking the files…'; await wait(250);
}
