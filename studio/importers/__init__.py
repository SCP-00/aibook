"""Book importers for AIbook Studio.

Supported formats:
- EPUB (spine + TOC/nav/NCX chapters)
- DOCX (heading styles and "Capítulo N" titles)

The importer parses the file, splits narration and dialogue, detects characters
and proposes a cast with ZONOS voices. It returns plain data that the API turns
into a project (characters, clips and manual chapters).
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from . import cast as cast_module
from .common import clean_text, word_count
from .docx import parse_docx
from .epub import parse_epub

__all__ = ["parse_book", "import_book", "detect_cast", "propose_cast", "build_import"]

SUPPORTED_EXTENSIONS = {".epub", ".docx"}
PAUSE_START = 0.4
PAUSE_SAME = 0.25
PAUSE_CHANGE = 0.45
PAUSE_CHAPTER = 0.8


def parse_book(data: bytes, filename: str) -> dict:
    """Parse EPUB/DOCX bytes into {title, language, chapters, warnings}."""
    suffix = Path(str(filename or "")).suffix.lower()
    if suffix == ".epub":
        return parse_epub(data)
    if suffix == ".docx":
        return parse_docx(data)
    raise ValueError("Formato no soportado: usa .epub o .docx")


def detect_cast(chapters: list[dict]) -> dict:
    return cast_module.analyze(chapters)


def propose_cast(characters: list[dict], language: str = "es",
                 voice_names: Optional[list[str]] = None) -> dict:
    return cast_module.propose_cast(characters, language, voice_names)


def estimate_duration(text: str) -> float:
    words = word_count(text)
    return round(max(1.2, words / 2.6 + 0.35), 2)


def import_book(data: bytes, filename: str, language: Optional[str] = None,
                voice_names: Optional[list[str]] = None,
                title: Optional[str] = None) -> dict:
    """Parse a book and return the full import payload.

    Payload:
    {
      title, format, language, stats, warnings,
      chapters: [{title, start}],
      characters: [{name, voice, language, attitude, speed, notes, narrator?, lines, mentions}],
      clips: [{chapter, trackId, type, character, text, start, duration, attitude, speed, volume, ...}]
    }
    """
    doc = parse_book(data, filename)
    detected_language = str(doc.get("language") or "").split("-")[0].lower()
    supported = cast_module.DEFAULT_VOICES
    lang = (language or "").split("-")[0].lower()
    if not lang:
        lang = detected_language if detected_language in supported else "es"
    if lang not in supported:
        lang = "es"

    analysis = detect_cast(doc["chapters"])
    proposal = propose_cast(analysis["characters"], lang, voice_names)
    narrator = proposal["narrator"]
    cast = proposal["characters"]
    warnings = list(doc.get("warnings") or []) + list(proposal.get("warnings") or [])

    voice_by_name = {narrator["name"]: narrator["voice"]}
    for item in cast:
        voice_by_name[item["name"]] = item["voice"]

    clips: list[dict] = []
    chapters: list[dict] = []
    cursor = PAUSE_START
    current_chapter = -1
    previous_speaker: Optional[str] = None

    for line in analysis["lines"]:
        chapter_index = int(line.get("chapter", 0))
        if chapter_index != current_chapter:
            if current_chapter >= 0:
                cursor += PAUSE_CHAPTER
            current_chapter = chapter_index
            chapters.append({
                "title": str(line.get("chapterTitle") or f"Capítulo {chapter_index + 1}"),
                "start": 0.0 if not chapters else round(cursor, 2),
            })
            previous_speaker = None
        kind = line["type"]
        speaker = line.get("speaker")
        if kind == "dialogue":
            if speaker:
                character_name = speaker
            else:
                character_name = "Voz"
                if "Voz" not in voice_by_name:
                    voice_by_name["Voz"] = narrator["voice"]
                    warnings.append("Hay diálogo sin hablante claro; se asigna al personaje 'Voz'")
            speed = 1.0
            attitude = "neutral"
            volume = 1.0
            clip_type = "dialogue"
        else:
            character_name = narrator["name"]
            speed = 1.0
            attitude = "narracion"
            volume = 1.0
            clip_type = "narration"
        duration = estimate_duration(line["text"])
        clips.append({
            "chapter": line.get("chapterTitle") or f"Capítulo {chapter_index + 1}",
            "trackId": "track_voice",
            "type": clip_type,
            "character": character_name,
            "text": line["text"],
            "start": round(cursor, 2),
            "sourceDuration": duration,
            "trimStart": 0.0,
            "trimEnd": 0.0,
            "duration": duration,
            "attitude": attitude,
            "speed": speed,
            "volume": volume,
            "fadeIn": 0.0,
            "fadeOut": 0.0,
            "language": lang,
        })
        cursor += duration
        current_speaker = character_name
        if kind == "dialogue" and previous_speaker and previous_speaker != current_speaker:
            cursor += PAUSE_CHANGE
        else:
            cursor += PAUSE_SAME
        previous_speaker = current_speaker

    characters = [{**narrator, "narrator": True}, *cast]
    # Add fallback "Voz" character when unattributed dialogue exists.
    if "Voz" in voice_by_name and not any(item["name"] == "Voz" for item in characters):
        characters.append({
            "name": "Voz",
            "voice": voice_by_name["Voz"],
            "language": lang,
            "attitude": "neutral",
            "speed": 1.0,
            "notes": "Diálogo sin hablante claro",
            "lines": sum(1 for clip in clips if clip["character"] == "Voz"),
            "mentions": 0,
            "narrator": False,
        })

    total_words = sum(word_count(clip["text"]) for clip in clips)
    title_value = clean_text(title or "") or doc.get("title") or Path(str(filename)).stem or "Libro importado"
    return {
        "title": title_value,
        "format": Path(str(filename)).suffix.lower().lstrip("."),
        "language": lang,
        "stats": {
            "chapters": len(chapters),
            "characters": len(cast),
            "lines": len(clips),
            "words": total_words,
        },
        "warnings": warnings,
        "chapters": chapters,
        "characters": characters,
        "clips": clips,
    }
