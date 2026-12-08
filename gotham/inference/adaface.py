from __future__ import annotations

import sys

from ..config import MODELS

MODEL = MODELS / "adaface_ir101_webface12m.onnx"
MODEL_FP16 = MODELS / "adaface_ir101_webface12m_fp16.onnx"
NAME = "adaface_ir101_webface12m"


def available() -> bool:
    return MODEL_FP16.exists() or MODEL.exists()


def model_path(prefer_fp16: bool | None = None):
    # DirectML executes FP16 quickly; CoreML (macOS) is dramatically faster on
    # the FP32 graph, so keep FP16 as the Windows default only.
    if prefer_fp16 is None:
        prefer_fp16 = sys.platform == "win32"
    return MODEL_FP16 if prefer_fp16 and MODEL_FP16.exists() else MODEL
