from __future__ import annotations

import io
import wave

import numpy as np
import pytest

from app.config import ROOT_DIR
from app.providers.speaker import OnnxSpeakerVerifier, decode_wav, fbank, resample

MODEL = ROOT_DIR / "models" / "speaker.onnx"


def _wav(x: np.ndarray, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def _voice(f0: float, seconds: float = 3.0, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * 16000)) / 16000
    x = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 12))
    x *= 0.5 + 0.5 * np.sin(2 * np.pi * 3 * t) ** 2
    return (0.2 * x / np.abs(x).max() + 0.005 * rng.standard_normal(len(t))).astype(np.float32)


def test_fbank_shape():
    feats = fbank(_voice(120, 1.0))
    assert feats.shape == (98, 80)
    assert abs(float(feats.mean())) < 1e-3  # CMN


def test_decode_and_resample():
    x, rate = decode_wav(_wav(_voice(150, 1.0), 16000))
    assert rate == 16000 and len(x) == 16000
    assert len(resample(x, 48000, 16000)) == 5333


@pytest.mark.skipif(not MODEL.exists(), reason="speaker model not present")
def test_embedding_similarity():
    v = OnnxSpeakerVerifier(MODEL)
    a1 = v.embed(_wav(_voice(110, seed=1)))
    a2 = v.embed(_wav(_voice(110, seed=2)))
    b = v.embed(_wav(_voice(240, seed=3)))
    assert len(a1) == 256
    assert v.similarity(a1, a2) > v.similarity(a1, b)
    assert v.embed(_wav(_voice(110, 0.2))) is None  # too short
