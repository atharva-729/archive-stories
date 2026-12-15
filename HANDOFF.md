# Handoff: where Archive Stories stands (10 Dec 2026)

For the next Claude Code session, and for Atharva. **Latest session: `SESSION-2026-12-11.md`** (reels made in the browser, your own model API). Before that: `SESSION-2026-12-10.md` (Save pictures, Save video, the UI rework, the claude.ai copy). Read this with `CLAUDE.md` (rules, file map, how to check a change) and `README.md` (the phased plan). Everything below is the state of the `main` branch at the time of writing.

## The idea in one paragraph

A photo archive goes in; an edited, Instagram-style story comes out. Claude acts as the art director (which frames, which edit, which words, what order); plain browser code does the editing (colour grades, collages, mosaics, titles). **Real photos only, nothing generated.** Photos stay on the device; the only thing that ever leaves it is one small contact sheet sent to Claude, and only when the user presses the button. The direction it's heading: point it at a big archive (a camera roll, or a media or sports library) and get stories that are worth posting, for an occasion ("on this day", an anniversary, a trip) or just because.

## What's live

- **GitHub Pages:** https://atharva-729.github.io/archive-stories/ (built from `main`, repo root). Works on a phone. The ✨ buttons work there with the viewer's own model API ("Use your own model API"); without one, ✨ links to the claude.ai copy.
- **A copy on claude.ai:** https://claude.ai/artifact/HkS6zjRrA3824HGcyTZSwu (public). The ✨ button works with the viewer's own Claude login; saves go through the `downloads` capability. Any Claude Code session with the claude-artifacts tools can update it: see `SESSION-2026-12-10.md`.

## What's built (all done and checked)

| Part | What it does |
|---|---|
| Story player | 9:16 slides drawn at 1080×1920, progress bars, tap left/right, hold to pause, auto-advance; an "Originals in this slide" panel beside it; a notes panel saying why each slide and edit was chosen. |
| 17 slide layouts | depth (big title, behind the scene where a sky mask exists), before/after wipe, polaroids, 2×2 grid, stack of two, mosaic, pan (a wide photo panned so nothing is cropped), film strip (keeper circled in red pencil), palette, diagonal split, detail (magnifier, aimable with `spot`), postcard, colour barcode, magazine cover, timeline (years or dates), one big number, end card. |
| Edits | warm, teal, punchy, faded, mono, golden; `auto` reads each photo (exposure, contrast, saturation, water/sky, warm stone, skin, sunset reds) and picks the edit that suits it, with the reason shown. Grades adapt their strength (no neon on already-vivid photos; night stays night). |
| Crops | Aimed at each photo's subject, not the centre: hand-set focus points for the samples, otherwise where detail and colour concentrate. Wide photos fill the frame in the reel, which moves across them (15 Dec; for two days they were shown whole on a blurred backdrop, which looked small). |
| Automatic cut + Remix | A story with no AI at all, different each time, choosing layouts for what the photos suit (widest photo pans, most colourful gets a palette, brightest and darkest share a split). Archives that span time are told in time: cover → then & now → timeline → busiest stretch → detail → one number the archive proves → mosaic. |
| Choose photos (scan) | One "Choose photos" button: up to 30 photos make a story straight away; more (or "pick a whole folder" on a computer) go through the scan. Thousands of photos read on the device: EXIF and the small preview phones embed, in workers (~10 s for 3,000 files) → moments (trips, big days, photo dumps) → picks with reasons; skips screenshots, chat forwards, blurry, dark and burst duplicates. Then on-device CLIP (aesthetic score, people, scene tags) re-picks and names moments ("3-day snow trip"). Tested on a synthetic 3,000-file roll: 6/6 planted events found, 0 flawed picks. |
| Samples | Jaisalmer (24 Wikimedia Commons photos, credited, a trip story), Apollo 11 (20 public-domain NASA photos, dated, an "eight days" story told in order), Kodak (the original 1990s test scans, small and soft). |
| Save pictures | One button saves every slide as a 1080×1920 JPEG. On a phone it opens the share sheet (Drive, Photos, Instagram); elsewhere it downloads one zip (plus `credits.txt` for the samples). A pan slide is saved as its middle, a before/after as a labelled half-and-half split. Hidden on claude.ai, which can't save files. |
| Save video | Records the story as it plays (zoom, pan, wipe, cross-fade) with MediaRecorder: MP4 where the browser can, else WebM; no music; takes as long as the story. On claude.ai both saves go through the `downloads` capability (one zip / one video). |
| A reel with music | On the page: any archive as a 34–65 s reel cut to Rajasthani folk music synthesised in the browser (`reel/synth.js`, `folk.js`, `film.js`, `plan.js`); about 9 s to make, then it plays; **Save reel** records one MP4 with music. Saved stories for Jaisalmer ("The Unfinished Tune") and Apollo 11 ("Eight Days in July", factual); ✨ has a model write the story for any photos; with no AI, an automatic plan with a short story template. |
| Your own model API | On GitHub Pages, ✨ (story and reel) works with an Anthropic-Messages or OpenAI-style API the viewer enters; streamed; kept in the browser; `?api=&model=` in a link fills it in. |
| Laptop reels | `reel/jaisalmer_tale.py` ("The Last Line", `reel/reel.mp4`) and `reel/story_to_reel.py` + `capture.mjs` (Beats engine). |

## Decisions and why

- **No generated pixels, ever.** That's the selling point for anyone who can't post AI imagery (news, sports, brands) and the line the project was built around.
- **AI decides, code edits.** Cheap, fast, predictable, runs on a phone, no GPU.
- **Titles are overlaid on the user's own photos**, not tucked behind the scene: the automatic sky cut-out missed too often. The behind-the-scene effect is used only where a sky mask was checked by eye.
- **Samples must tell a story.** A cricket archive was tried and dropped: mostly long-distance match shots where the subject is tiny, so every 9:16 crop lost him, and a list of years isn't a story. Apollo 11 replaced it because the archive itself has an arc.
- **Story text never states what the photos don't show**: no invented scores, records or quotes; captions come from the photos, their dates and their credits.
- **One file, plain JS, no build step**, so it runs from GitHub Pages and is easy for anyone to change.

## What Atharva liked and didn't

- Liked: edits that make the colours pop; the originals shown beside each slide; polaroids, mosaics, text-in-the-background looks; the variety once slides stopped being one fixed template; the Jaisalmer sample.
- Didn't: low-resolution samples (the Kodak set is only 500 px); crops that cut off the subject; anything that feels like a fixed template; stories with no story; slow back-and-forth when he's short on time.
- How to work with him: casual and direct; plain language, not jargon; short summaries with what to check and what he needs to do; plans in phases with checkpoints; when he says "be fast", ship the smallest good version and say what's left.

## What's left (pick from here)

1. **Edit a slide's words**: tap the notes panel to change a slide's title or caption (the last open item of the polish phase).
2. **Post a real test story**: export slides (the reel export already writes one PNG per slide) and post to Instagram from a personal account to see how easy the process is. Report the steps and time honestly.
3. **More music moods for reels**: only the folk arrangement exists, which suits Jaisalmer but not every archive. A calm one and an upbeat one, picked by the plan (or the model).
4. **Check reels on real phones**: sound after the tap on iPhone, Save reel (MediaRecorder with audio) on Safari and Android Chrome, and how long the music takes to make there.
5. **More archives**: another public, dated archive that tells a story (an anniversary, a season, a career with close-up photos). Check the crops by eye before shipping.
6. **Later ideas**: music moods (calm / upbeat) for the reel; a proper on-device subject cut-out so titles can sit behind people and landscapes on any photo; learning a brand's grade and type from its past posts; stories that rebuild live as photographers upload during an event.

## Gotchas

- `testroll/` (the 3,000-file synthetic roll) and `models/` (CLIP weights) are not in the repo. Rebuild the roll with `tools/make_test_roll.py`; the model loads from the Hugging Face hub when `models/` is missing.
- The claude.ai copy only updates from Atharva's laptop; GitHub Pages updates when `main` changes.
- Don't commit personal photos, and keep work names out of everything (see `CLAUDE.md`). When in doubt, ask.
