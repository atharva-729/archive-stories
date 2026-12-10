"""Turn an exported story (story.json + slide PNGs) into a 9:16 MP4 reel cut to music from the Beats engine.

usage:  python reel/story_to_reel.py reel/out/sample [--bpm 120] [--drop-bars 2] [--fps 30] [--out reel.mp4] [--beats DIR]

Run it with the Python that has Beats' requirements (numpy, scipy, opencv-python, librosa, soundfile, PyYAML, Pillow).
The music comes from Beats' own render.music() + synth.py, unchanged: this file only turns slides into the plan
(hit times, payoff, replay, final) that Beats writes its music around.

Timeline (whole beats, so every cut is on the beat grid):
  slides before the payoff   titles 4 beats, collages / before-after 8; the total is padded to whole bars
  one silent beat            the screen dims; the music drops out
  payoff (mosaic) = drop     pulls back from the tiles to the whole picture, drop_bars bars
  breakdown (2 bars)         a rewind recap of the slides, cut on the snare roll (every beat, then every half beat)
  end card = final hit       rings out and fades
"""
import os, sys, json, argparse, subprocess

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
BEATS_FOR = {"depth": 4, "beforeafter": 8, "polaroids": 8, "grid4": 8, "stack2": 8}   # beats per slide, by layout


def find_beats(arg):
    """Folder that holds the `beats` package (beats/render.py, beats/synth.py)."""
    up = os.path.dirname(ROOT)
    for c in (arg, os.environ.get("BEATS_DIR"), os.path.join(up, "beats"), os.path.join(up, "beats", "beats"),
              os.path.join(up, "beats-share", "beats")):
        if c and os.path.isfile(os.path.join(c, "beats", "render.py")): return os.path.abspath(c)
    sys.exit("Beats not found: pass --beats <folder that contains beats/render.py> or set BEATS_DIR")


def ease_out(x): x = min(max(x, 0.0), 1.0); return 1 - (1 - x)**3
def ease_io(x): x = min(max(x, 0.0), 1.0); return 3*x*x - 2*x*x*x


def plan(story, B, drop_bars):
    """Slides -> timeline segments, Beats-style hits and the list of cuts to verify."""
    BAR = 4*B; slides = story["slides"]
    end = slides[-1] if slides and slides[-1]["layout"] == "end" else None
    body = slides[:-1] if end else slides
    pay_i = next((i for i, s in enumerate(body) if s["layout"] == "mosaic"), len(body) - 1)
    pre, payoff, post = body[:pay_i], body[pay_i], body[pay_i + 1:]
    nb = [int(s.get("beats") or BEATS_FOR.get(s["layout"], 4)) for s in pre]
    if pre and sum(nb) % 4: nb[-1] += 4 - sum(nb) % 4            # the payoff must land on a bar line
    segs, hits, cuts, t, beat = [], [], [], 0.0, 0
    for i, (s, n) in enumerate(zip(pre, nb)):
        segs.append(dict(a=t, b=t + n*B, kind="wipe" if s["motion"] == "wipe" else "slide", s=s))
        cuts.append((t, beat, f"slide {slides.index(s) + 1} - {s['layout']}"))
        hits.append(dict(label=f"slide{i + 1}", out=t, big=(i == 0)))
        if s["motion"] == "wipe": hits.append(dict(label=f"slide{i + 1}-wipe", out=t + min(4, n)*B, minor=True))
        t += n*B; beat += n
    TP = t
    segs.append(dict(a=t, b=t + drop_bars*BAR, kind="payoff", s=payoff)); cuts.append((t, beat, f"slide {slides.index(payoff) + 1} - {payoff['layout']} (drop)"))
    t += drop_bars*BAR; beat += 4*drop_bars
    for s in post:
        segs.append(dict(a=t, b=t + BAR, kind="slide", s=s)); cuts.append((t, beat, f"slide {slides.index(s) + 1} - {s['layout']}")); t += BAR; beat += 4
    TR = t
    # breakdown: a rewind to the opening slide, cut on the snare roll (every beat, then every half beat). With fewer
    # slides than cuts, the payoff holds into the breakdown and the rewind takes the last, fastest cuts.
    grid = [0, 1, 2, 3, 4, 4.5, 5, 5.5, 6, 6.5, 7]                 # the roll stops half a beat before the final
    rev = list(reversed(pre + post))                               # latest first, back to the opening slide
    if len(rev) > len(grid): rev = [rev[round(k*(len(rev) - 1)/(len(grid) - 1))] for k in range(len(grid))]
    use = grid[len(grid) - len(rev):]
    segs[-1]["b"] = TR + (use[0] if rev else 7.5)*B                # the last drop slide holds until the rewind starts
    for k, (rb, s) in enumerate(zip(use, rev)):
        b_ = use[k + 1] if k + 1 < len(use) else 7.5
        segs.append(dict(a=TR + rb*B, b=TR + b_*B, kind="recap", s=s)); cuts.append((TR + rb*B, beat + rb, f"recap - slide {slides.index(s) + 1}"))
    segs.append(dict(a=TR + 7.5*B, b=TR + 2*BAR, kind="black", s=None)); cuts.append((TR + 7.5*B, beat + 7.5, "black (half-beat gap)"))
    TF = TR + 2*BAR; beat += 8
    TOT = TF + 1.5*BAR
    segs.append(dict(a=TF, b=TOT, kind="end", s=end or payoff)); cuts.append((TF, beat, "end card (final hit)" if end else "payoff again (final hit)"))
    hits += [dict(label="payoff", big=True, payoff=True, out=TP), dict(label="end", big=True, final=True, out=TF)]
    nb_drop = drop_bars + len(post)
    return dict(segs=segs, hits=hits, cuts=cuts, t_pay=TP, t_rep=TR, t_fin=TF, total=TOT, nb_drop=nb_drop)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("story_dir"); ap.add_argument("--bpm", type=float, default=120.0); ap.add_argument("--drop-bars", type=int, default=2)
    ap.add_argument("--fps", type=int, default=30); ap.add_argument("--out"); ap.add_argument("--beats")
    a = ap.parse_args()
    if not 110 <= a.bpm <= 150: print(f"note: {a.bpm:g} BPM is outside the 110-150 range Beats' drop arrangement was written for")
    sys.path.insert(0, find_beats(a.beats))
    from beats import render as R                                   # thread caps are set by beats.core on import
    from beats.core import SR, THREADS
    import numpy as np, cv2, soundfile as sf

    d = os.path.abspath(a.story_dir); story = json.load(open(os.path.join(d, "story.json"), encoding="utf-8"))
    out = os.path.abspath(a.out or os.path.join(d, "reel.mp4")); W, H, FPS = 1080, 1920, a.fps
    B = 60/a.bpm; BAR = 4*B; T = plan(story, B, a.drop_bars)
    print(f"[reel] \"{story['title']}\": {a.bpm:g} BPM | drop at {T['t_pay']:.2f}s | recap {T['t_rep']:.2f}s | end card {T['t_fin']:.2f}s | total {T['total']:.2f}s")

    # ---- music: Beats' own arrangement around these hits
    P = dict(bpm=a.bpm, beat=B, bar=BAR, hits=T["hits"], t_pay=T["t_pay"], t_rep=T["t_rep"], t_fin=T["t_fin"], total=T["total"])
    cfg = dict(drop_bars=T["nb_drop"])
    L = int((T["total"] + 1)*SR); N = int(T["total"]*SR)
    mus, (s0, s1) = R.music(cfg, P, L); mus = mus[:N]; mus /= np.abs(mus).max()
    mus = np.tanh(1.3*mus/np.abs(mus).max())/np.tanh(1.3)*0.9          # same master as Beats
    fade = np.ones(N); nf = int(0.8*SR); fade[-nf:] = np.linspace(1, 0, nf); mus *= fade[:, None]
    wav = os.path.join(d, "music.wav"); sf.write(wav, mus, SR)

    # ---- pictures
    cache = {}
    def img(name):
        if name not in cache:
            im = cv2.imread(os.path.join(d, name), cv2.IMREAD_COLOR)
            if im is None: sys.exit(f"missing slide image {name}")
            cache[name] = im if im.shape[:2] == (H, W) else cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4)
        return cache[name]
    def zoom(im, s, cx=0.5, cy=0.5):
        if abs(s - 1) < 1e-4: return im
        M = np.float32([[s, 0, (1 - s)*cx*W], [0, s, (1 - s)*cy*H]])
        return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    def frame(t):
        tc = t + 0.5/FPS                                              # cut on the frame nearest the beat (within half a frame)
        g = next((g for g in T["segs"] if tc < g["b"] - 1e-9), T["segs"][-1]); s = g["s"]; u = min(max((t - g["a"])/(g["b"] - g["a"]), 0.0), 1.0)
        k = g["kind"]
        if k == "black": return np.zeros((H, W, 3), np.uint8)
        if k == "wipe":                                             # raw for a beat, wipe to the edit, landing on beat 4
            raw, ed = img(s["images"][0]), img(s["images"][-1]); wa, wb = g["a"] + B, g["a"] + min(4, (g["b"] - g["a"])/B)*B
            x = int(round(ease_io((t - wa)/(wb - wa))*W)); f = raw.copy(); f[:, :x] = ed[:, :x]
            if 0 < x < W: f[:, max(0, x - 3):x] = 255                # the wipe line
            f = zoom(f, 1 + 0.03*u)
        elif k == "payoff":                                          # pull back from the tiles over the first bar
            p = ease_out((t - g["a"])/BAR); f = zoom(img(s["images"][-1]), 2.6 - 1.6*p + 0.03*max(0, (t - g["a"] - BAR)/(g["b"] - g["a"] - BAR + 1e-9)), 0.62, 0.42)
        elif k == "recap":
            f = zoom(img(s["images"][-1]), 1.02 + 0.06*u)
        elif k == "end":
            f = img(s["images"][-1]).copy()
        else:                                                         # the page's Ken Burns (1.07 -> 1) or a slow push
            f = zoom(img(s["images"][-1]), 1.07 - 0.07*ease_out(u) if s["motion"] == "kb" else 1 + 0.04*u)
        if T["t_pay"] - B <= tc < T["t_pay"]: f = (f*(1 - 0.85*min(1.0, (tc - T["t_pay"] + B)/B))).astype(np.uint8)   # the silent beat: dim
        for tf, b in ((0.0, 60), (T["t_pay"], 110), (T["t_fin"], 110)):
            if 0 <= tc - tf < 0.1: f = cv2.convertScaleAbs(f, alpha=1.0, beta=b*(1 - max(0.0, t - tf)/0.1))
        if t > T["total"] - 0.8: f = (f*max(0.0, (T["total"] - t)/0.8)).astype(np.uint8)
        return f

    print(f"[reel] rendering {int(T['total']*FPS)} frames ({THREADS} threads)...")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", wav, "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                            "-c:a", "aac", "-b:a", "256k", "-shortest", out], stdin=subprocess.PIPE)
    for k in range(int(T["total"]*FPS)): enc.stdin.write(frame(k/FPS).tobytes())
    enc.stdin.close(); enc.wait()
    if enc.returncode: sys.exit("ffmpeg failed")

    # ---- check: find each cut in the rendered file, against the beat grid and the music's onsets
    cap = cv2.VideoCapture(out); diffs, prev = [], None
    while True:
        ok, f = cap.read()
        if not ok: break
        sm = cv2.resize(f, (108, 192), interpolation=cv2.INTER_AREA).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(sm - prev).mean())); prev = sm
    diffs = np.array(diffs)
    import librosa
    y = mus.mean(1).astype(np.float32); env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=128)
    et = librosa.frames_to_time(np.arange(len(env)), sr=SR, hop_length=128); emed = float(np.median(env)) or 1.0
    rows, worst = [], 0.0
    for tb, bt, what in T["cuts"]:
        k0 = int(round(tb*FPS)); win = range(max(1, k0 - 3), min(len(diffs), k0 + 4))
        kd = max(win, key=lambda k: diffs[k]) if tb > 0 else 0    # first frame of the new picture
        off = kd - tb*FPS; worst = max(worst, abs(off))
        m = (et > tb - 0.06) & (et < tb + 0.06); i = int(np.argmax(np.where(m, env, -1)))   # strongest attack within 60 ms
        on = "silent (by design)" if what.startswith("black") else f"{(et[i] - tb)*1000:+.0f} ms, {env[i]/emed:.0f}x median"
        rows.append((what, bt, tb, kd, kd/FPS, off, on))
    md = [f"# Cuts against beats: {story['title']}", "", f"{a.bpm:g} BPM, {FPS} fps, beat = {B*1000:.0f} ms = {B*FPS:g} frames. "
          f"'First frame' is where the picture actually changes in the rendered MP4; 'music attack' is the strongest onset in the music within 60 ms of the beat, and how strong it is.", "",
          "| # | cut | beat | beat time (s) | first frame | frame time (s) | offset (frames) | music attack |", "|---|---|---|---|---|---|---|---|"]
    for i, (what, bt, tb, kd, tk, off, on) in enumerate(rows, 1):
        md.append(f"| {i} | {what} | {bt:g} | {tb:.3f} | {kd} | {tk:.3f} | {off:+.2f} | {on} |")
    md += ["", f"Worst offset: **{worst:.2f} frames** ({'OK, within 1 frame' if worst <= 1 else 'CHECK: over 1 frame'})."]
    open(os.path.join(d, "cuts.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md[4:]))
    print(f"[reel] wrote {out} and {os.path.join(d, 'cuts.md')}")


if __name__ == "__main__":
    main()
