# Plan: the browser's own AI model for ✨

**Use the AI model built into the browser to write stories here, with no API key and nothing leaving the laptop.** Work on it on its own branch (`browser-ai`); the probe page goes in `tools/`.

Today, archive-stories works with no AI at all (the scan and the automatic plans). The ✨ parts (write the story, pick the order and crops, write the tune) need either claude.ai or your own model API key. Chrome and Edge now ship small language models that a web page can call directly: Chrome has Gemini Nano through the Prompt API (`LanguageModel`), and Edge has a Phi model behind flags. If archive-stories can use them, ✨ works for anyone on a recent browser, and the photos still never leave the machine.

The suggestion from a demo: even if this works only on modern browsers with certain flags turned on, if it runs on our laptops, we can demo it to people.

This is a probe first (`tools/browser-ai-probe.html`), then a small change to `index.html`.

## Phases

### Phase 0: what does this laptop actually have?
These APIs change often, so check the current docs first:
- Chrome: https://developer.chrome.com/docs/ai/prompt-api (the Prompt API; image and audio inputs through `expectedInputs`; also the Summarizer, Writer, Rewriter and Proofreader APIs).
- Edge: search "Edge Prompt API" for the current flags (`edge://flags`) and model.

Build `tools/browser-ai-probe.html`, one page that for each API shows: present or not, `availability()`, download progress, one test prompt with tokens per second, and whether image input is accepted. Note anything the work laptop blocks (flags locked by policy, model download blocked by the network).

**Checkpoint:** a table in this README: browser × API × works / needs flag / blocked, with the model download size and speed.

### Phase 1: a story plan from text only
Give the model what the archive-stories scan already knows about each photo: date and time, gaps between moments, CLIP scene tags, "worth showing" scores, and the credits for samples. Ask for a story plan in the archive-stories JSON format. Use `responseConstraint` (a JSON Schema) so the output always parses. Small models need short prompts: cut archive-stories' `PROMPT()` down hard.

**Checkpoint:** 10 runs on the Kodak sample: how many plans are valid, how long each takes, and do the picks and order make sense?

### Phase 2: with images
If image input works, add small thumbnails (as archive-stories already does for Claude) and ask for captions and order. Compare with Claude's plan for the same photos.

**Checkpoint:** side-by-side contact sheets: built-in model vs Claude vs the no-AI plan. Is the built-in one clearly better than no AI?

### Phase 3: the tune
Ask for a reel tune in the format `reel/music.js` takes (key, scale, motif, answer). Constrain it with JSON Schema; validate it, and fall back to a library tune if it fails.

**Checkpoint:** five tunes that play and don't sound broken.

### Phase 4: put it into the page
A small change: `askModel()` gets a third route, "this browser's built-in model". Feature-detect it, show it only when available, and keep the no-AI plan as the fallback.

**Checkpoint:** on a laptop with the flag on, ✨ works with no key; on one without, nothing changes.

## Do
- Feature-detect everything; never assume the API exists.
- Keep prompts tiny and outputs constrained by schema.
- Record what works where, with dates: this changes every few months.

## Don't
- Don't make the main flow depend on flags; ordinary visitors must still get a story.
- No model API addresses or keys in the repo.
- No generated images. The model only picks, orders and writes.
