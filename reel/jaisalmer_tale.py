"""The Last Line: a made-up story told with the Jaisalmer sample photos, scored in code.

usage:  python reel/jaisalmer_tale.py [--out reel/out/tale] [--music-only]

An old musician's grandfather's song always breaks off on komal re, a note that begs to fall to Sa. He looks for the
ending through the bazaar (which hums it in the wrong scale), the fort (which only echoes it), a sadhu (who sends
him out of the city), the cenotaphs and the dunes. At sunset a camel driver plays the song on an algoza, reaches the
note where it always stops... one beat of silence... and plays on: the drop is the missing last line, with the whole
band. At night the old man plays it to the end, softly, and it finally comes home to Sa.

The music tells the same story: a Bhairav-flavoured tune over a tanpura drone, unresolved every time until the drop.
Instruments are synthesised (reel/tale.py): tanpura, bowed fiddle, algoza, plucked strings, morchang, dholak, khartal,
nagara, ghungroo, a temple bell, wind and crickets. The story is invented; the photos are real (Wikimedia Commons,
credited on the end card and in credits.txt).
"""
import os, sys, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import tale as T
from tale import SR

BPM = 100; B = 60/BPM; BAR = 4*B; FPS = 30; W, H = 1080, 1920
def at(bar, beat=0.0): return (bar*4 + beat)*B
END = at(27)

SA = 293.66                                   # Sa = D4 for the fiddle; tanpura an octave down, algoza an octave up
Sa, re, Ga, ma, Pa, dha, Ni, Sa2, re2, Ni_ = 0, 1, 4, 5, 7, 8, 11, 12, 13, -1
L1 = [(0, Pa, 2), (2, dha, 1), (3, Pa, 1), (4, ma, 1), (5, Ga, 1), (6, re, 2)]                     # ...stops on re
L3 = [(0, ma, 1), (1, Pa, 1), (2, dha, 1), (3, Pa, 1), (4, ma, 1), (5, Ga, 1), (6, re, 2)]         # ...stops on re
FOUND = [(0, Ga, 1), (1, ma, 1), (2, Pa, 1), (3, dha, 1), (4, Ni, 1), (5, Sa2, 3),                 # the last line
         (8, dha, 0.5), (8.5, Ni, 0.5), (9, Sa2, 1), (10, re2, 1), (11, Sa2, 1)]
HOME = [(0, Ga, 1), (1, re, 1), (2, Ni_, 1), (3, re, 1), (4, Sa, 4)]                                # re falls to Sa
WRONG = [(0, 7, .5), (.5, 9, .5), (1, 7, .5), (1.5, 5, .5), (2, 4, 1), (3, 2, 1),                  # bazaar: major scale
         (4, 4, .5), (4.5, 5, .5), (5, 7, .5), (5.5, 9, .5), (6, 11, .5), (6.5, 9, .5), (7, 7, 1),
         (8, 5, .5), (8.5, 7, .5), (9, 9, .5), (9.5, 7, .5), (10, 4, .5), (10.5, 2, .5), (11, 0, 1)]
KEHERWA = [("dha", 0), ("ge", .5), ("na", 1), ("ti", 1.5), ("na", 2), ("ka", 2.5), ("dhi", 3), ("na", 3.5)]
WALK = [("ge", 0), ("na", 1.5), ("ge", 2), ("na", 3), ("ti", 3.5)]


# ------------------------------------------------------------------ music
def score():
    st = {k: T.Mix(END + 1) for k in ("drone", "lead", "flute", "strings", "drums", "bells", "air")}
    T.tanpura(st["drone"], 0.0, at(26, 2), SA/2, g=0.11)
    def lead(notes, t0, g, hang=None, fx=None, sa=SA, inst="bowed", pan=0.0, verb=0.3, glide=0.08):
        f, a = T.phrase(notes, B, sa, glide=glide, hang=hang)
        x = T.bowed(f, a) if inst == "bowed" else T.flute(f, a)
        if fx: x = fx(x)
        (st["lead"] if inst == "bowed" else st["flute"]).add(t0, x, g, pan, verb)
    def drum(pattern, bars, g=0.5, every=1):
        for b in bars:
            for k, (s, o) in enumerate(pattern):
                st["drums"].add(at(b, o), T.dholak(s), g*(1.0 if s in ("dha", "dhi") else 0.8), -0.15, 0.12)
    def khartal(t0, t1, step, g=0.32, accent=4):
        t, k = t0, 0
        while t < t1 - 1e-6:
            st["drums"].add(t + T.rng.normal(0, 0.003), T.khartal(1.0 if k % accent == 0 else 0.6), g, 0.35, 0.15); t += step; k += 1
    # A, morning: the song, stopping on re
    lead(L1, at(0), 0.32, pan=-0.05)
    lead(L3, at(2), 0.32, hang=2.2, pan=-0.05)
    # B, setting out: walking khartal and dholak, plucked Sa-Pa
    khartal(at(4), at(6), B/2, g=0.22); drum(WALK, (4, 5), g=0.35)
    for k in range(16):
        st["strings"].add(at(4, k*0.5), T.pluck(T.hz(SA/2, (0, 7, 12, 7)[k % 4]), 1.2), 0.18, 0.3, 0.3)
    # C, bazaar: keherwa, khartal, ghungroo, morchang, the tune in the wrong scale
    drum(KEHERWA, (6, 7, 8), g=0.4); khartal(at(6), at(9), B/4, g=0.24)
    for k in range(24):
        st["bells"].add(at(6, k*0.5 + 0.5), T.ghungroo(), 0.5, 0.5, 0.15)
        shape = ((300, 2000, 600), (500, 1200, 300), (350, 2400, 900), (600, 900, 1600))[k % 4]
        st["strings"].add(at(6, k*0.5), T.morchang(SA/2, 0.26, shape), 0.16, -0.4, 0.1)
    for s, m, l in WRONG:
        for r in range(int(l/0.25) if l > 0.5 else 1):              # long notes tremolo like a rabab
            st["strings"].add(at(6, s + r*0.25), T.pluck(T.hz(SA, m), 0.5, bright=0.8), 0.5*(0.8 if r else 1), 0.15, 0.2)
    # D, the fort: a nagara roll in, then the song echoing off the walls
    t = at(8, 3)
    for k in range(8): st["drums"].add(t + k*B/8, T.nagara(0.15 + 0.08*k, 80), 0.45, 0, 0.3)
    st["drums"].add(at(9), T.nagara(1.0), 0.55, 0, 0.45); st["drums"].add(at(10), T.nagara(0.5), 0.35, 0, 0.45); st["drums"].add(at(11), T.nagara(0.4), 0.3, 0, 0.45)
    lead(L1, at(9), 0.30, hang=1.0, fx=lambda x: T.echo(x, 0.45, 0.5, 5), verb=0.5)
    lead([(0, ma, 1), (1, Ga, 1), (2, re, 2)], at(11), 0.18, hang=1.5, fx=lambda x: T.echo(x, 0.45, 0.5, 4), verb=0.6)
    # E, the sadhu: a temple bell and the drone
    st["bells"].add(at(12), T.bell(440, 6.0), 0.55, 0.1, 0.5); st["bells"].add(at(13), T.bell(330, 5.0), 0.35, -0.1, 0.5)
    # F, into the sand: wind, a slow heartbeat, a flute very far away
    w = T.wind(at(19, 3) - at(13, 2), 1.0); n = len(w); env = np.interp(np.arange(n)/SR, [0, 3, n/SR - 4, n/SR], [0, 1, 1, 0.15])
    st["air"].add(at(13, 2), w*env, 0.9, 0, 0.05)
    for b in (14, 15, 16):
        st["drums"].add(at(b, 0), T.dholak("lub"), 0.35, 0, 0.2); st["drums"].add(at(b, 0.4), T.dholak("lub"), 0.22, 0, 0.2)
    lead([(0, Pa, 1), (1, dha, 1), (2, Pa, 1.5)], at(16, 0.5), 0.06, hang=1.2, inst="flute", sa=2*SA, verb=1.2, pan=0.4)
    # G, the camel driver: algoza plays it, the band gathers, he reaches re... and the silence
    lead(L1, at(17), 0.26, inst="flute", sa=2*SA, pan=0.1, verb=0.35)
    lead([(0, ma, 1), (1, Ga, 1), (2, re, 1)], at(19), 0.28, inst="flute", sa=2*SA, pan=0.1, verb=0.35)
    st["flute"].add(at(17), T.drone_pipe(2*SA, at(19, 3) - at(17)), 0.05, 0.1, 0.3)
    drum(WALK, (17,), g=0.4); drum(KEHERWA, (18,), g=0.45); khartal(at(18), at(19), B/2, g=0.22)
    t, k = at(19), 0
    while t < at(19, 3) - 1e-6:                                      # the build: khartal and nagara accelerate
        p = (t - at(19))/(3*B); st["drums"].add(t, T.khartal(0.6 + 0.6*p), 0.3, 0.35, 0.15)
        if k % 2 == 0: st["drums"].add(t, T.nagara(0.2 + 0.6*p, 70), 0.5, 0, 0.3)
        t += B/2 if p < 0.34 else B/4 if p < 0.67 else B/8; k += 1
    gate = (at(19, 3), at(20))
    # H, the last line: everyone
    for inst, sa, g, pan in (("bowed", SA, 0.48, -0.15), ("flute", 2*SA, 0.30, 0.15)):
        lead(FOUND, at(20), g, hang=0.5, inst=inst, sa=sa, pan=pan, verb=0.3)
    st["drums"].add(at(20), T.nagara(1.3), 0.8, 0, 0.45); st["bells"].add(at(20), T.ghungroo(1.5), 0.8, 0, 0.3)
    drum(KEHERWA, (20, 21, 22), g=0.45); khartal(at(20), at(23), B/4, g=0.22)
    for b in (21, 22): st["drums"].add(at(b), T.nagara(0.7), 0.5, 0, 0.4); st["drums"].add(at(b, 2), T.nagara(0.4), 0.35, 0, 0.4)
    for k in range(24):
        st["bells"].add(at(20, k*0.5 + 0.5), T.ghungroo(), 0.55, 0.5, 0.15)
        shape = ((300, 2000, 600), (500, 1500, 400), (350, 2400, 900), (600, 1100, 1800))[k % 4]
        st["strings"].add(at(20, k*0.5), T.morchang(SA/2, 0.26, shape), 0.13, -0.4, 0.1)
        st["strings"].add(at(20, k*0.5), T.pluck(T.hz(SA/2, (0, 7, 12, 7)[k % 4]), 0.9, bright=0.7), 0.16, 0.35, 0.2)
    st["drums"].add(at(23), T.nagara(1.0), 0.45, 0, 0.5); st["drums"].add(at(23), T.dholak("dha"), 0.45, 0, 0.3)
    st["bells"].add(at(23), T.ghungroo(1.2), 0.6, 0, 0.3)
    # I, night: crickets, and the song played to the end, falling home to Sa
    st["air"].add(at(22, 3), T.crickets(END - at(22, 3) + 0.5), 0.05, 0, 0.3)
    lead(HOME, at(23), 0.30, hang=4.5, pan=-0.05, verb=0.4)
    st["bells"].add(at(25), T.bell(587, 6.0), 0.18, 0.15, 0.6)

    rendered = {k: m.render() for k, m in st.items()}; mix = sum(rendered.values())
    a, b = int(gate[0]*SR), int(gate[1]*SR); k = int(0.012*SR)
    mix[a - k:a] *= np.linspace(1, 0, k)[:, None]; mix[a:b] = 0
    n = int(END*SR); mix = mix[:n]; f = int(2.5*SR); mix[-f:] *= np.linspace(1, 0, f)[:, None]
    mix = T.master(mix, ref=(int(at(20)*SR), int(at(23)*SR)))
    score.stems = rendered
    stems = {k: np.abs(m.dry).max() for k, m in st.items()}
    return mix, gate, stems


# ------------------------------------------------------------------ pictures
GRADES = {   # con, sat, warm, tint, lift, gamma, shadows, frame vignette
 "morning": dict(con=1.06, sat=1.12, warm=0.45, lift=0.03, vig=0.30),
 "dawn":    dict(con=1.0, sat=0.92, warm=-0.25, lift=0.05, shadows=(0, 0.02, 0.05), vig=0.30),
 "bazaar":  dict(con=1.12, sat=1.35, warm=0.15, vig=0.22),
 "fort":    dict(con=1.12, sat=1.15, warm=0.5, vig=0.30),
 "sadhu":   dict(con=1.08, sat=1.05, warm=0.35, vig=0.40),
 "sand":    dict(con=1.10, sat=1.12, warm=0.7, vig=0.32),
 "sunset":  dict(con=1.15, sat=1.2, warm=0.4, vig=0.38),
 "joy":     dict(con=1.15, sat=1.3, warm=0.3, vig=0.22),
 "night":   dict(con=1.12, sat=1.0, warm=-0.15, gamma=1.12, shadows=(0, 0.015, 0.06), vig=0.40),
}
SHOTS = [  # (bar, beat), photo, camera from (cx, cy, zoom), camera to, grade
 ((0, 0), 12, (0.40, 0.52, 1.0), (0.40, 0.48, 1.18), "morning"),
 ((2, 0), 12, (0.33, 0.58, 2.3), (0.36, 0.56, 2.5), "morning"),     # the bow
 ((3, 0), 12, (0.35, 0.25, 2.6), (0.35, 0.22, 2.9), "morning"),     # his face, as the song stops
 ((4, 0), 14, (0.50, 0.45, 1.0), (0.50, 0.42, 1.15), "dawn"),
 ((5, 0), 16, (0.36, 0.55, 1.0), (0.40, 0.40, 1.12), "morning"),
 ((6, 0), 9, (0.45, 0.50, 1.0), (0.62, 0.50, 1.0), "bazaar"),
 ((6, 2), 9, (0.68, 0.32, 2.0), (0.68, 0.38, 2.2), "bazaar"),
 ((7, 0), 10, (0.42, 0.50, 1.0), (0.48, 0.50, 1.0), "bazaar"),
 ((7, 2), 10, (0.43, 0.75, 2.2), (0.40, 0.75, 2.4), "bazaar"),
 ((8, 0), 8, (0.50, 0.50, 1.0), (0.52, 0.45, 1.1), "bazaar"),
 ((8, 2), 8, (0.53, 0.33, 2.4), (0.53, 0.31, 2.7), "bazaar"),
 ((9, 0), 4, (0.50, 0.75, 1.6), (0.50, 0.35, 1.6), "fort"),         # tilt up the walls
 ((10, 0), 3, (0.72, 0.50, 1.0), (0.72, 0.42, 1.12), "fort"),
 ((11, 0), 6, (0.50, 0.55, 1.0), (0.50, 0.42, 1.2), "fort"),
 ((11, 2), 7, (0.50, 0.50, 1.0), (0.50, 0.42, 1.15), "fort"),
 ((12, 0), 13, (0.50, 0.50, 1.0), (0.43, 0.36, 1.65), "sadhu"),
 ((14, 0), 19, (0.45, 0.50, 1.0), (0.70, 0.50, 1.0), "sand"),
 ((15, 0), 20, (0.60, 0.50, 1.0), (0.62, 0.55, 1.35), "sand"),      # a lone figure among the cenotaphs
 ((16, 0), 21, (0.58, 0.42, 1.3), (0.63, 0.36, 1.5), "sand"),       # (kept clear of the date stamp)
 ((17, 0), 23, (0.55, 0.50, 1.0), (0.55, 0.48, 1.08), "sunset"),
 ((18, 0), 23, (0.40, 0.40, 1.9), (0.40, 0.38, 2.1), "sunset"),     # the camel driver
 ((19, 0), 23, (0.53, 0.38, 2.4), (0.53, 0.36, 3.2), "sunset"),     # into the sun
 ((20, 0), 22, (0.36, 0.50, 1.0), (0.58, 0.50, 1.0), "joy"),        # the drop: across the jumpers
 ((20, 2), 22, (0.44, 0.40, 2.2), (0.44, 0.38, 2.4), "joy"),
 ((21, 0), 18, (0.50, 0.50, 1.0), (0.50, 0.45, 1.12), "sunset"),
 ((21, 2), 17, (0.35, 0.50, 1.0), (0.42, 0.50, 1.0), "joy"),        # (kept clear of the watermark)
 ((22, 0), 15, (0.28, 0.50, 1.0), (0.30, 0.42, 1.12), "joy"),
 ((22, 2), 2, (0.55, 0.50, 1.0), (0.60, 0.45, 1.1), "joy"),
 ((23, 0), 24, (0.45, 0.42, 1.15), (0.50, 0.40, 1.3), "night"),     # (kept clear of the caption)
 ((24, 0), 11, (0.50, 0.45, 1.0), (0.50, 0.42, 1.15), "night"),
]
CAPTIONS = [
 ((0, 0.1), (1, 3.6), "Every morning, I play my grandfather’s song."),
 ((2, 0.1), (3, 3.6), "He never taught me how it ends."),
 ((4, 0.1), (5, 3.6), "So today, I went looking for the last line."),
 ((6, 2.0), (8, 3.6), "The bazaar hums it. All wrong."),
 ((9, 0.5), (11, 3.6), "The fort only echoes what I already know."),
 ((12, 0.5), (13, 3.8), "A sadhu laughed: “Songs end where the city ends.”"),
 ((14, 0.5), (15, 3.6), "So I walked past the cenotaphs…"),
 ((16, 0.2), (16, 3.8), "…into the sand."),
 ((17, 0.3), (18, 2.0), "At sunset, a camel driver was playing my song."),
 ((18, 2.2), (19, 2.9), "And he didn’t stop where I always stop."),
 ((23, 0.3), (24, 3.8), "Tonight, I played it to the end."),
]


def credits_for(photos):
    c = json.load(open(os.path.join(ROOT, "img", "jaisalmer", "credits.json"), encoding="utf-8"))
    used = [c[p - 1] for p in sorted(set(photos))]
    names = []
    for u in used:
        if u["author"] not in names: names.append(u["author"])
    return used, names


def render(out_dir, music_only=False):
    import cv2
    from scipy.io import wavfile
    os.makedirs(out_dir, exist_ok=True)
    mix, gate, stems = score()
    wav = os.path.join(out_dir, "music.wav"); wavfile.write(wav, SR, (mix*32767).astype(np.int16))
    print(f"[tale] music: {END:.1f}s, {BPM} BPM; stem peaks: " + ", ".join(f"{k} {v:.2f}" for k, v in stems.items()))
    if music_only: return
    # sources, graded once per (photo, grade)
    src = {}
    for _, p, _, _, g in SHOTS:
        if (p, g) not in src:
            im = cv2.imread(os.path.join(ROOT, "img", "jaisalmer", f"p{p:02d}.jpg"))[:, :, ::-1].astype(np.float32)/255
            gd = {k: v for k, v in GRADES[g].items() if k != "vig"}
            src[(p, g)] = (T.grade(im, vig=0, **gd)[:, :, ::-1]*255).astype(np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]; r = np.hypot((xx/W - 0.5)*W/H, yy/H - 0.5); vshape = np.clip((r - 0.25)/0.45, 0, 1)**1.6
    shots = [dict(a=at(*s[0]), p=s[1], c0=s[2], c1=s[3], g=s[4]) for s in SHOTS]
    for i, s in enumerate(shots): s["b"] = shots[i + 1]["a"] if i + 1 < len(shots) else at(25)
    # text
    narr = T.font(["georgiai.ttf", "Georgia Italic.ttf", "DejaVuSerif-Italic.ttf"], 62)
    big = T.font(["impact.ttf", "Impact.ttf", "DejaVuSans-Bold.ttf"], 160)
    big2 = T.font(["impact.ttf", "Impact.ttf", "DejaVuSans-Bold.ttf"], 150)
    sub = T.font(["georgiai.ttf", "Georgia Italic.ttf", "DejaVuSerif-Italic.ttf"], 46)
    caps = [(at(*a), at(*b), T.text_layer(W, H, [(txt, narr, 1290, (255, 250, 240))], band=(1120, 1460, 0.42))) for a, b, txt in CAPTIONS]
    caps.append((at(20, 0.02), at(21, 0), T.text_layer(W, H, [("THE LAST LINE", big, 1330, (255, 236, 200))])))
    used, names = credits_for([s["p"] for s in shots])
    endcard_txt = [("THE LAST LINE", big2, 720, (255, 236, 200)),
                   ("a made-up story, told with real photos of Jaisalmer", sub, 880, (240, 230, 215))]
    end_rgb, end_a, (e0, e1) = T.text_layer(W, H, endcard_txt)
    cr_rgb, cr_a = T.shaped_text("Photos via Wikimedia Commons (CC BY / CC BY-SA): " + ", ".join(names) + ". Music synthesised in code.", W, 28)
    bg = src[(24, "night")]; bg = cv2.GaussianBlur(cv2.warpAffine(bg, T.cam(bg, 0.5, 0.42, 1.15), (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP), (0, 0), 25)
    endcard = (bg.astype(np.float32)*0.28); endcard[e0:e1] = endcard[e0:e1]*(1 - end_a[..., None]) + end_rgb[..., ::-1]*255*end_a[..., None]
    c0 = 1060; endcard[c0:c0 + len(cr_a)] = endcard[c0:c0 + len(cr_a)]*(1 - cr_a[..., None]) + cr_rgb[..., ::-1]*255*cr_a[..., None]
    endcard = endcard.astype(np.uint8)
    def ease(u): u = min(max(u, 0.0), 1.0); return u*u*(3 - 2*u)
    def shot_frame(s, t):
        u = ease((t - s["a"])/(s["b"] - s["a"])); c0, c1 = s["c0"], s["c1"]
        cx, cy = c0[0] + (c1[0] - c0[0])*u, c0[1] + (c1[1] - c0[1])*u; z = c0[2]*(c1[2]/c0[2])**u
        im = src[(s["p"], s["g"])]; f = cv2.warpAffine(im, T.cam(im, cx, cy, z), (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
        v = GRADES[s["g"]]["vig"]; return (f.astype(np.float32)*(1 - v*vshape)[..., None])
    enc = T.encoder(os.path.join(out_dir, "reel.mp4"), wav, W, H, FPS); nfr = int(END*FPS)
    print(f"[tale] rendering {nfr} frames...")
    for k in range(nfr):
        t = k/FPS; tc = t + 0.5/FPS
        if tc >= at(25):                                             # end card, crossfading in over one beat
            x = min(1.0, (t - at(25) + 0.5/FPS)/B); f = endcard.astype(np.float32)
            if x < 1: f = f*x + shot_frame(shots[-1], t)*(1 - x)
        else:
            s = next(s for s in shots if tc < s["b"]); f = shot_frame(s, t)
        if gate[0] <= tc < gate[1]: f *= max(0.0, 1 - (t - gate[0] + 0.5/FPS)/0.1)*0.0   # the silent beat: black
        for tf, amt in ((at(20), 130), (at(20, 2), 40), (at(21), 50), (at(21, 2), 35), (at(22), 35), (at(22, 2), 35), (at(23), 60)):
            if 0 <= tc - tf < 0.14: f += amt*(1 - max(0.0, t - tf)/0.14)
        for a, b, (rgb, al, (r0, r1)) in caps:
            if a <= t < b:
                o = min(1.0, (t - a)/0.25, (b - t)/0.25)*al[..., None]
                f[r0:r1] = f[r0:r1]*(1 - o) + rgb[..., ::-1]*255*o
        if t > END - 2.5: f *= max(0.0, (END - t)/2.5)
        enc.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close(); enc.wait()
    with open(os.path.join(out_dir, "credits.txt"), "w", encoding="utf-8") as fh:
        fh.write("The Last Line: a made-up story told with real photos of Jaisalmer. Story and music invented; music synthesised in code.\n"
                 "This reel adapts CC BY-SA photos, so it is shared under CC BY-SA 4.0.\n\nPhotos (Wikimedia Commons):\n")
        for u in used: fh.write(f"- {u['file']}: {u['title'].replace('File:', '')}, by {u['author']}, {u['licence']}, {u['source']}\n")
    verify(os.path.join(out_dir, "reel.mp4"), shots, mix, gate, out_dir)


def verify(path, shots, mix, gate, out_dir):
    """Find each cut in the rendered file and check it against its beat and the music."""
    import cv2, librosa
    cap = cv2.VideoCapture(path); diffs, prev = [], None
    while True:
        ok, f = cap.read()
        if not ok: break
        sm = cv2.resize(f, (108, 192), interpolation=cv2.INTER_AREA).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(sm - prev).mean())); prev = sm
    diffs = np.array(diffs); y = mix.mean(1).astype(np.float32)
    env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=128); et = librosa.frames_to_time(np.arange(len(env)), sr=SR, hop_length=128); med = float(np.median(env)) or 1
    rows, worst = [], 0.0
    cuts = [(s["a"], f"#{s['p']}") for s in shots[1:]] + [(gate[0], "black (silent beat)"), (gate[1], "the drop")]
    for tb, what in sorted(cuts):
        k0 = int(round(tb*FPS)); win = range(max(1, k0 - 3), min(len(diffs), k0 + 4)); kd = max(win, key=lambda k: diffs[k])
        off = kd - tb*FPS; worst = max(worst, abs(off))
        m = (et > tb - 0.06) & (et < tb + 0.06); i = int(np.argmax(np.where(m, env, -1)))
        rows.append(f"| {what} | {tb/B:g} | {tb:.2f} | {kd} | {off:+.2f} | {'silent' if 'black' in what else f'{(et[i] - tb)*1000:+.0f} ms, {env[i]/med:.0f}x'} |")
    md = ["| cut | beat | time (s) | first frame | offset (frames) | music attack |", "|---|---|---|---|---|---|"] + rows + ["", f"Worst offset: {worst:.2f} frames."]
    open(os.path.join(out_dir, "cuts.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(f"[tale] {len(rows)} cuts, worst offset {worst:.2f} frames; wrote {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=os.path.join(HERE, "out", "tale")); ap.add_argument("--music-only", action="store_true")
    a = ap.parse_args(); render(a.out, a.music_only)
