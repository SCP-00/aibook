"""Character detection and cast proposal for imported books.

Finds dialogue lines in quotes, rayas de diálogo (—) and script lines (NOMBRE: texto).
Attributes each dialogue to a speaker through speech verbs and proposes ZONOS voices.
"""
from __future__ import annotations

import re
from typing import Optional

from .common import clean_text, has_letters

SPEECH_VERBS = [
    "dijo", "dice", "decía", "preguntó", "pregunta", "respondió", "responde",
    "contestó", "contesta", "exclamó", "exclama", "gritó", "grita", "susurró",
    "susurra", "murmuró", "murmura", "añadió", "añade", "replicó", "replica",
    "comentó", "comenta", "explicó", "explica", "afirmó", "afirma", "aseguró",
    "señaló", "señala", "continuó", "continúa", "terminó", "termina", "empezó",
    "empieza", "pensó", "piensa", "contestaron", "dijeron", "gritaron",
    "said", "says", "asked", "asks", "replied", "replies", "answered", "answers",
    "shouted", "shouts", "whispered", "whispers", "murmured", "murmurs", "added",
    "adds", "exclaimed", "exclaims", "cried", "cries", "called", "calls",
    "continued", "continues", "explained", "explains", "muttered", "mutters",
    "thought", "thinks",
]

STOP_WORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "pero", "cuando",
    "entonces", "luego", "después", "mientras", "aunque", "porque", "sí", "no",
    "y", "o", "ni", "que", "como", "donde", "cuándo", "cómo", "qué", "quién",
    "quien", "ella", "él", "ellos", "ellas", "esto", "eso", "este", "esta",
    "ese", "esa", "todo", "todos", "todas", "algo", "nada", "nadie", "alguien",
    "yo", "tú", "usted", "ustedes", "nosotros", "the", "a", "an", "but", "when",
    "then", "after", "while", "although", "because", "yes", "he", "she", "they",
    "it", "this", "that", "there", "here", "and", "or", "if", "so", "as", "at",
    "in", "on", "for", "with", "from", "to", "not", "now", "well", "oh", "ah",
    "eh", "bueno", "pues", "claro", "bien", "además", "sin", "con", "por",
    "para", "sobre", "entre", "hasta", "desde", "según", "también", "tampoco",
    "quizá", "tal", "vez", "de", "del", "al", "lo", "le", "les", "se", "su",
    "sus", "mi", "mis", "tu", "tus", "nuestro", "nuestra", "cada", "otro",
    "otra", "mismo", "misma", "primero", "finalmente", "apenas", "mientras",
    "para", "todo", "toda", "mucho", "mucha", "poco", "poca", "tan", "más",
    "menos", "ya", "aún", "aquí", "allí", "ahí", "allá", "hoy", "ayer",
    "mañana", "noche", "día", "capítulo", "capitulo", "chapter", "parte",
    "prólogo", "prologo", "epílogo", "epilogo", "nota", "aviso", "fin",
}
HONORIFICS = {"don", "doña", "señor", "señora", "señorita", "sr", "sra"}
NON_NAME_SCRIPT = {
    "nota", "aviso", "fin", "capítulo", "capitulo", "chapter", "parte",
    "prólogo", "prologo", "epílogo", "epilogo", "resumen", "dedicatoria",
}

NAME = r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+(?:-[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+)?(?:[ \t]+[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+(?:-[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+)?){0,2}"
VERBS = "|".join(sorted((re.escape(v) for v in SPEECH_VERBS), key=len, reverse=True))
NOUN_PREFIX = r"(?:(?:el|la|los|las|un|una|al|a|del|de|con|para|hacia)\s+)?"
HONORIFIC_PREFIX = r"(?:(?:señor|señora|señorita|don|doña|sr\.?|sra\.?)\s+)?"
NAME_GROUP = r"(?P<name>" + NAME + r")"

AFTER_VERB_RE = re.compile(
    r"(?i:(?:le\s+|les\s+)?(?:" + VERBS + r"))\s*[,:]?\s*" + NOUN_PREFIX + HONORIFIC_PREFIX + NAME_GROUP + r"\b"
)
BEFORE_VERB_RE = re.compile(NAME_GROUP + r"\s+(?i:(?:" + VERBS + r"))\b")
AFTER_QUOTE_RE = re.compile(
    r"^[\s,.;:!?—–\-]*(?:y\s+|and\s+)?(?i:(?:le\s+|les\s+)?(?:" + VERBS + r"))\s*[,:]?\s*"
    + NOUN_PREFIX + HONORIFIC_PREFIX + NAME_GROUP + r"\b"
)
SCRIPT_RE = re.compile(r"^([A-ZÁÉÍÓÚÜÑ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ .'\-]{1,28}):\s+(.+)$")
QUOTE_RE = re.compile(r'["“«„]([^"”»“\n]{1,1500})["”»“]')
DASH_RE = re.compile(r"^[—–\-]\s*(.+)$", re.S)
DASH_ATTR_RE = re.compile(
    r"\s*[—–\-]\s*(?i:(?:le\s+|les\s+)?(?:" + VERBS + r"))\s*[,:]?\s*"
    + NOUN_PREFIX + HONORIFIC_PREFIX + r"(?P<name>" + NAME + r")\b"
)
MENTION_RE_CACHE: dict[str, re.Pattern] = {}


def _clean_name(raw: str) -> Optional[str]:
    words = [w for w in str(raw or "").replace(",", " ").split() if w]
    while words and words[-1].lower().strip(".,;:") in STOP_WORDS:
        words.pop()
    if not words:
        return None
    first = words[0].lower().strip(".,;:")
    if first in STOP_WORDS and first not in HONORIFICS:
        return None
    if any(w.lower().strip(".,;:") in SPEECH_VERBS for w in words):
        return None
    if len(words) == 1 and len(words[0]) < 2:
        return None
    return " ".join(words)


def _speaker_from_after(text: str) -> Optional[str]:
    match = AFTER_VERB_RE.search(text)
    return _clean_name(match.group("name")) if match else None


def _speaker_from_before(text: str) -> Optional[str]:
    matches = list(BEFORE_VERB_RE.finditer(text))
    for match in reversed(matches):
        name = _clean_name(match.group("name"))
        if name:
            return name
    return None


def _speaker_from_quote_context(after_text: str, before_text: str) -> Optional[str]:
    match = AFTER_QUOTE_RE.match(after_text[:140])
    if match:
        name = _clean_name(match.group("name"))
        if name:
            return name
    tail = after_text[:160]
    split = re.split(r"(?<=[.!?])\s", tail, maxsplit=1)[0]
    name = _speaker_from_after(split)
    if name:
        return name
    return _speaker_from_before(before_text[-120:])


def _find_mentions(paragraphs: list[str], name: str) -> int:
    pattern = MENTION_RE_CACHE.get(name)
    if pattern is None:
        pattern = re.compile(r"(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ])" + re.escape(name) + r"(?![A-Za-zÁÉÍÓÚÜÑáéíóúüñ])")
        MENTION_RE_CACHE[name] = pattern
    return sum(len(pattern.findall(text)) for text in paragraphs)


def analyze(chapters: list[dict]) -> dict:
    """Split chapters into narration/dialogue lines and detect speakers.

    Returns {"lines": [{chapter, type, text, speaker}], "characters": [{name, lines, mentions}]}.
    """
    all_paragraphs = [p for chapter in chapters for p in chapter.get("paragraphs", [])]

    script_names: dict[str, int] = {}
    for paragraph in all_paragraphs:
        match = SCRIPT_RE.match(paragraph)
        if not match:
            continue
        candidate = _clean_name(match.group(1))
        if not candidate:
            continue
        if candidate.lower() in NON_NAME_SCRIPT:
            continue
        if len(candidate.split()) > 3:
            continue
        script_names[candidate] = script_names.get(candidate, 0) + 1

    lines: list[dict] = []
    counts: dict[str, int] = {}

    def add(speaker: Optional[str], kind: str, text: str, chapter_index: int, chapter_title: str) -> None:
        value = clean_text(text)
        if not value or not has_letters(value):
            return
        if speaker:
            counts[speaker] = counts.get(speaker, 0) + 1
        lines.append({
            "chapter": chapter_index,
            "chapterTitle": chapter_title,
            "type": kind,
            "text": value,
            "speaker": speaker,
        })

    for chapter_index, chapter in enumerate(chapters):
        chapter_title = str(chapter.get("title") or f"Capítulo {chapter_index + 1}")
        last_speaker: Optional[str] = None
        for paragraph in chapter.get("paragraphs", []):
            text = clean_text(paragraph)
            if not text:
                continue

            script_match = SCRIPT_RE.match(text)
            if script_match:
                name = _clean_name(script_match.group(1))
                if name and name in script_names and name.lower() not in NON_NAME_SCRIPT:
                    last_speaker = name
                    add(name, "dialogue", script_match.group(2), chapter_index, chapter_title)
                    continue

            dash_match = DASH_RE.match(text)
            if dash_match:
                body = clean_text(dash_match.group(1))
                if not has_letters(body):
                    continue
                attr = DASH_ATTR_RE.search(body)
                speaker = None
                speech = body
                if attr:
                    speaker = _clean_name(attr.group("name"))
                    if speaker:
                        speech = clean_text(body[:attr.start()])
                if not speaker:
                    speaker = _speaker_from_after(body) or _speaker_from_before(body)
                if not speaker:
                    speaker = last_speaker
                if speaker:
                    last_speaker = speaker
                add(speaker, "dialogue", speech, chapter_index, chapter_title)
                continue

            cursor = 0
            found_quote = False
            for match in QUOTE_RE.finditer(text):
                found_quote = True
                before = text[cursor:match.start()]
                add(None, "narration", before, chapter_index, chapter_title)
                speech = clean_text(match.group(1))
                after_text = text[match.end():]
                speaker = _speaker_from_quote_context(after_text, text[:match.start()])
                if not speaker:
                    speaker = last_speaker
                if speaker:
                    last_speaker = speaker
                add(speaker, "dialogue", speech, chapter_index, chapter_title)
                cursor = match.end()
                attr_match = AFTER_QUOTE_RE.match(after_text[:140])
                if attr_match:
                    cursor += attr_match.end()
            if found_quote:
                add(None, "narration", text[cursor:], chapter_index, chapter_title)
            else:
                add(None, "narration", text, chapter_index, chapter_title)

    characters = []
    for name, line_count in counts.items():
        characters.append({
            "name": name,
            "lines": line_count,
            "mentions": _find_mentions(all_paragraphs, name),
        })
    characters.sort(key=lambda item: (-item["lines"], -item["mentions"], item["name"]))
    return {"lines": lines, "characters": characters}


DEFAULT_VOICES = {
    "es": "Ximena_es_F_1",
    "en": "Savannah_en-American_F_1",
    "ja": "Meilin_zh-energetic_F_1",
    "zh": "Meilin_zh-energetic_F_1",
    "fr": "Gaspard_fr_M_1",
    "de": "Liesel_de_F_1",
    "pt": "Leonor_pt_F_1",
    "ko": "Seoyeon_ko_F_1",
    "it": "Ginevra_it_F_1",
    "hi": "Ananya_hi_F_1",
    "te": "Sravya_te_F_1",
}


def _voice_language(name: str) -> str:
    parts = str(name).split("_")
    if len(parts) < 2:
        return ""
    return parts[1].split("-")[0].lower()


def _voice_gender(name: str) -> str:
    parts = str(name).split("_")
    if len(parts) < 3:
        return "F"
    code = parts[-2].upper()
    return "F" if code.startswith("F") else "M"


def _interleave_opposite(voices: list[str], wanted: str) -> list[str]:
    primary = [v for v in voices if _voice_gender(v) == wanted]
    secondary = [v for v in voices if _voice_gender(v) != wanted]
    ordered: list[str] = []
    for index in range(max(len(primary), len(secondary))):
        if index < len(primary):
            ordered.append(primary[index])
        if index < len(secondary):
            ordered.append(secondary[index])
    return ordered


def propose_cast(characters: list[dict], language: str = "es", voice_names: Optional[list[str]] = None) -> dict:
    """Propose a narrator and one ZONOS voice per detected character.

    Returns {"narrator": character, "characters": [character], "warnings": [str]}.
    Character dicts contain name, voice, language, attitude, speed, notes, lines, mentions.
    """
    language = (language or "es").split("-")[0].lower()
    pool = [str(v) for v in (voice_names or []) if v]
    matching = [v for v in pool if _voice_language(v) == language]
    warnings: list[str] = []
    if not matching:
        fallback = DEFAULT_VOICES.get(language, DEFAULT_VOICES["es"])
        if pool and fallback in pool:
            matching = [fallback]
        elif pool:
            matching = [pool[0]]
        else:
            matching = [fallback]
        warnings.append(f"No hay voces para el idioma '{language}'; se usa {matching[0]}")

    preferred = DEFAULT_VOICES.get(language, matching[0])
    narrator_voice = preferred if preferred in matching else matching[0]
    narrator_gender = _voice_gender(narrator_voice)
    others = [v for v in matching if v != narrator_voice]
    ordered = _interleave_opposite(others, "F" if narrator_gender == "M" else "M") or [narrator_voice]

    used: dict[str, int] = {}
    cast: list[dict] = []
    for item in characters:
        name = item["name"]
        voice = ordered[len(cast) % len(ordered)]
        used[voice] = used.get(voice, 0) + 1
        notes = f"Detectado al importar · {item.get('lines', 0)} líneas"
        if item.get("mentions"):
            notes += f" · {item['mentions']} menciones"
        cast.append({
            "name": name,
            "voice": voice,
            "language": language,
            "attitude": "neutral",
            "speed": 1.0,
            "notes": notes,
            "lines": item.get("lines", 0),
            "mentions": item.get("mentions", 0),
        })

    if len(cast) > len(ordered):
        warnings.append("Hay más personajes que voces disponibles: algunas voces se repiten")
    if any(item["mentions"] == 0 for item in characters):
        warnings.append("Algunos personajes solo aparecen en diálogo; revisa el reparto")

    narrator = {
        "name": "Narrador",
        "voice": narrator_voice,
        "language": language,
        "attitude": "narracion",
        "speed": 1.0,
        "notes": "Voz de la narración",
        "lines": 0,
        "mentions": 0,
    }
    return {"narrator": narrator, "characters": cast, "warnings": warnings}
