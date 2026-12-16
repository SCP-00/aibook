"""Offline mix rendering for AIbook Studio projects.

Kept independent from FastAPI so CLI tools and tests can call it directly.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

try:
    from . import audio_io, ducking as ducking_module, loudness as loudness_module
except ImportError:  # running as a script from studio/
    import audio_io
    import ducking as ducking_module
    import loudness as loudness_module


def render_mix(project: dict, audio_dir: Path, loudness_preset: str = "none") -> tuple[np.ndarray, dict]:
    """Mix all project clips with trims, volume, fades and track settings.

    Returns the mixed audio and a loudness report.
    Raises ValueError when the project has no audio.
    """
    audio_dir = Path(audio_dir)
    sr = audio_io.SR
    tracks = {track["id"]: track for track in project.get("tracks", [])}
    clips = [clip for clip in project.get("clips", []) if clip.get("audio")]
    if not clips:
        raise ValueError("No hay audio para mezclar. Genera o sube clips primero.")

    total = max(
        float(clip.get("start", 0)) + float(clip.get("duration", 0)) for clip in clips
    )
    mix = np.zeros(int(math.ceil(total * sr)) + sr, dtype=np.float32)
    duck_settings = ducking_module.get_settings(project)
    duck_enabled = bool(duck_settings["enabled"])
    voice_bus = np.zeros_like(mix) if duck_enabled else None
    music_bus = np.zeros_like(mix) if duck_enabled else None

    for clip in clips:
        track = tracks.get(clip.get("trackId"), {})
        if track.get("muted"):
            continue
        track_kind = track.get("kind")
        path = audio_dir / str(clip["audio"])
        if not path.exists():
            continue
        data, rate = audio_io.read_wav(path)
        data = audio_io.resample(data, rate)
        trim_start = int(round(float(clip.get("trimStart", 0)) * sr))
        trim_end = int(round(float(clip.get("trimEnd", 0)) * sr))
        piece = data[trim_start:len(data) - trim_end if trim_end else len(data)]
        if len(piece) == 0:
            continue
        volume = float(clip.get("volume", 1.0)) * float(track.get("volume", 1.0))
        fade_in = int(round(float(clip.get("fadeIn", 0)) * sr))
        fade_out = int(round(float(clip.get("fadeOut", 0)) * sr))
        if fade_in > 0:
            fade_in = min(fade_in, len(piece))
            piece = piece.copy()
            piece[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
        if fade_out > 0:
            fade_out = min(fade_out, len(piece))
            piece = piece.copy()
            piece[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
        offset = int(round(float(clip.get("start", 0)) * sr))
        end = min(offset + len(piece), len(mix))
        segment = piece[:end - offset] * volume
        if duck_enabled and track_kind == "music" and music_bus is not None:
            music_bus[offset:end] += segment
        elif duck_enabled and track_kind == "voice" and voice_bus is not None:
            voice_bus[offset:end] += segment
            mix[offset:end] += segment
        else:
            mix[offset:end] += segment

    if duck_enabled and music_bus is not None and voice_bus is not None:
        music_bus, duck_report = ducking_module.apply_ducking(voice_bus, music_bus, sr, duck_settings)
        mix += music_bus
    else:
        duck_report = ducking_module.normalize_settings(duck_settings)
        duck_report.update({"activeRatio": 0.0, "minMusicGainDb": 0.0})

    peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
    if peak > 0.99:
        mix *= 0.99 / peak

    preset = loudness_module.PRESETS.get(str(loudness_preset or "none").lower())
    if preset is None:
        raise ValueError(f"Preset de sonoridad desconocido: {loudness_preset}")
    gain_db = 0.0
    if preset.get("targetLufs") is not None:
        mix, info = loudness_module.normalize(
            mix, sr, float(preset["targetLufs"]), float(preset.get("peakDb", -1.0))
        )
        gain_db = float(info.get("gainDb", 0.0))

    report = {
        "loudnessPreset": preset["id"],
        "targetLufs": preset.get("targetLufs"),
        "lufs": loudness_module.integrated_loudness(mix, sr),
        "peakDb": loudness_module.peak_db(mix),
        "rmsDb": loudness_module.rms_db(mix),
        "gainDb": round(gain_db, 2),
        "ducking": duck_report,
    }
    return mix, report
