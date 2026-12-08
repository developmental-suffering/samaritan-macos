from __future__ import annotations

import logging
import os
import sys
import threading
from pathlib import Path

import numpy as np
import onnxruntime as ort

log = logging.getLogger(__name__)
ort.set_default_logger_severity(3)

_CPU = "CPUExecutionProvider"
_GPU_LOCK = threading.Lock()
_KEEP_ALIVE: list = []

# Windows uses DirectML; Apple Silicon (and Intel Macs) use the CoreML
# execution provider shipped in the regular onnxruntime wheel.
_ACCELERATORS = (
    ("DmlExecutionProvider", "dml"),
    ("CoreMLExecutionProvider", "coreml"),
)


def _gpu_candidates() -> list[tuple[str, str]]:
    if os.environ.get("GOTHAM_FORCE_CPU") == "1":
        return []
    available = set(ort.get_available_providers())
    if sys.platform == "win32":
        order = ("DmlExecutionProvider", "CoreMLExecutionProvider")
    elif sys.platform == "darwin":
        order = ("CoreMLExecutionProvider", "DmlExecutionProvider")
    else:
        order = ("CUDAExecutionProvider", "DmlExecutionProvider", "CoreMLExecutionProvider")
    label = {p: a for p, a in _ACCELERATORS}
    label.setdefault("CUDAExecutionProvider", "cuda")
    return [(p, label[p]) for p in order if p in available]


class Session:
    def __init__(self, path: Path, prefer_gpu: bool = True):
        self.path = Path(path)
        self._lock = threading.Lock()
        self.provider = _CPU
        self.accelerator = "cpu"
        self.sess = None
        errors = []
        if prefer_gpu:
            for provider, accelerator in _gpu_candidates():
                try:
                    so = ort.SessionOptions()
                    so.log_severity_level = 3
                    so.enable_mem_pattern = False
                    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                    self.sess = ort.InferenceSession(str(self.path), so, providers=[provider, _CPU])
                    self.provider = self.sess.get_providers()[0]
                    if self.provider == provider:
                        self.accelerator = accelerator
                        break
                    self.sess = None
                except Exception as e:
                    errors.append(repr(e))
                    self.sess = None
        if self.sess is None:
            so = ort.SessionOptions()
            so.log_severity_level = 3
            so.intra_op_num_threads = 4
            self.sess = ort.InferenceSession(str(self.path), so, providers=[_CPU])
            self.provider = _CPU
            self.accelerator = "cpu"
            if errors:
                log.warning("GPU session failed for %s: %s", self.path.name, errors)
        self.input_name = self.sess.get_inputs()[0].name
        self.input_shape = self.sess.get_inputs()[0].shape
        self.output_names = [o.name for o in self.sess.get_outputs()]
        if self.on_gpu:
            self._lock = _GPU_LOCK
            _KEEP_ALIVE.append(self.sess)

    @property
    def on_gpu(self) -> bool:
        return self.provider != _CPU

    def run(self, x: np.ndarray) -> list[np.ndarray]:
        with self._lock:
            return self.sess.run(self.output_names, {self.input_name: x})


_cache: dict[tuple[str, bool], Session] = {}
_cache_lock = threading.Lock()


def shared_session(path: Path, prefer_gpu: bool = True) -> Session:
    key = (str(path), prefer_gpu)
    with _cache_lock:
        if key not in _cache:
            _cache[key] = Session(path, prefer_gpu)
        return _cache[key]


def run_batched(session, blob: np.ndarray, size: int = 8) -> np.ndarray:
    # Keep GPU batches at a fixed shape: CoreML otherwise recompiles its graph
    # every time the number of visible faces changes, which costs seconds per
    # frame. CPU is faster without the padding.
    pad = getattr(session, "accelerator", "cpu") != "cpu"
    out = []
    for i in range(0, len(blob), size):
        b = blob[i:i + size]
        n = len(b)
        if pad and n < size:
            b = np.concatenate([b, np.zeros((size - n,) + b.shape[1:], np.float32)])
        out.append(session.run(b)[0][:n])
    return np.concatenate(out).astype(np.float32)
