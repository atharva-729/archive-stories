"""Rebuild the hand-checked sky masks for the sample archive (mask/pNN.png).

Used only for the sample Kodak photos: it lets the title sit *behind* the
lighthouse / plane / mast (iPhone lock-screen effect). User photos do NOT use
masks: their titles are overlaid on top (the automatic version missed too often).

Method: sky = bright low-saturation or blue pixels with low local gradient,
flood-filled from the top edge; then anything not connected to the bottom edge
(floating clouds) is turned into sky. Foreground = what stands on the ground.
Output: RGBA PNG, alpha = foreground.

Run from the repo root:
  python tools/make_sky_masks.py                                   # the Kodak sample (img/, mask/)
  python tools/make_sky_masks.py --img img/jaisalmer --mask mask/jaisalmer --photos 1 2 4
Detection runs at ~768 px wide (what the thresholds were tuned for); the mask is scaled back to full size.
Needs: opencv-python, numpy, pillow.
"""
import argparse, os

import cv2
import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--img", default="img")
ap.add_argument("--mask", default="mask")
ap.add_argument("--photos", type=int, nargs="*", default=[3, 6, 12, 20, 21, 22])  # Kodak: the ones that looked right by eye
a = ap.parse_args()
os.makedirs(a.mask, exist_ok=True)

for n in a.photos:
    full = cv2.imread(f"{a.img}/p{n:02d}.jpg")
    s = min(1.0, 768 / full.shape[1])
    im = cv2.resize(full, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else full
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    H, S, V = [hsv[..., i].astype(int) for i in range(3)]
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gm = cv2.GaussianBlur(np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 3)
    sky = ((((V > 150) & (S < 80)) | ((H >= 85) & (H <= 130) & (V > 100))) & (gm < 28)).astype(np.uint8)
    sky = cv2.morphologyEx(sky, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    _, lab = cv2.connectedComponents(sky)
    top = set(np.unique(lab[:6, :])) - {0}
    m = np.isin(lab, list(top)).astype(np.uint8)
    _, lab = cv2.connectedComponents((1 - m).astype(np.uint8), connectivity=4)
    keep = set(np.unique(lab[-3:, :])) - {0}
    fg = np.isin(lab, list(keep)).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur((fg * 255).astype(np.uint8), (0, 0), 1.0)
    if s < 1:
        alpha = cv2.resize(alpha, (full.shape[1], full.shape[0]), interpolation=cv2.INTER_LINEAR)
    rgba = Image.new("RGBA", (full.shape[1], full.shape[0]), (255, 255, 255, 0))
    rgba.putalpha(Image.fromarray(alpha))
    rgba.save(f"{a.mask}/p{n:02d}.png", optimize=True)
    print(f"p{n:02d}: sky fraction {1 - fg.mean():.2f}")
