"""Music ducking under voice for AIbook Studio mixes.

Keeps the music bus below the voice bus while dialogue is active.
Independent from FastAPI so CLI tools and tests can call it directly.
"""
from __future__ import annotations

import math

import numpy as np

DEFAULT_SETTINGS = {
    "enabled": False,
    "amountDb": -12.0,
    "attackMs": 80.0,
    "releaseMs": 350.0,
    "thresholdDb": -35.0,
}


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def normalize_settings(raw: dict | None) -> dict:
    """Return a validated settings dict with defaults and safe ranges."""
    data = raw if isinstance(raw, dict) else {}
    defaults = DEFAULT_SETTINGS
    try:
        amount_db = float(data.get("amountDb", defaults["amountDb"]))
    except (TypeError, ValueError):
        amount_db = defaults["amountDb"]
    try:
        attack_ms = float(data.get("attackMs", defaults["attackMs"]))
    except (TypeError, ValueError):
        attack_ms = defaults["attackMs"]
    try:
        release_ms = float(data.get("releaseMs", defaults["releaseMs"]))
    except (TypeError, ValueError):
        release_ms = defaults["releaseMs"]
    try:
        threshold_db = float(data.get("thresholdDb", defaults["thresholdDb"]))
    except (TypeError, ValueError):
        threshold_db = defaults["thresholdDb"]
    enabled = data.get("enabled", defaults["enabled"])
    if isinstance(enabled, str):
        enabled = enabled.strip().lower() in ("1", "true", "yes", "on", "si", "sí")
    return {
        "enabled": bool(enabled),
        "amountDb": round(_clamp(amount_db, -36.0, 0.0), 2),
        "attackMs": round(_clamp(attack_ms, 5.0, 2000.0), 1),
        "releaseMs": round(_clamp(release_ms, 20.0, 5000.0), 1),
        "thresholdDb": round(_clamp(threshold_db, -70.0, -10.0), 1),
    }


def get_settings(project: dict | None) -> dict:
    """Read and normalize the ducking settings stored in a project."""
    return normalize_settings((project or {}).get("ducking"))


def _gain_curve(voice: np.ndarray, music_length: int, sr: int, settings: dict) -> tuple[np.ndarray, float, float]:
    """Build a linear gain curve for the music bus.

    Returns (curve, activeRatio, minGainDb).
    """
    amount_db = float(settings["amountDb"])
    if music_length <= 0:
        return np.ones(0, dtype=np.float32), 0.0, 0.0
    if amount_db >= 0.0 or len(voice) == 0:
        return np.ones(music_length, dtype=np.float32), 0.0, 0.0

    n = min(len(voice), music_length)
    signal = voice[:n]
    if not np.any(signal):
        return np.ones(music_length, dtype=np.float32), 0.0, 0.0

    hop = max(1, int(round(sr * 0.01)))
    window = max(hop, int(round(sr * 0.02)))
    positions = np.arange(0, n, hop)
    starts = np.clip(positions - window // 2, 0, n)
    ends = np.clip(positions + window // 2, 0, n)
    lengths = np.maximum(ends - starts, 1)
    energy = np.empty(len(positions), dtype=np.float64)
    for i in range(0, len(positions), 1024):
        sl = slice(i, i + 1024)
        left, right = starts[i], ends[sl][-1]
        cumulative = np.concatenate(([0.0], np.cumsum(np.square(signal[left:right], dtype=np.float64))))
        energy[sl] = (cumulative[ends[sl]-left] - cumulative[starts[sl]-left]) / lengths[sl]
    level_db = 10.0 * np.log10(np.maximum(energy, 1e-12))

    active = level_db > float(settings["thresholdDb"])
    if not np.any(active):
        return np.ones(music_length, dtype=np.float32), 0.0, 0.0

    hop_s = hop / sr
    attack_s = max(0.001, float(settings["attackMs"]) / 1000.0)
    release_s = max(0.001, float(settings["releaseMs"]) / 1000.0)
    attack_coef = math.exp(-hop_s / attack_s)
    release_coef = math.exp(-hop_s / release_s)

    envelope = np.empty(len(positions), dtype=np.float64)
    state = 0.0
    for index, is_active in enumerate(active):
        if is_active:
            state = attack_coef * state + (1.0 - attack_coef)
        else:
            state = release_coef * state
        envelope[index] = state

    gain = 10.0 ** (amount_db * envelope / 20.0)
    centers = np.minimum(positions + hop / 2.0, music_length - 1)
    curve = np.empty(music_length, dtype=np.float32)
    for i in range(0, music_length, 524288):
        end = min(i + 524288, music_length)
        curve[i:end] = np.interp(np.arange(i, end), centers, gain)
    min_gain_db = 20.0 * math.log10(max(float(np.min(curve)), 1e-6))
    return curve, round(float(np.mean(active)), 4), round(min_gain_db, 2)


def apply_ducking(
    voice: np.ndarray,
    music: np.ndarray,
    sr: int,
    settings: dict | None = None,
) -> tuple[np.ndarray, dict]:
    """Lower the music bus while voice is active. Returns (duckedMusic, report)."""
    config = normalize_settings(settings)
    music_array = np.asarray(music, dtype=np.float32)
    report = {
        "enabled": bool(config["enabled"]),
        "amountDb": config["amountDb"],
        "attackMs": config["attackMs"],
        "releaseMs": config["releaseMs"],
        "thresholdDb": config["thresholdDb"],
        "activeRatio": 0.0,
        "minMusicGainDb": 0.0,
    }
    if not config["enabled"] or len(music_array) == 0:
        return music_array.copy(), report
    curve, active_ratio, min_gain_db = _gain_curve(
        np.asarray(voice, dtype=np.float32), len(music_array), sr, config
    )
    report["activeRatio"] = active_ratio
    report["minMusicGainDb"] = min_gain_db
    return (music_array * curve).astype(np.float32), report
