"""ACX preflight checks for AIbook Studio exports.

Independent module: accepts a mono audio array and metadata, and returns a
report with metrics and pass/fail checks. Can also run from the command line:

    python studio/preflight.py export.wav
"""
from __future__ import annotations

import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

try:
    from . import audio_io, loudness as loudness_module
except ImportError:  # running as a script from studio/
    import audio_io
    import loudness as loudness_module

ACX_LIMITS = {
    "sampleRate": 44100,
    "bitDepth": 16,
    "rmsMin": -23.0,
    "rmsMax": -18.0,
    "peakMax": -3.0,
    "noiseFloorMax": -60.0,
    "maxDuration": 7200.0,
    "roomToneMin": 1.0,
    "roomToneMax": 5.0,
    "roomToneThresholdDb": -50.0,
}


def _block_rms_db(data: np.ndarray, sr: int, block_seconds: float = 0.1) -> np.ndarray:
    block = max(1, int(round(block_seconds * sr)))
    count = len(data) // block
    if count == 0:
        return np.array([], dtype=np.float64)
    trimmed = np.asarray(data[: count * block], dtype=np.float64).reshape(count, block)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1))
    with np.errstate(divide="ignore"):
        values = 20.0 * np.log10(np.maximum(rms, 1e-6))
    return np.maximum(values, -120.0)


def _quiet_edges(blocks: np.ndarray, block_seconds: float, threshold: float) -> tuple[float, float]:
    quiet = blocks < threshold
    start = 0
    while start < len(quiet) and quiet[start]:
        start += 1
    end = 0
    while end < len(quiet) and quiet[len(quiet) - 1 - end]:
        end += 1
    return round(start * block_seconds, 2), round(end * block_seconds, 2)


def _check(check_id: str, label: str, value, target: str, status: str, detail: str = "") -> dict:
    return {
        "id": check_id,
        "label": label,
        "value": value,
        "target": target,
        "status": status,
        "detail": detail,
    }


def check_acx(data: np.ndarray, sr: int = 44100, bit_depth: int | None = 16,
              channels: int | None = 1) -> dict:
    """Review mono audio against ACX requirements and return a report."""
    limits = ACX_LIMITS
    audio = np.asarray(data, dtype=np.float32)
    duration = round(len(audio) / sr, 2) if sr else 0.0
    rms = loudness_module.rms_db(audio)
    peak = loudness_module.peak_db(audio)
    lufs = loudness_module.integrated_loudness(audio, sr) if sr else -70.0
    blocks = _block_rms_db(audio, sr) if sr else np.array([], dtype=np.float64)
    noise_floor = round(float(np.min(blocks)), 2) if len(blocks) else -120.0
    room_start, room_end = _quiet_edges(blocks, 0.1, limits["roomToneThresholdDb"])

    checks: list[dict] = []

    checks.append(_check(
        "sampleRate", "Frecuencia de muestreo", sr,
        f"{limits['sampleRate']} Hz",
        "pass" if sr == limits["sampleRate"] else "fail",
    ))

    if bit_depth is None:
        checks.append(_check("bitDepth", "Profundidad de bits", None, "16 bits", "warn",
                             "Sin dato de profundidad"))
    else:
        checks.append(_check(
            "bitDepth", "Profundidad de bits", bit_depth, "16 bits",
            "pass" if bit_depth == limits["bitDepth"] else "fail",
        ))

    if channels is None:
        checks.append(_check("channels", "Canales", None, "mono o estéreo", "warn", "Sin dato de canales"))
    else:
        checks.append(_check(
            "channels", "Canales", channels, "mono o estéreo",
            "pass" if channels in (1, 2) else "fail",
        ))

    checks.append(_check(
        "duration", "Duración", duration, f"<= {int(limits['maxDuration'])} s",
        "pass" if 0 < duration <= limits["maxDuration"] else "fail",
    ))

    checks.append(_check(
        "rms", "RMS de programa", rms,
        f"{limits['rmsMin']} a {limits['rmsMax']} dB",
        "pass" if limits["rmsMin"] <= rms <= limits["rmsMax"] else "fail",
    ))

    checks.append(_check(
        "peak", "Pico", peak, f"<= {limits['peakMax']} dB",
        "pass" if peak <= limits["peakMax"] else "fail",
    ))

    checks.append(_check(
        "noiseFloor", "Piso de ruido", noise_floor, f"<= {limits['noiseFloorMax']} dB",
        "pass" if noise_floor <= limits["noiseFloorMax"] else "fail",
    ))

    start_ok = limits["roomToneMin"] <= room_start <= limits["roomToneMax"]
    checks.append(_check(
        "roomToneStart", "Tono de sala al inicio", room_start,
        f"{limits['roomToneMin']} a {limits['roomToneMax']} s",
        "pass" if start_ok else "fail",
    ))

    end_ok = limits["roomToneMin"] <= room_end <= limits["roomToneMax"]
    checks.append(_check(
        "roomToneEnd", "Tono de sala al final", room_end,
        f"{limits['roomToneMin']} a {limits['roomToneMax']} s",
        "pass" if end_ok else "fail",
    ))

    failed = [check["id"] for check in checks if check["status"] == "fail"]
    return {
        "standard": "ACX",
        "passed": len(failed) == 0,
        "failed": failed,
        "checks": checks,
        "metrics": {
            "duration": duration,
            "rmsDb": rms,
            "peakDb": peak,
            "lufs": lufs,
            "noiseFloorDb": noise_floor,
            "roomToneStart": room_start,
            "roomToneEnd": room_end,
            "sampleRate": sr,
            "bitDepth": bit_depth,
            "channels": channels,
        },
    }


def preflight_file(path: Path | str) -> dict:
    """Run the ACX preflight on a WAV file."""
    target = Path(path)
    with wave.open(str(target), "rb") as wf:
        channels = wf.getnchannels()
        bit_depth = wf.getsampwidth() * 8
        sr = wf.getframerate()
    data, _ = audio_io.read_wav(target)
    return check_acx(data, sr, bit_depth, channels)


def main() -> None:
    parser = argparse.ArgumentParser(description="Preflight ACX para un WAV")
    parser.add_argument("file")
    args = parser.parse_args()
    report = preflight_file(args.file)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
