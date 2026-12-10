"""A small toolkit for story reels: Rajasthani folk instruments synthesised in numpy, a stereo mixer with reverb,
and a shot renderer (crop, camera move, grade, captions) that pipes 1080x1920 frames to ffmpeg.

Everything is synthesised; no samples, no AI music model. Needs numpy, scipy, opencv-python, Pillow and ffmpeg.
"""
import os, subprocess, numpy as np
from scipy.signal import butter, sosfilt, lfilter, fftconvolve

SR = 44100
rng = np.random.default_rng(7)


# ------------------------------------------------------------------ basics
def ts(d): return np.arange(int(round(d*SR)))/SR
def lp(x, f, o=2): return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], "band", fs=SR, output="sos"), x)
def noise(d): return rng.standard_normal(int(round(d*SR)))
def ar(n, a, r):
    """Attack/release envelope of n samples."""
    e = np.ones(n); ai, ri = max(1, int(a*SR)), max(1, int(r*SR))
    e[:min(ai, n)] = np.linspace(0, 1, ai)[:n]; e[-min(ri, n):] *= np.linspace(1, 0, min(ri, n)); return e
def hz(sa, semis): return sa*2**(semis/12)


class Mix:
    """Stereo bus: add() mono or stereo sounds at a time, with pan and a reverb send. gate() silences a span
    after the reverb (for a beat of real silence)."""
    def __init__(self, dur):
        self.L = int(dur*SR); self.dry = np.zeros((self.L, 2)); self.wet = np.zeros((self.L, 2)); self.gates = []
    def add(self, t0, x, g=1.0, pan=0.0, verb=0.2):
        x = np.asarray(x, float)
        if x.ndim == 1:
            a = (pan + 1)*np.pi/4; x = np.stack([x*np.cos(a), x*np.sin(a)], 1)*np.sqrt(2)
        i = int(round(t0*SR))
        if i < 0: x, i = x[-i:], 0
        n = min(len(x), self.L - i)
        if n <= 0: return
        self.dry[i:i + n] += g*x[:n]; self.wet[i:i + n] += g*verb*x[:n]
    def gate(self, t0, t1, fade=0.012): self.gates.append((t0, t1, fade))
    def render(self, ir_len=2.8):
        t = ts(ir_len); out = self.dry.copy()
        for ch, seed in ((0, 11), (1, 23)):
            r_ = np.random.default_rng(seed); ir = lp(r_.standard_normal(len(t))*np.exp(-t/(ir_len/6.5)), 6500)
            ir[:int(0.018*SR)] = 0; ir /= np.sqrt((ir**2).sum())
            out[:, ch] += fftconvolve(self.wet[:, ch], ir)[:self.L]*0.9
        for t0, t1, f in self.gates:
            a, b, k = int(t0*SR), int(t1*SR), int(f*SR)
            out[max(0, a - k):a] *= np.linspace(1, 0, min(k, a))[:, None]; out[a:b] = 0
            out[b:b + k] *= np.linspace(0, 1, len(out[b:b + k]))[:, None]
        return out


def master(x, ref=None, target_db=-12.0, ceiling=0.89):
    """Set the level so the loudest part (ref = (i, j) samples, e.g. the drop) sits at target_db RMS, then a peak
    limiter (2 ms look-ahead, 120 ms release) holds every peak under the ceiling, so drum hits don't set the level."""
    from scipy.ndimage import maximum_filter1d
    i, j = ref or (0, len(x)); rms = np.sqrt(np.mean(x[i:j]**2)); x = x*10**(target_db/20)/max(rms, 1e-9)
    la = int(0.002*SR); pk = maximum_filter1d(np.abs(x).max(1), 2*la + 1)
    g = np.minimum(1.0, ceiling/np.maximum(pk, 1e-9)); a = np.exp(-1/(0.12*SR))
    g = -lfilter([1 - a], [1, -a], -g)                       # smooth the release (gain may drop fast, rises slowly)
    g = np.minimum(g, np.minimum(1.0, ceiling/np.maximum(pk, 1e-9)))
    return np.clip(x*g[:, None], -0.99, 0.99)


def echo(x, delay, fb=0.45, repeats=5, cut=3500):
    """Lowpassed echoes, each darker than the last (for the fort walls)."""
    d = int(delay*SR); y = np.concatenate([x, np.zeros(d*repeats)]); r = x.copy()
    for k in range(1, repeats + 1):
        r = lp(r, cut)*fb; y[k*d:k*d + len(r)] += r
    return y


# ------------------------------------------------------------------ melody: pitch curves with meend and vibrato
def phrase(notes, beat, sa, glide=0.08, vib=(5.6, 0.006, 0.25), legato=True, hang=None):
    """notes: [(start_beat, semitones from sa, length_beats)]. Returns (f, amp) arrays: pitch glides (meend) into each
    note, vibrato grows after a delay, a small dip in level where the bow or breath changes. hang: seconds the last
    note rings on, fading (an unresolved ending)."""
    end = max(s + l for s, _, l in notes)*beat + (hang or 0.12); n = int(end*SR)
    f = np.zeros(n); amp = np.zeros(n); prev = None
    rate, depth, delay = vib
    for k, (s, m, l) in enumerate(notes):
        a = int(s*beat*SR); b = int((s + l)*beat*SR) if k < len(notes) - 1 else n
        tgt = hz(sa, m); seg = np.full(b - a, tgt); tt = np.arange(b - a)/SR
        if prev is not None and legato:
            g = min(int(glide*SR), b - a); seg[:g] = prev*(tgt/prev)**(0.5 - 0.5*np.cos(np.pi*np.arange(g)/g))
        vd = depth*np.clip((tt - delay)/0.35, 0, 1)
        f[a:b] = seg*(1 + vd*np.sin(2*np.pi*rate*tt + k))
        e = np.ones(b - a); w = min(int(0.05*SR), b - a)
        e[:w] = np.linspace(0.55 if (prev is not None and legato) else 0, 1, w)
        if k == len(notes) - 1 and hang: e *= np.exp(-tt/max(0.3, hang/2.5))
        amp[a:b] = e; prev = tgt
    amp[-int(0.08*SR):] *= np.linspace(1, 0, int(0.08*SR))
    f[f == 0] = prev
    return f, amp


def bowed(f, amp, bright=1.0):
    """A bowed folk fiddle (sarangi / kamaicha flavour): rich saw, nasal body resonances, bow hiss."""
    ph = 2*np.pi*np.cumsum(f)/SR; x = np.zeros(len(f))
    for h in range(1, 31):
        if h*f.max() > 15000: break
        x += np.sin(h*ph)/h**(1.15/bright)
    body = 0.5*bp(x, 380, 650) + 1.0*bp(x, 950, 1450) + 0.55*bp(x, 2400, 3300) + 0.18*x
    hiss = bp(rng.standard_normal(len(f)), 2500, 7000)*0.05*(0.5 + 0.5*np.abs(np.gradient(amp))*SR/40)
    return lp(body*amp + hiss*amp, 7500)*0.9


def flute(f, amp, breath=0.12):
    """Algoza-like flute: near-sine with a little edge, breath noise, a chiff on every note."""
    ph = 2*np.pi*np.cumsum(f)/SR
    x = np.sin(ph) + 0.22*np.sin(2*ph) + 0.06*np.sin(3*ph)
    b = bp(rng.standard_normal(len(f)), 1200, 5200)*breath
    chiff = np.clip(np.gradient(amp)*SR/30, 0, 1); chiff = lp(chiff, 40)*bp(rng.standard_normal(len(f)), 2000, 6000)*0.25
    return (x + b)*amp + chiff


def drone_pipe(fq, d):
    """The algoza's second pipe: one steady note under the tune."""
    t = ts(d); return (np.sin(2*np.pi*fq*t) + 0.15*np.sin(4*np.pi*fq*t))*ar(len(t), 0.08, 0.3)


# ------------------------------------------------------------------ strings
def pluck(f, d, g=0.996, bright=0.55):
    """Karplus-Strong plucked string with exact (fractional) tuning."""
    P = SR/f - 0.5; N = int(P); fr = P - N; n = int(d*SR)
    x = np.zeros(n); burst = rng.standard_normal(N + 2); burst = bright*burst + (1 - bright)*np.r_[0, burst[:-1]]
    x[:N + 2] = burst - burst.mean()
    a = np.zeros(N + 3); a[0] = 1; a[N] = -g*0.5*(1 - fr); a[N + 1] = -g*0.5; a[N + 2] = -g*0.5*fr
    y = lfilter([1.0], a, x); return y/np.abs(y).max()*ar(n, 0.001, 0.05)


def tanpura_pluck(f, d=3.8, seed=0):
    """One tanpura string: the jawari bridge makes a band of upper partials bloom and drift after the pluck."""
    r_ = np.random.default_rng(seed); t = ts(d); x = np.zeros(len(t)); c = 3 + 15*(t/d)**0.6
    for h in range(1, 30):
        if h*f > 11000: break
        a = h**-1.05*(0.35 + 0.9*np.exp(-((h - c)/3.2)**2))
        x += a*np.sin(2*np.pi*f*h*(1 + 0.00012*h*h)*t + r_.uniform(0, 6.28))
    return x*np.exp(-t/2.5)*np.minimum(1, t/0.005)


def tanpura(mix, t0, t1, sa, g=0.12, cycle=3.2):
    """Pa, Sa', Sa', Sa (low), round and round, from t0 to t1."""
    strings = [(hz(sa, -5), -0.35), (sa, 0.15), (sa*1.0015, 0.3), (sa/2, -0.1)]
    snd = [tanpura_pluck(fq, seed=k) for k, (fq, _) in enumerate(strings)]
    t = t0
    while t < t1:
        for k, (_, pan) in enumerate(strings):
            tk = t + k*cycle/4.6
            if tk < t1: mix.add(tk, snd[k][:int((t1 - tk + 1.5)*SR)]*ar(min(len(snd[k]), int((t1 - tk + 1.5)*SR)), 0.001, 1.2), g, pan, 0.35)
        t += cycle


def morchang(f0, d=0.28, shape=(350, 1900, 700)):
    """Jaw harp: a buzzy reed whose formant the mouth sweeps (the 'boi-yoing')."""
    t = ts(d); fc = np.interp(t, [0, d*0.3, d], shape); x = np.zeros(len(t)); ph = 2*np.pi*f0*t
    for h in range(1, int(5200/f0)):
        x += (np.exp(-((h*f0 - fc)/230)**2) + 0.06/h)*np.sin(h*ph)
    return x*np.exp(-t/0.18)*np.minimum(1, t/0.003)


# ------------------------------------------------------------------ percussion
def dholak(stroke, g=1.0):
    """dha / dhi (bass + slap), ge (bass with the gliding 'ghum'), na (ringing slap), ti / ka (dead slap)."""
    out = []
    if stroke in ("dha", "dhi", "ge", "lub"):
        d = 0.45; t = ts(d)
        f = 92 + 38*(1 - np.exp(-t/0.11)) if stroke == "ge" else 100*(1 + 0.5*np.exp(-t/0.012))
        b = np.tanh(1.8*np.sin(2*np.pi*np.cumsum(f)/SR))*np.exp(-t/(0.30 if stroke != "lub" else 0.2))
        b[:int(0.004*SR)] += lp(rng.standard_normal(int(0.004*SR)), 900)*0.6; out.append(b)
    if stroke in ("dha", "dhi", "na", "ti", "ka"):
        dead = stroke in ("ti", "ka"); d = 0.25; t = ts(d); f0 = 510 if stroke != "ka" else 470
        s = sum(a*np.sin(2*np.pi*f0*r*t)*np.exp(-t/(dd*(0.35 if dead else 1))) for r, a, dd in
                ((1, 1, 0.13), (1.59, 0.6, 0.08), (2.14, 0.45, 0.05), (2.30, 0.35, 0.04), (2.65, 0.25, 0.03)))
        c = hp(rng.standard_normal(len(t)), 2500)*np.exp(-t/0.004)*0.5
        out.append((s*0.55 + c)*(0.7 if dead else 1.0))
    n = max(len(o) for o in out); y = np.zeros(n)
    for o in out: y[:len(o)] += o
    return y*g


def khartal(g=1.0):
    """Wooden clappers: a short bright clack with two resonances."""
    d = 0.06; t = ts(d); c = bp(rng.standard_normal(len(t)), 1800, 6000)*np.exp(-t/0.006)
    r = (np.sin(2*np.pi*2350*t) + 0.7*np.sin(2*np.pi*3720*t))*np.exp(-t/0.022)*0.35
    return (c + r)*g*rng.uniform(0.8, 1.1)


def nagara(g=1.0, f0=56):
    """Big kettle drum: a deep boom that drops in pitch, plus the stick."""
    d = 1.6; t = ts(d); f = f0*(1 + 0.45*np.exp(-t/0.05))
    x = np.tanh(1.6*(np.sin(2*np.pi*np.cumsum(f)/SR) + 0.35*np.sin(2*np.pi*np.cumsum(f*1.58)/SR)*np.exp(-t/0.3)))*np.exp(-t/0.55)
    x[:int(0.01*SR)] += lp(rng.standard_normal(int(0.01*SR)), 2500)*np.exp(-np.arange(int(0.01*SR))/90)
    return x*g


def ghungroo(g=1.0):
    """A shake of ankle bells: a few tiny bright bells, slightly apart."""
    d = 0.16; y = np.zeros(int(d*SR)); t = ts(0.1)
    for k in range(5):
        i = int(rng.uniform(0, 0.035)*SR); b = sum(np.sin(2*np.pi*rng.uniform(4800, 9200)*t)*np.exp(-t/rng.uniform(0.02, 0.05)) for _ in range(3))
        y[i:i + len(b)] += b[:len(y) - i]*rng.uniform(0.5, 1)
    return hp(y, 3000)*g*0.25


def bell(f=440, d=5.0, g=1.0):
    """Temple bell: inharmonic partials, each a slowly beating pair."""
    t = ts(d); x = np.zeros(len(t))
    for r, a, dd in ((0.5, 0.5, 3.5), (1, 1, 2.6), (1.98, 0.6, 1.6), (2.74, 0.45, 1.1), (4.07, 0.3, 0.7), (5.4, 0.2, 0.4)):
        x += a*(np.sin(2*np.pi*f*r*t) + np.sin(2*np.pi*(f*r + 0.7)*t))/2*np.exp(-t/dd)
    return x*np.minimum(1, t/0.002)*g*0.5


def wind(d, g=1.0, seed=3):
    """Desert wind: noise in three bands, each breathing at its own slow rate."""
    r_ = np.random.default_rng(seed); n = int(d*SR); t = np.arange(n)/SR; y = np.zeros(n)
    for (a, b), rate in (((120, 450), 0.11), ((450, 1300), 0.17), ((1300, 3200), 0.23)):
        lfo = 0.5 + 0.5*np.sin(2*np.pi*rate*t + r_.uniform(0, 6.28))*np.sin(2*np.pi*rate*0.37*t + r_.uniform(0, 6.28))
        y += bp(r_.standard_normal(n), a, b)*lfo**2
    return y*g


def crickets(d, g=1.0, seed=5):
    """Two crickets: trains of short 4.5 kHz pulses, every second or so."""
    r_ = np.random.default_rng(seed); y = np.zeros((int(d*SR), 2)); p = ts(0.012)
    pulse = np.sin(2*np.pi*4550*p)*np.sin(np.pi*p/0.012)
    for ch, off in ((0, 0.0), (1, 0.45)):
        t = off
        while t < d - 0.2:
            for k in range(3):
                i = int((t + k*0.028)*SR); y[i:i + len(pulse), ch] += pulse[:len(y) - i]
            t += r_.uniform(0.75, 1.05)
    return y*g


# ------------------------------------------------------------------ pictures
def cam(img, cx, cy, z, W=1080, H=1920):
    """Affine map (output -> source) for a 9:16 window centred at (cx, cy) (0..1 of the photo), zoom z >= 1."""
    h, w = img.shape[:2]
    ww0, wh0 = (h*W/H, h) if w/h > W/H else (w, w*H/W)
    ww, wh = ww0/z, wh0/z; x0 = np.clip(cx*w - ww/2, 0, w - ww); y0 = np.clip(cy*h - wh/2, 0, h - wh)
    s = ww/W; return np.float32([[s, 0, x0], [0, s, y0]])


def grade(rgb, con=1.0, sat=1.0, warm=0.0, tint=0.0, lift=0.0, gamma=1.0, vig=0.25, shadows=(0, 0, 0)):
    """Colour grade on float RGB 0..1: contrast, saturation, warmth, tint, lift, gamma, a vignette, and a colour cast
    pushed into the shadows (for night and dusk)."""
    x = rgb.astype(np.float32)
    x = x*np.float32([1 + warm*0.12, 1 + warm*0.03 + tint*0.05, 1 - warm*0.12])
    l = x @ np.float32([0.299, 0.587, 0.114]); x = l[..., None] + (x - l[..., None])*sat
    x = np.clip((x - 0.5)*con + 0.5, 0, 1)**gamma
    sh = (1 - np.clip(l, 0, 1))[..., None]**2; x = x + sh*np.float32(shadows)
    x = lift + x*(1 - lift)
    if vig:
        h, w = x.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; r = np.hypot((xx/w - 0.5)*w/h, yy/h - 0.5)
        x *= (1 - vig*np.clip((r - 0.25)/0.45, 0, 1)**1.6)[..., None]
    return np.clip(x, 0, 1)


def font(names, size):
    from PIL import ImageFont
    for n in names:
        for d in ("C:/Windows/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts", "/usr/share/fonts/truetype/dejavu"):
            p = os.path.join(d, n)
            if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def text_layer(W, H, lines, band=None):
    """RGBA layer (as float arrays) with centred text and a soft shadow; band=(y0, y1, alpha) darkens behind it.
    lines: [(text, font, y_centre, rgb)]. Returns (rgb, alpha, (row0, row1))."""
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh = Image.new("L", (W, H), 0)
    d, ds = ImageDraw.Draw(img), ImageDraw.Draw(sh)
    for txt, fnt, yc, col in lines:
        wrapped = wrap(txt, fnt, W*0.84, d)
        lh = fnt.size*1.22; y = yc - lh*len(wrapped)/2
        for ln in wrapped:
            x = (W - d.textlength(ln, font=fnt))/2
            ds.text((x + 3, y + 4), ln, font=fnt, fill=200); d.text((x, y), ln, font=fnt, fill=col + (255,)); y += lh
    sh = np.asarray(sh.filter(ImageFilter.GaussianBlur(9)), np.float32)/255
    a = np.asarray(img, np.float32)/255; al = a[..., 3]; rgb = a[..., :3]
    dark = 0.85*sh
    if band:
        y0, y1, ba = band; yy = np.arange(H, dtype=np.float32)
        prof = np.clip(np.minimum((yy - y0)/((y1 - y0)*0.35), (y1 - yy)/((y1 - y0)*0.35)), 0, 1)*ba
        dark = np.maximum(dark, prof[:, None])
    # combine: darken first, then text on top
    out_a = al + dark*(1 - al); out_rgb = (rgb*al[..., None])/np.maximum(out_a, 1e-6)[..., None]
    rows = np.where(out_a.max(1) > 0.003)[0]
    r0, r1 = (int(rows[0]), int(rows[-1]) + 1) if len(rows) else (0, 0)
    return out_rgb[r0:r1], out_a[r0:r1], (r0, r1)


def shaped_text(text, W, size=28, color="d0c8bc", fonts=("C:/Windows/Fonts/Nirmala.ttc", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
                "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"), maxw=0.86, line=1.35):
    """Centred, wrapped text rendered by ffmpeg's drawtext, which shapes complex scripts (Devanagari conjuncts)
    that Pillow without raqm cannot. Returns (rgb float 0..1, alpha) arrays, W wide."""
    import tempfile, shutil
    from PIL import ImageFont, ImageDraw, Image
    fp = next((f for f in fonts if os.path.exists(f)), None)
    if fp is None: raise RuntimeError("no font with Devanagari found for the credits")
    meas = ImageDraw.Draw(Image.new("L", (1, 1))); mf = ImageFont.truetype(fp, size)
    lines = wrap(text, mf, W*maxw, meas); lh = int(size*line); Hh = lh*len(lines) + size
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(fp, os.path.join(d, "f" + os.path.splitext(fp)[1])); filt = []
        for k, ln in enumerate(lines):
            open(os.path.join(d, f"l{k}.txt"), "w", encoding="utf-8").write(ln)
            filt.append(f"drawtext=fontfile=f{os.path.splitext(fp)[1]}:textfile=l{k}.txt:text_shaping=1:fontsize={size}:fontcolor=0x{color}:x=(w-text_w)/2:y={k*lh + size//4}")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black@0.0:s={W}x{Hh},format=rgba",
                            "-vf", ",".join(filt), "-frames:v", "1", "t.png"], cwd=d, capture_output=True, text=True)
        if r.returncode: raise RuntimeError(r.stderr)
        a = np.asarray(Image.open(os.path.join(d, "t.png")).convert("RGBA"), np.float32)/255
    return a[..., :3], a[..., 3]


def wrap(txt, fnt, maxw, d):
    words, lines, cur = txt.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=fnt) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur] if cur else lines


def encoder(out, wav, W=1080, H=1920, fps=30):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                             "-i", wav, "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                             "-c:a", "aac", "-b:a", "256k", "-shortest", out], stdin=subprocess.PIPE)
