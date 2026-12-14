/* Archive scan worker: one photo in, metadata + cheap pixel scores out. Never sends pixels anywhere.
   Stage 1 reads only the start of the file (EXIF + the small preview phones embed);
   stage 3 decodes a ~480 px copy for sharpness. */
'use strict';
const HEAD = 65536;

function exif(buf) {
  const v = new DataView(buf), n = buf.byteLength;
  if (n < 4 || v.getUint16(0) !== 0xFFD8) return { type: sniff(v) };
  let o = 2;
  while (o + 4 <= n) {
    if (v.getUint8(o) !== 0xFF) break;
    const mk = v.getUint8(o + 1), len = v.getUint16(o + 2);
    if (mk === 0xDA || mk === 0xD9) break;                     // image data starts: no EXIF
    if (mk === 0xE1 && v.getUint32(o + 4) === 0x45786966) {     // "Exif"
      const end = o + 2 + len;
      if (end > n) return { type: 'jpeg', need: end };          // APP1 longer than what we read
      return { type: 'jpeg', ...tiff(v, o + 10, end) };
    }
    o += 2 + len;
  }
  return { type: 'jpeg' };
}
function sniff(v) {
  if (v.byteLength >= 8 && v.getUint32(0) === 0x89504E47) return 'png';
  if (v.byteLength >= 12 && v.getUint32(8) === 0x57454250) return 'webp';
  if (v.byteLength >= 12 && v.getUint32(4) === 0x66747970) return 'heic';
  return 'other';
}
function tiff(v, t, end) {
  const le = v.getUint16(t) === 0x4949, u16 = p => v.getUint16(p, le), u32 = p => v.getUint32(p, le);
  const out = {};
  const str = (p, c) => { let s = ''; for (let i = 0; i < c; i++) { const ch = v.getUint8(p + i); if (!ch) break; s += String.fromCharCode(ch) } return s.trim() };
  const ifd = (off, fn) => {
    const p = t + off; if (p + 2 > end) return 0; const cnt = u16(p);
    for (let i = 0; i < cnt; i++) {
      const e = p + 2 + i * 12; if (e + 12 > end) break;
      const tag = u16(e), type = u16(e + 2), c = u32(e + 4), size = [0, 1, 1, 2, 4, 8, 1, 1, 2, 4, 8][type] * c;
      const vp = size > 4 ? t + u32(e + 8) : e + 8;
      if (vp + size > end) continue;
      fn(tag, type, c, vp);
    }
    const nx = p + 2 + cnt * 12; return nx + 4 <= end ? u32(nx) : 0;
  };
  const num = (type, p) => type === 3 ? u16(p) : u32(p);
  const rat = p => u32(p) / (u32(p + 4) || 1);
  let exifPtr = 0, gpsPtr = 0;
  const next = ifd(u32(t + 4), (tag, type, c, p) => {
    if (tag === 0x010F) out.make = str(p, c);
    else if (tag === 0x0110) out.model = str(p, c);
    else if (tag === 0x0112) out.orient = num(type, p);
    else if (tag === 0x8769) exifPtr = u32(p);
    else if (tag === 0x8825) gpsPtr = u32(p);
  });
  if (exifPtr) ifd(exifPtr, (tag, type, c, p) => {
    if (tag === 0x9003) out.dto = str(p, c);
    else if (tag === 0x9011) out.off = str(p, c);
    else if (tag === 0x9291) out.sub = str(p, c);
  });
  if (gpsPtr) { const g = {}; ifd(gpsPtr, (tag, type, c, p) => {
    if (tag === 1 || tag === 3) g[tag] = str(p, c);
    else if ((tag === 2 || tag === 4) && type === 5 && c >= 3) g[tag] = rat(p) + rat(p + 8) / 60 + rat(p + 16) / 3600;
  }); if (g[2] != null && g[4] != null && (g[2] || g[4])) out.gps = [g[1] === 'S' ? -g[2] : g[2], g[3] === 'W' ? -g[4] : g[4]] }
  if (next) { let jo = 0, jl = 0; ifd(next, (tag, type, c, p) => { if (tag === 0x0201) jo = u32(p); if (tag === 0x0202) jl = u32(p) });
    if (jo && jl && t + jo + jl <= end) out.thumb = [t + jo, jl] }
  return out;
}
function when(m, file) {
  if (m.dto && /^\d{4}:\d\d:\d\d \d\d:\d\d:\d\d/.test(m.dto)) {
    const [d, h] = m.dto.split(' '), iso = d.replace(/:/g, '-') + 'T' + h + (m.sub ? '.' + m.sub.slice(0, 3).padEnd(3, '0') : '');
    const off = /^[+-]\d\d:\d\d$/.test(m.off || '') ? m.off : '';
    const t = Date.parse(iso + off);                      // no offset: read as this device's local time
    if (!isNaN(t)) return { t, src: off ? 'exif' : 'exif-local', local: iso };
  }
  return fromName(file.name) || { t: file.lastModified, src: 'file' };
}
/* no EXIF date: many phones and apps write it into the file name instead.
   IMG_20241012_183211.jpg, PXL_20241012_183211123.jpg, 20241012_183211.jpg, IMG-20241012-WA0007.jpg (WhatsApp: date only),
   WhatsApp Image 2024-10-12 at 18.32.11.jpeg, Screenshot 2024-10-12 183211.png, 2024-10-12 18.32.11.jpg */
function fromName(name) {
  const m = name.match(/(?:^|[^\d])((?:19|20)\d\d)[-_.]?(\d\d)[-_.]?(\d\d)(?:(?:[ _T-]|\s+at\s+)(\d\d)[-_.:]?(\d\d)[-_.:]?(\d\d)(?:\d{3})?)?(?!\d)/i);
  if (!m) return null;
  const [, y, mo, d, h, mi, se] = m, Y = +y, M = +mo, D = +d;
  if (Y < 1990 || Y > 2100 || M < 1 || M > 12 || D < 1 || D > 31 || (h != null && (+h > 23 || +mi > 59 || +se > 59))) return null;
  const wa = name.match(/-WA(\d+)/i), iso = `${y}-${mo}-${d}T${h != null ? `${h}:${mi}:${se}` : '12:00:00'}`;
  const t = Date.parse(iso) + (h == null && wa ? +wa[1] * 1000 : 0);   // WhatsApp keeps the order in its counter
  return isNaN(t) ? null : { t, src: 'name', local: iso, nohour: h == null };
}

/* ---- pixel scores ---- */
function scores(img, w, h) {
  const c = new OffscreenCanvas(w, h), x = c.getContext('2d', { willReadFrequently: true });
  x.drawImage(img, 0, 0, w, h);
  const d = x.getImageData(0, 0, w, h).data, n = w * h, g = new Float32Array(n);
  let sum = 0, dark = 0, bright = 0, rg = 0, yb = 0, rg2 = 0, yb2 = 0, same = 0;
  for (let i = 0, j = 0; i < n; i++, j += 4) {
    const r = d[j], gg = d[j + 1], b = d[j + 2], l = .299 * r + .587 * gg + .114 * b; g[i] = l; sum += l;
    if (l < 28) dark++; if (l > 245) bright++;
    const a = r - gg, bb = .5 * (r + gg) - b; rg += a; yb += bb; rg2 += a * a; yb2 += bb * bb;
    if (i && d[j] === d[j - 4] && d[j + 1] === d[j - 3] && d[j + 2] === d[j - 2]) same++;
  }
  const mrg = rg / n, myb = yb / n, srg = Math.sqrt(rg2 / n - mrg * mrg), syb = Math.sqrt(yb2 / n - myb * myb);
  let lap = 0, lap2 = 0, m = 0;   // variance of the Laplacian: low = soft or blurry
  for (let y = 1; y < h - 1; y++) for (let X = 1; X < w - 1; X++) {
    const i = y * w + X, L = 4 * g[i] - g[i - 1] - g[i + 1] - g[i - w] - g[i + w]; lap += L; lap2 += L * L; m++;
  }
  const lm = lap / m;
  return { lum: sum / n, dark: dark / n, bright: bright / n, colour: Math.sqrt(srg * srg + syb * syb) + .3 * Math.sqrt(mrg * mrg + myb * myb),
           sharp: lap2 / m - lm * lm, flat: same / n };
}
function dhash(img) {               // 64-bit difference hash, as two 32-bit ints
  const c = new OffscreenCanvas(9, 8), x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, 9, 8);
  const d = x.getImageData(0, 0, 9, 8).data, l = i => .299 * d[i] + .587 * d[i + 1] + .114 * d[i + 2];
  let a = 0, b = 0;
  for (let y = 0; y < 8; y++) for (let X = 0; X < 8; X++) {
    const bit = l((y * 9 + X) * 4) > l((y * 9 + X + 1) * 4) ? 1 : 0, k = y * 8 + X;
    if (k < 32) a = (a | (bit << k)) >>> 0; else b = (b | (bit << (k - 32))) >>> 0;
  }
  return [a, b];
}

async function one(file) {
  const out = { name: file.name, size: file.size, path: file.webkitRelativePath || file.name };
  let head = await file.slice(0, HEAD).arrayBuffer(), m = exif(head);
  if (m.need) { head = await file.slice(0, m.need).arrayBuffer(); m = exif(head) }
  out.type = m.type; out.make = m.make || ''; out.model = m.model || ''; out.orient = m.orient || 1; out.gps = m.gps || null;
  Object.assign(out, when(m, file));
  if (m.type === 'heic' || m.type === 'other') { out.skip = m.type === 'heic' ? 'heic' : 'unsupported'; return { out } }
  let thumb = null, thumbBlob = null;
  if (m.thumb) { thumbBlob = new Blob([head.slice(m.thumb[0], m.thumb[0] + m.thumb[1])], { type: 'image/jpeg' });
    try { thumb = await createImageBitmap(thumbBlob) } catch (_) { thumbBlob = null } }
  // sharpness needs more pixels than the 160 px preview: decode a ~480 px copy
  let big;
  try { big = await createImageBitmap(file) } catch (_) { out.skip = 'unreadable'; return { out } }
  out.w = big.width; out.h = big.height;
  const s = Math.min(1, 480 / Math.max(big.width, big.height)), sw = Math.max(8, Math.round(big.width * s)), sh = Math.max(8, Math.round(big.height * s));
  Object.assign(out, scores(big, sw, sh));
  out.hash = dhash(big);
  if (!thumbBlob) {   // no embedded preview (screenshots, forwards): make one, ~160 px
    const ts = 160 / Math.max(big.width, big.height), c = new OffscreenCanvas(Math.round(big.width * ts), Math.round(big.height * ts));
    c.getContext('2d').drawImage(big, 0, 0, c.width, c.height); thumbBlob = await c.convertToBlob({ type: 'image/jpeg', quality: .7 });
    out.thumbRot = 0;
  } else out.thumbRot = out.orient;   // the embedded preview is stored unrotated
  big.close(); if (thumb) thumb.close();
  return { out, thumbBlob };
}

self.onmessage = async e => {
  const { id, file } = e.data, t0 = performance.now();
  try { const r = await one(file); r.out.ms = performance.now() - t0; self.postMessage({ id, ...r }) }
  catch (err) { self.postMessage({ id, out: { name: file.name, skip: 'error', err: String(err) } }) }
};
