# Archive Stories: notes for Claude Code

A camera roll or photo archive goes in; an edited, Instagram-style story comes out. Real photos only: nothing is ever generated or inpainted. The AI picks frames, edits, words and order; plain browser code does the editing. Read `README.md` for the phased plan and what each part does.

## Rules

- **This is a personal project in a public repo.** Never add company names, client names, internal project names, internal URLs or work-specific env var names to files, code comments, commit messages or branch names. Keep anything work-related out; if unsure, ask the user before committing.
- **Never commit personal photos.** `personal/`, `testroll/` and `models/` are gitignored. Sample archives must be freely licensed and credited (`credits.json` beside the photos, shown in the app).
- **No generated images, no image models.** No React, bundler or server: one `index.html` with plain JS and canvas, plus static files. It must run from GitHub Pages (`main`, repo root).
- **Don't invent facts** in story text: captions only say what the photos and their dates or credits show.
- Stage explicit paths (`git add <files>`), never `git add -A`. End commit messages with the `Co-Authored-By` line Claude Code adds.

## Layout

- `index.html`: the whole app. Story player; `L` holds the slide layouts (depth, beforeafter, polaroids, grid4, stack2, mosaic, pan, filmstrip, palette, split, detail, postcard, huestrip, cover, years, number, end); `PRESET` + `grade()` the edits (adaptive strength); `pickEdit()` matches an edit to each photo; `autoPlan()` / `occasionPlan()` build a story with no AI; `PROMPT()` + `clean()` ask Claude for a story plan (works only when the page runs on claude.ai); `ARCH` lists the sample archives (Jaisalmer, Apollo 11, Kodak) with focus points, masks and saved stories (`<script type="application/json" id="saved-…">`).
- `scan.js`, `scan-worker.js`: the scan behind "Choose photos" (over 30 photos) and "pick a whole folder": EXIF and embedded thumbnails in workers → moments → picks with reasons.
- `ml/`, `vendor/transformers/`: on-device CLIP (aesthetics, people, scene tags) for the scan. Model weights load from the Hugging Face hub when `models/` is absent.
- `reel/`: export a story as a music-cut MP4 (see `reel/README.md`; needs the user's separate Beats repo).
- `tools/`: rebuild sample archives (`fetch_commons_sample.py`, `fetch_nasa_sample.py`), sky masks (`make_sky_masks.py`), the synthetic test roll (`make_test_roll.py`), CLIP prompt embeddings (`build-clip-text.html`).

## A story plan

`{"title": "...", "slides": [{"layout": "...", "photos": [1, 2], "edit": "auto|warm|teal|punchy|faded|mono|golden", "word": "BIG TITLE", "caption": "...", "note": "why", "spot": [x, y]}]}`. Photo numbers are 1-based into the current archive. `edit: "auto"` picks per photo. Photo counts per layout are in `LIMIT`.

## Checking a change

Serve the folder (`python -m http.server 8000`) and drive it in a headless browser (Playwright): wait for `#load` to disappear, check there are no page errors, tap through slides (`#tl`/`#tr`), switch samples (`.samp button`), press `#remix`. `window.AS` exposes test hooks: `AS.play(story)`, `AS.plan()`, `AS.pickEdit(n)`, `AS.shot(n, w, h, edit)`. Look at rendered slides (draw each `.slide canvas` into one contact sheet) before calling a visual change done. Slides are laid out in 720×1280 units and drawn at 1080×1920; keep key text between `SAFE_T` and `SAFE_B` (Instagram covers the top and bottom).
