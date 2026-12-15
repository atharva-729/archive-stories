# Archive Stories

**A camera roll goes in; an edited, Instagram-style story comes out. Real photos only, AI taste.**

Claude acts as the art director: it picks the frames, chooses an edit for each, writes the words and sets the order. The browser does the editing: colour grades with vibrance, polaroid collages, a 2×2 grid, a before/after wipe, a photo mosaic built from every photo, big titles and an end card. Nothing is generated. Photos stay on the device; only one small contact sheet goes to the model.

**Run it:** `python -m http.server 8000` in this folder, then open http://localhost:8000. No build step.

---

## How to use this README (for Claude Code)

- Work **one phase at a time**. At each **CHECKPOINT**, stop, show what it asks for, and wait for a go-ahead.
- Don't start later phases early. Don't add frameworks, a build step or a backend unless a phase says so.
- Keep it simple: one `index.html` with plain JS and canvas, plus static files. It must run from any static host (GitHub Pages).
- If something in a phase turns out impossible (CORS, browser limits), stop and report. Don't fake it.

## What's in the box

```
index.html                 the whole app (player, layouts, edit presets, auto plan, Claude plan, upload)
img/jaisalmer/p01..p24.jpg default sample: 24 Jaisalmer photos from Wikimedia Commons (CC BY / BY-SA; credits.json beside them)
img/apollo11/p01..p20.jpg  archive sample: 20 dated Apollo 11 photos from NASA's image library (public domain; credits.json with dates)
img/p01..p24.jpg           second sample: Kodak PhotoCD 24 test images (free for any use; only 500 px, so they look soft)
mask/pNN.png               hand-checked sky masks for 6 sample photos (title-behind-landscape effect)
mask/jaisalmer/pNN.png     sky masks for 2 Jaisalmer photos (the fort on its hill, the ramparts)
tools/fetch_commons_sample.py, tools/jaisalmer_picks.json   rebuild the Jaisalmer set and its credits
scan.js, scan-worker.js    Phase A: "Scan a folder" -> moments -> picks with reasons (runs on the device, in workers)
tools/make_sky_masks.py    rebuilds those masks (opencv + numpy + pillow); run from the repo root
tools/make_test_roll.py    builds a synthetic ~3,000-file camera roll in testroll/ for testing the scan (never committed)
ml/                        Phase A stage 4: CLIP worker, prompts, prompt embeddings, aesthetic head
vendor/transformers/       transformers.js + onnxruntime-web, vendored from npm (no CDN at runtime; ~29 MB)
tools/build-clip-text.html rebuilds ml/clip-text.json from ml/prompts.json
models/                    (gitignored) local copy of the CLIP weights; without it the model comes from the Hugging Face hub
LICENSE_NOTES.md           code is MIT; sample photos are Kodak's unrestricted-use set
```

The site is served from the **repo root** (GitHub Pages: main branch, `/`).

## Ground rules

**Do**
- Keep the sample archive as the default, so the page works on first open with zero input.
- Keep the **saved story** and the **automatic plan** (`autoPlan()`) working with no AI at all. AI is an upgrade, never a requirement.
- Keep user photos on the device. The only thing that may leave the browser is the contact sheet sent to the model, and only when the user presses the button.
- Keep titles **overlaid on top** for user photos. The automatic behind-the-landscape effect (`segment()`) was tested and is a miss on real photos. It stays unused until Phase 5.
- Keep the "Originals in this slide" panel.

**Don't**
- Don't generate or inpaint images. No image models.
- **Never commit Atharva's personal photos.** Add `personal/` and `*.HEIC` to `.gitignore`.
- Don't put an API key in the repo or in the page source.
- Don't add React, a bundler or a server.

---

## Phase 0: Repo and local run

1. Create a repo `archive-stories` with the layout above (move `site/` contents to the repo root, or serve from `/docs` for GitHub Pages; pick one and say which).
2. Add `.gitignore` (`personal/`, `*.HEIC`, `.env`, `__pycache__/`), a short `LICENSE_NOTES.md` (the Kodak images are released for unrestricted use; the code is MIT) and this README.
3. Run it locally: `python -m http.server 8000` from the folder with `index.html`, then open `http://localhost:8000`.
4. Check: the saved story plays, tap left and right works, hold pauses, **Use my photos** works with a few JPEGs, and the originals panel updates.

**Don't:** change any behaviour yet.

### CHECKPOINT 0
Show:
- The repo tree.
- A screenshot of the story playing locally.
- A screenshot after uploading a few test JPEGs (not Atharva's personal photos).
- That the live button shows "Live mode unavailable here" with no console errors.

---

## Phase 1: GitHub Pages

1. Enable GitHub Pages (main branch, root or `/docs`).
2. Open the Pages URL on a laptop and a phone. On iPhone, choosing from Photos converts HEIC to JPEG automatically. On Windows Chrome, HEIC won't open, and the page already says so.
3. Note: GitHub and GitHub Pages may be blocked on the office network. If so, test on another network and say that in the report.

### CHECKPOINT 1
Show:
- The live Pages URL.
- Phone and laptop screenshots.

---

## Phase 2: Bring back "Let Claude direct a new story" outside claude.ai

On claude.ai, the page used `claude.use('sample')`, which uses the viewer's own login with no key. On GitHub Pages that's gone. Replace it with a **bring-your-own-key** model call made from the browser:

1. Add a small **"AI settings"** panel with a provider select and a key field. The key goes in `sessionStorage` only, is never logged and is never committed. Providers, in this order of preference:
   - **An OpenAI-compatible LLM gateway** (base URL + token, if you have access to one). **First test whether it allows browser CORS calls.** If it doesn't, skip it and say so.
   - **Anthropic API**: direct browser calls need the header `anthropic-dangerous-direct-browser-access: true`. Use a current Claude model with image input.
   - **Gemini API**: as a fallback.
2. Wrap all of them behind one function, `askModel(promptText, imageBlob) -> text`. Keep `PROMPT()` and `clean()` exactly as they are. They already validate the JSON plan, swap invalid layouts and pad missing photos.
3. If no key is set, the button says "Add a key to let AI direct the story", and the auto plan stays.
4. Cost guard: one call per click, contact sheet JPEG at 1200 px wide or less, and show the approximate size before sending.

**Don't:** proxy through any server, or store the key in `localStorage`.

### CHECKPOINT 2
Show:
- Which providers work from the browser (the gateway CORS result especially).
- One full AI-directed story on the sample archive (screenshots of 3–4 slides).
- The network tab showing that only the contact sheet is sent.

---

## Phase 3: Polish for demos

1. Add **Download slide** and **Download all slides (PNG)** buttons (plain `<a download>` works on Pages).
2. Add a story title editor and a way to edit any slide's word or caption by tapping the notes panel.
3. Shuffle the edit presets per story, so two runs don't look identical. Add one more preset: "golden" (warm highlights, deep shadows).
   *Status (10 Dec 2026): "golden" added. Shuffling was replaced by something better: edits matched to each photo (below).*
4. Optional: add an `og:image` thumbnail.

### CHECKPOINT 3
Show:
- The downloaded PNGs.
- The edit flow.
- The new preset next to an original.

---

## Phase 4: Cut to music with Beats (route A, reel export)

Atharva's private repo `atharva-729/beats` renders music in code (numpy/scipy, `synth.py`, the `edm_drop` arrangement) and cuts video to the beat. Photos are easier than video because we control the timing.

1. Add **Export for reel** to the page. It downloads `story.json` (slides, layouts, words, notes) plus `slide_01.png` … `slide_NN.png` at 1080×1920.
2. In the beats repo, or a `reel/` folder here (ask Atharva which), write an adapter, `story_to_reel.py`:
   - pick a BPM (default 120; Beats' range is 110–150);
   - give each slide a whole number of beats (titles 4, collages 8, before/after 8 as the build);
   - **one beat of silence before the mosaic, and the mosaic lands on the drop**;
   - the end card is the final hit;
   - a light Ken Burns zoom per slide;
   - mux to MP4 with ffmpeg.
3. Reuse Beats' `synth.py` as-is for the music. Don't rewrite it.
4. Verify that every cut lands within 1 frame of a beat.

**Don't:** use any AI music model or copyrighted audio.

### CHECKPOINT 4
Show:
- A 30–45 s MP4 of the sample story.
- A table of cut times against beat times.

---

## Phase A: Archive scan (a folder of ~3,000 photos → story-worthy moments)

Goal: point the browser at a big folder and get back the moments worth a story, without anyone picking photos by hand. Hard judgement is turned into mostly mechanical steps: cheap filters do most of the work; ML runs on a shortlist; AI only sees the final few dozen.

**Funnel**
1. **Metadata pass (all files, no full decode):** read only the first ~128 KB of each JPEG: EXIF date, GPS, camera, orientation and the embedded thumbnail. Fall back to `file.lastModified` and a downscaled decode when a field is missing.
2. **Moments:** group by time gaps (and GPS distance when present) into events: "14–17 Mar · 412 photos".
3. **Cheap pixel scores on thumbnails:** sharpness, exposure, colourfulness, a perceptual hash for near-duplicates; keep the best frame of each burst.
4. **Browser ML on the shortlist (~300):** faces (count, size), CLIP-style embeddings for variety, scene tags and an aesthetic score. Libraries vendored from npm into the repo; models loaded from a model hub or vendored. No third-party CDN at runtime.
5. **Story:** per moment, the top 12–24 photos go into the existing story builder (`autoPlan()` now, the AI director once Phase 2 is done).

**UI:** an **Open a folder** button beside "Use my photos"; a shelf of moment cards; every pick shows why ("sharpest of a 6-shot burst", "3 faces", "newest"); a "skipped and why" view (duplicate, blurry, dark, screenshot).

**Test data (never committed):** `tools/make_test_roll.py` builds a synthetic camera roll in `testroll/` from a public captioned photo set: realistic EXIF dates, GPS and camera fields, events (trips, a birthday, weekdays), bursts of near-duplicates, some blurry/dark frames and screenshots. It is clearly synthetic; a real phone roll is the final test.

**Don't:** upload anything; decode 3,000 full-size images when a thumbnail will do; block the page (use workers/batches with progress); commit the test roll.

**Status (9 Dec 2026): stages 1–4 built and checked on the synthetic roll.**
- Stages 1–3 (`scan.js`, `scan-worker.js`): 3,000 files in ~10 s on a 12-core laptop. All 6 planted events found (100% recall and purity); screenshots and forwards set aside 385/385 with no real photo lost; 0 flawed picks; 84/87 blurry and 31/34 dark frames caught.
- Stage 4 (`ml/`): CLIP ViT-B/32 (int8, WASM, 3 workers) on a ~550-photo shortlist in ~45 s. Picks' mean aesthetic score rose in every moment (+0.5 to +1.4 on 1–10). The people score is a zero-shot nudge (~80% right on the roll), not a face detector. Moments named by content ("3-day snow trip", "Wildlife day trip", "A party", "Match day").
- Known gaps: WebGPU not wired (see `vendor/transformers/README.md`); a real phone roll (HEIC conversion, Live Photos, real time zones) is the true test; no reverse geocoding, so moments say "~500 km from home", not a place name.

### CHECKPOINT A
Show:
- Scan time for the test roll (metadata pass, then the full funnel), on this laptop.
- The moments found against the moments the simulator planted.
- For one moment: picks with reasons, and what was skipped and why.
- A story built from a moment.

---

## Edits matched to each photo (done 10 Dec 2026)

Each photo is read on the device (brightness, contrast, saturation, how much is water/sky, warm stone, skin, sunset reds) and gets the grade that suits it, with the reason shown in the notes panel ("Why teal: water or sky fills 45% of the frame…"). A collage gets one shared grade, the one most of its photos call for. Grades also adapt their strength to the photo: less colour boost on photos that are already vivid, less contrast on contrasty ones, dark or bright frames pulled halfway to a normal exposure. The automatic cut and the scan's stories use `edit:"auto"`; Claude can choose `auto` or name an edit itself.

Checked with the LAION aesthetic score (a weak judge of grading, used as a guard): the matched edit beats the average preset on 19/24 Jaisalmer photos and 22/24 Kodak photos, and lifts the Kodak set from 5.49 to 5.92 on average (Jaisalmer: 5.89 → 5.93). Over-saturated ("neon") pixels fell from 6.8% to 2.9% on the Jaisalmer set.

## More slide types and Remix (done 10 Dec 2026)

Beyond depth, before/after, polaroids, grid, stack and mosaic, a story can now use: **pan** (a wide photo panned across the frame, nothing cropped away), **filmstrip** (a contact-sheet strip with the keeper circled in grease pencil), **palette** (the photo and its five colours), **split** (two photos on one diagonal: day/night, then/now), **detail** (a magnifier on the most detailed part, found automatically), **postcard** (photo, stamp cut from another photo, postmark with the place), **huestrip** (every photo squeezed into one line of its colours, sorted into a spectrum) and **cover** (a magazine cover). The automatic cut picks a different mix each time, chosen for what the photos suit (the widest photo pans, the most colourful gets a palette, the brightest and darkest share a split); **Remix** makes a new one from the same photos with no AI. Claude knows all of them when it directs.

## Archive stories: an occasion from a dated archive (#2, done 10 Dec 2026; sample changed to Apollo 11)

When most photos carry a year and the archive spans three years or more, the automatic cut tells it in time: a cover with the occasion, then & now (earliest against latest), a **years** timeline, the busiest year as a film strip, polaroids or grid, a detail, a **number** slide with the one figure the archive itself proves (the years it covers), and a mosaic payoff. Years come from `credits.json` for the samples and from EXIF dates for a scanned folder. Claude's contact sheet shows each photo's year, and Claude is told the occasion and never to state facts the photos and years don't show. Archives that cover one event are told by day instead ("Jul 16 → Jul 20 → Jul 24"; the number slide counts days). The sample is 20 public-domain Apollo 11 photos from NASA with a hand-directed "eight days" story. Crops aim at each photo's subject (hand-set focus points for the samples, otherwise where the detail and colour concentrate), not the centre. A detail slide can aim its magnifier with `"spot":[x,y]`.

## Reels in the browser and your own model API (done 11 Dec 2026)

- **A reel with music** on the page: any archive becomes a 34 to 65 second reel cut to folk music synthesised in the browser (`reel/synth.js`, `folk.js`, `film.js`, `plan.js`), saved as one MP4 with its music. The samples have saved stories; a model can write one for any photos (✨); with no AI an automatic plan and a short story template are used. Reel stories may be lightly made up and say so on the end card.
- **Use your own model API:** on GitHub Pages the ✨ buttons work with an API the viewer enters (Anthropic Messages or OpenAI-style chat completions, streamed). The address and key stay in the browser; `?api=<address>&model=<id>` in a privately shared link fills them in. Nothing about any particular service is in the repo.

## Redesign: one flow, privacy first (14 Dec 2026)

Feedback from a first-time user: after choosing a folder the page still showed the sample and every button, Remix seemed to do nothing, and there was no way to get a reel without AI or typing. The page now has three stages:

- **Start:** one "Choose photos" button (or a whole folder), three promises (nothing uploaded, no AI looks at your photos, real photos only) and example photos to try. No AI anywhere on it.
- **Pick a moment** (more than 30 photos): the scan's moments, full width. The on-device image model ("Look closer") now runs only when asked.
- **Your photos:** what you chose stays on screen (thumbnails, count, dates). The reel is made straight away and waits for ▶ (sound needs a tap); a Story slides tab sits beside it. Three ways to make it:
  - **Just make it** (no AI): the photos in the order their camera dates say, captions only from those dates ("Day 2 · Saturday", "Evening"), cut to music. Without dates, the short story template.
  - **Tell it my story** (no AI): your lines become the captions in order, first line opens, last line closes.
  - **Let AI write it** (optional): the only option that sends anything off the device (one contact sheet), and only when its button is pressed.
- **Folders that used to give nothing now work:** photos with no camera data (WhatsApp, downloads) are set aside only when they are a minority; dates come from file names when EXIF has none (`IMG-20241012-WA0007`, `PXL_20241012_183211123`, `WhatsApp Image 2024-10-12 at 18.32.11`); a folder of 30 photos or fewer goes straight in; "The whole folder" is always a choice; HEIC-only folders say what to do.
- **A seek bar** on the reel: drag to jump (picture and sound together), tap the reel to pause and resume where it was.
- **Remix** makes a visibly new cut: a new opening slide, new photo picks and look, the next music mood (unless you chose one), and says what changed.

## Phase 2: a music library and three cuts (14 Dec 2026)

- **18 tracks in 7 styles** (`Music.TRACKS` in `reel/music.js`): folk (Golden City, Desert Road, Monsoon Fair), calm (Sunday Light, Old Letters, Slow Tide), pop (Weekend, Road Trip, Confetti), EDM (Night Drive, Festival), and three new arrangements: lo-fi (Late Chai, Rainy Window: dusty keys, vinyl, a swung beat), acoustic (Back Roads, Little Things, Campfire: strummed guitar, stomps, claps, a whistle) and cinematic (The Long Way, Summit: strings, a piano ostinato, big drums, a horn). Each track is a style, a tempo and a tune; all keep the same sections, the silent beat and the drop, so any track fits any reel.
- **Picking:** `Music.trackFor(photos, k)` ranks styles by the photos' light and colour; Remix walks on through the library (the styles that suit first). On the page: a style row, the tracks of that style, all synthesised in the browser.
- **Three cuts** (`ReelPlan.CUTS`): Story (as before), Beat cut (a new photo on every beat in the busy parts, more photos, fewer words) and Slow (one photo a bar). The build's three zooms stay in every cut.

## The result first (15 Dec 2026)

Feedback from a second demo: while a folder was read, the phone still showed the example; the page asked how you wanted it before showing anything; and wide photos looked wrong in the tall reel.

- **Your photos from the first second.** While a folder is scanned (or photos open), the phone fills with them as they are read: a contact sheet that keeps changing. While the reel is made, it shows the photos picked for it.
- **The story first.** Photos in, the story slides play straight away; the reel is made beside them and plays, with sound, when you open its tab (the tap that chose the photos unlocks sound). On claude.ai, which has no slides, the reel plays by itself once made.
- **Choices come after.** Play, Remix and Save come first, then Story, Music, Song and Pace, then "Change the words" (just make it, tell it my story, let AI write it). On claude.ai the choice stays on top: there, letting Claude make it is the point.
- **Wide photos fill the frame.** A landscape photo's wide shots now move a full 9:16 frame across it (left to right, then back), instead of showing it small on a blurred copy. Close-ups stay gentle. In fast cuts the frame moves less.
- **A reel still being made for photos no longer in is dropped** when it finishes, so it never replaces yours.
- **Copied folders no longer stop dead.** Photos with no camera dates (downloads, copies) carry file times seconds apart, and the scan took them for one burst and kept a single photo, so nothing came out. Now only a camera's clock makes a burst (otherwise photos must look alike), a set with too few picks falls back to its usable photos, and such sets are called "Your photos" with no made-up date.

Ideas from the same demo: two offshoots in their own folders beside this one, themed stories from one big event folder on the device (`photo-themes`) and stories from a few videos (`video-stories`); and the browser's own AI model for ✨, planned here (`plans/browser-ai.md`).

## Phase 5 (later, pick one)

- **Mood arrangements:** Claude picks calm, upbeat or epic. Add 2 arrangements to the synth (slow piano/pad, upbeat), so a Jaisalmer sunset story doesn't get an EDM drop.
- **Real subject cut-out:** replace the heuristic `segment()` with an on-device segmentation model. It must run in the browser and be hosted as a repo file, with no GPU. That brings back the title-behind-landscape effect on any photo.
- **Brand style:** learn a grade and type from 50–200 example posts and apply them to new photos.
- **Archive mode:** point it at a folder or year of photos and produce "on this day" or "then vs now" stories.

---

## Rough timeline

| Phase | Time |
|---|---|
| 0 Repo + local | 1 hour |
| 1 Pages | 30 minutes |
| 2 BYO-key AI | ½–1 day (depends on gateway CORS) |
| 3 Polish | ½ day |
| 4 Beats reel | ½–1 day |
| A Archive scan | 2–4 days |

## Out of scope
- Generated or inpainted images of any kind.
- Accounts, a backend, or storing anyone's photos.
- Video input (that's Beats' own job).
