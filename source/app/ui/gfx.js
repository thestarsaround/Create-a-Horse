// When the graphics card stops answering (its driver restarted, another program used it up), everything on it is gone.
// The page then starts again by itself. If it happens again soon after, the app starts again without the graphics card: slower, but it works.
import {Engine} from './engine.js';
const wait = ms => new Promise(r => setTimeout(r, ms)), S = sessionStorage; let gone = false;
export const lost = () => gone;
async function again(say, before) {
  const T = window.top; gone = true; if (T.gfxBusy) return; T.gfxBusy = true; let L = []; try { L = JSON.parse(S['cah.lost'] || '[]').filter(t => Date.now() - t < 6e5); } catch {} L.push(Date.now()); S['cah.lost'] = JSON.stringify(L);
  say('The graphics card stopped responding. One moment, the horse comes back…', true); if (T.gfxBefore) T.gfxBefore(); before(); await wait(1500);
  if (L.length > 1) { const r = await fetch('plain', {method: 'POST'}).catch(() => 0); if (r && r.ok) return; if (L.length > 4) return say('The graphics card keeps failing. Please close games and other heavy programs, then open the app again.', true, 1e8); }
  S['cah.back'] = 1; T.location.reload();
}
// before: called just before the page starts again
export function engineOn(canvas, say, before = () => {}) {
  if (window.top === window) window.gfxBefore = before; canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); again(say, before); });
  if (S['cah.back'] && window.top === window) { delete S['cah.back']; setTimeout(() => say('The horse is back. The graphics card had stopped responding.'), 1200); }
  try { return new Engine(canvas); } catch (e) { again(say, before); throw e; }
}
