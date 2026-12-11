"""Hindi voiceover for The Last Line: Kokoro TTS (open weights, runs on the CPU), aged in code.

usage:  python reel/voice.py            # narrate the whole reel -> reel/out/voice/reel_narrated.mp4
        python reel/voice.py --test     # morning-scene test: 2 lines x 4 voice variants
Needs: kokoro, soundfile, scipy, truststore (pip), and reel/out/tale/{reel.mp4,music.wav} from jaisalmer_tale.py.

Ageing, all plain DSP: a tape-style slowdown (lowers pitch and formants together, so it sounds like an older, bigger
man without phase-vocoder warble), breath noise that follows the speech, a slight tremor, a little grit, a small room.
The voice is synthetic: keep it off anything that carries a "no AI" claim.
"""
import os, sys, json, subprocess, numpy as np
from fractions import Fraction
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out", "voice")
TTS_SR, SR = 24000, 44100

# narration: (Hindi line, English subtitle already in the reel, start time in s)
LINES = [
 ("हर सुबह, मैं दादा का गीत बजाता हूँ।", "Every morning, I play my grandfather's song.", 0.3),
 ("उन्होंने इसका अंत कभी नहीं सिखाया।", "He never taught me how it ends.", 5.1),
]
VARIANTS = {   # voice, final speaking rate, semitones down, breath, tremor, grit
 "omega_plain": dict(voice="hm_omega", rate=0.9, semis=0.0, breath=0.0, tremor=0.0, grit=0.0),
 "psi_plain":   dict(voice="hm_psi", rate=0.9, semis=0.0, breath=0.0, tremor=0.0, grit=0.0),
 "omega_old":   dict(voice="hm_omega", rate=0.84, semis=-1.5, breath=0.10, tremor=0.04, grit=0.25),
 "psi_old":     dict(voice="hm_psi", rate=0.84, semis=-2.2, breath=0.15, tremor=0.06, grit=0.35),
}


def tts(pipe, text, voice, speed):
    chunks = [a for _, _, a in pipe(text, voice=voice, speed=speed)]
    return np.concatenate([np.asarray(c, np.float32) for c in chunks])


def age(x, semis, breath, tremor, grit, seed=1):
    from scipy.signal import resample_poly, butter, sosfilt, fftconvolve
    def f(kind, fc): return butter(2, fc, kind, fs=SR, output="sos")
    r = 2**(semis/12)                                            # tape slowdown: longer, lower, deeper formants
    fr = Fraction(1/r).limit_denominator(200)*Fraction(SR, TTS_SR); fr = fr.limit_denominator(2000)
    y = resample_poly(x, fr.numerator, fr.denominator).astype(np.float64)
    rng = np.random.default_rng(seed); t = np.arange(len(y))/SR
    env = np.maximum(sosfilt(f("low", 25), np.abs(y)), 0); env /= env.max() + 1e-9   # the filter can dip below 0
    if tremor:                                                   # an old voice's slight shake
        drift = np.cumsum(rng.normal(0, 0.002, len(y))); y *= 1 + tremor*np.sin(2*np.pi*5.1*t + drift)
    if grit:                                                     # a little rasp in the mids
        mid = sosfilt(butter(2, [250, 3200], "band", fs=SR, output="sos"), y); m = np.abs(mid).max() + 1e-9
        y += grit*(np.tanh(3*mid/m)*m - mid)
    if breath:                                                   # husk: breath noise riding on the speech
        n = sosfilt(butter(2, [1400, 6500], "band", fs=SR, output="sos"), rng.standard_normal(len(y)))
        y += breath*n/np.std(n)*np.std(y)*env**0.7
    y = y + 0.35*sosfilt(f("low", 180), y)                       # warmth
    y = sosfilt(f("low", 8500), y)
    ir_t = np.arange(int(0.5*SR))/SR; ir = rng.standard_normal(len(ir_t))*np.exp(-ir_t/0.09); ir[:int(0.008*SR)] = 0; ir /= np.sqrt((ir**2).sum())
    y = y + 0.10*fftconvolve(y, ir)[:len(y)]                     # a small room
    y = y/np.sqrt(np.mean(y[env > 0.05]**2) + 1e-12)*10**(-20/20)
    return y/max(1.0, np.abs(y).max()/0.9)                       # peak guard


def mix_scene(name, voice_lines, music_path, video_path, dur=10.6):
    import soundfile as sf
    from scipy.signal import butter, sosfilt
    mus, sr = sf.read(music_path); assert sr == SR; n = int(dur*SR); mus = mus[:n].copy()
    assert all(np.isfinite(y).all() for y, _ in voice_lines), "voice has NaN"
    v = np.zeros(n)
    for y, t0 in voice_lines:
        i = int(t0*SR); m = min(len(y), n - i); v[i:i + m] += y[:m]
    act = np.clip(4*sosfilt(butter(1, 3, "low", fs=SR, output="sos"), (np.abs(v) > 0.01).astype(float)), 0, 1)   # "someone is speaking", smoothed
    duck = 1 - 0.5*act                                                       # music about -6 dB under the voice
    out = mus*duck[:, None] + np.stack([v, v], 1)
    out = np.clip(out/max(1.0, np.abs(out).max()/0.95), -1, 1)
    wav = os.path.join(OUT, f"morning_{name}.wav"); sf.write(wav, out, SR)
    mp4 = os.path.join(OUT, f"morning_{name}.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video_path, "-i", wav, "-t", str(dur), "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", mp4], check=True)
    return mp4


def at(bar, beat=0.0): return (bar*4 + beat)*0.6              # The Last Line's grid: 100 BPM

# the whole narration: (Hindi, start, must end by). Starts follow the English captions already in the reel; nothing
# is spoken over the drop (the music tells it) and the line before the silent beat must end before it.
FULL = [
 ("हर सुबह, मैं दादा का गीत बजाता हूँ।", at(0, 0.5), at(2)),
 ("उन्होंने इसका अंत कभी नहीं सिखाया।", at(2, 0.5), at(4)),
 ("तो आज, मैं उसकी आख़िरी पंक्ति ढूँढने निकला।", at(4, 0.3), at(6, 1)),
 ("बाज़ार इसे गुनगुनाता है... पर सब ग़लत।", at(6, 2.2), at(9)),
 ("क़िला बस वही लौटाता है, जो मैं पहले से जानता हूँ।", at(9, 0.6), at(12)),
 ("एक साधु हँसा: गीत वहीं ख़त्म होते हैं, जहाँ शहर ख़त्म होता है।", at(12, 0.4), at(14, 0.4)),
 ("तो मैं छतरियों के पार चल पड़ा...", at(14, 0.6), at(16, 0.2)),
 ("रेत में।", at(16, 0.4), at(17)),
 ("सूरज ढलते, एक ऊँट वाला मेरा गीत बजा रहा था।", at(17, 0.0), at(18, 2.2)),
 ("और इस बार... वो रुका नहीं।", at(18, 2.4), at(19, 2.9)),
 ("आज रात, मैंने इसे आख़िर तक बजाया।", at(23, 0.4), at(25)),
]


def narrate(voice="hm_psi", rate=0.9):
    """Narrate the whole reel with the chosen voice; a line too long for its slot is re-read faster (up to 1.25x)."""
    import truststore; truststore.inject_into_ssl()
    import soundfile as sf
    from scipy.signal import butter, sosfilt
    from kokoro import KPipeline
    tale = os.path.join(HERE, "out", "tale"); os.makedirs(OUT, exist_ok=True)
    pipe = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M")
    mus, sr = sf.read(os.path.join(tale, "music.wav")); n = len(mus); v = np.zeros(n); rows = []
    for k, (hi, t0, t1) in enumerate(FULL):
        for sp in (rate, rate*1.08, rate*1.16, rate*1.25):
            y = age(tts(pipe, hi, voice, sp), 0.0, 0.0, 0.0, 0.0, seed=k + 1)
            act = np.where(np.abs(y) > 0.02)[0]; y = y[:act[-1] + int(0.08*SR)] if len(act) else y   # trim the tail
            if t0 + len(y)/SR <= t1: break
        fits = t0 + len(y)/SR <= t1
        i = int(t0*SR); m = min(len(y), n - i); v[i:i + m] += y[:m]
        rows.append((k + 1, t0, t0 + len(y)/SR, t1, sp, fits))
        print(f"[voice] line {k + 1:2d}: {t0:5.2f}-{t0 + len(y)/SR:5.2f}s (slot ends {t1:5.2f}) speed {sp:.2f} {'ok' if fits else 'OVER'}")
    assert np.isfinite(v).all(), "voice has NaN"
    act = np.clip(4*sosfilt(butter(1, 3, "low", fs=SR, output="sos"), (np.abs(v) > 0.01).astype(float)), 0, 1)
    out = mus*(1 - 0.5*act)[:, None] + np.stack([v, v], 1)
    out = out/max(1.0, np.abs(out).max()/0.97)
    wav = os.path.join(OUT, "narrated.wav"); sf.write(wav, out, SR)
    # end card: say the narration is synthetic (drawtext shapes text; the font is copied beside a temp file)
    import tempfile, shutil
    mp4 = os.path.join(OUT, "reel_narrated.mp4")
    with tempfile.TemporaryDirectory() as d:
        shutil.copy("C:/Windows/Fonts/georgiai.ttf" if os.path.exists("C:/Windows/Fonts/georgiai.ttf") else
                    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf", os.path.join(d, "f.ttf"))
        open(os.path.join(d, "t.txt"), "w", encoding="utf-8").write("Narration: a synthetic voice (Kokoro TTS), in Hindi.")
        dt = f"drawtext=fontfile=f.ttf:textfile=t.txt:fontsize=34:fontcolor=0xe8dcc8:x=(w-text_w)/2:y=1500:enable='gte(t,{at(25) + 0.3})'"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(tale, "reel.mp4"), "-i", wav, "-map", "0:v", "-map", "1:a",
                        "-vf", dt, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        "-c:a", "aac", "-b:a", "256k", "-shortest", mp4], check=True, cwd=d)
    print(f"[voice] wrote {mp4}")
    return rows


def main():
    import truststore; truststore.inject_into_ssl()             # the work network re-signs HTTPS
    import soundfile as sf
    from kokoro import KPipeline
    os.makedirs(OUT, exist_ok=True)
    pipe = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M")
    report = {}
    for name, v in VARIANTS.items():
        r = 2**(v["semis"]/12); lines = []
        for k, (hi, en, t0) in enumerate(LINES):
            raw = tts(pipe, hi, v["voice"], v["rate"]/r)              # the slowdown below brings it to `rate`
            sf.write(os.path.join(OUT, f"raw_{name}_{k + 1}.wav"), raw, TTS_SR)
            y = age(raw, v["semis"], v["breath"], v["tremor"], v["grit"], seed=k + 1)
            lines.append((y, t0)); sf.write(os.path.join(OUT, f"line_{name}_{k + 1}.wav"), y, SR)
        report[name] = [round(len(y)/SR, 2) for y, _ in lines]
        mp4 = mix_scene(name, lines, os.path.join(HERE, "out", "tale", "music.wav"), os.path.join(HERE, "out", "tale", "reel.mp4"))
        print(f"[voice] {name}: line lengths {report[name]} s -> {mp4}")
    json.dump(report, open(os.path.join(OUT, "lengths.json"), "w"), indent=1)


if __name__ == "__main__":
    narrate() if "--test" not in sys.argv else main()
