#!/usr/bin/env python3
"""AIbook Studio API.

A small local API for the timeline editor:
- projects (JSON on disk)
- dialogue lines with voice, language, attitude and timing
- ZONOS3-Mini generation through the local llama.cpp server
- WAV upload, waveform peaks and final mix render

Run:
    python studio/server.py
or:
    uvicorn studio.server:app --port 8787
"""
from __future__ import annotations

from contextvars import ContextVar

if __package__:
    from .worklist import WorkList
else:
    from worklist import WorkList
import asyncio
import base64
import io
import json
import math
import os
import re
import shutil
import subprocess
import time
import tempfile
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
import numpy as np
from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

try:
    from . import (
        audio_io,
        chapters as chapters_module,
        compliance as compliance_module,
        ducking as ducking_module,
        history as project_history_module,
        importers as importers_module,
        loudness as loudness_module,
        preflight as preflight_module,
        pronunciation as pronunciation_module,
        qa as qa_module,
        render as render_module,
        rerender as rerender_module,
        takes as takes_module,
    )
except ImportError:  # running as a script from studio/
    import audio_io
    import chapters as chapters_module
    import compliance as compliance_module
    import ducking as ducking_module
    import history as project_history_module
    import importers as importers_module
    import loudness as loudness_module
    import preflight as preflight_module
    import pronunciation as pronunciation_module
    import qa as qa_module
    import render as render_module
    import rerender as rerender_module
    import takes as takes_module

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("STUDIO_DATA_DIR", BASE_DIR / "data"))
AUDIO_DIR = DATA_DIR / "audio"
EXPORT_DIR = DATA_DIR / "exports"
PROJECT_DIR = DATA_DIR / "projects"
HISTORY_DIR = DATA_DIR / "history"
TAKES_DIR = DATA_DIR / "takes"
REF_DIR = DATA_DIR / "refs"
SEED_DIR = BASE_DIR / "seed"

for folder in (AUDIO_DIR, EXPORT_DIR, PROJECT_DIR, HISTORY_DIR, TAKES_DIR, REF_DIR):
    folder.mkdir(parents=True, exist_ok=True)

project_history = project_history_module.ProjectHistory(HISTORY_DIR)
take_store = takes_module.TakeStore(TAKES_DIR)

SR = audio_io.SR
read_wav_bytes = audio_io.read_wav_bytes
read_wav = audio_io.read_wav
resample = audio_io.resample
write_wav = audio_io.write_wav
peaks_of = audio_io.peaks_of

ZONOS_URL = os.getenv("ZONOS_URL", "http://127.0.0.1:9931").rstrip("/")
MAX_TEXT = 4000

ATTITUDES = [
    {"id": "preocupacion", "label": "Preocupación", "speed": 0.92, "volume": 1.0},
    {"id": "curiosidad", "label": "Curiosidad", "speed": 1.06, "volume": 1.0},
    {"id": "neutral", "label": "Neutral", "speed": 1.0, "volume": 1.0},
    {"id": "narracion", "label": "Narración", "speed": 1.0, "volume": 1.0},
    {"id": "alegre", "label": "Alegre", "speed": 1.05, "volume": 1.0},
    {"id": "emocionado", "label": "Emocionado", "speed": 1.08, "volume": 1.0},
    {"id": "serio", "label": "Serio", "speed": 0.96, "volume": 1.0},
    {"id": "triste", "label": "Triste", "speed": 0.92, "volume": 0.9},
    {"id": "suspenso", "label": "Suspenso", "speed": 0.94, "volume": 0.95},
    {"id": "miedo", "label": "Miedo", "speed": 1.06, "volume": 0.95},
    {"id": "enojado", "label": "Enojado", "speed": 1.04, "volume": 1.05},
    {"id": "susurro", "label": "Susurro", "speed": 0.92, "volume": 0.65},
    {"id": "pensamiento", "label": "Pensamiento", "speed": 0.9, "volume": 0.72},
]

LANGUAGES = [
    {"id": "es", "label": "Español"},
    {"id": "en", "label": "Inglés"},
    {"id": "ja", "label": "Japonés"},
    {"id": "zh", "label": "Chino"},
    {"id": "fr", "label": "Francés"},
    {"id": "de", "label": "Alemán"},
    {"id": "pt", "label": "Portugués"},
    {"id": "ko", "label": "Coreano"},
    {"id": "it", "label": "Italiano"},
    {"id": "hi", "label": "Hindi"},
    {"id": "te", "label": "Telugu"},
]

LANGUAGE_LABELS = {item["id"]: item["label"] for item in LANGUAGES}

STYLE_LABELS = {
    "american": "Estadounidense",
    "british": "Británico",
    "irish": "Irlandés",
    "announcervoice": "Locutor",
    "energetic": "Enérgico",
    "witch": "Misterioso",
    "anime": "Anime",
    "asrm": "ASMR",
}

FALLBACK_VOICES = [
    "Savannah_en-American_F_1", "Ananya_hi_F_1", "Arjun_hi_M_1",
    "Chaitanya_te_M_1", "Cillian_en-Irish_M_1", "Gaspard_fr_M_1",
    "Ginevra_it_F_1", "Haoran_zh-energetic_M_1", "Imogen_en-British_F_1",
    "Jett_en-energetic_M_1", "Leonor_pt_F_1", "Liesel_de_F_1",
    "Lorenzo_it_M_1", "Meilin_zh-energetic_F_1", "Minjun_ko_M_1",
    "Morgana_en-witch_F_1", "Rodrigo_es_M_1", "Rupert_en-British_M_1",
    "Sakura_en-anime_F_1", "Seoyeon_ko_F_1", "Sravya_te_F_1",
    "Thaddeus_en-announcervoice_M_1", "Thiago_pt_M_1", "Willow_en-asrm_F_1",
    "Wolfgang_de_M_1", "Wyatt_en-American_M_1", "Ximena_es_F_1",
]

COLORS = ["#38bdf8", "#f472b6", "#a78bfa", "#34d399", "#f59e0b", "#fb7185", "#22d3ee", "#c084fc"]

DEFAULT_TRACKS = [
    {"id": "track_voice", "name": "Diálogo", "kind": "voice", "volume": 1.0, "muted": False, "color": "#38bdf8"},
    {"id": "track_ambience", "name": "Fondo / Ambiente", "kind": "ambience", "volume": 0.8, "muted": False, "color": "#34d399"},
    {"id": "track_music", "name": "Música", "kind": "music", "volume": 0.5, "muted": False, "color": "#a78bfa"},
    {"id": "track_sfx", "name": "Efectos", "kind": "sfx", "volume": 1.0, "muted": False, "color": "#f59e0b"},
]

_tts_lock = asyncio.Lock()
_voice_cache: dict[str, Any] = {"at": 0.0, "voices": []}


# ── helpers ────────────────────────────────────────────────────────────────

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slugify(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return value[:40] or "proyecto"


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def safe_project_id(project_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", project_id or ""):
        raise HTTPException(400, "ID de proyecto inválido")
    return project_id


def project_path(project_id: str) -> Path:
    return PROJECT_DIR / f"{safe_project_id(project_id)}.json"


_versions: ContextVar[dict | None] = ContextVar("versions", default=None)


def write_project(project: dict) -> dict:
    path = project_path(project["id"])
    project["revision"] = uuid.uuid4().hex
    project_history_module.atomic_json(path, project)
    versions = _versions.get()
    if versions is not None:
        versions[project["id"]] = project["revision"]
    return project


def save_project(project: dict, *, rendered: bool = False) -> dict:
    if not rendered:
        project.pop("lastRender", None)
    project["updatedAt"] = now_iso()
    write_project(project)
    project_history.record(project)
    return project


def load_project(project_id: str) -> dict:
    path = project_path(project_id)
    if not path.exists():
        raise HTTPException(404, "Proyecto no encontrado")
    project = json.loads(path.read_text(encoding="utf-8"))
    project_history.ensure(project)
    legacy = [c for c in project.get("clips", []) if c.get("audio") and not c.get("activeTakeId")]
    if legacy:
        entries = take_store.load(project_id)["clips"]
        for clip in legacy:
            entry = entries.get(clip["id"], {})
            active = next((t for t in entry.get("takes", []) if t["id"] == entry.get("activeId")), None)
            if active and active.get("legacyAudio") == clip["audio"]:
                clip.update(audio=active["audio"], activeTakeId=active["id"])
    return project


def list_projects() -> list[dict]:
    items = []
    for path in sorted(PROJECT_DIR.glob("*.json")):
        try:
            project = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        clips = project.get("clips", [])
        items.append({
            "id": project.get("id"),
            "title": project.get("title", "Sin título"),
            "description": project.get("description", ""),
            "language": project.get("language", "es"),
            "updatedAt": project.get("updatedAt"),
            "clipCount": len(clips),
            "characterCount": len(project.get("characters", [])),
            "duration": round(max([c.get("start", 0) + c.get("duration", 0) for c in clips] or [0]), 2),
            "readyCount": len([c for c in clips if c.get("status") == "ready"]),
        })
    items.sort(key=lambda item: item.get("updatedAt") or "", reverse=True)
    return items


def audio_in_use(filename: str) -> bool:
    """Return True if any project still references this audio file."""
    for path in PROJECT_DIR.glob("*.json"):
        try:
            project = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if any(clip.get("audio") == filename for clip in project.get("clips", [])):
            return True
    return False


def estimate_duration(text: str) -> float:
    words = len(str(text or "").split())
    return round(max(1.2, words / 2.6 + 0.35), 2)


def subtitle_clips(project: dict) -> list[dict]:
    clips = [
        clip for clip in project.get("clips", [])
        if clip.get("type") in ("dialogue", "narration", "thought")
        and str(clip.get("text") or "").strip()
    ]
    clips.sort(key=lambda clip: float(clip.get("start", 0)))
    return clips


def srt_timestamp(seconds: float, sep: str = ",") -> str:
    millis = int(round(max(0.0, float(seconds or 0)) * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{millis:03d}"


def build_srt(project: dict) -> str:
    blocks = []
    for index, clip in enumerate(subtitle_clips(project), 1):
        start = float(clip.get("start", 0))
        end = start + float(clip.get("duration", 0))
        text = str(clip.get("text") or "").strip()
        blocks.append(f"{index}\n{srt_timestamp(start)} --> {srt_timestamp(end)}\n{text}\n")
    return "\n".join(blocks)


def build_vtt(project: dict) -> str:
    lines = ["WEBVTT", ""]
    for clip in subtitle_clips(project):
        start = float(clip.get("start", 0))
        end = start + float(clip.get("duration", 0))
        text = str(clip.get("text") or "").strip()
        lines.append(f"{srt_timestamp(start, '.')} --> {srt_timestamp(end, '.')}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines)


def find_character(project: dict, character_id: Optional[str]) -> Optional[dict]:
    if not character_id:
        return None
    return next((c for c in project.get("characters", []) if c.get("id") == character_id), None)


def find_clip(project: dict, clip_id: str) -> dict:
    clip = next((c for c in project.get("clips", []) if c.get("id") == clip_id), None)
    if not clip:
        raise HTTPException(404, "Clip no encontrado")
    return clip


def find_track(project: dict, track_id: Optional[str]) -> dict:
    track = next((t for t in project.get("tracks", []) if t.get("id") == track_id), None)
    if not track:
        raise HTTPException(400, "Pista no encontrada")
    return track


def track_end(project: dict, track_id: str) -> float:
    ends = [c.get("start", 0) + c.get("duration", 0) for c in project.get("clips", []) if c.get("trackId") == track_id]
    return round(max(ends or [0]), 2)


def resolve_reference(project: dict, clip: dict) -> Optional[tuple[Path, str]]:
    """Return the reference WAV path and text for cloning, if the clip or character has one."""
    candidates = [(clip.get("referenceAudio"), clip.get("referenceText"))]
    character = find_character(project, clip.get("characterId")) or {}
    candidates.append((character.get("referenceAudio"), character.get("referenceText")))
    for filename, text in candidates:
        if not filename:
            continue
        path = REF_DIR / Path(str(filename)).name
        if path.is_file():
            return path, str(text or "").strip()
        raise HTTPException(409, "Falta el WAV vinculado. Vuelve a cargarlo o elige Volver al banco.")
    return None


def resolve_voice(project: dict, clip: dict) -> str:
    reference = resolve_reference(project, clip)
    if reference:
        character = find_character(project, clip.get("characterId")) or {}
        return str(clip.get("voice") or character.get("voice") or "clon_voz")
    if clip.get("voice"):
        return clip["voice"]
    character = find_character(project, clip.get("characterId"))
    if character and character.get("voice"):
        return character["voice"]
    language = clip.get("language") or (character or {}).get("language") or "es"
    defaults = {
        "es": "Ximena_es_F_1", "en": "Savannah_en-American_F_1", "ja": "Meilin_zh-energetic_F_1",
        "zh": "Meilin_zh-energetic_F_1", "fr": "Gaspard_fr_M_1", "de": "Liesel_de_F_1",
        "pt": "Leonor_pt_F_1", "ko": "Seoyeon_ko_F_1", "it": "Ginevra_it_F_1",
        "hi": "Ananya_hi_F_1", "te": "Sravya_te_F_1",
    }
    return defaults.get(str(language).split("-")[0], "Ximena_es_F_1")


def resolve_language(project: dict, clip: dict) -> str:
    if clip.get("language"):
        return str(clip["language"]).split("-")[0]
    character = find_character(project, clip.get("characterId"))
    if character and character.get("language"):
        return str(character["language"]).split("-")[0]
    return str(project.get("language", "es")).split("-")[0]


def resolve_speed(project: dict, clip: dict) -> float:
    if clip.get("speed") is not None:
        return float(clip["speed"])
    character = find_character(project, clip.get("characterId"))
    if character and character.get("speed") is not None:
        return float(character["speed"])
    return 1.0


def parse_voice(name: str) -> dict:
    parts = str(name).split("_")
    character = parts[0] if parts else name
    locale = parts[1] if len(parts) > 1 else "en"
    gender_code = parts[-2] if len(parts) >= 3 else "F"
    lang = locale.split("-")[0] if locale else "en"
    style = "-".join(locale.split("-")[1:]) or "neutral"
    return {
        "name": name,
        "voice": name,
        "character": character,
        "language": lang,
        "languageLabel": LANGUAGE_LABELS.get(lang, lang.upper()),
        "gender": "Femenino" if gender_code.upper().startswith("F") else "Masculino",
        "genderCode": "F" if gender_code.upper().startswith("F") else "M",
        "style": style,
        "styleLabel": STYLE_LABELS.get(style, "Neutral"),
        "label": f"{character} · {LANGUAGE_LABELS.get(lang, lang.upper())} · {STYLE_LABELS.get(style, 'Neutral')}",
    }


def enrich_voices(names: list[str]) -> list[dict]:
    voices = [parse_voice(name) for name in names]
    voices.sort(key=lambda v: (v["language"] != "es", v["language"], v["character"]))
    return voices


async def fetch_zonos_voices() -> list[dict]:
    if time.time() - float(_voice_cache["at"]) < 60 and _voice_cache["voices"]:
        return _voice_cache["voices"]
    names = FALLBACK_VOICES
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(f"{ZONOS_URL}/props")
            response.raise_for_status()
            payload = response.json()
            names = payload.get("voices") or FALLBACK_VOICES
    except Exception:
        names = FALLBACK_VOICES
    voices = enrich_voices(list(names))
    _voice_cache.update({"at": time.time(), "voices": voices})
    return voices


def new_project(title: str, language: str = "es", description: str = "") -> dict:
    project_id = f"{slugify(title)}-{uuid.uuid4().hex[:4]}"
    stamp = now_iso()
    return {
        "id": project_id,
        "title": title.strip() or "Proyecto sin título",
        "description": description,
        "language": language,
        "characters": [],
        "tracks": [dict(track) for track in DEFAULT_TRACKS],
        "clips": [],
        "ducking": dict(ducking_module.DEFAULT_SETTINGS),
        "compliance": compliance_module.normalize_settings({}),
        "pronunciation": pronunciation_module.default_dictionary(),
        "createdAt": stamp,
        "updatedAt": stamp,
    }


def seed_demo(force: bool = False) -> None:
    """Copy the bundled demo project on first start or when it is requested."""
    demo_file = SEED_DIR / "demo.json"
    if not demo_file.exists():
        return
    if not force and list(PROJECT_DIR.glob("*.json")):
        return
    seed_audio = SEED_DIR / "audio"
    if seed_audio.exists():
        for wav in seed_audio.glob("*.wav"):
            target = AUDIO_DIR / wav.name
            if not target.exists():
                shutil.copy2(wav, target)
    project = json.loads(demo_file.read_text(encoding="utf-8"))
    if force and project_path(project["id"]).exists():
        return
    save_project(project)


# ── app ────────────────────────────────────────────────────────────────────

app = FastAPI(title="AIbook Studio API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    expose_headers=["X-Studio-Revisions"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def revisions(request: Request, call_next):
    changes = {}
    token = _versions.set(changes)
    try:
        response = await call_next(request)
        if changes:
            response.headers["X-Studio-Revisions"] = json.dumps(changes)
        return response
    finally:
        _versions.reset(token)


@app.on_event("startup")
def on_startup() -> None:
    seed_demo()


def find_zonos_script() -> Optional[Path]:
    """Locate the local start-zonos.ps1 script used by the desktop launcher."""
    candidates = [
        os.getenv("AIBOOK_ZONOS_SCRIPT"),
        str(BASE_DIR.parent / "scripts" / "start-zonos.ps1"),
        str(Path.home() / "Documents/Projects/TTS/scripts/start-zonos.ps1"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return Path(candidate)
    return None


async def check_zonos_available() -> tuple[bool, Optional[str]]:
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"{ZONOS_URL}/health")
            return response.status_code == 200, None
    except Exception as exc:
        return False, str(exc)


@app.get("/api/ping")
async def ping() -> dict:
    return {"ok": True}


@app.get("/api/health")
async def health() -> dict:
    (available, error), voices = await asyncio.gather(check_zonos_available(), fetch_zonos_voices())
    return {
        "ok": True,
        "zonos": {"available": available, "url": ZONOS_URL, "error": error},
        "voices": len(voices),
        "projects": len(list(PROJECT_DIR.glob("*.json"))),
    }


@app.post("/api/zonos/start")
async def start_zonos() -> dict:
    """Start the local ZONOS3-Mini script if the server is not running."""
    available, _ = await check_zonos_available()
    if available:
        return {
            "started": False, "available": True,
            "message": "ZONOS3-Mini ya está activo",
        }
    if os.name != "nt":
        raise HTTPException(400, "El arranque automático de ZONOS3 solo está disponible en Windows")
    script = find_zonos_script()
    if not script:
        raise HTTPException(
            404,
            "No se encontró start-zonos.ps1. Define AIBOOK_ZONOS_SCRIPT con su ruta.",
        )
    try:
        flags = (
            getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
            cwd=str(BASE_DIR.parent),
            creationflags=flags,
        )
    except Exception as exc:
        raise HTTPException(500, f"No se pudo iniciar ZONOS3: {exc}") from exc
    return {
        "started": True,
        "available": False,
        "script": str(script),
        "message": "ZONOS3-Mini se está iniciando en una ventana nueva. Puede tardar unos segundos.",
    }


@app.get("/api/meta")
async def meta() -> dict:
    return {
        "attitudes": ATTITUDES,
        "languages": LANGUAGES,
        "tracks": DEFAULT_TRACKS,
        "zonosUrl": ZONOS_URL,
        "loudnessPresets": list(loudness_module.PRESETS.values()),
    }


@app.get("/api/voices")
async def voices() -> list[dict]:
    return await fetch_zonos_voices()


@app.get("/api/projects")
async def projects() -> list[dict]:
    return list_projects()


@app.post("/api/projects", status_code=201)
async def create_project(payload: dict = Body(default={})) -> dict:
    project = new_project(
        str(payload.get("title") or "Proyecto sin título"),
        str(payload.get("language") or "es"),
        str(payload.get("description") or ""),
    )
    return save_project(project)


@app.post("/api/projects/demo", status_code=201)
async def demo_project() -> dict:
    demo_file = SEED_DIR / "demo.json"
    if not demo_file.exists():
        raise HTTPException(404, "No hay proyecto demo incluido")
    seed_demo(force=True)
    project = json.loads(demo_file.read_text(encoding="utf-8"))
    return load_project(project["id"])


@app.get("/api/projects/{project_id}")
async def get_project(project_id: str) -> dict:
    return load_project(project_id)


@app.put("/api/projects/{project_id}")
async def update_project(project_id: str, payload: dict = Body(...)) -> dict:
    current = load_project(project_id)
    if "revision" in payload and payload["revision"] != current.get("revision"):
        raise HTTPException(409, "Existe otra versión del proyecto. Descarga tus cambios y vuelve a abrirlo.")
    before = {line["id"]: line for line in current["clips"]}
    for line in payload.get("clips", []):
        previous = before.get(line["id"])
        if not previous:
            continue
        if previous.get("locked") and line.get("locked") and any(
            previous.get(k) != line.get(k) for k in (*rerender_module.SIGNATURE_FIELDS, "audio", "characterId")
        ):
            raise HTTPException(409, "Desbloquea la línea antes de modificar su audio")
        if line.get("audio") and (previous.get("characterId") != line.get("characterId")
                or rerender_module.clip_signature(previous) != rerender_module.clip_signature(line)):
            line.update(approved=False, status="stale")
    for key in ("title", "description", "language", "characters", "tracks", "clips", "chapters", "ducking", "compliance", "pronunciation"):
        if key in payload:
            if key == "ducking":
                current[key] = ducking_module.normalize_settings(payload[key])
            elif key == "compliance":
                current[key] = compliance_module.normalize_settings(payload[key])
            elif key == "pronunciation":
                current[key] = pronunciation_module.normalize_dictionary(payload[key])
            else:
                current[key] = payload[key]
    return save_project(current)


def apply_ducking_override(project: dict, payload: dict) -> None:
    override = payload.get("ducking") if isinstance(payload, dict) else None
    if isinstance(override, dict):
        merged = {**ducking_module.get_settings(project), **override}
        project["ducking"] = ducking_module.normalize_settings(merged)


@app.get("/api/projects/{project_id}/ducking")
async def get_ducking(project_id: str) -> dict:
    project = load_project(project_id)
    return {"projectId": project_id, "ducking": ducking_module.get_settings(project)}


@app.put("/api/projects/{project_id}/ducking")
async def set_ducking(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    merged = {**ducking_module.get_settings(project), **(payload if isinstance(payload, dict) else {})}
    project["ducking"] = ducking_module.normalize_settings(merged)
    save_project(project)
    return {"projectId": project_id, "ducking": project["ducking"]}


def compliance_payload(project_id: str, project: dict) -> dict:
    chapters = chapters_module.detect_chapters(project)
    return {
        "projectId": project_id,
        "compliance": compliance_module.get_settings(project),
        "notice": compliance_module.disclosure_text(project),
        "metadata": compliance_module.document(project, chapters),
        "check": compliance_module.check_compliance(project),
    }


@app.get("/api/projects/{project_id}/compliance")
async def get_compliance(project_id: str) -> dict:
    project = load_project(project_id)
    return compliance_payload(project_id, project)


@app.put("/api/projects/{project_id}/compliance")
async def set_compliance(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    merged = {
        **compliance_module.get_settings(project),
        **(payload if isinstance(payload, dict) else {}),
    }
    project["compliance"] = compliance_module.normalize_settings(merged)
    save_project(project)
    return compliance_payload(project_id, project)


def pronunciation_payload(project_id: str, data: dict) -> dict:
    return {
        "projectId": project_id,
        "pronunciation": data,
        "summary": pronunciation_module.summary(data),
    }


@app.get("/api/projects/{project_id}/pronunciation")
async def get_pronunciation(project_id: str) -> dict:
    project = load_project(project_id)
    return pronunciation_payload(project_id, pronunciation_module.get_dictionary(project))


@app.put("/api/projects/{project_id}/pronunciation")
async def set_pronunciation(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    body = payload if isinstance(payload, dict) else {}
    source = body.get("dictionary") if isinstance(body.get("dictionary"), dict) else body
    data = pronunciation_module.normalize_dictionary(source)
    project["pronunciation"] = data
    save_project(project)
    return pronunciation_payload(project_id, data)


@app.post("/api/projects/{project_id}/pronunciation/preview")
async def preview_pronunciation(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    body = payload if isinstance(payload, dict) else {}
    data = pronunciation_module.get_dictionary(project)
    if body.get("text") is not None:
        preview = pronunciation_module.preview_text(
            str(body.get("text") or ""), data, body.get("language") or project.get("language"),
        )
        return {"projectId": project_id, **preview}
    changes = []
    for clip in rerender_module.voice_clips(project):
        preview = pronunciation_module.preview_text(
            str(clip.get("text") or ""), data,
            clip.get("language") or project.get("language"),
        )
        if preview["changed"]:
            preview.pop("changed", None)
            changes.append({"clipId": clip.get("id"), **preview})
    return {"projectId": project_id, "changed": len(changes), "changes": changes}


@app.get("/api/projects/{project_id}/pronunciation/export")
async def export_pronunciation(project_id: str, format: str = Query("json")) -> Response:
    project = load_project(project_id)
    fmt = str(format or "json").lower()
    if fmt not in ("json", "pls"):
        raise HTTPException(400, "Formato de lexicón no soportado (usa json o pls)")
    content = pronunciation_module.export_lexicon(
        pronunciation_module.get_dictionary(project), fmt,
    )
    media = "application/json" if fmt == "json" else "application/xml"
    return Response(
        content,
        media_type=f"{media}; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{project_id}-lexicon.{fmt}"'},
    )


@app.post("/api/projects/{project_id}/pronunciation/import")
async def import_pronunciation(
    project_id: str, request: Request, merge: bool = Query(False),
) -> dict:
    raw = await request.body()
    try:
        incoming = pronunciation_module.import_lexicon(raw)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    project = load_project(project_id)
    current = pronunciation_module.get_dictionary(project)
    data = pronunciation_module.merge_dictionaries(current, incoming) if merge else incoming
    project["pronunciation"] = data
    save_project(project)
    return pronunciation_payload(project_id, data)


@app.post("/api/projects/{project_id}/pronunciation/{kind}", status_code=201)
async def add_pronunciation_entry(project_id: str, kind: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    data = pronunciation_module.get_dictionary(project)
    try:
        entry = pronunciation_module.add_entry(data, kind, payload if isinstance(payload, dict) else {})
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    project["pronunciation"] = data
    save_project(project)
    return {**pronunciation_payload(project_id, data), "entry": entry}


@app.patch("/api/projects/{project_id}/pronunciation/{kind}/{entry_id}")
async def update_pronunciation_entry(
    project_id: str, kind: str, entry_id: str, payload: dict = Body(default={}),
) -> dict:
    project = load_project(project_id)
    data = pronunciation_module.get_dictionary(project)
    try:
        entry = pronunciation_module.update_entry(
            data, kind, entry_id, payload if isinstance(payload, dict) else {},
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not entry:
        raise HTTPException(404, "Entrada de pronunciación no encontrada")
    project["pronunciation"] = data
    save_project(project)
    return {**pronunciation_payload(project_id, data), "entry": entry}


@app.delete("/api/projects/{project_id}/pronunciation/{kind}/{entry_id}", status_code=204)
async def delete_pronunciation_entry(project_id: str, kind: str, entry_id: str) -> None:
    project = load_project(project_id)
    data = pronunciation_module.get_dictionary(project)
    try:
        removed = pronunciation_module.remove_entry(data, kind, entry_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not removed:
        raise HTTPException(404, "Entrada de pronunciación no encontrada")
    project["pronunciation"] = data
    save_project(project)
    return None


@app.delete("/api/projects/{project_id}", status_code=204)
async def delete_project(project_id: str) -> None:
    path = project_path(project_id)
    if not path.exists():
        raise HTTPException(404, "Proyecto no encontrado")
    queue.control(project_id, "clear")
    path.unlink()
    project_history.drop(project_id)
    for filename in take_store.drop(project_id):
        if not audio_in_use(filename):
            (AUDIO_DIR / filename).unlink(missing_ok=True)
    return None


@app.get("/api/projects/{project_id}/history")
async def history_status(project_id: str) -> dict:
    load_project(project_id)
    return project_history.status(project_id)


@app.post("/api/projects/{project_id}/undo")
async def undo_project(project_id: str) -> dict:
    load_project(project_id)
    restored = project_history.undo(project_id)
    if restored is None:
        raise HTTPException(409, "No hay cambios para deshacer")
    return write_project(restored)


@app.post("/api/projects/{project_id}/redo")
async def redo_project(project_id: str) -> dict:
    load_project(project_id)
    restored = project_history.redo(project_id)
    if restored is None:
        raise HTTPException(409, "No hay cambios para rehacer")
    return write_project(restored)


@app.post("/api/projects/{project_id}/characters", status_code=201)
async def add_character(project_id: str, payload: dict = Body(...)) -> dict:
    project = load_project(project_id)
    name = str(payload.get("name") or "Personaje").strip()
    character = {
        "id": new_id("char"),
        "name": name,
        "voice": payload.get("voice") or "Ximena_es_F_1",
        "language": payload.get("language") or project.get("language", "es"),
        "attitude": payload.get("attitude") or "neutral",
        "speed": float(payload.get("speed") or 1.0),
        "color": payload.get("color") or COLORS[len(project["characters"]) % len(COLORS)],
        "notes": payload.get("notes") or "",
    }
    project["characters"].append(character)
    save_project(project)
    return character


@app.patch("/api/projects/{project_id}/characters/{character_id}")
async def update_character(project_id: str, character_id: str, payload: dict = Body(...)) -> dict:
    project = load_project(project_id)
    character = find_character(project, character_id)
    if not character:
        raise HTTPException(404, "Personaje no encontrado")
    for key in ("name", "voice", "language", "attitude", "speed", "color", "notes", "referenceAudio", "referenceText"):
        if key in payload:
            character[key] = payload[key]
    save_project(project)
    return character


@app.post("/api/projects/{project_id}/characters/{character_id}/reference")
async def upload_character_reference(
    project_id: str,
    character_id: str,
    request: Request,
    text: str = Query(""),
) -> dict:
    """Upload a WAV voice reference for cloning a character voice."""
    project = load_project(project_id)
    character = find_character(project, character_id)
    if not character:
        raise HTTPException(404, "Personaje no encontrado")
    raw = await request.body()
    if len(raw) < 100:
        raise HTTPException(400, "Audio de referencia vacío")
    try:
        data, rate = read_wav_bytes(raw)
        data = resample(data, rate)
    except Exception as exc:
        raise HTTPException(400, f"WAV de referencia inválido: {exc}") from exc
    if len(data) / SR < 1.0:
        raise HTTPException(400, "La referencia debe durar al menos 1 segundo")
    filename = f"ref_{project_id}_{character_id}_{uuid.uuid4().hex[:6]}.wav"
    write_wav(REF_DIR / filename, data)
    project = load_project(project_id)
    character = find_character(project, character_id)
    if not character:
        raise HTTPException(404, "Personaje no encontrado")
    for line in project["clips"]:
        if line.get("characterId") == character_id and line.get("audio") and not line.get("locked"):
            line.update(status="stale", approved=False)
    character["referenceAudio"] = filename
    character["referenceText"] = str(text or "").strip()
    save_project(project)
    return character


@app.delete("/api/projects/{project_id}/characters/{character_id}", status_code=204)
async def delete_character(project_id: str, character_id: str) -> None:
    project = load_project(project_id)
    project["characters"] = [c for c in project["characters"] if c.get("id") != character_id]
    for clip in project["clips"]:
        if clip.get("characterId") == character_id:
            clip["characterId"] = None
    save_project(project)
    return None


@app.post("/api/projects/{project_id}/clips", status_code=201)
async def add_clip(project_id: str, payload: dict = Body(...)) -> dict:
    project = load_project(project_id)
    track_id = payload.get("trackId") or "track_voice"
    track = find_track(project, track_id)
    character = find_character(project, payload.get("characterId"))
    text = str(payload.get("text") or "").strip()
    clip_type = payload.get("type") or ("dialogue" if track["kind"] == "voice" else track["kind"])
    start = payload.get("start")
    if start is None:
        start = round(track_end(project, track_id) + 0.25, 2)
    duration = float(payload.get("duration") or estimate_duration(text))
    clip = {
        "id": new_id("clip"),
        "trackId": track_id,
        "type": clip_type,
        "characterId": payload.get("characterId"),
        "text": text,
        "voice": payload.get("voice") or (character or {}).get("voice"),
        "language": payload.get("language") or (character or {}).get("language") or project.get("language", "es"),
        "attitude": payload.get("attitude") or (character or {}).get("attitude") or "neutral",
        "speed": float(payload.get("speed") or (character or {}).get("speed") or 1.0),
        "seed": int(payload.get("seed") or 42),
        "start": max(0.0, round(float(start), 2)),
        "sourceDuration": round(duration, 2),
        "trimStart": 0.0,
        "trimEnd": 0.0,
        "duration": round(duration, 2),
        "volume": float(payload.get("volume") if payload.get("volume") is not None else 1.0),
        "fadeIn": float(payload.get("fadeIn") or 0.0),
        "fadeOut": float(payload.get("fadeOut") or 0.0),
        "audio": None,
        "peaks": [],
        "status": "idle",
        "error": None,
        "locked": False,
    }
    project["clips"].append(clip)
    save_project(project)
    return clip


@app.patch("/api/projects/{project_id}/clips/{clip_id}")
async def update_clip(project_id: str, clip_id: str, payload: dict = Body(...)) -> dict:
    project = load_project(project_id)
    clip = find_clip(project, clip_id)
    if clip.get("locked") and any(key != "locked" for key in payload):
        raise HTTPException(409, "El clip está bloqueado; desbloquéalo para editarlo")
    audio_fields = {"text", "voice", "language", "speed", "seed", "attitude"}
    invalidate = False
    for key in ("text", "voice", "language", "attitude", "speed", "seed", "start", "trimStart",
                "trimEnd", "sourceDuration", "volume", "fadeIn", "fadeOut", "trackId",
                "characterId", "type", "locked"):
        if key not in payload:
            continue
        value = payload[key]
        if key == "locked":
            clip["locked"] = bool(value)
            continue
        if key in ("start", "trimStart", "trimEnd", "sourceDuration", "volume", "fadeIn", "fadeOut"):
            value = float(value)
        if key == "speed":
            value = float(value)
        if key == "seed":
            value = int(value)
        clip[key] = value
        if key in audio_fields and clip.get("audio"):
            invalidate = True
    if "characterId" in payload and payload["characterId"]:
        character = find_character(project, payload["characterId"])
        if character:
            if "voice" not in payload:
                clip["voice"] = character.get("voice")
            if "language" not in payload:
                clip["language"] = character.get("language")
    clip["start"] = max(0.0, round(float(clip.get("start", 0)), 3))
    clip["trimStart"] = max(0.0, float(clip.get("trimStart", 0)))
    clip["trimEnd"] = max(0.0, float(clip.get("trimEnd", 0)))
    source = max(0.05, float(clip.get("sourceDuration", clip.get("duration", 1.0))))
    clip["sourceDuration"] = round(source, 3)
    if clip["trimStart"] + clip["trimEnd"] > source - 0.05:
        clip["trimEnd"] = max(0.0, source - clip["trimStart"] - 0.05)
    clip["duration"] = round(max(0.05, source - clip["trimStart"] - clip["trimEnd"]), 3)
    if invalidate:
        clip["approved"] = False
    if invalidate and clip.get("status") == "ready":
        clip["status"] = "stale"
    save_project(project)
    return clip


@app.delete("/api/projects/{project_id}/clips/{clip_id}", status_code=204)
async def delete_clip(project_id: str, clip_id: str) -> None:
    project = load_project(project_id)
    clip = find_clip(project, clip_id)
    if clip.get("locked"):
        raise HTTPException(409, "El clip está bloqueado; desbloquéalo para eliminarlo")
    project["clips"] = [c for c in project["clips"] if c.get("id") != clip_id]
    save_project(project)
    # A revision can restore this ID, its WAV and all associated takes.
    # Keep those resources available for undo and cross-project copies.
    return None


@app.get("/api/projects/{project_id}/clips/{clip_id}/takes")
async def list_takes(project_id: str, clip_id: str) -> dict:
    project = load_project(project_id)
    find_clip(project, clip_id)
    data = take_store.list(project_id, clip_id)
    active = next((t for t in data["takes"] if t["audio"] == find_clip(project, clip_id).get("audio")), None)
    if active:
        data["activeTakeId"] = active["id"]
    return data


@app.post("/api/projects/{project_id}/clips/{clip_id}/takes", status_code=201)
async def save_take(project_id: str, clip_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    clip = find_clip(project, clip_id)
    payload = payload if isinstance(payload, dict) else {}
    take = take_store.snapshot(
        project_id, clip_id, clip, AUDIO_DIR,
        label=str(payload.get("label") or ""), source="manual",
    )
    if not take:
        raise HTTPException(400, "El clip no tiene audio para guardar como toma")
    return {**take_store.list(project_id, clip_id), "take": take}


@app.post("/api/projects/{project_id}/clips/{clip_id}/takes/{take_id}/activate")
async def activate_take(project_id: str, clip_id: str, take_id: str) -> dict:
    project = load_project(project_id)
    clip = find_clip(project, clip_id)
    if clip.get("locked"):
        raise HTTPException(409, "El clip está bloqueado; desbloquéalo para cambiar la toma")
    candidate = next((t for t in take_store.list(project_id, clip_id)["takes"] if t["id"] == take_id), None)
    if candidate and not (AUDIO_DIR / candidate["audio"]).is_file():
        raise HTTPException(409, "Falta el WAV de esta toma")
    take = take_store.set_active(project_id, clip_id, take_id)
    if not take:
        raise HTTPException(404, "Toma no encontrada")
    clip.update(takes_module.clip_fields_from_take(take))
    clip["activeTakeId"] = take_id
    clip["status"] = "ready"
    clip["error"] = None
    clip["approved"] = False
    clip["generatedAt"] = take.get("createdAt") or clip.get("generatedAt")
    clip["spokenText"] = take.get("spokenText") or take.get("text", "")
    clip["audioSignature"] = take.get("audioSignature") or rerender_module.clip_signature(clip)
    if take.get("status") == "stale" or rerender_module.is_changed(clip, project):
        clip["status"] = "stale"
    save_project(project)
    return {"clip": clip, **take_store.list(project_id, clip_id)}


@app.delete("/api/projects/{project_id}/clips/{clip_id}/takes/{take_id}", status_code=204)
async def delete_take(project_id: str, clip_id: str, take_id: str) -> None:
    project = load_project(project_id)
    find_clip(project, clip_id)
    if (await list_takes(project_id, clip_id))["activeTakeId"] == take_id:
        raise HTTPException(409, "No se puede eliminar la toma activa")
    take = take_store.remove(project_id, clip_id, take_id)
    if not take:
        raise HTTPException(404, "Toma no encontrada")
    filename = take.get("audio")
    if filename and not audio_in_use(filename):
        (AUDIO_DIR / filename).unlink(missing_ok=True)
    return None


def level_voice(data: np.ndarray) -> tuple[np.ndarray, dict]:
    """One gain per utterance. Keep dynamics, user faders and pauses intact."""
    before = loudness_module.integrated_loudness(data, SR)
    peak = float(np.max(np.abs(data))) if len(data) else 0
    if not math.isfinite(peak) or peak < 1e-5 or before <= -65:
        raise ValueError("El motor devolvió silencio o audio inválido")
    gain = min(8.0, max(-8.0, -20.0 - before), -3.0 - 20 * math.log10(peak))
    out = data * np.float32(10 ** (gain / 20))
    return out, {"inputLUFS": before, "gainDb": round(gain, 2),
                 "outputLUFS": loudness_module.integrated_loudness(out, SR),
                 "peakDb": loudness_module.peak_db(out)}


@app.post("/api/projects/{project_id}/clips/{clip_id}/generate")
async def generate_clip(project_id: str, clip_id: str) -> dict:
    project = load_project(project_id)
    clip = find_clip(project, clip_id)
    if clip.get("locked"):
        raise HTTPException(409, "El clip está bloqueado; desbloquéalo para regenerarlo")
    text = str(clip.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "El clip no tiene texto")
    if len(text) > MAX_TEXT:
        raise HTTPException(400, f"Texto demasiado largo (máximo {MAX_TEXT} caracteres)")
    voice = resolve_voice(project, clip)
    language = resolve_language(project, clip)
    speed = resolve_speed(project, clip)
    # These two directions are tempo presets. Respect explicit user overrides.
    mood = clip.get("attitude")
    if mood in ("preocupacion", "curiosidad") and speed == 1.0:
        speed = next(a["speed"] for a in ATTITUDES if a["id"] == mood)
    spoken = pronunciation_module.apply_text(text, pronunciation_module.get_dictionary(project), language)
    payload = {
        "input": spoken,
        "lang": language,
        "seed": int(clip.get("seed") or 42),
        "speed": max(0.5, min(1.6, speed)),
    }
    reference = resolve_reference(project, clip)
    if reference:
        ref_path, ref_text = reference
        payload["speaker_ref_b64"] = base64.b64encode(ref_path.read_bytes()).decode("ascii")
        if ref_text:
            payload["speaker_ref_text"] = ref_text
        payload.pop("voice", None)
    else:
        payload["voice"] = voice
    revision = project.get("revision")
    if clip.get("audio") and (AUDIO_DIR / clip["audio"]).exists():
        existing = take_store.list(project_id, clip_id)["takes"]
        if not any(t.get("audio") == clip["audio"] for t in existing):
            take_store.snapshot(project_id, clip_id, clip, AUDIO_DIR, source="before-regenerate")
    try:
        async with _tts_lock:
            async with httpx.AsyncClient(timeout=240) as client:
                response = await client.post(f"{ZONOS_URL}/tts", json=payload)
                response.raise_for_status()
                raw = response.content
        if len(raw) < 200:
            raise RuntimeError("ZONOS3 devolvió audio vacío")
        if load_project(project_id).get("revision") != revision:
            raise HTTPException(409, "Se modificó el proyecto durante la síntesis. Vuelve a generar la línea.")
        data, rate = read_wav_bytes(raw)
        data = resample(data, rate)
        data, level = level_voice(data)
        filename = f"{project_id}_{clip_id}_{uuid.uuid4().hex[:8]}.wav"
        write_wav(AUDIO_DIR / filename, data)
        clip.update({
            "audio": filename,
            "voice": voice,
            "language": language,
            "sourceDuration": round(len(data) / SR, 3),
            "trimStart": 0.0,
            "trimEnd": 0.0,
            "duration": round(len(data) / SR, 3),
            "peaks": peaks_of(data),
            "status": "ready",
            "error": None,
            "spokenText": spoken,
            "generatedAt": now_iso(),
            "levelReport": level,
            "referenceId": ref_path.name if reference else voice,
        })
        clip["audioSignature"] = rerender_module.clip_signature(clip)
        take = take_store.snapshot(
            project_id, clip_id, clip, AUDIO_DIR, source="generated", make_active=True,
        )
        if not take:
            raise ValueError("No se pudo guardar la toma")
        clip["audio"] = take["audio"]
        clip["activeTakeId"] = take["id"]
        (AUDIO_DIR / filename).unlink(missing_ok=True)
    except HTTPException:
        raise
    except Exception as exc:
        if load_project(project_id).get("revision") != revision:
            raise HTTPException(409, "El proyecto cambió mientras se generaba el audio") from exc
        clip["status"] = "error"
        clip["error"] = str(exc)
    clip["approved"] = False
    save_project(project)
    return clip


queue = WorkList(DATA_DIR, safe_project_id, project_history_module.atomic_json, load_project, generate_clip)


@app.get("/api/projects/{project_id}/queue")
async def get_queue(project_id: str):
    return queue.get(project_id)


@app.post("/api/projects/{project_id}/queue")
async def control_queue(project_id: str, payload: dict = Body(...)):
    return queue.control(project_id, payload.get("action"), payload.get("clipIds"))


@app.post("/api/projects/{project_id}/audition")
async def audition(project_id: str, payload: dict = Body(...)):
    project = load_project(project_id)
    character = find_character(project, str(payload.get("characterId")))
    text = str(payload.get("text") or "").strip()
    if not character or not text or len(text) > 300:
        raise HTTPException(400, "Selecciona un personaje y una frase de hasta 300 caracteres")
    data = {"input": text, "lang": character["language"], "speed": character.get("speed", 1), "seed": 42}
    ref = resolve_reference(project, {"characterId": character["id"]})
    if ref:
        data.update(speaker_ref_b64=base64.b64encode(ref[0].read_bytes()).decode("ascii"), speaker_ref_text=ref[1])
    else:
        data["voice"] = character["voice"]
    try:
        async with _tts_lock:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(f"{ZONOS_URL}/tts", json=data)
                response.raise_for_status()
                return {"audio": "data:audio/wav;base64," + base64.b64encode(response.content).decode("ascii")}
    except httpx.HTTPError as exc:
        raise HTTPException(503, "No se pudo probar la voz. Comprueba ZONOS3.") from exc


@app.post("/api/projects/{project_id}/direction")
async def direction(project_id: str, payload: dict = Body(...)):
    project = load_project(project_id)
    clip = find_clip(project, str(payload.get("clipId")))
    lines = sorted(project["clips"], key=lambda c: c["start"])
    index = lines.index(clip)
    text = str(clip.get("text", ""))
    model = os.getenv("AIBOOK_OLLAMA_MODEL")
    if model:
        character = find_character(project, clip.get("characterId")) or {}
        choices = [item["id"] for item in ATTITUDES]
        context = {
            "personaje": character.get("name"), "guía": str(character.get("notes") or "")[:350],
            "anterior": str(lines[index-1].get("text") or "")[-300:] if index else "",
            "frase": text[:750],
            "siguiente": str(lines[index+1].get("text") or "")[:300] if index+1 < len(lines) else "",
        }
        schema = {"type": "object", "required": ["attitude", "pause"],
                  "properties": {"attitude": {"type": "string", "enum": choices},
                                 "pause": {"type": "number", "minimum": 0, "maximum": 2}}}
        try:
            async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
                response = await client.post("http://127.0.0.1:11434/api/generate", json={
                    "model": model, "stream": False, "format": schema, "think": False,
                    "options": {"num_gpu": 0, "num_predict": 70, "temperature": 0.1},
                    "prompt": "Dirige solo la frase central del guion siguiendo la guía del personaje. "
                    "Elige attitude entre " + ", ".join(choices) + " y pause en segundos de 0 a 2. "
                    "Responde en JSON. Guion: " + json.dumps(context, ensure_ascii=False) + " /no_think",
                })
                response.raise_for_status()
                suggestion = json.loads(response.json()["response"])
                mood = next(a for a in ATTITUDES if a["id"] == suggestion["attitude"])
                return {**mood, "pause": max(0, min(2, float(suggestion["pause"]))), "source": model}
        except (httpx.HTTPError, KeyError, ValueError, TypeError, StopIteration):
            pass
    mood = "pensamiento" if clip.get("type") == "thought" else "neutral"
    for pattern, name in [(r"susurr|en voz baja", "susurro"), (r"miedo|tembl|terror", "miedo"),
                          (r"llor|triste|pena", "triste"), (r"feliz|sonri|alegr", "alegre"),
                          (r"…|\.\.\.", "suspenso"), ("[!¡]", "emocionado"), ("[?¿]", "serio")]:
        if re.search(pattern, text, re.I):
            mood = name
            break
    return {**next(a for a in ATTITUDES if a["id"] == mood),
            "pause": 0.8 if mood == "suspenso" else 0.35, "source": "Reglas locales"}


@app.post("/api/projects/{project_id}/generate")
async def generate_all(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    clip_ids = payload.get("clipIds")
    missing_only = bool(payload.get("missingOnly", True))
    targets = [
        clip for clip in project["clips"]
        if str(clip.get("text") or "").strip() and (clip_ids is None or clip.get("id") in clip_ids)
        and not clip.get("locked")
        and (not missing_only or clip.get("status") != "ready")
    ]
    generated = 0
    errors = []
    for clip in targets:
        try:
            result = await generate_clip(project_id, clip["id"])
        except HTTPException as exc:
            errors.append({"clipId": clip["id"], "error": str(exc.detail)})
            continue
        if result.get("status") == "ready":
            generated += 1
        else:
            errors.append({"clipId": clip["id"], "error": result.get("error")})
    return {"generated": generated, "errors": errors, "project": load_project(project_id)}


@app.post("/api/projects/{project_id}/audio", status_code=201)
async def upload_audio(
    project_id: str,
    request: Request,
    trackId: str = Query(...),
    start: float = Query(0.0),
    name: str = Query("audio.wav"),
) -> dict:
    raw = await request.body()
    project = load_project(project_id)
    track = find_track(project, trackId)
    if len(raw) < 100:
        raise HTTPException(400, "Audio vacío")
    try:
        data, rate = read_wav_bytes(raw)
    except Exception as exc:
        raise HTTPException(400, f"WAV inválido: {exc}") from exc
    data = resample(data, rate)
    filename = f"{project_id}_upload_{uuid.uuid4().hex[:8]}.wav"
    write_wav(AUDIO_DIR / filename, data)
    clip_type = {"voice": "dialogue", "ambience": "ambience", "music": "music", "sfx": "sfx"}.get(track["kind"], "sfx")
    clip = {
        "id": new_id("clip"),
        "trackId": trackId,
        "type": clip_type,
        "characterId": None,
        "text": name,
        "voice": None,
        "language": project.get("language", "es"),
        "attitude": "neutral",
        "speed": 1.0,
        "seed": 42,
        "start": max(0.0, round(float(start), 2)),
        "sourceDuration": round(len(data) / SR, 3),
        "trimStart": 0.0,
        "trimEnd": 0.0,
        "duration": round(len(data) / SR, 3),
        "volume": 1.0,
        "fadeIn": 0.0,
        "fadeOut": 0.0,
        "audio": filename,
        "peaks": peaks_of(data),
        "status": "ready",
        "error": None,
        "locked": False,
    }
    clip["audioSignature"] = rerender_module.clip_signature(clip)
    project["clips"].append(clip)
    save_project(project)
    return clip


@app.get("/api/projects/{project_id}/issues")
async def export_issues(project_id: str):
    return render_module.issues(load_project(project_id), AUDIO_DIR)


@app.post("/api/projects/{project_id}/render")
async def render_project(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    preset = str(payload.get("loudness") or "none").lower()
    if preset not in loudness_module.PRESETS:
        raise HTTPException(400, f"Preset de sonoridad desconocido: {preset}")
    apply_ducking_override(project, payload)
    try:
        draft = payload.get("draft") is True
        mix, report = await asyncio.to_thread(render_module.render_mix, project, AUDIO_DIR, preset, draft=draft)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    duration = round(len(mix) / SR, 2)
    filename = f"{project_id}_borrador.wav" if draft else f"{project_id}_mix.wav"
    path = EXPORT_DIR / filename
    temp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    try:
        await asyncio.to_thread(write_wav, temp, mix)
        if not draft and load_project(project_id).get("revision") != project.get("revision"):
            raise HTTPException(409, "El proyecto cambió. Vuelve a exportarlo.")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    result = {
        "url": f"/api/audio/{filename}",
        "filename": filename,
        "duration": duration,
        "size": (EXPORT_DIR / filename).stat().st_size,
    }
    result.update(report)
    if draft or load_project(project_id).get("revision") != project.get("revision"):
        return result
    project["lastRender"] = {
        "filename": filename,
        "url": result["url"],
        "duration": duration,
        "loudnessPreset": result.get("loudnessPreset"),
        "lufs": result.get("lufs"),
        "generatedAt": now_iso(),
    }
    save_project(project, rendered=True)
    return result


@app.get("/api/projects/{project_id}/subtitles")
async def export_subtitles(project_id: str, format: str = Query("srt")) -> Response:
    project = load_project(project_id)
    fmt = str(format or "srt").lower()
    if fmt == "srt":
        content = build_srt(project)
    elif fmt == "vtt":
        content = build_vtt(project)
    else:
        raise HTTPException(400, "Formato no soportado (usa srt o vtt)")
    return Response(content, media_type="text/plain; charset=utf-8")


@app.post("/api/projects/{project_id}/clips/{clip_id}/split", status_code=201)
async def split_clip(project_id: str, clip_id: str, payload: dict = Body(...)) -> dict:
    project = load_project(project_id)
    clip = find_clip(project, clip_id)
    if clip.get("locked"):
        raise HTTPException(409, "El clip está bloqueado; desbloquéalo para dividirlo")
    if "at" not in payload:
        raise HTTPException(400, "Falta el segundo de corte 'at'")
    at = float(payload["at"])
    original = dict(clip)
    start = float(original.get("start", 0))
    duration = float(original.get("duration", 0))
    if at <= start + 0.05 or at >= start + duration - 0.05:
        raise HTTPException(400, "El corte debe estar dentro del clip")
    offset = at - start
    ratio = offset / duration if duration > 0 else 0.5
    words = str(original.get("text") or "").split()
    if len(words) > 1:
        cut = min(max(1, int(round(len(words) * ratio))), len(words) - 1)
        left_text = " ".join(words[:cut])
        right_text = " ".join(words[cut:])
    else:
        left_text = str(original.get("text") or "")
        right_text = left_text

    left = clip
    right = {**original}
    right["id"] = new_id("clip")
    right["start"] = round(at, 3)
    right["duration"] = round(duration - offset, 3)
    right["text"] = right_text
    right["fadeIn"] = 0.0
    left["text"] = left_text
    left["duration"] = round(offset, 3)
    left["fadeOut"] = 0.0

    if original.get("audio"):
        source_duration = float(original.get("sourceDuration", duration))
        old_trim_start = float(original.get("trimStart", 0))
        old_trim_end = float(original.get("trimEnd", 0))
        split_point = old_trim_start + offset
        left["trimEnd"] = round(max(0.0, source_duration - split_point), 3)
        right["trimStart"] = round(split_point, 3)
        right["trimEnd"] = old_trim_end
    else:
        left["trimStart"] = 0.0
        left["trimEnd"] = 0.0
        left["sourceDuration"] = round(offset, 3)
        right["trimStart"] = 0.0
        right["trimEnd"] = 0.0
        right["sourceDuration"] = round(duration - offset, 3)

    for part in (left, right):
        part["approved"] = False
        if original.get("audio") and not rerender_module.is_changed(original, project):
            part["spokenText"] = rerender_module.spoken_text(project, part)
            part["audioSignature"] = rerender_module.clip_signature(part)
    project["clips"].append(right)
    save_project(project)
    return {"left": left, "right": right}


@app.post("/api/projects/{project_id}/clips/{clip_id}/transfer", status_code=201)
async def transfer_clip(project_id: str, clip_id: str, payload: dict = Body(...)) -> dict:
    """Move or copy a clip (with its audio) to another project."""
    source = load_project(project_id)
    clip = find_clip(source, clip_id)
    target_id = str(payload.get("targetProjectId") or "").strip()
    if not target_id:
        raise HTTPException(400, "Falta targetProjectId")
    if target_id == project_id:
        raise HTTPException(400, "El proyecto destino debe ser diferente")
    target = load_project(target_id)
    mode = str(payload.get("mode") or "move").lower()
    if mode not in ("move", "copy"):
        raise HTTPException(400, "mode debe ser move o copy")

    track_id = clip.get("trackId")
    target_tracks = {track["id"]: track for track in target.get("tracks", [])}
    if track_id not in target_tracks:
        source_track = next((t for t in source.get("tracks", []) if t.get("id") == track_id), None)
        kind = source_track.get("kind") if source_track else "voice"
        match = next((t for t in target.get("tracks", []) if t.get("kind") == kind), None)
        track_id = (match or {}).get("id") or "track_voice"

    new_clip = {**clip}
    new_clip["id"] = new_id("clip")
    new_clip["trackId"] = track_id
    if payload.get("start") is not None:
        new_clip["start"] = max(0.0, round(float(payload["start"]), 3))
    target.setdefault("clips", []).append(new_clip)
    save_project(target)

    if mode == "move":
        source["clips"] = [c for c in source["clips"] if c.get("id") != clip_id]
        save_project(source)
    return {"mode": mode, "clip": new_clip}


@app.post("/api/projects/{project_id}/preflight")
async def preflight_project(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    preset = str(payload.get("loudness") or "none").lower()
    if preset not in loudness_module.PRESETS:
        raise HTTPException(400, f"Preset de sonoridad desconocido: {preset}")
    apply_ducking_override(project, payload)
    try:
        mix, report = render_module.render_mix(project, AUDIO_DIR, preset)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    result = preflight_module.check_acx(mix, SR, bit_depth=16, channels=1)
    result["render"] = report
    return result


@app.get("/api/projects/{project_id}/reader")
async def project_reader(project_id: str) -> dict:
    """Return the ordered script with speakers, emotions and sync timing."""
    project = load_project(project_id)
    characters = project.get("characters", [])
    by_id = {c.get("id"): c for c in characters}
    attitude_labels = {item["id"]: item["label"] for item in ATTITUDES}
    voice_types = {"dialogue", "narration", "thought"}
    source = sorted(
        [
            clip for clip in project.get("clips", [])
            if clip.get("type") in voice_types and str(clip.get("text") or "").strip()
        ],
        key=lambda c: float(c.get("start", 0)),
    )
    lines = []
    for index, clip in enumerate(source, 1):
        character = by_id.get(clip.get("characterId")) or {}
        attitude = str(clip.get("attitude") or "neutral")
        speaker = character.get("name")
        if not speaker:
            speaker = "Narrador" if clip.get("type") == "narration" else "Voz"
        lines.append({
            "index": index,
            "id": clip.get("id"),
            "start": round(float(clip.get("start", 0)), 3),
            "duration": round(float(clip.get("duration", 0)), 3),
            "end": round(float(clip.get("start", 0)) + float(clip.get("duration", 0)), 3),
            "text": str(clip.get("text") or "").strip(),
            "type": clip.get("type"),
            "characterId": clip.get("characterId"),
            "speaker": speaker,
            "speakerColor": character.get("color") or "#38bdf8",
            "emotion": attitude,
            "emotionLabel": attitude_labels.get(attitude, attitude),
            "audio": clip.get("audio"),
            "status": clip.get("status"),
        })
    mix = None
    last = project.get("lastRender") if isinstance(project.get("lastRender"), dict) else None
    if last and last.get("filename") and (EXPORT_DIR / Path(str(last["filename"])).name).exists():
        mix = {
            "filename": Path(str(last["filename"])).name,
            "url": f"/api/audio/{Path(str(last['filename'])).name}",
            "duration": float(last.get("duration") or 0),
        }
    return {
        "projectId": project_id,
        "title": project.get("title", "Sin título"),
        "description": project.get("description", ""),
        "language": project.get("language", "es"),
        "mix": mix,
        "characters": [
            {
                "id": c.get("id"),
                "name": c.get("name"),
                "color": c.get("color") or "#38bdf8",
                "notes": c.get("notes") or "",
            }
            for c in characters
        ],
        "lines": lines,
        "duration": max([line["end"] for line in lines] or [0.0]),
    }


@app.get("/api/projects/{project_id}/chapters")
async def project_chapters(project_id: str) -> dict:
    project = load_project(project_id)
    return {"projectId": project_id, "chapters": chapters_module.detect_chapters(project)}


@app.post("/api/projects/{project_id}/package")
async def project_package(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    preset = str(payload.get("loudness") or "none").lower()
    if preset not in loudness_module.PRESETS:
        raise HTTPException(400, f"Preset de sonoridad desconocido: {preset}")
    chapters_payload = payload.get("chapters")
    if isinstance(chapters_payload, list):
        project["chapters"] = chapters_payload
    apply_ducking_override(project, payload)
    try:
        with tempfile.TemporaryDirectory(dir=EXPORT_DIR) as folder:
            manifest = await asyncio.to_thread(chapters_module.export_package, project, AUDIO_DIR, Path(folder), preset)
            if load_project(project_id).get("revision") != project.get("revision"):
                raise HTTPException(409, "El proyecto cambió. Vuelve a exportarlo.")
            for item in manifest["files"]:
                name = Path(item["name"]).name
                (Path(folder) / name).replace(EXPORT_DIR / name)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    for item in manifest.get("files", []):
        item["url"] = f"/api/audio/{item['name']}"
    return manifest


@app.get("/api/audio/{filename}")
async def get_audio(filename: str) -> FileResponse:
    name = Path(filename).name
    suffix = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    media_type = {
        "wav": "audio/wav",
        "mp3": "audio/mpeg",
        "m4b": "audio/mp4",
        "m4a": "audio/mp4",
        "json": "application/json",
    }.get(suffix, "application/octet-stream")
    for folder in (AUDIO_DIR, EXPORT_DIR):
        path = folder / name
        if path.exists():
            return FileResponse(path, media_type=media_type, filename=name)
    raise HTTPException(404, "Audio no encontrado")


@app.post("/api/projects/{project_id}/rerender")
async def rerender_project_endpoint(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    payload = payload if isinstance(payload, dict) else {}
    include_pending = bool(payload.get("includePending", False))
    clip_ids = payload.get("clipIds") if isinstance(payload.get("clipIds"), list) else None
    plan = rerender_module.plan_rerender(project, include_pending, clip_ids)
    if payload.get("preview", True):
        return {"projectId": project_id, "plan": plan}
    generated = 0
    errors: list[dict] = []
    results: list[dict] = []
    for target in plan["targets"]:
        clip_id = target["clipId"]
        current = load_project(project_id)
        clip = next((c for c in current["clips"] if c.get("id") == clip_id), None)
        if not clip or clip.get("locked"):
            results.append({"clipId": clip_id, "status": "skipped"})
            continue
        try:
            result = await generate_clip(project_id, clip_id)
        except HTTPException as exc:
            result = {"status": "error", "error": str(exc.detail)}
        if result.get("status") == "ready":
            generated += 1
            results.append({"clipId": clip_id, "status": "ready"})
        else:
            errors.append({"clipId": clip_id, "error": result.get("error")})
            results.append({"clipId": clip_id, "status": result.get("status") or "error"})
    project = load_project(project_id)
    return {
        "projectId": project_id,
        "plan": plan,
        "generated": generated,
        "errors": errors,
        "results": results,
        "project": project,
    }


@app.post("/api/projects/{project_id}/qa")
async def qa_project_endpoint(project_id: str, payload: dict = Body(default={})) -> dict:
    project = load_project(project_id)
    payload = payload if isinstance(payload, dict) else {}
    transcripts = payload.get("transcripts") if isinstance(payload.get("transcripts"), dict) else {}
    try:
        threshold = float(payload.get("werThreshold", qa_module.DEFAULT_WER_THRESHOLD))
    except (TypeError, ValueError):
        threshold = qa_module.DEFAULT_WER_THRESHOLD
    threshold = max(0.0, min(1.0, threshold))
    report = qa_module.qa_project(project, AUDIO_DIR, transcripts, threshold)
    result: dict[str, Any] = {"projectId": project_id, "report": report, "retries": []}

    if payload.get("retry") and report["issues"]:
        try:
            max_retries = int(payload.get("maxRetries", 1) or 1)
        except (TypeError, ValueError):
            max_retries = 1
        max_retries = max(1, min(3, max_retries))
        for issue in report["issues"]:
            project = load_project(project_id)
            clip = next((c for c in project["clips"] if c.get("id") == issue["clipId"]), None)
            if not clip or not str(clip.get("text") or "").strip():
                continue
            before_clip = dict(clip)
            old_path = AUDIO_DIR / clip["audio"] if clip.get("audio") else None
            old_bytes = old_path.read_bytes() if old_path and old_path.exists() else None
            before_score = float(issue.get("score") or 0.0)
            entry: dict[str, Any] = {
                "clipId": clip["id"],
                "before": {"status": issue["status"], "score": before_score},
                "after": None,
                "attempts": 0,
                "improved": False,
            }
            for attempt in range(1, max_retries + 1):
                entry["attempts"] = attempt
                await generate_clip(project_id, clip["id"])
                project = load_project(project_id)
                current = find_clip(project, clip["id"])
                transcript = transcripts.get(clip["id"]) or current.get("transcript")
                evaluation = qa_module.evaluate_clip(current, AUDIO_DIR, transcript, threshold)
                new_score = float(evaluation.get("score") or 0.0)
                entry["after"] = {"status": evaluation["status"], "score": new_score}
                better_status = evaluation["status"] == "ok" and issue["status"] != "ok" and new_score >= before_score
                if evaluation["status"] not in ("missing", "error") and (new_score > before_score + 1e-6 or better_status):
                    entry["improved"] = True
                    break
                # Restore the best take (previous audio and clip fields).
                new_audio = current.get("audio")
                for key, value in before_clip.items():
                    current[key] = value
                if old_bytes is not None and old_path is not None:
                    old_path.write_bytes(old_bytes)
                elif new_audio and new_audio != before_clip.get("audio") and not audio_in_use(new_audio):
                    (AUDIO_DIR / new_audio).unlink(missing_ok=True)
            save_project(project)
            result["retries"].append(entry)
        project = load_project(project_id)
        result["report"] = qa_module.qa_project(project, AUDIO_DIR, transcripts, threshold)
    return result


@app.post("/api/projects/import-book", status_code=201)
async def import_book_endpoint(
    request: Request,
    filename: str = Query(...),
    title: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    preview: bool = Query(False),
) -> dict:
    """Import an EPUB or DOCX file: chapters, characters, proposed cast and lines."""
    raw = await request.body()
    if not raw:
        raise HTTPException(400, "Archivo vacío")
    if len(raw) > 60 * 1024 * 1024:
        raise HTTPException(400, "Archivo demasiado grande (máximo 60 MB)")
    name = Path(filename).name
    if Path(name).suffix.lower() not in importers_module.SUPPORTED_EXTENSIONS:
        raise HTTPException(400, "Formato no soportado: usa .epub o .docx")
    try:
        data = importers_module.import_book(
            raw, name, language=language, voice_names=FALLBACK_VOICES, title=title,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if preview:
        return JSONResponse(data, status_code=200)
    project = new_project(
        data["title"], data["language"], f"Importado desde {data['format'].upper()}",
    )
    character_ids: dict[str, str] = {}
    for index, item in enumerate(data["characters"]):
        character = {
            "id": new_id("char"),
            "name": item["name"],
            "voice": item["voice"],
            "language": item.get("language") or data["language"],
            "attitude": item.get("attitude") or "neutral",
            "speed": float(item.get("speed") or 1.0),
            "color": COLORS[index % len(COLORS)],
            "notes": item.get("notes") or "",
        }
        project["characters"].append(character)
        character_ids[item["name"]] = character["id"]
    for item in data["clips"]:
        character_id = character_ids.get(item.get("character"))
        character = find_character(project, character_id)
        project["clips"].append({
            "id": new_id("clip"),
            "trackId": "track_voice",
            "type": item.get("type") or "narration",
            "characterId": character_id,
            "text": item["text"],
            "voice": (character or {}).get("voice"),
            "language": item.get("language") or data["language"],
            "attitude": item.get("attitude") or "neutral",
            "speed": float(item.get("speed") or 1.0),
            "seed": 42,
            "start": float(item.get("start") or 0.0),
            "sourceDuration": float(item.get("sourceDuration") or item.get("duration") or 1.2),
            "trimStart": 0.0,
            "trimEnd": 0.0,
            "duration": float(item.get("duration") or 1.2),
            "volume": float(item.get("volume") if item.get("volume") is not None else 1.0),
            "fadeIn": 0.0,
            "fadeOut": 0.0,
            "audio": None,
            "peaks": [],
            "status": "idle",
            "error": None,
        })
    project["chapters"] = [
        {"id": new_id("chap"), "title": chapter["title"], "start": float(chapter["start"])}
        for chapter in data["chapters"]
    ]
    saved = save_project(project)
    return {
        **saved,
        "import": {
            "format": data["format"],
            "stats": data["stats"],
            "warnings": data["warnings"],
        },
    }


@app.post("/api/projects/import-script", status_code=201)
async def import_script(payload: dict = Body(...)) -> dict:
    script = payload.get("script") if isinstance(payload.get("script"), dict) else payload
    if not isinstance(script, dict) or not script.get("lineas"):
        raise HTTPException(400, "El guion necesita una lista 'lineas'")
    title = str(payload.get("title") or script.get("titulo") or "Guion importado")
    project = new_project(title, str(script.get("idioma_principal") or "es"), str(script.get("descripcion") or ""))
    palette = COLORS
    character_map: dict[str, str] = {}
    for index, (key, data) in enumerate((script.get("personajes") or {}).items()):
        character = {
            "id": new_id("char"),
            "name": data.get("nombre") or key,
            "voice": data.get("voz") or "Ximena_es_F_1",
            "language": data.get("lang") or project["language"],
            "attitude": "neutral",
            "speed": float(data.get("speed") or 1.0),
            "color": palette[index % len(palette)],
            "notes": data.get("descripcion") or "",
        }
        project["characters"].append(character)
        character_map[key] = character["id"]
    pause_same = float(script.get("pausa_misma_voz", 0.30))
    pause_change = float(script.get("pausa_cambio_voz", 0.55))
    cursor = 0.4
    previous_character = None
    for line in script["lineas"]:
        text = str(line.get("texto") or "").strip()
        if not text:
            continue
        kind = line.get("tipo", "dialogo")
        character_id = character_map.get(line.get("personaje"))
        character = find_character(project, character_id)
        duration = estimate_duration(text)
        clip = {
            "id": new_id("clip"),
            "trackId": "track_voice",
            "type": {"narracion": "narration", "pensamiento": "thought"}.get(kind, "dialogue"),
            "characterId": character_id,
            "text": text,
            "voice": (character or {}).get("voice"),
            "language": (character or {}).get("language") or project["language"],
            "attitude": line.get("actitud") or {"narracion": "narracion", "pensamiento": "pensamiento"}.get(kind, "neutral"),
            "speed": float((character or {}).get("speed") or 1.0) * (0.9 if kind == "pensamiento" else 1.0),
            "seed": 42,
            "start": round(cursor, 2),
            "sourceDuration": duration,
            "trimStart": 0.0,
            "trimEnd": 0.0,
            "duration": duration,
            "volume": 0.72 if kind == "pensamiento" else 1.0,
            "fadeIn": 0.0,
            "fadeOut": 0.0,
            "audio": None,
            "peaks": [],
            "status": "idle",
            "error": None,
        }
        project["clips"].append(clip)
        cursor += duration
        if kind == "pensamiento":
            cursor += 0.22
        elif previous_character == character_id:
            cursor += pause_same
        else:
            cursor += pause_change
        previous_character = character_id
    total = cursor
    for entry in script.get("fondo") or []:
        text = str(entry.get("texto") or "").strip()
        if not text:
            continue
        character_id = character_map.get(entry.get("personaje"))
        character = find_character(project, character_id)
        duration = estimate_duration(text)
        project["clips"].append({
            "id": new_id("clip"),
            "trackId": "track_ambience",
            "type": "ambience",
            "characterId": character_id,
            "text": text,
            "voice": (character or {}).get("voice"),
            "language": (character or {}).get("language") or project["language"],
            "attitude": "neutral",
            "speed": float((character or {}).get("speed") or 1.0),
            "seed": 42,
            "start": round(float(entry.get("posicion", 0.0)) * total, 2),
            "sourceDuration": duration,
            "trimStart": 0.0,
            "trimEnd": 0.0,
            "duration": duration,
            "volume": float((character or {}).get("gain") or 0.2),
            "fadeIn": 0.2,
            "fadeOut": 0.4,
            "audio": None,
            "peaks": [],
            "status": "idle",
            "error": None,
        })
    return save_project(project)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "studio.server:app",
        host=os.getenv("STUDIO_HOST", "127.0.0.1"),
        port=int(os.getenv("STUDIO_PORT", "8787")),
        reload=False,
    )
