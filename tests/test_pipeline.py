"""Pipeline helpers that are easy to break without noticing."""

import numpy as np

import export_site
import prepare_art


def test_mojibake_is_repaired():
    assert export_site.fix_text("Qui est ton papa! Ã\xa0 nouveau") == "Qui est ton papa! à nouveau"
    assert export_site.fix_text("Crazy Raven") == "Crazy Raven"


def test_palette_lock_keeps_shape_and_paper():
    img = np.zeros((4, 4, 3), dtype=np.uint8)
    img[:2] = 255                    # white paper
    img[2:, :, 0] = 200              # a red patch
    out = prepare_art.lock_palette(img)
    assert out.shape == img.shape and out.dtype == np.uint8
    assert tuple(out[0, 0]) == tuple(prepare_art.PAPER.astype(int))  # white maps to the site's paper


def test_spot_trim_removes_empty_paper():
    paper = np.broadcast_to(prepare_art.PAPER.astype(np.uint8), (100, 100, 3)).copy()
    paper[40:60, 40:60] = prepare_art.INK.astype(np.uint8)
    trimmed = prepare_art.trim_paper(paper)
    assert trimmed.shape[0] < 100 and trimmed.shape[1] < 100
