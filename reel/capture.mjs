// Capture a sample archive's saved story as reel input (story.json + slide PNGs).
// Serves the repo folder locally, opens it in headless Edge/Chrome, waits for the story to build, then runs
// reel/export.js in the page on the story it shows.
//
//   node reel/capture.mjs [--archive jaisalmer|kodak] [outDir]     default: the page's default archive -> reel/out/<archive>
//   CHROME=/path/to/browser node reel/capture.mjs
//
// Needs Node 22+ (built-in WebSocket) and Edge or Chrome. No npm packages.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, '..');
const args = process.argv.slice(2), ai = args.indexOf('--archive');
const ARCHIVE = ai >= 0 ? args.splice(ai, 2)[1] : null;
const OUT = path.resolve(args[0] || path.join(HERE, 'out', ARCHIVE || 'sample'));
const TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.jpg': 'image/jpeg',
               '.png': 'image/png', '.css': 'text/css', '.wasm': 'application/wasm', '.svg': 'image/svg+xml', '.onnx': 'application/octet-stream'};

function serve() {
  const srv = http.createServer((req, res) => {
    const rel = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '') || 'index.html';
    const file = path.resolve(ROOT, rel);
    if (!file.startsWith(ROOT + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return }
    res.writeHead(200, {'content-type': TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream'});
    fs.createReadStream(file).pipe(res);
  });
  return new Promise(ok => srv.listen(0, '127.0.0.1', () => ok(srv)));
}

function browserPath() {
  const c = [process.env.CHROME,
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Google/Chrome/Application/chrome.exe', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].filter(Boolean);
  const p = c.find(f => fs.existsSync(f));
  if (!p) throw new Error('no Edge or Chrome found; set CHROME to the browser executable');
  return p;
}

function launch(exe) {
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'reel-capture-'));
  const proc = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${prof}`, '--no-first-run',
                           '--no-default-browser-check', '--hide-scrollbars', 'about:blank'], {stdio: ['ignore', 'ignore', 'pipe']});
  return new Promise((ok, no) => {
    let buf = '';
    const t = setTimeout(() => no(new Error('browser did not start')), 20000);
    proc.stderr.on('data', d => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { clearTimeout(t); ok({proc, prof, ws: m[1]}) } });
    proc.on('exit', c => no(new Error(`browser exited (${c})`)));
  });
}

async function cdp(url) {
  const ws = new WebSocket(url); let id = 0; const wait = new Map();
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { const [ok, no] = wait.get(m.id); wait.delete(m.id); m.error ? no(new Error(m.error.message)) : ok(m.result) } };
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('could not connect to the browser')) });
  return {send: (method, params = {}) => new Promise((ok, no) => { const i = ++id; wait.set(i, [ok, no]); ws.send(JSON.stringify({id: i, method, params})) }),
          close: () => ws.close()};
}

async function main() {
  const srv = await serve(), port = srv.address().port, b = await launch(browserPath());
  try {
    const devPort = new URL(b.ws).port;
    const target = (await (await fetch(`http://127.0.0.1:${devPort}/json/list`)).json()).find(t => t.type === 'page');
    const page = await cdp(target.webSocketDebuggerUrl);
    const ev = async (expr) => {
      const r = await page.send('Runtime.evaluate', {expression: expr, awaitPromise: true, returnByValue: true});
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
      return r.result.value;
    };
    await page.send('Page.navigate', {url: `http://127.0.0.1:${port}/index.html`});
    const t0 = Date.now();
    while (true) {            // the page removes #load once the saved story is built
      await new Promise(r => setTimeout(r, 500));
      const st = await ev(`document.readyState==='complete' ? (document.querySelector('#load') ? (document.querySelector('#load').textContent||'loading') : 'ready') : 'loading'`).catch(() => 'loading');
      if (st === 'ready') break;
      if (/did not load/.test(st)) throw new Error('the page could not load its photos');
      if (Date.now() - t0 > 60000) throw new Error('timed out waiting for the story to build');
    }
    if (ARCHIVE) {            // switch sample archive with the page's own button, then wait for that story
      const ok = await ev(`(()=>{const b=document.querySelector('.samp button[data-a="${ARCHIVE}"]');if(!b)return false;
        window.__reelOld=document.querySelector('#slides .slide canvas');b.click();return true})()`);
      if (!ok) throw new Error(`the page has no sample archive "${ARCHIVE}"`);
      const t1 = Date.now();
      while (!(await ev(`(()=>{const c=document.querySelector('#slides .slide canvas');return !!c&&c!==window.__reelOld})()`))) {
        if (Date.now() - t1 > 60000) throw new Error('timed out switching archive');
        await new Promise(r => setTimeout(r, 300));
      }
    }
    if (!(await ev(`typeof ArchiveReel==='object'`))) await ev(fs.readFileSync(path.join(HERE, 'export.js'), 'utf8'));
    if (!(await ev(`typeof archiveStory==='function'`))) throw new Error('this page does not expose its story (window.archiveStory)');
    const {manifest, files} = await ev(`ArchiveReel.collect(archiveStory())`);
    fs.mkdirSync(OUT, {recursive: true});
    fs.writeFileSync(path.join(OUT, 'story.json'), JSON.stringify(manifest, null, 1));
    for (const [name, url] of Object.entries(files)) fs.writeFileSync(path.join(OUT, name), Buffer.from(url.split(',')[1], 'base64'));
    console.log(`captured "${manifest.title}": ${manifest.slides.length} slides at ${manifest.size.join('x')} -> ${OUT}`);
    page.close();
  } finally {
    b.proc.kill(); srv.close();
    setTimeout(() => fs.rmSync(b.prof, {recursive: true, force: true}), 1500);
  }
}
main().catch(e => { console.error('capture failed:', e.message); process.exit(1) });
