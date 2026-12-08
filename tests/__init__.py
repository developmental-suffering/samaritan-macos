from __future__ import annotations

import numpy as np

_WARMED = False


def warm_models():
    """Compile/warm the shared detector and embedder once per test process.

    The app's boot sequence does this before opening feeds. Tests that create a
    Feed directly need the same warm start, otherwise CoreML's first-run graph
    compilation can consume most of a short test video.
    """
    global _WARMED
    if _WARMED:
        return
    _WARMED = True
    from gotham.inference.models import make_detector, make_embedder

    make_detector().detect(np.zeros((480, 640, 3), np.uint8))
    make_embedder().embed(np.zeros((112, 112, 3), np.uint8),
                          np.array([[38, 52], [74, 52], [56, 72], [42, 92], [70, 92]], np.float32))
