"""Synthetic voice labels and compliance metadata for AIbook Studio.

Per-project settings live in project["compliance"]:
    enabled, voiceType ("synthetic" | "cloned"), disclosure, author, publisher,
    rights, contact

Pure module: no API or disk access. chapters.py uses document(), notice_text()
and tags() to add metadata and the synthetic voice notice to the exported
package. server.py stores the settings and exposes the API routes.
"""
from __future__ import annotations

from datetime import datetime, timezone

GENERATOR = "AIbook Studio"
MODEL = "ZONOS3-Mini"
VOICE_TYPES = {"synthetic": "Voz sintética", "cloned": "Voz clonada"}
DEFAULT_DISCLOSURE = (
    "Este audiolibro fue narrado con voces sintéticas generadas por inteligencia artificial."
)
MAX_TEXT = 2000

DEFAULT_SETTINGS = {
    "enabled": True,
    "voiceType": "synthetic",
    "disclosure": DEFAULT_DISCLOSURE,
    "author": "",
    "publisher": "",
    "rights": "",
    "contact": "",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on", "si", "sí")
    return bool(value)


def normalize_settings(raw) -> dict:
    """Return validated compliance settings with defaults."""
    data = raw if isinstance(raw, dict) else {}
    defaults = DEFAULT_SETTINGS
    voice_type = str(data.get("voiceType") or defaults["voiceType"]).strip().lower()
    if voice_type not in VOICE_TYPES:
        voice_type = defaults["voiceType"]

    def text(key: str) -> str:
        value = data.get(key, defaults.get(key, ""))
        return str(value or "").strip()[:MAX_TEXT]

    disclosure = text("disclosure") or DEFAULT_DISCLOSURE
    return {
        "enabled": _bool(data.get("enabled", defaults["enabled"]), defaults["enabled"]),
        "voiceType": voice_type,
        "disclosure": disclosure,
        "author": text("author"),
        "publisher": text("publisher"),
        "rights": text("rights"),
        "contact": text("contact"),
    }


def get_settings(project) -> dict:
    if not isinstance(project, dict):
        return normalize_settings({})
    return normalize_settings(project.get("compliance"))


def disclosure_text(project) -> str:
    """Active synthetic voice notice, or empty when disabled."""
    settings = get_settings(project)
    return settings["disclosure"] if settings["enabled"] else ""


def project_duration(project) -> float:
    ends = [
        float(clip.get("start", 0)) + float(clip.get("duration", 0))
        for clip in (project or {}).get("clips", [])
    ]
    return round(max(ends or [0.0]), 2)


def document(project, chapters=None, duration=None, generated_at=None) -> dict:
    """Compliance metadata document for JSON sidecar and package manifest."""
    project = project if isinstance(project, dict) else {}
    settings = get_settings(project)
    notice = disclosure_text(project)
    chapter_count = len(chapters) if isinstance(chapters, list) else 0
    total = project_duration(project) if duration is None else float(duration)
    title = str(project.get("title") or "Audiolibro").strip() or "Audiolibro"
    return {
        "projectId": project.get("id"),
        "title": title,
        "author": settings["author"] or None,
        "publisher": settings["publisher"] or None,
        "rights": settings["rights"] or None,
        "contact": settings["contact"] or None,
        "language": str(project.get("language") or "es").split("-")[0],
        "duration": round(max(0.0, total), 2),
        "chapterCount": chapter_count,
        "syntheticVoice": {
            "enabled": settings["enabled"],
            "voiceType": settings["voiceType"],
            "label": VOICE_TYPES[settings["voiceType"]],
            "model": MODEL,
            "generator": GENERATOR,
            "disclosure": settings["disclosure"],
            "notice": notice,
        },
        "generatedAt": generated_at or now_iso(),
    }


def notice_text(project, chapters=None, duration=None, generated_at=None) -> str:
    """Plain text notice for the exported package. Empty when disabled."""
    doc = document(project, chapters, duration, generated_at)
    voice = doc["syntheticVoice"]
    if not voice.get("notice"):
        return ""
    lines = [voice["notice"], "", f"Título: {doc['title']}"]
    for label, key in (
        ("Autor", "author"), ("Editorial", "publisher"),
        ("Derechos", "rights"), ("Contacto", "contact"),
    ):
        if doc.get(key):
            lines.append(f"{label}: {doc[key]}")
    lines.append(f"Voz: {voice['label']} ({voice['model']})")
    lines.append(f"Generado con: {voice['generator']}")
    if doc.get("generatedAt"):
        lines.append(f"Fecha: {doc['generatedAt']}")
    return "\n".join(lines) + "\n"


def tags(project, chapters=None, duration=None) -> dict:
    """Metadata tags (ID3 / ffmetadata) with the synthetic voice label."""
    doc = document(project, chapters, duration)
    voice = doc["syntheticVoice"]
    result = {
        "title": doc["title"],
        "album": doc["title"],
        "artist": doc["author"] or GENERATOR,
        "genre": "Audiobook",
        "encoded_by": f"{GENERATOR} ({voice['model']})",
    }
    if doc.get("publisher"):
        result["publisher"] = doc["publisher"]
    if doc.get("rights"):
        result["copyright"] = doc["rights"]
    if voice.get("notice"):
        result["comment"] = voice["notice"]
        result["description"] = voice["notice"]
    return result


def check_compliance(project) -> dict:
    """Quick review of the compliance settings before export."""
    settings = get_settings(project)
    checks = [
        {
            "id": "disclosure", "label": "Aviso de voz sintética",
            "status": "pass" if (not settings["enabled"] or settings["disclosure"]) else "fail",
            "target": "Texto de aviso presente",
            "value": settings["disclosure"][:160] if settings["enabled"] else "Desactivado",
        },
        {
            "id": "voiceType", "label": "Tipo de voz",
            "status": "pass", "target": "Sintética o clonada",
            "value": VOICE_TYPES[settings["voiceType"]],
        },
        {
            "id": "author", "label": "Autor",
            "status": "pass" if settings["author"] else "warn",
            "target": "Autor declarado",
            "value": settings["author"] or "Sin autor",
        },
        {
            "id": "rights", "label": "Derechos",
            "status": "pass" if settings["rights"] else "warn",
            "target": "Derechos declarados",
            "value": settings["rights"] or "Sin derechos",
        },
    ]
    return {
        "passed": all(item["status"] == "pass" for item in checks),
        "enabled": settings["enabled"],
        "checks": checks,
        "warnings": [item["id"] for item in checks if item["status"] == "warn"],
    }
