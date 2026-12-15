/* Archive scan: a folder of thousands of photos -> the moments worth a story.
   Cheap, explainable steps first (metadata, time, place, pixel scores); every pick carries its reasons.
   Everything stays on this device. Talks to the story player through window.AS (see index.html). */
(() => {
'use strict';
const $ = s => document.querySelector(s);
const KM = (a, b) => { const R = 6371, r = Math.PI / 180, dl = (b[0] - a[0]) * r, dn = (b[1] - a[1]) * r,
  h = Math.sin(dl / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dn / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(h)) };
const pop = x => { x -= (x >>> 1) & 0x55555555; x = (x & 0x33333333) + ((x >>> 2) & 0x33333333); return (((x + (x >>> 4)) & 0x0F0F0F0F) * 0x01010101) >>> 24 };
const ham = (a, b) => pop(a[0] ^ b[0]) + pop(a[1] ^ b[1]);
const med = a => { if (!a.length) return 0; const s = [...a].sort((p, q) => p - q); return s[s.length >> 1] };
const whenOf = p => p.src === 'file' ? { year: null } : { t: p.t, year: +(p.local || '').slice(0, 4) || new Date(p.t).getFullYear(), day: p.local ? p.local.slice(0, 10) : null, hour: p.local && !p.nohour ? +p.local.slice(11, 13) : null };
const fmtD = (t, o) => new Date(t).toLocaleDateString('en-GB', o || { day: 'numeric', month: 'short', year: 'numeric' });
const IMG_RX = /\.(jpe?g|png|webp|heic|heif)$/i;

let LIB = [], MOMENTS = [], FILES = [];

/* ---- stage 1 + 3: worker pool ---- */
function scanFiles(files, onProgress, onThumb) {
  const n = Math.max(1, Math.min(6, (navigator.hardwareConcurrency || 4) - 1));
  const workers = Array.from({ length: n }, () => new Worker('scan-worker.js'));
  const res = new Array(files.length); let next = 0, done = 0;
  return new Promise((ok, no) => {
    workers.forEach(w => { w.onerror = e => { workers.forEach(x => x.terminate()); no(e) } });   // e.g. a page that may not start workers
    const feed = w => { if (next >= files.length) return; const id = next++; w.postMessage({ id, file: files[id] }) };
    workers.forEach(w => { w.onmessage = e => { const { id, out, thumbBlob } = e.data; out.i = id; out.thumb = thumbBlob || null; res[id] = out; done++; if (onThumb && out.thumb && !out.skip) onThumb(out);
      if (done % 25 === 0 || done === files.length) onProgress(done, files.length);
      if (done === files.length) { workers.forEach(x => x.terminate()); ok(res) } else feed(w) };
      feed(w); feed(w) });   // two in flight per worker: one reading, one decoding
  });
}

/* ---- classify: what is not a camera photo, or not a good one ---- */
function classify(lib) {
  const fwd = [];
  for (const p of lib) {
    if (p.skip) continue;
    const camera = !!(p.make || p.model);
    if (p.type === 'png' && !camera && (p.flat > .25 || p.h > p.w * 1.9)) p.skip = 'screenshot';
    else if (/screenshot|screen shot|scrn/i.test(p.name)) p.skip = 'screenshot';
    else if (!camera && (p.src === 'file' || /-WA\d|whatsapp/i.test(p.name))) fwd.push(p);   // chat forwards and downloads: no camera data
  }
  // set forwards aside only in a camera roll, where they are clutter. A folder that is mostly forwards (a trip shared
  // on WhatsApp, a download from a shared album) is the photos themselves.
  const kept = lib.filter(p => !p.skip).length;
  if (fwd.length < kept / 2) for (const p of fwd) p.skip = 'forwarded';
}

/* ---- stage 2: moments ---- */
/* home = where photos were taken on the most different days (a trip has more photos, but on few days) */
function findHome(lib) {
  const c = new Map();
  for (const p of lib) if (p.gps && !p.skip) { const k = Math.round(p.gps[0] * 10) + ',' + Math.round(p.gps[1] * 10);
    if (!c.has(k)) c.set(k, new Set()); c.get(k).add(new Date(p.t).toDateString()) }
  let best = null, bn = 0; for (const [k, v] of c) if (v.size > bn) { bn = v.size; best = k }
  if (!best) return null;
  const [a, b] = best.split(',').map(Number), near = lib.filter(p => p.gps && Math.abs(p.gps[0] - a / 10) < .1 && Math.abs(p.gps[1] - b / 10) < .1);
  return [med(near.map(p => p.gps[0])), med(near.map(p => p.gps[1]))];
}
function moments(lib) {
  const ph = lib.filter(p => !p.skip).sort((a, b) => a.t - b.t), home = findHome(ph);
  // sessions: split where the gap is over 2 hours
  const ses = []; let cur = null;
  for (const p of ph) { if (!cur || p.t - cur.end > 2 * 3600e3) { cur = { items: [], start: p.t, end: p.t }; ses.push(cur) } cur.items.push(p); cur.end = p.t }
  for (const s of ses) { const g = s.items.filter(p => p.gps).map(p => p.gps);
    s.gps = g.length ? [med(g.map(x => x[0])), med(g.map(x => x[1]))] : null; s.km = s.gps && home ? KM(s.gps, home) : null; s.far = s.km != null && s.km > 40 }
  // trips: away-from-home sessions less than 2 days apart and within 400 km of each other; sessions with no GPS inside a trip join it
  const out = []; let trip = null;
  for (const s of ses) {
    const joins = trip && s.start - trip.end < 48 * 3600e3 && (s.far ? KM(s.gps, trip.gps) < 400 : s.gps == null);
    if (s.far && !joins) { trip = { kind: 'trip', ses: [s], start: s.start, end: s.end, gps: s.gps }; out.push(trip) }
    else if (joins) { trip.ses.push(s); trip.end = s.end }
    else { trip = null; out.push({ kind: 'local', ses: [s], start: s.start, end: s.end, gps: s.gps }) }
  }
  // a trip that ends on no-GPS sessions: give those back
  for (const m of out.filter(m => m.kind === 'trip')) while (m.ses.length > 1 && !m.ses[m.ses.length - 1].far) { const s = m.ses.pop(); out.push({ kind: 'local', ses: [s], start: s.start, end: s.end, gps: s.gps }); m.end = m.ses[m.ses.length - 1].end }
  const res = [], everyday = new Map();
  for (const m of out) {
    const items = m.ses.flatMap(s => s.items);
    if (m.kind === 'trip' && items.length >= 15) res.push(make('trip', items, m, home));
    else if (m.kind === 'local' && items.length >= 30) res.push(make('day', items, m, home));
    else for (const p of items) { const k = new Date(p.t).toISOString().slice(0, 7); if (!everyday.has(k)) everyday.set(k, []); everyday.get(k).push(p) }
  }
  // everything else: monthly photo dumps (only months with enough to say something)
  const ev = [...everyday.entries()].sort();
  for (let i = 0; i < ev.length; i += 3) {   // quarters, so each dump has enough frames
    const items = ev.slice(i, i + 3).flatMap(e => e[1]); if (items.length >= 20) res.push(make('everyday', items, { start: items[0].t, end: items[items.length - 1].t }, home));
  }
  const W = { trip: 3, day: 2, everyday: 1 };
  res.sort((a, b) => W[b.kind] - W[a.kind] || b.score - a.score);
  // never a dead end: the whole folder is always a choice (the only one, if nothing above came out of it)
  if (ph.length >= 4 && (res.length !== 1 || res[0].items.length < ph.length)) {
    const all = make('all', ph, { start: ph[0].t, end: ph[ph.length - 1].t }, home); all.title = res.length ? 'The whole folder' : `All ${ph.length} photos`; res.push(all);
  }
  return res;
}
function make(kind, items, m, home) {
  const g = items.filter(p => p.gps).map(p => p.gps), gps = g.length ? [med(g.map(x => x[0])), med(g.map(x => x[1]))] : null;
  const days = Math.max(1, Math.round((new Date(m.end).setHours(0, 0, 0, 0) - new Date(m.start).setHours(0, 0, 0, 0)) / 864e5) + 1);
  const km = gps && home ? Math.round(KM(gps, home)) : null;
  const s = new Date(m.start), e = new Date(m.end), same = s.toDateString() === e.toDateString();
  const when = kind === 'everyday' || kind === 'all' ? `${fmtD(m.start, { month: 'short', year: 'numeric' })} – ${fmtD(m.end, { month: 'short', year: 'numeric' })}`
    : same ? fmtD(m.start, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
    : `${s.getDate()}${s.getMonth() !== e.getMonth() ? ' ' + fmtD(m.start, { month: 'short' }) : ''} – ${fmtD(m.end)}`;
  const hrs = (m.end - m.start) / 3600e3, from = new Date(m.start).getHours();
  const title = kind === 'trip' ? (days > 1 ? `${days}-day trip` : 'Day trip') : kind === 'everyday' ? 'Photo dump'
    : hrs < 7 && from >= 16 ? 'An evening' : 'A big day';
  const undated = items.filter(p => p.src === 'file').length > items.length / 2;   // file times say when they were copied, not taken
  const mo = undated ? { kind, items, start: m.start, end: m.end, gps, km, days, undated, when: 'no dates on these photos', title: kind === 'all' && title ? title : 'Your photos' }
    : { kind, items, start: m.start, end: m.end, gps, km, days, when, title };
  mo.score = items.length * (kind === 'trip' ? 1.5 : 1) + (Date.now() - m.end < 365 * 864e5 ? 40 : 0);
  return mo;
}

/* ---- stage 3: within a moment, drop the weak and the repeated, then pick with reasons ---- */
function pick(mo) {
  const it = mo.items, ms = med(it.map(p => p.sharp)), mc = med(it.map(p => p.colour));
  const skipped = [];
  for (const p of it) {
    p.why = []; p.drop = null; p.burstN = 0;
    if (p.lum < 38 || p.dark > .55) p.drop = 'too dark';
    else if (p.bright > .5) p.drop = 'blown out';
    else if (p.sharp < Math.max(40, ms * .06)) p.drop = 'blurry';   // planted blur sits far below the moment's median; soft-but-fine frames don't
  }
  // bursts: frames under 1.5 s apart, or under 4 s apart that look alike; keep the sharpest. Only a camera's own clock
  // counts: copied or downloaded photos carry file times seconds apart (or a date with no time), so those must look alike
  const ok = it.filter(p => !p.drop); let group = [];
  const clock = p => p.src !== 'file' && !p.nohour, near = (p, q) => clock(p) && clock(q) ? p.t - q.t < 1500 || (p.t - q.t < 4000 && ham(p.hash, q.hash) <= 18) : ham(p.hash, q.hash) <= 12;
  const flush = () => { if (group.length > 1) { const best = group.reduce((a, b) => b.sharp * (1 - b.dark) > a.sharp * (1 - a.dark) ? b : a);
      for (const p of group) if (p !== best) p.drop = 'burst duplicate'; best.burstN = group.length; best.why.push(`best of a ${group.length}-shot burst`) } group = [] };
  for (const p of ok) { const last = group[group.length - 1]; if (last && near(p, last)) group.push(p); else { flush(); group = [p] } }
  flush();
  for (const p of it) if (p.drop) skipped.push(p);
  const pool = it.filter(p => !p.drop);
  for (const p of pool) p.q = Math.log(1 + p.sharp / (ms || 1)) + .8 * Math.log(1 + p.colour / (mc || 1)) - 1.5 * Math.abs(p.lum - 120) / 255 - p.bright;
  // spread through the moment: K slices in time order, best of each slice, never a near-copy of an earlier pick
  const K = Math.min(24, Math.max(Math.min(pool.length, 14), Math.round(pool.length / 6)));   // a reel needs ~14-24
  const picks = [];
  for (let k = 0; k < K; k++) {
    const a = Math.floor(k * pool.length / K), b = Math.floor((k + 1) * pool.length / K);
    const cand = pool.slice(a, b).filter(p => picks.every(q => ham(p.hash, q.hash) > 10)).sort((x, y) => y.q - x.q);
    if (!cand.length) continue; const p = cand[0];
    if (p.colour >= mc * 1.6) p.why.push('vivid colour');
    if (p.sharp >= ms * 4) p.why.push('crisp detail');
    if (!p.why.length) p.why.push(`best of ${b - a} from ${fmtD(p.t, { hour: 'numeric', minute: '2-digit', weekday: 'short' })}`);
    picks.push(p);
  }
  const byColour = [...picks].sort((x, y) => y.colour - x.colour)[0]; if (byColour) byColour.why.unshift('most colourful of the moment');
  mo.picks = picks; mo.skipped = skipped; mo.quick = picks.map(p => p.name);
  return mo;
}

/* ---- stage 4: CLIP on a shortlist, on this device ----
   Each shortlisted photo gets: an aesthetic score (LAION predictor, 1-10), a people score (zero-shot, ~80% right
   on the test roll: a ranking nudge, not a face detector) and a scene tag. Picks are then chosen for look + people
   + quality, with a penalty for looking like something already picked. */
let TEXT = null, HEAD = null, OPEN = 0, STATS = '';
const dot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s };
const ADJ = { beach: 'beach', snow: 'snow', city: 'city', wildlife: 'wildlife', party: 'party', sport: 'sports', nature: 'nature', food: 'food', pets: 'pet', transport: 'travel', night: 'night', home: 'home' };
const WORD = { beach: 'BEACH', snow: 'SNOW', city: 'CITY', wildlife: 'WILD', party: 'PARTY', sport: 'GAME DAY', nature: 'OUTSIDE', food: 'FEAST', pets: 'PETS', night: 'NIGHT', transport: 'ON THE MOVE', home: 'HOME' };
const cap1 = s => s[0].toUpperCase() + s.slice(1);

function tag(p) {
  const e = p.emb, sm = ts => ts.map(t => 100 * dot(e, TEXT.emb[t]));
  p.aes = dot(HEAD.w, e) + HEAD.b;
  const Y = TEXT.prompts.people.yes, z = sm([...Y, ...TEXT.prompts.people.no]), m = Math.max(...z), x = z.map(v => Math.exp(v - m));
  p.ppl = x.slice(0, Y.length).reduce((a, b) => a + b, 0) / x.reduce((a, b) => a + b, 0);
  const sc = Object.entries(TEXT.prompts.scene).map(([k, ts]) => [k, Math.max(...sm(ts))]), top = Math.max(...sc.map(s => s[1]));
  const ex = sc.map(([k, v]) => [k, Math.exp(v - top)]), tot = ex.reduce((a, s) => a + s[1], 0), best = ex.sort((a, b) => b[1] - a[1])[0];
  p.scene = best[0]; p.sceneP = best[1] / tot;
}
function pickML(mo) {
  const P0 = mo.items.filter(p => !p.drop && p.emb);
  for (const p of P0) if (p.scene === 'document' && p.sceneP > .6 && p.ppl < .5) { p.drop = 'document or screen'; mo.skipped.push(p) }
  const P = P0.filter(p => !p.drop); if (P.length < 4) return mo;
  const zs = k => { const v = P.map(p => p[k]), m = v.reduce((a, b) => a + b, 0) / v.length, sd = Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / v.length) || 1; P.forEach(p => p['z' + k] = (p[k] - m) / sd) };
  zs('aes'); zs('q');
  for (const p of P) p.s = p.zaes + .5 * p.zq + 1.2 * (p.ppl - .4);
  const K = Math.min(mo.picks.length || 8, P.length), picks = [];
  while (picks.length < K) {   // greedy: best score, minus a penalty for resembling what is already in
    let best = null, bv = -1e9;
    for (const p of P) { if (picks.includes(p) || (p.zaes < -.5 && P.length > 2 * K)) continue; const sim = picks.reduce((a, q) => Math.max(a, dot(p.emb, q.emb)), 0), v = p.s - 6 * Math.max(0, sim - .8); if (v > bv) { bv = v; best = p } }
    if (!best) break; picks.push(best);
  }
  const mc = med(mo.items.map(p => p.colour));
  for (const p of picks) {
    p.why = []; if (p.burstN) p.why.push(`best of a ${p.burstN}-shot burst`);
    if (p.zaes >= 1) p.why.push(`looks great (${p.aes.toFixed(1)}/10)`);
    if (p.ppl > .5) p.why.push('people in it');
    if (p.colour >= mc * 1.6) p.why.push('vivid colour');
    if (!p.why.length) p.why.push(p.zaes > 0 ? 'better-looking than most' : 'adds variety');
    p.tag = p.sceneP > .5 ? p.scene : '';
  }
  mo.picks = picks.sort((a, b) => a.t - b.t);
  // name it by what is in it
  const cnt = {}, cnt2 = {}; P.forEach(p => { if (p.sceneP > .5 && ADJ[p.scene]) { cnt[p.scene] = (cnt[p.scene] || 0) + 1; const k = p.scene === 'transport' ? 'city' : p.scene; cnt2[k] = (cnt2[k] || 0) + 1 } });
  const ranked = Object.entries(cnt).sort((a, b) => b[1] - a[1]); mo.tags = ranked.slice(0, 3).map(r => r[0]);
  const r2 = Object.entries(cnt2).sort((a, b) => b[1] - a[1]), [top, n] = r2[0] || [], second = r2[1] ? r2[1][1] : 0;   // buses and trains count as city
  if (top && n / P.length >= .28 && n >= 1.3 * second && mo.kind !== 'everyday') {
    mo.theme = top; mo.word = WORD[top];
    mo.title = mo.kind === 'trip' ? (mo.days > 1 ? `${mo.days}-day ${ADJ[top]} trip` : `${cap1(ADJ[top])} day trip`)
      : ({ party: 'A party', sport: 'Match day' })[top] || `${cap1(ADJ[top])} day`;
  }
  mo.ml = true; return mo;
}
async function look() {
  if (window.AS_ON_CLAUDE) return;   // on claude.ai the page cannot fetch the model; Claude itself directs there (pink button)
  try { [TEXT, HEAD] = await Promise.all(['ml/clip-text.json', 'ml/aesthetic-head.json'].map(u => fetch(u).then(r => { if (!r.ok) throw 0; return r.json() }))) }
  catch (_) { return }
  for (const m of MOMENTS) m.short = m.items.filter(p => !p.drop).sort((a, b) => b.q - a.q).slice(0, m.kind === 'everyday' ? 24 : 60);
  const queue = MOMENTS.flatMap(m => m.short.map(p => [m, p])), total = queue.length; if (!total) return;
  const left = new Map(MOMENTS.map(m => [m, m.short.length]));
  const nW = Math.max(1, Math.min(3, Math.floor((navigator.hardwareConcurrency || 4) / 4)));
  const t0 = performance.now(); let done = 0;
  AS.status(`Loading the AI model (on this device; ~85 MB the first time, then cached)…`);
  const ws = Array.from({ length: nW }, () => new Worker('ml/ml-worker.js', { type: 'module' }));
  try { await Promise.all(ws.map(w => new Promise((ok, no) => { w.onmessage = e => e.data.type === 'ready' ? ok() : no(new Error(e.data.err)); w.onerror = no; w.postMessage({ type: 'init', device: 'wasm' }) }))) }
  catch (e) { ws.forEach(w => w.terminate()); AS.status('The AI look is unavailable here (model did not load); these are the quick picks.', true); return }
  const tl = performance.now();
  await new Promise(fin => {
    let next = 0;
    const feed = w => { if (next >= queue.length) return; const [m, p] = queue[next++]; w.postMessage({ type: 'embed', id: p.i, file: FILES[p.i], w: p.w, h: p.h }); w._job = [m, p] };
    ws.forEach(w => { w.onmessage = e => {
      const [m, p] = w._job; if (e.data.type === 'emb') { p.emb = e.data.emb; tag(p) }
      done++; left.set(m, left.get(m) - 1);
      if (!left.get(m)) { pickML(m); render(STATS); open(Math.min(OPEN, MOMENTS.length - 1)) }
      if (done % 10 === 0) AS.status(`Looking closer with AI, on this device… ${done} / ${total}`);
      if (done === total) fin(); else feed(w) }; feed(w) });
  });
  ws.forEach(w => w.terminate());
  const secs = ((performance.now() - tl) / 1000).toFixed(0);
  STATS += ` AI look: ${total} photos in ${secs} s (model load ${((tl - t0) / 1000).toFixed(1)} s).`;
  render(STATS); open(Math.min(OPEN, MOMENTS.length - 1));
  AS.status(`Done. ${MOMENTS.length} moments; picks now use the AI look (aesthetics, people, variety).`);
  if (window.__scan) Object.assign(window.__scan, { mlDone: true, mlMs: performance.now() - tl, mlLoad: tl - t0, mlN: total });
}

/* ---- UI ---- */
const url = new WeakMap(); const thumbURL = p => { if (!p.thumb) return ''; if (!url.has(p)) url.set(p, URL.createObjectURL(p.thumb)); return url.get(p) };
const rot = p => ({ 3: 180, 6: 90, 8: 270 })[p.thumbRot] || 0;
const tn = (p, cls = '') => { const i = document.createElement('img'); i.src = thumbURL(p); i.alt = ''; i.loading = 'lazy'; i.className = cls; if (rot(p)) i.style.transform = `rotate(${rot(p)}deg)`; return i };

function render(stats) {
  const box = $('#moments'); box.hidden = false; box.innerHTML = '';
  const h = document.createElement('div'); h.className = 'mhd';
  h.innerHTML = `<h2>Other sets from this folder</h2><p class="mlead">Each could be a reel of its own. Tap one to switch to it.</p><p></p>`;
  h.querySelector('p:last-child').textContent = stats; box.append(h);
  if (!window.AS_ON_CLAUDE && !MOMENTS.some(m => m.ml)) {
    const lk = document.createElement('div'); lk.className = 'mlook';
    const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Look closer (optional)';
    const t = document.createElement('small'); t.textContent = 'The picks above use dates and simple pixel maths. This runs an image model on this device to judge looks and find people: about 85 MB to download once, and nothing is uploaded.';
    b.addEventListener('click', () => { b.disabled = true; b.textContent = 'Looking closer…'; look() }); lk.append(b, t); h.append(lk);
  }
  const row = document.createElement('div'); row.className = 'mrow'; box.append(row);
  MOMENTS.forEach((m, k) => {
    const c = document.createElement('button'); c.className = 'mcard'; c.type = 'button';
    const strip = document.createElement('div'); strip.className = 'mstrip'; m.picks.slice(0, 4).forEach(p => strip.append(tn(p)));
    const t = document.createElement('b'); t.textContent = m.title;
    const s = document.createElement('small'); s.textContent = `${m.when} · ${m.items.length} photos${m.km != null && m.km > 40 ? ` · ~${m.km.toLocaleString()} km from home` : ''}`;
    const s2 = document.createElement('small'); s2.textContent = `${m.picks.length} picked · ${m.skipped.length} skipped${m.tags ? ' · ' + m.tags.map(t => '#' + t).join(' ') : ''}${m.ml ? '' : ' · quick picks'}`;
    c.append(strip, t, s, s2); c.addEventListener('click', () => { if (OPEN === k && window.AS.photoCount && c.dataset.used) return; open(k); document.querySelectorAll('.mcard').forEach(x => delete x.dataset.used); c.dataset.used = '1'; story(m) }); row.append(c);
  });
  const det = document.createElement('div'); det.id = 'mdet'; box.append(det);
}
function open(k) {
  OPEN = k; const m = MOMENTS[k]; document.querySelectorAll('.mcard').forEach((c, i) => c.classList.toggle('on', i === k));
  const d = $('#mdet'); d.innerHTML = '';
  const top = document.createElement('div'); top.className = 'mtop';
  const t = document.createElement('h3'); t.textContent = `${m.title} · ${m.when}`;
  const go = document.createElement('button'); go.className = 'go'; go.type = 'button'; go.textContent = `Use these ${m.picks.length} photos`;
  go.addEventListener('click', () => story(m)); top.append(t, go); d.append(top);
  const g = document.createElement('div'); g.className = 'mgrid';
  m.picks.forEach(p => { const f = document.createElement('figure'); f.append(tn(p)); const cap = document.createElement('figcaption');
    cap.textContent = (p.why.length ? p.why.join(' · ') : 'good all round') + (p.tag ? ` · #${p.tag}` : ''); f.title = p.path; f.append(cap); g.append(f) });
  d.append(g);
  const by = {}; m.skipped.forEach(p => (by[p.drop] = by[p.drop] || []).push(p));
  const sk = document.createElement('details'); sk.className = 'mskip';
  const sum = document.createElement('summary'); sum.textContent = `Skipped ${m.skipped.length}: ` + Object.entries(by).map(([r, a]) => `${a.length} ${r}`).join(', ');
  sk.append(sum);
  for (const [r, a] of Object.entries(by)) { const h = document.createElement('p'); h.textContent = r; sk.append(h);
    const s = document.createElement('div'); s.className = 'mgrid small'; a.slice(0, 12).forEach(p => { const f = document.createElement('figure'); f.append(tn(p)); s.append(f) }); sk.append(s) }
  d.append(sk);
}
let CURRENT = null;
/* the rest of the set the reel is made from (for the fast cut): its good photos that were not picked, spread through time, opened smaller */
async function more(limit, onStep) {
  const m = CURRENT; if (!m || limit <= 0) return null;
  const pool = m.items.filter(p => !p.drop && !p.skip && !m.picks.includes(p)).sort((a, b) => a.t - b.t);
  const take = pool.length <= limit ? pool : Array.from({ length: limit }, (_, i) => pool[Math.floor(i * pool.length / limit)]);
  const imgs = [], meta = [];
  for (let i = 0; i < take.length; i++) { const p = take[i]; if (onStep) onStep(i + 1, take.length);
    try { const b = await createImageBitmap(FILES[p.i]), s = Math.min(1, 1280 / Math.max(b.width, b.height)), c = document.createElement('canvas');
      c.width = Math.round(b.width * s); c.height = Math.round(b.height * s); c.getContext('2d').drawImage(b, 0, 0, c.width, c.height); b.close(); imgs.push(c); meta.push(whenOf(p)) } catch (_) {}
    if (i % 6 === 5) await new Promise(r => setTimeout(r, 0)) }
  // in time order with the picks: the page puts these after its own photos, and the dated plan sorts them all by time
  return { imgs, meta };
}
async function story(m) {
  CURRENT = m;
  if (m.picks.length < 4) {   // never stop at too few: take the set's usable photos, spread through it (up to 24)
    const use = m.items.filter(p => !['too dark', 'blown out', 'blurry'].includes(p.drop)), from = use.length >= 4 ? use : m.items;
    m.picks = from.length <= 24 ? from : Array.from({ length: 24 }, (_, k) => from[Math.floor(k * from.length / 24)]);
  }
  if (AS.busy) { AS.busy(`Opening ${m.picks.length} photos at full size…`, 0); await AS.paint() } else AS.status(`Opening ${m.picks.length} photos at full size…`);
  const imgs = [], meta = [];
  for (const p of m.picks) { if (AS.busy) AS.busy(`Opening photos at full size… ${imgs.length + 1} of ${m.picks.length}`, 0.8 * imgs.length / m.picks.length); try { const b = await createImageBitmap(FILES[p.i]), s = Math.min(1, 2048 / Math.max(b.width, b.height)), c = document.createElement('canvas');
    c.width = Math.round(b.width * s); c.height = Math.round(b.height * s); c.getContext('2d').drawImage(b, 0, 0, c.width, c.height); b.close(); imgs.push(c); meta.push(whenOf(p)) } catch (_) {} }
  // the mosaic is built from every photo in the moment, using the small previews already in memory
  const tiles = [];
  for (const p of m.items.length > 600 ? m.items.filter((_, i) => i % Math.ceil(m.items.length / 600) === 0) : m.items) if (p.thumb) { try { tiles.push(await createImageBitmap(p.thumb)) } catch (_) {} }
  const word = m.word || (m.kind === 'trip' ? 'AWAY' : m.kind === 'everyday' || m.kind === 'all' ? 'LATELY' : 'THAT DAY');
  return AS.useImages(imgs, m.kind === 'all' || m.undated ? { meta, tiles, tileCount: m.items.length, fromScan: true } : { fromScan: true, meta, title: `${m.title}, ${fmtD(m.start, { month: 'short', year: 'numeric' })}`, word, tiles, tileCount: m.items.length, moment: m.title });
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

/* ---- entry ---- */
async function run(fileList) {
  FILES = [...fileList].filter(f => IMG_RX.test(f.name));
  if (!FILES.length) { AS.status('No photos found in that folder (JPEG, PNG, WebP).', true); return }
  const t0 = performance.now();
  AS.status(`Scanning ${FILES.length.toLocaleString()} files on this device…`);
  LIB = await scanFiles(FILES, (d, n) => AS.status(`Scanning on this device… ${d.toLocaleString()} / ${n.toLocaleString()}`), p => { if (AS.peek) AS.peek(p.thumb, rot(p)) });   // the phone shows them coming in
  const t1 = performance.now();
  classify(LIB);
  const usable = LIB.filter(p => !p.skip);
  if (!usable.length) {
    const heic = LIB.filter(p => p.skip === 'heic').length;
    AS.status(heic ? `These are HEIC photos (${heic}), which this browser cannot open on Windows. On an iPhone, set Settings › Camera › Formats › Most Compatible, or share them as JPEG, then choose them again.`
      : 'None of these files open here as photos (JPEG, PNG or WebP).', true); return -1;
  }
  if (usable.length <= 30) {   // a small folder: no moments to choose between, use them all, in time order
    const ph = usable.sort((a, b) => a.t - b.t); await story({ title: '', picks: ph, items: ph, start: ph[0].t, kind: 'all' }); return -1;
  }
  MOMENTS = moments(LIB).map(pick);
  if (MOMENTS.length === 1 && MOMENTS[0].kind === 'all') { await story(MOMENTS[0]); return -1 }   // nothing to choose between
  const t2 = performance.now();
  const sk = {}; LIB.forEach(p => { if (p.skip) sk[p.skip] = (sk[p.skip] || 0) + 1 });
  const stats = `${FILES.length.toLocaleString()} files scanned in ${((t1 - t0) / 1000).toFixed(1)} s, grouped in ${Math.round(t2 - t1)} ms. ` +
    `${MOMENTS.length} moments. Set aside: ${Object.entries(sk).map(([k, v]) => `${v} ${k}`).join(', ') || 'nothing'}.`;
  STATS = stats; OPEN = 0; render(stats); if (MOMENTS.length) open(0);
  // straight in with the best set; the others wait below the reel
  window.__scan = { LIB, MOMENTS, ms: { scan: t1 - t0, group: t2 - t1 } };   // for tests
  if (MOMENTS.length) await story(MOMENTS[0]);   // the page says what came in (or why nothing could); the other sets are listed below
  return MOMENTS.length;
}
/* dates (and GPS) for a few photos chosen straight into a story: the same worker read, no grouping */
async function meta(files) { const lib = await scanFiles(files, () => {}); return lib.map(p => ({ ...whenOf(p), gps: p.gps || null })) }
window.ASScan = { run, meta, look, more, forget: () => { CURRENT = null } };   // the "Choose photos" button sends more than 30 photos here
['#folder', '#folder2', '#folder3'].forEach(k => { const el = $(k); if (el) el.addEventListener('change', e => { const f = [...e.target.files]; e.target.value = ''; if (!f.length) return; if (AS.busy) AS.busy(`Opening ${f.length.toLocaleString()} files…`);
  run(f).catch(err => { console.error(err); AS.status('Could not scan that folder here: ' + (err && err.message || err), true) }).finally(() => { if (AS.busy) AS.busy(); if (AS.peek) AS.peek(null) }) }) });
})();
