"""Lock an illustration to the site's palette and save it for the website.

AI image tools drift: yellowed paper, grass-green ink, extra colors. This maps every
pixel onto the house palette so all issues match:
  - darkness becomes a blend from forest-green ink (#1F3D2B) to the page's paper (#FBF8F1)
  - clearly red areas (pennants, pylons, stripes) keep a brick-red tone (#9E1B1B)
Everything else (yellow, olive, blue) is folded into the green-to-paper scale.
Spot illustrations (names starting with "spot") are also trimmed to the drawing.

Originals stay private in data/raw/art/<issue>/; the result goes to
site/src/assets/newsletters/<issue>/<name>.webp.

Usage:  python pipeline/prepare_art.py <issue> <original image> <name>
   e.g. python pipeline/prepare_art.py 2026-week-13 data/raw/art/2026-week-13/hero-original.png hero
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

from config import ROOT

INK = np.array([0x1F, 0x3D, 0x2B], float)
PAPER = np.array([0xFB, 0xF8, 0xF1], float)
RED_DARK = np.array([0x5E, 0x10, 0x10], float)
RED = np.array([0x9E, 0x1B, 0x1B], float)
RED_LIGHT = np.array([0xD9, 0x9A, 0x8C], float)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def lock_palette(rgb: np.ndarray) -> np.ndarray:
    img = rgb.astype(float) / 255
    lum = img @ np.array([0.2126, 0.7152, 0.0722])
    # Stretch so the darkest ink is full ink and the paper is exactly the page color
    lo, hi = np.percentile(lum, [1, 90])  # paper fills well over 10% of any illustration
    t = np.clip((lum - lo) / max(hi - lo, 1e-6), 0, 1)[..., None]
    out = INK + (PAPER - INK) * t

    # Red: hue near red, clearly saturated, not too dark
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    mx, mn = img.max(-1), img.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    reddish = (r >= mx - 1e-6) & (r - np.maximum(g, b) > 0.12)
    w = (reddish * smoothstep(0.30, 0.55, sat) * smoothstep(0.15, 0.30, mx))[..., None]
    red_shade = np.where(t < 0.5, RED_DARK + (RED - RED_DARK) * (t / 0.5), RED + (RED_LIGHT - RED) * ((t - 0.5) / 0.5))
    out = out * (1 - w) + red_shade * w
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def trim_paper(arr: np.ndarray, pad: float = 0.04) -> np.ndarray:
    """Crop empty paper around the drawing (spots only), keeping a small margin."""
    ink = np.abs(arr.astype(int) - PAPER.astype(int)).sum(-1) > 24
    rows, cols = np.where(ink.any(1))[0], np.where(ink.any(0))[0]
    if not len(rows):
        return arr
    p = int(max(arr.shape[:2]) * pad)
    r0, r1 = max(rows[0] - p, 0), min(rows[-1] + p + 1, arr.shape[0])
    c0, c1 = max(cols[0] - p, 0), min(cols[-1] + p + 1, arr.shape[1])
    return arr[r0:r1, c0:c1]


def main(issue: str, src: str, name: str):
    im = Image.open(src).convert("RGB")
    arr = lock_palette(np.asarray(im))
    if name.startswith("spot"):
        arr = trim_paper(arr)
    out = Image.fromarray(arr)
    dest = ROOT / "site" / "src" / "assets" / "newsletters" / issue / f"{name}.webp"
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.save(dest, quality=92, method=6)  # high-quality WebP keeps the repo small
    print(f"{dest.relative_to(ROOT)}  ({out.width}x{out.height})")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
