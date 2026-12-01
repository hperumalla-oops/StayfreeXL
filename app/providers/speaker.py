"""ONNX speaker verification (WeSpeaker ResNet34, CPU onnxruntime, numpy fbank). No PyTorch."""
from __future__ import annotations

import hashlib
import io
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np

from app.providers.base import SpeakerVerifier

SAMPLE_RATE = 16000


def decode_wav(data: bytes) -> tuple[np.ndarray, int]:
    """Decode a PCM WAV into mono float32 in [-1, 1]."""
    with wave.open(io.BytesIO(data), "rb") as w:
        n_ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width == 2:
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        x = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    elif width == 1:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width {width}")
    if n_ch > 1:
        x = x.reshape(-1, n_ch).mean(axis=1)
    return x, rate


def resample(x: np.ndarray, rate: int, target: int = SAMPLE_RATE) -> np.ndarray:
    if rate == target or len(x) == 0:
        return x
    n_out = int(round(len(x) * target / rate))
    return np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x).astype(np.float32)


def wav_duration_ms(data: bytes) -> int:
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            return int(w.getnframes() * 1000 / w.getframerate())
    except Exception:  # noqa: BLE001
        return 0


def _mel(f):
    return 1127.0 * np.log(1.0 + f / 700.0)


def _mel_banks(n_mels=80, n_fft=512, sr=SAMPLE_RATE, low=20.0, high=None) -> np.ndarray:
    high = high or sr / 2
    n_bins = n_fft // 2
    fft_freqs = np.arange(n_bins) * sr / n_fft
    mel_low, mel_high = _mel(low), _mel(high)
    delta = (mel_high - mel_low) / (n_mels + 1)
    banks = np.zeros((n_mels, n_bins + 1), dtype=np.float32)
    mel_f = _mel(fft_freqs)
    for m in range(n_mels):
        left, center, right = mel_low + m * delta, mel_low + (m + 1) * delta, mel_low + (m + 2) * delta
        up = (mel_f - left) / (center - left)
        down = (right - mel_f) / (right - center)
        banks[m, :n_bins] = np.maximum(0.0, np.minimum(up, down))
    return banks


_BANKS = _mel_banks()
_WIN = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(400) / 399)) ** 0.85


def fbank(x: np.ndarray) -> np.ndarray:
    """Kaldi-style 80-dim log-mel filterbank (25 ms / 10 ms, povey window, dither 0) + CMN."""
    x = x.astype(np.float64) * 32768.0
    if len(x) < 400:
        return np.zeros((0, 80), dtype=np.float32)
    n_frames = 1 + (len(x) - 400) // 160
    idx = np.arange(400)[None, :] + 160 * np.arange(n_frames)[:, None]
    frames = x[idx]
    frames = frames - frames.mean(axis=1, keepdims=True)
    pre = frames.copy()
    pre[:, 1:] = frames[:, 1:] - 0.97 * frames[:, :-1]
    pre[:, 0] = frames[:, 0] - 0.97 * frames[:, 0]
    spec = np.abs(np.fft.rfft(pre * _WIN, n=512)) ** 2
    feats = np.log(np.maximum(spec @ _BANKS.T, np.finfo(np.float32).eps))
    feats = feats - feats.mean(axis=0, keepdims=True)
    return feats.astype(np.float32)


class OnnxSpeakerVerifier(SpeakerVerifier):
    name = "onnx"
    real = True

    def __init__(self, model_path: Path, url: str = "", sha256: str = ""):
        self.model_path = model_path
        self.model_name = model_path.name
        self.url, self.sha256 = url, sha256.lower()
        self._session = None
        self._lock = threading.Lock()

    def _local_model(self) -> Path:
        """The bundled file, or a copy downloaded once into /tmp and checked against its SHA-256."""
        if self.model_path.exists():
            return self.model_path
        if not self.url:
            raise FileNotFoundError(f"Speaker model not found at {self.model_path} and SPEAKER_MODEL_URL is empty")
        cached = Path(tempfile.gettempdir()) / "stayfree-models" / self.model_path.name
        if not cached.exists():
            import httpx

            data = httpx.get(self.url, timeout=60, follow_redirects=True).raise_for_status().content
            digest = hashlib.sha256(data).hexdigest()
            if self.sha256 and digest != self.sha256:
                raise ValueError(f"Speaker model download failed its checksum (got {digest[:12]}...)")
            cached.parent.mkdir(parents=True, exist_ok=True)
            part = cached.with_suffix(".part")
            part.write_bytes(data)
            part.replace(cached)
        return cached

    @property
    def loaded(self) -> bool:
        return self._session is not None

    def _sess(self):
        if self._session is None:
            with self._lock:
                if self._session is None:
                    import onnxruntime as ort

                    opts = ort.SessionOptions()
                    opts.intra_op_num_threads = 2
                    self._session = ort.InferenceSession(str(self._local_model()), opts, providers=["CPUExecutionProvider"])
        return self._session

    def embed_samples(self, x: np.ndarray) -> list[float] | None:
        feats = fbank(x)
        if feats.shape[0] < 50:  # < ~0.5 s of audio
            return None
        sess = self._sess()
        inp = sess.get_inputs()[0].name
        out = sess.run(None, {inp: feats[None, :, :]})[0][0]
        norm = float(np.linalg.norm(out)) or 1.0
        return (out / norm).astype(np.float32).tolist()

    def embed(self, wav: bytes) -> list[float] | None:
        x, rate = decode_wav(wav)
        return self.embed_samples(resample(x, rate))


def average_embeddings(embs: list[list[float]]) -> list[float]:
    arr = np.asarray(embs, dtype=np.float32)
    mean = arr.mean(axis=0)
    return (mean / (np.linalg.norm(mean) or 1.0)).tolist()
