# Archive Stories: notes for Claude Code

A camera roll or photo archive goes in; an edited, Instagram-style story comes out. Real photos only: nothing is ever generated or inpainted. The AI picks frames, edits, words and order; plain browser code does the editing. Read `README.md` for the phased plan and what each part does.

## Rules

- **This is a personal project in a public repo.** Never add company names, client names, internal project names, internal URLs or work-specific env var names to files, code comments, commit messages or branch names. Keep anything work-related out; if unsure, ask the user before committing.
- **Never commit personal photos.** `personal/`, `testroll/` and `models/` are gitignored. Sample archives must be freely licensed and credited (`credits.json` beside the photos, shown in the app).
- **No generated images, no image models.** No React, bundler or server: one `index.html` with plain JS and canvas, plus static files. It must run from GitHub Pages (`main`, repo root).
- **Don't invent facts** in story slides: captions only say what the photos and their dates or credits show. **Reels may tell a lightly made-up story** (a narrator, a feeling, a small quest) that follows the music's arc, and their end card says the story is partly made up. Never invent names, quotes or facts about real people or real events (the Apollo 11 reel stays factual).
- **No model API addresses or keys in the repo.** The page asks for them at runtime ("Use your own model API", kept in the browser) or reads `?api=<address>&model=<id>` from a link shared privately; nothing service-specific is written in code, docs or commits.
- Stage explicit paths (`git add <files>`), never `git add -A`. End commit messages with the `Co-Authored-By` line Claude Code adds.

## Layout

- `index.html`: the whole app. Story player; `L` holds the slide layouts (depth, beforeafter, polaroids, grid4, stack2, mosaic, pan, filmstrip, palette, split, detail, postcard, huestrip, cover, years, number, end); `PRESET` + `grade()` the edits (adaptive strength); `pickEdit()` matches an edit to each photo; `autoPlan()` / `occasionPlan()` build a story with no AI; `PROMPT()` + `clean()` ask a model for a story plan through `askModel()` (Claude on claude.ai, or the viewer's own model API: Anthropic Messages or OpenAI-style, streamed); `ARCH` lists the sample archives (Jaisalmer, Apollo 11, Kodak) with focus points, masks and saved stories (`<script type="application/json" id="saved-…">`).
- `scan.js`, `scan-worker.js`: the scan behind "Choose photos" (over 30 photos) and "pick a whole folder": EXIF and embedded thumbnails in workers → moments → picks with reasons.
- `ml/`, `vendor/transformers/`: on-device CLIP (aesthetics, people, scene tags) for the scan. Model weights load from the Hugging Face hub when `models/` is absent.
- `reel/synth.js`, `reel/folk.js`, `reel/music.js`, `reel/film.js`, `reel/plan.js`: the reel made in the browser (the "Reel with music" tab). `synth.js` synthesises the instruments (folk, piano, pads, drums, synths), `folk.js` is the folk score in sections (open, walk, bazaar, fort, still, sand, build, drop, night), `music.js` the other moods (calm, pop, edm, same sections and bar lengths) and tunes (key, scale, a motif that stops short, its answer on the drop; Claude can write one), `film.js` draws and records frames, `plan.js` holds the saved reels (Jaisalmer, Apollo 11), the automatic plan (`auto()`: dated photos in time order with date-only captions, your own lines, or a short template; `seed` for Remix), and the prompt that has a model write a reel's story. `reel/browser.html` is a test page for the Jaisalmer reel.
- `reel/` (Python): the laptop reels (`jaisalmer_tale.py`, `story_to_reel.py`; see `reel/README.md`).
- `tools/`: rebuild sample archives (`fetch_commons_sample.py`, `fetch_nasa_sample.py`), sky masks (`make_sky_masks.py`), the synthetic test roll (`make_test_roll.py`), CLIP prompt embeddings (`build-clip-text.html`).

## A story plan

`{"title": "...", "slides": [{"layout": "...", "photos": [1, 2], "edit": "auto|warm|teal|punchy|faded|mono|golden", "word": "BIG TITLE", "caption": "...", "note": "why", "spot": [x, y]}]}`. Photo numbers are 1-based into the current archive. `edit: "auto"` picks per photo. Photo counts per layout are in `LIMIT`.

## Checking a change

Serve the folder (`python -m http.server 8000`) and drive it in a headless browser (Playwright): wait for `#load` to disappear, check there are no page errors, tap through slides (`#tl`/`#tr`), press an example (`.samp button`, start stage only) or choose files (`#files`; `#files2` once photos are in), which goes to the `made` stage (`.wrap[data-stage]`: start, scan, made) and makes the reel; `#t-reel`/`#t-story` switch tabs, `.mode[data-mode=auto|mine|ai]` the three ways, press `#remix`. `window.AS` exposes test hooks: `AS.play(story)`, `AS.plan()`, `AS.pickEdit(n)`, `AS.shot(n, w, h, edit)`, `AS.reel()` (the reel made last: `.R` for `Film.draw`), `AS.reelSpec()`. For reels, wait for `#reelbig` (▶) to show, press `#reelmake` (plays, or stops) and draw `Film.draw(ctx, AS.reel().R, t)` at a few times into a contact sheet. To test the ✨ buttons without a key, open the page with `?api=https://mock.test/anthropic/v1` and answer `mock.test` with a Playwright route (streamed SSE). Look at rendered slides (draw each `.slide canvas` into one contact sheet) before calling a visual change done. Slides are laid out in 720×1280 units and drawn at 1080×1920; keep key text between `SAFE_T` and `SAFE_B` (Instagram covers the top and bottom).
