"""Pronunciation dictionary for AIbook Studio.

Per-project dictionary with three entry lists:
- rules: text replacements applied before TTS (find -> replace)
- aliases: whole-word aliases for names (term -> spoken alias)
- phonemes: IPA entries kept for the lexicon export (ZONOS3 does not accept
  IPA directly, so the text rewriter uses rules and aliases)

Entry shape:
    rule:    {id, find, replace, matchCase, wholeWord, enabled, language}
    alias:   {id, term, alias, enabled, language}
    phoneme: {id, word, phonemes, enabled, language}

The module is pure: no API or disk access. server.py stores the dictionary in
project["pronunciation"], applies it in generate_clip and exposes the routes.
"""
from __future__ import annotations

import json
import re
import uuid
from xml.etree import ElementTree
from xml.sax.saxutils import escape

KINDS = ("rules", "aliases", "phonemes")
KIND_PREFIX = {"rules": "rule", "aliases": "alias", "phonemes": "phoneme"}
LEXICON_FORMAT = "aibook-lexicon"


def default_dictionary() -> dict:
    return {"rules": [], "aliases": [], "phonemes": []}


def _clean(value) -> str:
    return str(value or "").strip()


def _language(value):
    return _clean(value).lower() or None


def _bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    return bool(value)


def normalize_entry(kind: str, item) -> dict:
    """Validate and complete one entry. Raises ValueError when it is invalid."""
    if kind not in KINDS:
        raise ValueError(f"Tipo de entrada inválido: {kind}")
    item = item if isinstance(item, dict) else {}
    entry = {
        "id": _clean(item.get("id")) or f"{KIND_PREFIX[kind]}_{uuid.uuid4().hex[:8]}",
        "enabled": _bool(item.get("enabled"), True),
        "language": _language(item.get("language")),
    }
    if kind == "rules":
        find = _clean(item.get("find"))
        if not find:
            raise ValueError("La regla necesita 'find'")
        replace = item.get("replace")
        entry.update({
            "find": find,
            "replace": "" if replace is None else str(replace),
            "matchCase": _bool(item.get("matchCase"), False),
            "wholeWord": _bool(item.get("wholeWord"), True),
        })
    elif kind == "aliases":
        term = _clean(item.get("term"))
        alias = _clean(item.get("alias"))
        if not term or not alias:
            raise ValueError("El alias necesita 'term' y 'alias'")
        entry.update({"term": term, "alias": alias})
    else:
        word = _clean(item.get("word"))
        phonemes = _clean(item.get("phonemes"))
        if not word or not phonemes:
            raise ValueError("El fonema necesita 'word' y 'phonemes'")
        entry.update({"word": word, "phonemes": phonemes})
    return entry


def entry_key(kind: str, entry: dict) -> tuple:
    if kind == "rules":
        term = entry.get("find", "")
    elif kind == "aliases":
        term = entry.get("term", "")
    else:
        term = entry.get("word", "")
    return (kind, str(term).strip().lower(), entry.get("language") or "")


def normalize_dictionary(data) -> dict:
    """Return a clean dictionary. Invalid and duplicate entries are dropped."""
    source = data if isinstance(data, dict) else {}
    result = default_dictionary()
    for kind in KINDS:
        raw = source.get(kind)
        items = raw if isinstance(raw, list) else []
        seen: set[tuple] = set()
        for item in items:
            try:
                entry = normalize_entry(kind, item)
            except ValueError:
                continue
            key = entry_key(kind, entry)
            if key in seen:
                continue
            seen.add(key)
            result[kind].append(entry)
    return result


def get_dictionary(project) -> dict:
    if not isinstance(project, dict):
        return default_dictionary()
    return normalize_dictionary(project.get("pronunciation"))


def summary(dictionary) -> dict:
    data = normalize_dictionary(dictionary)
    counts = {kind: len(data[kind]) for kind in KINDS}
    enabled = sum(1 for kind in KINDS for item in data[kind] if item.get("enabled"))
    return {**counts, "enabled": enabled, "total": sum(counts.values())}


def add_entry(dictionary, kind: str, fields) -> dict:
    """Add one entry. An entry with the same key is replaced."""
    data = dictionary if isinstance(dictionary, dict) else default_dictionary()
    for name in KINDS:
        data.setdefault(name, [])
    entry = normalize_entry(kind, fields)
    key = entry_key(kind, entry)
    data[kind] = [item for item in data[kind] if entry_key(kind, item) != key]
    data[kind].append(entry)
    return entry


def update_entry(dictionary, kind: str, entry_id: str, fields) -> dict | None:
    if kind not in KINDS:
        raise ValueError(f"Tipo de entrada inválido: {kind}")
    data = dictionary if isinstance(dictionary, dict) else default_dictionary()
    items = data.get(kind) if isinstance(data.get(kind), list) else []
    current = next((item for item in items if item.get("id") == entry_id), None)
    if not current:
        return None
    merged = {**current, **(fields if isinstance(fields, dict) else {}), "id": entry_id}
    entry = normalize_entry(kind, merged)
    data[kind] = [entry if item.get("id") == entry_id else item for item in items]
    return entry


def remove_entry(dictionary, kind: str, entry_id: str) -> bool:
    if kind not in KINDS:
        raise ValueError(f"Tipo de entrada inválido: {kind}")
    data = dictionary if isinstance(dictionary, dict) else default_dictionary()
    items = data.get(kind) if isinstance(data.get(kind), list) else []
    remaining = [item for item in items if item.get("id") != entry_id]
    if len(remaining) == len(items):
        return False
    data[kind] = remaining
    return True


def _active(dictionary, kind: str, language) -> list[dict]:
    lang = str(language or "").split("-")[0].lower()
    result = []
    for entry in normalize_dictionary(dictionary)[kind]:
        if not entry.get("enabled"):
            continue
        entry_lang = (entry.get("language") or "").split("-")[0]
        if entry_lang and lang and entry_lang != lang:
            continue
        result.append(entry)
    return result


def _pattern(term: str, whole_word: bool) -> str:
    escaped = re.escape(term)
    if not whole_word:
        return escaped
    prefix = r"(?<!\w)" if (term[0].isalnum() or term[0] == "_") else ""
    suffix = r"(?!\w)" if (term[-1].isalnum() or term[-1] == "_") else ""
    return f"{prefix}{escaped}{suffix}"


def _replace(text: str, term: str, replacement: str, match_case: bool, whole_word: bool) -> tuple[str, int]:
    flags = 0 if match_case else re.IGNORECASE
    pattern = _pattern(term, whole_word)
    value = replacement
    return re.subn(pattern, lambda _match: value, text, flags=flags)


def apply_text_with_matches(text: str, dictionary, language=None) -> tuple[str, list[dict]]:
    """Rewrite text with rules first, then whole-word aliases."""
    current = str(text or "")
    matches: list[dict] = []
    for entry in _active(dictionary, "rules", language):
        current, count = _replace(
            current, entry["find"], entry["replace"],
            entry.get("matchCase", False), entry.get("wholeWord", True),
        )
        if count:
            matches.append({
                "kind": "rules", "id": entry["id"], "term": entry["find"],
                "replacement": entry["replace"], "count": count,
            })
    for entry in _active(dictionary, "aliases", language):
        current, count = _replace(current, entry["term"], entry["alias"], False, True)
        if count:
            matches.append({
                "kind": "aliases", "id": entry["id"], "term": entry["term"],
                "replacement": entry["alias"], "count": count,
            })
    return current, matches


def apply_text(text: str, dictionary, language=None) -> str:
    """Return the text that is sent to the TTS engine."""
    return apply_text_with_matches(text, dictionary, language)[0]


def preview_text(text: str, dictionary, language=None) -> dict:
    original = str(text or "")
    spoken, matches = apply_text_with_matches(original, dictionary, language)
    return {"original": original, "spoken": spoken, "changed": spoken != original, "matches": matches}


# ── lexicon import / export ─────────────────────────────────────────────────

def _lexicon_entries(dictionary) -> list[dict]:
    data = normalize_dictionary(dictionary)
    entries: list[dict] = []
    for entry in data["rules"]:
        entries.append({
            "kind": "rule", "find": entry["find"], "replace": entry["replace"],
            "matchCase": entry["matchCase"], "wholeWord": entry["wholeWord"],
            "enabled": entry["enabled"], "language": entry["language"],
        })
    for entry in data["aliases"]:
        entries.append({
            "kind": "alias", "term": entry["term"], "alias": entry["alias"],
            "enabled": entry["enabled"], "language": entry["language"],
        })
    for entry in data["phonemes"]:
        entries.append({
            "kind": "phoneme", "word": entry["word"], "phonemes": entry["phonemes"],
            "enabled": entry["enabled"], "language": entry["language"],
        })
    return entries


def to_lexicon_json(dictionary) -> dict:
    return {"format": LEXICON_FORMAT, "version": 1, "entries": _lexicon_entries(dictionary)}


def to_pls_xml(dictionary) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<lexicon version="1.0" xmlns="http://www.w3.org/2005/01/pronunciation-lexicon" alphabet="ipa">',
    ]
    for entry in _lexicon_entries(dictionary):
        if entry["kind"] == "rule":
            grapheme, spoken, phonemes = entry["find"], entry["replace"], ""
        elif entry["kind"] == "alias":
            grapheme, spoken, phonemes = entry["term"], entry["alias"], ""
        else:
            grapheme, spoken, phonemes = entry["word"], "", entry["phonemes"]
        lang_attr = ""
        if entry.get("language"):
            lang_value = escape(str(entry["language"]), {'"': "&quot;"})
            lang_attr = f' xml:lang="{lang_value}"'
        lines.append(f"  <lexeme{lang_attr}>")
        lines.append(f"    <grapheme>{escape(grapheme)}</grapheme>")
        if spoken:
            lines.append(f"    <alias>{escape(spoken)}</alias>")
        if phonemes:
            lines.append(f"    <phoneme>{escape(phonemes)}</phoneme>")
        lines.append("  </lexeme>")
    lines.append("</lexicon>")
    return "\n".join(lines) + "\n"


def export_lexicon(dictionary, fmt: str = "json") -> str:
    fmt = str(fmt or "json").lower()
    if fmt == "json":
        return json.dumps(to_lexicon_json(dictionary), ensure_ascii=False, indent=2)
    if fmt == "pls":
        return to_pls_xml(dictionary)
    raise ValueError("Formato de lexicón no soportado (usa json o pls)")


def _from_json_list(items: list) -> list[tuple[str, dict]]:
    pairs: list[tuple[str, dict]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "").strip().lower()
        if kind in ("rule", "rules", "regla", "reglas"):
            pairs.append(("rules", item))
        elif kind in ("alias", "aliases"):
            pairs.append(("aliases", item))
        elif kind in ("phoneme", "phonemes", "fonema", "fonemas"):
            pairs.append(("phonemes", item))
        elif item.get("word") and item.get("phonemes"):
            pairs.append(("phonemes", item))
        elif item.get("term") and item.get("alias"):
            pairs.append(("aliases", item))
        elif item.get("find"):
            pairs.append(("rules", item))
    return pairs


def _from_json_object(payload) -> list[tuple[str, dict]]:
    if isinstance(payload, list):
        return _from_json_list(payload)
    if not isinstance(payload, dict):
        return []
    if any(name in payload for name in KINDS):
        pairs: list[tuple[str, dict]] = []
        for kind in KINDS:
            items = payload.get(kind)
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict):
                        pairs.append((kind, item))
        return pairs
    if isinstance(payload.get("entries"), list):
        return _from_json_list(payload["entries"])
    # Flat map: grapheme -> alias
    pairs = []
    for term, alias in payload.items():
        if isinstance(alias, str):
            pairs.append(("aliases", {"term": term, "alias": alias}))
    return pairs


def _local_name(tag: str) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _from_pls_xml(text: str) -> list[tuple[str, dict]]:
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from exc
    pairs: list[tuple[str, dict]] = []
    for lexeme in root.iter():
        if _local_name(lexeme.tag) != "lexeme":
            continue
        language = None
        for key, value in lexeme.attrib.items():
            if _local_name(key) == "lang" and value:
                language = value
        grapheme, alias = "", ""
        phonemes: list[str] = []
        for child in lexeme:
            name = _local_name(child.tag)
            value = (child.text or "").strip()
            if name == "grapheme":
                grapheme = value
            elif name == "alias":
                alias = value
            elif name == "phoneme" and value:
                phonemes.append(value)
        if not grapheme:
            continue
        if alias:
            pairs.append(("aliases", {"term": grapheme, "alias": alias, "language": language}))
        for phoneme in phonemes:
            pairs.append(("phonemes", {"word": grapheme, "phonemes": phoneme, "language": language}))
    return pairs


def import_lexicon(content) -> dict:
    """Read a JSON or PLS lexicon and return a clean dictionary."""
    if isinstance(content, (bytes, bytearray)):
        raw = content.decode("utf-8", errors="replace")
    else:
        raw = str(content or "")
    raw = raw.strip()
    if not raw:
        raise ValueError("Lexicón vacío")
    if raw.startswith("<"):
        pairs = _from_pls_xml(raw)
    else:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON inválido: {exc.msg}") from exc
        pairs = _from_json_object(payload)
    data = default_dictionary()
    for kind, item in pairs:
        try:
            data[kind].append(normalize_entry(kind, item))
        except ValueError:
            continue
    return normalize_dictionary(data)


def merge_dictionaries(base, incoming) -> dict:
    """Merge incoming entries into base. Same key replaces the base entry."""
    result = normalize_dictionary(base)
    extra = normalize_dictionary(incoming)
    for kind in KINDS:
        for item in extra[kind]:
            key = entry_key(kind, item)
            if any(entry_key(kind, existing) == key for existing in result[kind]):
                result[kind] = [item if entry_key(kind, existing) == key else existing for existing in result[kind]]
            else:
                result[kind].append(item)
    return result
