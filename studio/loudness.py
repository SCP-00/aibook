"""Loudness measurement and normalization for AIbook Studio.

Uses the ITU-R BS.1770 K-weighting curve and gated integrated loudness.
Only numpy is required: the K-weighting filters are applied in the frequency
domain, which is fast for full-file offline analysis.
"""
from __future__ import annotations

import math

import numpy as np

PRESETS = {
    "none": {
        "id": "none",
        "label": "Sin normalizar",
        "targetLufs": None,
        "peakDb": None,
    },
    "podcast-stereo": {
        "id": "podcast-stereo",
        "label": "Podcast (-16 LUFS)",
        "targetLufs": -16.0,
        "peakDb": -1.0,
    },
    "podcast-mono": {
        "id": "podcast-mono",
        "label": "Podcast mono (-19 LUFS)",
        "targetLufs": -19.0,
        "peakDb": -1.0,
    },
    "audiobook-acx": {
        "id": "audiobook-acx",
        "label": "Audiolibro ACX (-20 LUFS, pico -3 dB)",
        "targetLufs": -20.0,
        "peakDb": -3.0,
    },
}


def _k_weight_coeffs(sr: int) -> list[tuple[float, float, float, float, float]]:
    """Return the two BS.1770 biquads (b0, b1, b2, a1, a2) for a sample rate."""
    # Stage 1: high shelf
    gain = 3.999843853973347
    q1 = 0.7071752369554196
    f1 = 1681.974450955533
    k = math.tan(math.pi * f1 / sr)
    vh = 10.0 ** (gain / 20.0)
    vb = vh ** 0.4996667741545416
    a0 = 1.0 + k / q1 + k * k
    shelf = (
        (vh + vb * k / q1 + k * k) / a0,
        2.0 * (k * k - vh) / a0,
        (vh - vb * k / q1 + k * k) / a0,
        2.0 * (k * k - 1.0) / a0,
        (1.0 - k / q1 + k * k) / a0,
    )
    # Stage 2: high pass
    q2 = 0.5003270373238773
    f2 = 38.13547087602444
    k = math.tan(math.pi * f2 / sr)
    a0 = 1.0 + k / q2 + k * k
    highpass = (
        1.0 / a0,
        -2.0 / a0,
        1.0 / a0,
        2.0 * (k * k - 1.0) / a0,
        (1.0 - k / q2 + k * k) / a0,
    )
    return [shelf, highpass]


def k_weight(data: np.ndarray, sr: int) -> np.ndarray:
    """Apply BS.1770 K-weighting in the frequency domain."""
    x = np.asarray(data, dtype=np.float64)
    n = len(x)
    if n == 0:
        return x.astype(np.float32)
    fft_len = 1 << (n + sr).bit_length()
    spectrum = np.fft.rfft(x, fft_len)
    freqs = np.fft.rfftfreq(fft_len, d=1.0 / sr)
    z1 = np.exp(-2j * np.pi * freqs / sr)
    z2 = z1 * z1
    response = np.ones(len(freqs), dtype=np.complex128)
    for b0, b1, b2, a1, a2 in _k_weight_coeffs(sr):
        response *= (b0 + b1 * z1 + b2 * z2) / (1.0 + a1 * z1 + a2 * z2)
    filtered = np.fft.irfft(spectrum * response, fft_len)[:n]
    return filtered.astype(np.float32)


def integrated_loudness(data: np.ndarray, sr: int) -> float:
    """Return gated integrated loudness in LUFS for mono audio."""
    x = np.asarray(data, dtype=np.float32)
    if len(x) == 0:
        return -70.0
    block = max(1, int(round(0.4 * sr)))
    step = max(1, int(round(0.1 * sr)))
    if len(x) < block:
        ms = float(np.mean(k_weight(x, sr).astype(np.float64) ** 2))
        return round(-0.691 + 10.0 * math.log10(max(ms, 1e-12)), 2)
    # Keep the FFT bounded. Preserve a second of filter history and include
    # the full tail of every overlapping 400 ms window across chunk edges.
    count = (len(x) - block) // step + 1
    ms = np.empty(count, dtype=np.float64)
    for i in range(0, count, 120):
        size = min(120, count - i)
        left = max(0, i * step - sr)
        right = (i + size - 1) * step + block
        filtered = k_weight(x[left:right], sr).astype(np.float64)
        cumulative = np.concatenate(([0.0], np.cumsum(filtered ** 2)))
        starts = (np.arange(size) + i) * step - left
        ms[i:i+size] = (cumulative[starts + block] - cumulative[starts]) / block
    loudness = -0.691 + 10.0 * np.log10(np.maximum(ms, 1e-12))
    mask = loudness > -70.0
    if not np.any(mask):
        return -70.0
    absolute = -0.691 + 10.0 * math.log10(float(np.mean(ms[mask])))
    relative_threshold = absolute - 10.0
    mask2 = mask & (loudness > relative_threshold)
    if not np.any(mask2):
        return round(absolute, 2)
    return round(-0.691 + 10.0 * math.log10(float(np.mean(ms[mask2]))), 2)


def peak_db(data: np.ndarray) -> float:
    peak = float(max(np.max(data), -np.min(data))) if len(data) else 0.0
    return round(20.0 * math.log10(peak), 2) if peak > 0 else -120.0


def rms_db(data: np.ndarray) -> float:
    energy = sum(float(np.sum(np.square(data[i:i+524288], dtype=np.float64)))
                 for i in range(0, len(data), 524288))
    rms = math.sqrt(energy / len(data)) if len(data) else 0.0
    return round(20.0 * math.log10(rms), 2) if rms > 0 else -120.0


def normalize(data: np.ndarray, sr: int, target_lufs: float,
              peak_limit_db: float = -1.0) -> tuple[np.ndarray, dict]:
    """Scale audio to a target LUFS with a sample-peak safety limit."""
    x = np.asarray(data, dtype=np.float32)
    current = integrated_loudness(x, sr)
    if not math.isfinite(current) or len(x) == 0:
        return x, {"gainDb": 0.0}
    gain_db = target_lufs - current
    out = x * np.float32(10.0 ** (gain_db / 20.0))
    peak = float(max(np.max(out), -np.min(out))) if len(out) else 0.0
    limit = 10.0 ** (peak_limit_db / 20.0)
    if peak > limit and peak > 0:
        out *= np.float32(limit / peak)
        gain_db -= 20.0 * math.log10(peak / limit)
    return out.astype(np.float32, copy=False), {"gainDb": round(gain_db, 2)}
