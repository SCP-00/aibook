"""Regenerate only changed lines and protect locked clips for AIbook Studio.

Independent module:
- clip_signature(clip): hash of the fields that affect the generated audio
- is_changed(clip): True when the clip audio is stale or its signature differs
- plan_rerender(project, include_pending=False, clip_ids=None): preview targets,
  skipped clips and estimated cost
- lock helpers: locked clips are skipped and protected by the API

The API stores clip["audioSignature"] when audio is generated or replaced and
clip["locked"] = True/False. server.py runs generate_clip for each target.
"""
from __future__ import annotations

import hashlib
import json
from typing import Optional

try:
    from . import pronunciation
except ImportError:  # running as a script from studio/
    import pronunciation

SPEECH_TYPES = {"dialogue", "narration", "thought"}
SIGNATURE_FIELDS = ("text", "voice", "language", "attitude", "speed", "seed")
WORDS_PER_SECOND = 2.6
GENERATION_FACTOR = 1.5  # estimated TTS time relative to audio duration


def clip_signature(clip: dict) -> str:
    """Hash of the fields that change the generated audio."""
    payload = {}
    for field in SIGNATURE_FIELDS:
        value = clip.get(field)
        if field == "text":
            value = " ".join(str(value or "").split())
        elif field == "speed":
            value = round(float(value if value is not None else 1.0), 3)
        elif field == "seed":
            value = int(value if value is not None else 42)
        payload[field] = value
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def is_locked(clip: dict) -> bool:
    return bool(clip.get("locked"))


def spoken_text(project: dict, clip: dict) -> str:
    """Text the TTS engine should say for this clip with the project dictionary."""
    text = str(clip.get("text") or "")
    language = clip.get("language")
    if not language:
        character = next(
            (c for c in project.get("characters", []) if c.get("id") == clip.get("characterId")),
            None,
        )
        language = (character or {}).get("language") or project.get("language") or "es"
    return pronunciation.apply_text(text, pronunciation.get_dictionary(project), language)


def is_changed(clip: dict, project: Optional[dict] = None) -> bool:
    """True when the clip has audio that no longer matches its settings."""
    if not clip.get("audio"):
        return False
    if clip.get("status") == "stale":
        return True
    stored = clip.get("audioSignature")
    if stored and stored != clip_signature(clip):
        return True
    if project is not None and str(clip.get("text") or "").strip():
        expected = spoken_text(project, clip)
        stored_spoken = clip.get("spokenText")
        if stored_spoken is None:
            stored_spoken = str(clip.get("text") or "")
        if " ".join(expected.split()) != " ".join(str(stored_spoken).split()):
            return True
    return False


def estimate_duration(text: str) -> float:
    words = len(str(text or "").split())
    return round(max(1.2, words / WORDS_PER_SECOND + 0.35), 2)


def voice_clips(project: dict) -> list[dict]:
    clips = [
        clip for clip in project.get("clips", [])
        if clip.get("type") in SPEECH_TYPES and str(clip.get("text") or "").strip()
    ]
    clips.sort(key=lambda item: float(item.get("start", 0)))
    return clips


def plan_rerender(
    project: dict,
    include_pending: bool = False,
    clip_ids: Optional[list[str]] = None,
) -> dict:
    """Return targets, skipped clips and cost preview.

    - changed clips: audio exists but text/voice/language/attitude/speed/seed changed
    - pending clips: no audio yet (only included when include_pending=True)
    - locked clips: never regenerated; reported in skipped and summary
    """
    wanted = set(clip_ids) if clip_ids else None
    targets: list[dict] = []
    skipped: list[dict] = []
    counts = {"changed": 0, "pending": 0, "unchanged": 0, "locked": 0}
    characters = 0
    words = 0
    audio_seconds = 0.0

    for clip in voice_clips(project):
        clip_id = clip.get("id")
        if wanted is not None and clip_id not in wanted:
            continue
        text = str(clip.get("text") or "")
        changed = is_changed(clip, project)
        pending = not clip.get("audio")
        if is_locked(clip):
            counts["locked"] += 1
            reason = "Bloqueado"
            if changed:
                reason = "Bloqueado con cambios pendientes"
            elif pending:
                reason = "Bloqueado sin audio"
            skipped.append({"clipId": clip_id, "text": text[:120], "reason": reason, "locked": True})
            continue
        if pending:
            counts["pending"] += 1
            if include_pending:
                duration = estimate_duration(text)
                targets.append({
                    "clipId": clip_id,
                    "text": text[:120],
                    "reason": "Sin audio",
                    "kind": "pending",
                    "duration": duration,
                    "characters": len(text),
                    "words": len(text.split()),
                })
                characters += len(text)
                words += len(text.split())
                audio_seconds += duration
            else:
                skipped.append({"clipId": clip_id, "text": text[:120], "reason": "Sin audio (pendiente)", "locked": False})
            continue
        if changed:
            counts["changed"] += 1
            duration = estimate_duration(text)
            targets.append({
                "clipId": clip_id,
                "text": text[:120],
                "reason": "Cambió el texto o la configuración de voz",
                "kind": "changed",
                "duration": duration,
                "characters": len(text),
                "words": len(text.split()),
            })
            characters += len(text)
            words += len(text.split())
            audio_seconds += duration
        else:
            counts["unchanged"] += 1
            skipped.append({"clipId": clip_id, "text": text[:120], "reason": "Sin cambios", "locked": False})

    audio_seconds = round(audio_seconds, 2)
    return {
        "projectId": project.get("id"),
        "includePending": bool(include_pending),
        "targets": targets,
        "skipped": skipped,
        "summary": {
            "total": counts["changed"] + counts["pending"] + counts["unchanged"] + counts["locked"],
            "changed": counts["changed"],
            "pending": counts["pending"],
            "unchanged": counts["unchanged"],
            "locked": counts["locked"],
            "toGenerate": len(targets),
            "characters": characters,
            "words": words,
            "audioSeconds": audio_seconds,
            "estimatedGenerationSeconds": round(audio_seconds * GENERATION_FACTOR, 1),
        },
    }
