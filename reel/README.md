# Reel export: a story cut to music

Turns a story from the player into a 1080×1920 MP4 with music written around it, using the Beats engine (`synth.py` and its drop arrangement, unchanged). One file works as an Instagram reel, a story or a feed post, with no library music needed.

## Run it

**Any story on the page** (sample, AI-directed or your own photos): press **Export for reel**. It downloads `story.json` and one PNG per slide (`slide_NN_raw.png` too for a before/after). The browser may ask once to allow several downloads. Put them in one folder, then:

```
<beats python> reel/story_to_reel.py <that folder>      # -> <that folder>/reel.mp4 + cuts.md
```

**A sample archive's saved story, without opening the page:**

```
node reel/capture.mjs --archive jaisalmer               # -> reel/out/jaisalmer/ (also: --archive kodak)
<beats python> reel/story_to_reel.py reel/out/jaisalmer
```

- `capture.mjs` needs Node 22+ and Edge or Chrome (set `CHROME` if it isn't found). It serves this folder locally, opens the page headless, switches to the archive, waits for its story and exports the story the page shows (`window.archiveStory()` through `export.js`).
- `story_to_reel.py` needs the Beats repo and its Python (numpy, scipy, opencv-python, librosa, soundfile, PyYAML, Pillow). It looks for Beats in `--beats DIR`, then `BEATS_DIR`, then `../beats`, `../beats-share/beats` next to this repo. The folder must contain `beats/render.py`.
- Options: `--bpm` (default 120; Beats' drop is written for 110–150), `--drop-bars` (default 2), `--fps` (default 30), `--out`.

## How the story maps onto the music

| Part of the reel | What's on screen | Music (Beats) |
|---|---|---|
| Slides before the payoff | Titles 4 beats; collages and before/after 8. The total is padded to whole bars. The before/after wipe lands on its 4th beat. | Pad, bass and pulse, opening up; a hit on every cut |
| Last 2 bars before the payoff | Whatever slide is there | The build: snare roll and riser |
| One beat | The screen dims | Silence |
| Payoff (the mosaic) | Pulls back from the tiles to the whole picture over the first bar | The drop |
| Breakdown, 2 bars | A rewind through the slides back to the opening one, cut on the snare roll (every beat, then every half beat), then half a beat of black | Breakdown with an accelerating roll |
| End card | The filmstrip card, ringing out and fading | The final hit |

At 120 BPM the saved stories come to 35 s (Jaisalmer) and 33 s (Kodak).

## Checking the sync

Every run writes `cuts.md`. For each cut it shows the beat time, the frame where the picture actually changes in the rendered MP4 (found from frame differences, not from the plan) and the strongest music attack within 60 ms. Cuts go on the frame nearest the beat, so the offset is at most half a frame. On the Kodak story at 113, 120, 137 and 150 BPM, and on the Jaisalmer story at 120, the worst offset was 0.50 frames.

## Limits

- One arrangement (EDM drop). Beats also has a calm `sad_score`; using it needs slower slide timings, since a 72 BPM version of this story would run about 55 s.
- The page's film grain is random, so two exports of the same story differ by a few levels per pixel. Nothing else changes.

## A story reel: The Last Line

`jaisalmer_tale.py` doesn't reuse the page's slides. It tells its own made-up story with the Jaisalmer photos: an old musician looking for the missing last line of his grandfather's song. It has its own score, built with `tale.py`, which synthesises Rajasthani folk instruments in numpy and needs no Beats repo. The tune breaks off on komal re every time until the drop, which is the missing line.

```
<python with numpy, scipy, opencv-python, Pillow, librosa> reel/jaisalmer_tale.py    # -> reel/out/tale/reel.mp4, credits.txt, cuts.md
```

It takes about 5 minutes. The reel adapts CC BY-SA photos, so share it under CC BY-SA 4.0 with the credits on its end card.
