"""WAV reading, writing and analysis helpers shared by Studio modules."""
from __future__ import annotations

import io
import wave
from pathlib import Path

import numpy as np

SR = 44100


def read_wav_bytes(raw: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(raw), "rb") as wf:
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    if width == 2:
        data = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 1:
        data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 4:
        data = np.frombuffer(frames, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Formato WAV no soportado ({width * 8} bits)")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    return read_wav_bytes(Path(path).read_bytes())


def resample(data: np.ndarray, rate: int, target: int = SR) -> np.ndarray:
    if rate == target or len(data) == 0:
        return data
    new_len = max(1, int(round(len(data) * target / rate)))
    old_pos = np.linspace(0.0, 1.0, num=len(data), endpoint=False)
    new_pos = np.linspace(0.0, 1.0, num=new_len, endpoint=False)
    return np.interp(new_pos, old_pos, data).astype(np.float32)


def write_wav(path: Path, data: np.ndarray, rate: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.setnframes(len(data))
        for start in range(0, len(data), 524288):
            pcm = (np.clip(data[start:start+524288], -1.0, 1.0) * 32767.0).astype("<i2")
            wf.writeframesraw(pcm.tobytes())


def peaks_of(data: np.ndarray, buckets: int = 420) -> list[float]:
    if len(data) == 0:
        return []
    buckets = max(20, min(buckets, len(data)))
    edges = np.linspace(0, len(data), buckets + 1, dtype=int)
    values = []
    for start, end in zip(edges[:-1], edges[1:]):
        chunk = data[start:end]
        values.append(float(np.max(np.abs(chunk))) if len(chunk) else 0.0)
    top = max(values) or 1.0
    return [round(value / top, 3) for value in values]
