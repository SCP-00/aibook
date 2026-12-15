#!/usr/bin/env python3
"""Build the bundled demo project from the real Fiesta Tech Tokyo audio.

Run once from the repository root:
    python studio/build_demo.py

It reads the generated segments in ../audiolibro-prueba/salida and writes
studio/seed/demo.json plus studio/seed/audio/*.wav.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import wave
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GITHUB = ROOT.parent
SALIDA = GITHUB / "audiolibro-prueba" / "salida"
SCRIPT = ROOT / "examples" / "fiesta-tech-tokyo" / "fiesta-tech-tokyo.json"
SEED = HERE / "seed"
SEED_AUDIO = SEED / "audio"
SR = 44100

COLORS = {
    "narradora": "#94a3b8",
    "mateo": "#38bdf8",
    "hector": "#f59e0b",
    "anya": "#a78bfa",
    "val": "#f472b6",
    "evento": "#34d399",
}


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def peaks(data: np.ndarray, buckets: int = 420) -> list[float]:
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


def cache_key(character: dict, text: str, speed: float | None = None) -> str:
    value = speed if speed is not None else float(character.get("speed", 1.0))
    raw = f"{character['voz']}|{character['lang']}|{value}|{text}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def parse_times(path: Path) -> list[tuple[int, float, float]]:
    rows = []
    pattern = re.compile(r"^\|\s*(\d+)\s*\|\s*([\d.]+)s\s*\|\s*([\d.]+)s\s*\|")
    for line in path.read_text(encoding="utf-8").splitlines():
        match = pattern.match(line)
        if match:
            rows.append((int(match.group(1)), float(match.group(2)), float(match.group(3))))
    return rows


def main() -> None:
    script = json.loads(SCRIPT.read_text(encoding="utf-8"))
    times = parse_times(SALIDA / "guion_tiempos.md")
    if len(times) != len(script["lineas"]):
        raise SystemExit(f"Tiempos ({len(times)}) y líneas ({len(script['lineas'])}) no coinciden")
    SEED_AUDIO.mkdir(parents=True, exist_ok=True)
    for old in SEED_AUDIO.glob("*.wav"):
        old.unlink()

    characters = []
    character_ids = {}
    for index, (key, data) in enumerate(script["personajes"].items()):
        character_id = f"char_{key}"
        character_ids[key] = character_id
        characters.append({
            "id": character_id,
            "name": data["nombre"],
            "voice": data["voz"],
            "language": data["lang"],
            "attitude": "narracion" if key == "narradora" else "neutral",
            "speed": float(data.get("speed", 1.0)),
            "color": COLORS.get(key, "#38bdf8"),
            "notes": data.get("descripcion", ""),
        })

    clips = []
    for number, start, end in times:
        line = script["lineas"][number - 1]
        key = line["personaje"]
        data = script["personajes"][key]
        kind = line.get("tipo", "dialogo")
        speed = float(data.get("speed", 1.0)) * (0.9 if kind == "pensamiento" else 1.0)
        source = SALIDA / "segmentos" / f"{cache_key(data, line['texto'], speed)}.wav"
        audio_name = f"demo_line_{number:02d}.wav"
        duration = round(end - start, 2)
        peaks_data = []
        status = "idle"
        if source.exists():
            shutil.copy2(source, SEED_AUDIO / audio_name)
            samples = read_wav(source)
            duration = round(len(samples) / SR, 3)
            peaks_data = peaks(samples)
            status = "ready"
        clips.append({
            "id": f"clip_{number:02d}",
            "trackId": "track_voice",
            "type": {"narracion": "narration", "pensamiento": "thought"}.get(kind, "dialogue"),
            "characterId": character_ids[key],
            "text": line["texto"],
            "voice": data["voz"],
            "language": data["lang"],
            "attitude": {"narracion": "narracion", "pensamiento": "pensamiento"}.get(kind, "neutral"),
            "speed": round(speed, 3),
            "seed": 42,
            "start": start,
            "sourceDuration": duration,
            "trimStart": 0.0,
            "trimEnd": 0.0,
            "duration": duration,
            "volume": 0.72 if kind == "pensamiento" else 1.0,
            "fadeIn": 0.0,
            "fadeOut": 0.0,
            "audio": audio_name if source.exists() else None,
            "peaks": peaks_data,
            "status": status,
            "error": None,
        })

    total = max(clip["start"] + clip["duration"] for clip in clips)
    for index, entry in enumerate(script.get("fondo", []), 1):
        key = entry["personaje"]
        data = script["personajes"][key]
        source = SALIDA / "segmentos" / f"{cache_key(data, entry['texto'])}.wav"
        audio_name = f"demo_fondo_{index}.wav"
        duration = round(max(1.2, len(entry["texto"].split()) / 2.6), 2)
        peaks_data = []
        status = "idle"
        if source.exists():
            shutil.copy2(source, SEED_AUDIO / audio_name)
            samples = read_wav(source)
            duration = round(len(samples) / SR, 3)
            peaks_data = peaks(samples)
            status = "ready"
        clips.append({
            "id": f"clip_fondo_{index}",
            "trackId": "track_ambience",
            "type": "ambience",
            "characterId": character_ids[key],
            "text": entry["texto"],
            "voice": data["voz"],
            "language": data["lang"],
            "attitude": "neutral",
            "speed": float(data.get("speed", 1.0)),
            "seed": 42,
            "start": round(float(entry.get("posicion", 0.0)) * total, 2),
            "sourceDuration": duration,
            "trimStart": 0.0,
            "trimEnd": 0.0,
            "duration": duration,
            "volume": float(data.get("gain", 0.16)),
            "fadeIn": 0.2,
            "fadeOut": 0.4,
            "audio": audio_name if source.exists() else None,
            "peaks": peaks_data,
            "status": status,
            "error": None,
        })

    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    project = {
        "id": "demo-fiesta-tech",
        "title": "Fiesta Tech en Tokio — Demo",
        "description": "Historia corta estilo Wattpad con 4 personajes, pensamientos y anuncios en japonés. Audio real de ZONOS3-Mini.",
        "language": "es",
        "characters": characters,
        "tracks": [
            {"id": "track_voice", "name": "Diálogo", "kind": "voice", "volume": 1.0, "muted": False, "color": "#38bdf8"},
            {"id": "track_ambience", "name": "Fondo / Ambiente", "kind": "ambience", "volume": 0.8, "muted": False, "color": "#34d399"},
            {"id": "track_music", "name": "Música", "kind": "music", "volume": 0.5, "muted": False, "color": "#a78bfa"},
            {"id": "track_sfx", "name": "Efectos", "kind": "sfx", "volume": 1.0, "muted": False, "color": "#f59e0b"},
        ],
        "clips": clips,
        "createdAt": stamp,
        "updatedAt": stamp,
    }
    SEED.mkdir(parents=True, exist_ok=True)
    (SEED / "demo.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    ready = len([clip for clip in clips if clip["status"] == "ready"])
    print(f"OK -> {SEED / 'demo.json'} ({len(clips)} clips, {ready} con audio, {total:.1f} s)")


if __name__ == "__main__":
    main()
