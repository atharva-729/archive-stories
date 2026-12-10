# License notes

**Code** (everything except `img/` and `mask/jaisalmer/`): MIT License.

Copyright (c) 2026 Atharva

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

**Kodak sample photos** (`img/p01.jpg` … `img/p24.jpg`): the Kodak PhotoCD test images (the "Kodak Lossless True Color Image Suite"), released by Eastman Kodak for unrestricted use.

**Sky masks** (`mask/*.png`): derived from those photos by `tools/make_sky_masks.py`; same terms as the code.

**Vendored libraries** (`vendor/transformers/`): transformers.js (Apache-2.0, Hugging Face) and onnxruntime-web (MIT, Microsoft). Licence files and versions are in that folder.

**AI model** (not in the repo; loaded from `models/` locally or the Hugging Face hub): CLIP ViT-B/32 by OpenAI (MIT), ONNX conversion `Xenova/clip-vit-base-patch32`.

**Aesthetic head** (`ml/aesthetic-head.json`): the LAION aesthetic predictor v1 linear layer for CLIP ViT-B/32 (`sa_0_4_vit_b_32_linear`, LAION-AI/aesthetic-predictor, MIT), read from the Hugging Face port `shunk031/aesthetics-predictor-v1-vit-base-patch32`.

**Prompt embeddings** (`ml/clip-text.json`): generated from `ml/prompts.json` with `tools/build-clip-text.html`.

**Jaisalmer sample photos** (`img/jaisalmer/`): 24 photos from Wikimedia Commons by their individual photographers, each under CC BY or CC BY-SA (2.0–4.0). Author, licence and source page for every photo are in `img/jaisalmer/credits.json` and shown in the app ("Photo credits", and under each original). They were downscaled (and four were fetched taller) by `tools/fetch_commons_sample.py`; no other changes. Story slides made from the CC BY-SA photos are adaptations and are shared under CC BY-SA too. The sky masks in `mask/jaisalmer/` are derived from those photos and share their licences.

**Cricket archive sample** (`img/virat/`): 20 photos from Wikimedia Commons by their individual photographers, each under CC BY or CC BY-SA (2.0–4.0); author, licence, source page and year for each are in `img/virat/credits.json` and shown in the app. Fetched (downscaled only) by `tools/fetch_commons_sample.py` from `tools/virat_picks.json`. The page is a demo of archive storytelling, not affiliated with the player, any team or any broadcaster. Story slides made from the CC BY-SA photos are shared under CC BY-SA too.
