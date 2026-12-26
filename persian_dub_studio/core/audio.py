"""Small pure-Python + numpy audio helpers (WAV I/O, resampling, trimming)."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Tuple

import numpy as np


def read_wav(path: str | Path) -> Tuple[np.ndarray, int]:
    """Read a PCM WAV file → (mono float32 samples in [-1, 1], sample_rate)."""
    with wave.open(str(path), "rb") as wf:
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {width}")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return np.ascontiguousarray(data, dtype=np.float32), rate


def write_wav(path: str | Path, samples: np.ndarray, sample_rate: int) -> str:
    """Write mono float32 samples as 16-bit PCM WAV."""
    data = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    pcm = (data * 32767.0).astype("<i2").tobytes()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm)
    return str(path)


def resample(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """High-quality-ish resampling (scipy polyphase when available, linear fallback)."""
    if src_rate == dst_rate or len(samples) == 0:
        return samples.astype(np.float32, copy=False)
    try:
        from scipy.signal import resample_poly
        from math import gcd

        g = gcd(int(src_rate), int(dst_rate))
        up, down = int(dst_rate // g), int(src_rate // g)
        return resample_poly(samples, up, down).astype(np.float32)
    except Exception:
        n_out = max(1, int(round(len(samples) * dst_rate / src_rate)))
        x_old = np.linspace(0.0, 1.0, len(samples), endpoint=False)
        x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
        return np.interp(x_new, x_old, samples).astype(np.float32)


def trim_silence(samples: np.ndarray, sample_rate: int, threshold: float = 0.012, pad_ms: int = 30) -> np.ndarray:
    """Trim leading/trailing silence while keeping a short natural pad."""
    if samples.size == 0:
        return samples
    amplitude = np.abs(samples)
    idx = np.where(amplitude > threshold)[0]
    if idx.size == 0:
        return samples[:0]
    pad = int(sample_rate * pad_ms / 1000)
    start = max(0, int(idx[0]) - pad)
    end = min(len(samples), int(idx[-1]) + pad + 1)
    return np.ascontiguousarray(samples[start:end], dtype=np.float32)

