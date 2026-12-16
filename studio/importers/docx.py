"""DOCX importer: reads word/document.xml paragraphs and heading styles."""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile

from .common import clean_text, has_letters

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
TITLE_RE = re.compile(
    r"^(cap[ií]tulo|chapter|parte|part|pr[oó]logo|prologue|ep[ií]logo|epilogue)\b",
    re.I,
)


def _paragraph_style(paragraph: ET.Element) -> str:
    for node in paragraph.findall(f"{W}pPr/{W}pStyle"):
        return (node.attrib.get(f"{W}val") or "").strip().lower()
    return ""


def _paragraph_text(paragraph: ET.Element) -> str:
    parts: list[str] = []
    for node in paragraph.iter():
        tag = node.tag
        if tag == f"{W}t":
            parts.append(node.text or "")
        elif tag == f"{W}tab":
            parts.append(" ")
        elif tag in (f"{W}br", f"{W}cr"):
            parts.append(" ")
    return clean_text("".join(parts))


def _heading_level(style: str, text: str) -> int:
    if style in ("title", "título", "titulo"):
        return 1
    if style in ("subtitle", "subtítulo", "subtitulo"):
        return 2
    match = re.match(r"^(?:heading|t[ií]tulo)\s*(\d)$", style)
    if match:
        return int(match.group(1))
    if style in ("heading", "encabezado"):
        return 1
    if len(text) <= 90 and TITLE_RE.match(text):
        return 1
    return 0


def parse_docx(data: bytes) -> dict:
    """Parse DOCX bytes and return {title, language, chapters: [{title, paragraphs}], warnings}."""
    warnings: list[str] = []
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("El archivo no es un DOCX válido") from exc
    with zf:
        try:
            raw = zf.read("word/document.xml")
        except KeyError as exc:
            raise ValueError("El DOCX no tiene word/document.xml") from exc
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as exc:
            raise ValueError("El DOCX tiene XML inválido") from exc
        body = root.find(f"{W}body")
        if body is None:
            raise ValueError("El DOCX no tiene cuerpo")

        paragraphs: list[tuple[int, str]] = []
        for node in body:
            if node.tag == f"{W}p":
                text = _paragraph_text(node)
                if not text or not has_letters(text):
                    continue
                style = _paragraph_style(node)
                level = _heading_level(style, text)
                if level and len(text) > 120:
                    level = 0
                paragraphs.append((level, text))
            elif node.tag == f"{W}tbl":
                for inner in node.iter(f"{W}p"):
                    text = _paragraph_text(inner)
                    if text and has_letters(text):
                        paragraphs.append((0, text))

        if not paragraphs:
            raise ValueError("El DOCX no tiene texto legible")

        title = ""
        core_title = ""
        try:
            core = ET.fromstring(zf.read("docProps/core.xml"))
            for elem in core.iter():
                if elem.tag.rsplit("}", 1)[-1].lower() == "title" and elem.text:
                    core_title = clean_text(elem.text)
        except Exception:
            pass

        levels = [level for level, _ in paragraphs if level]
        split_level = 0
        if levels:
            split_level = min(levels) if levels.count(min(levels)) > 0 else min(levels)
            if len([lv for lv in levels if lv == split_level]) == 1 and levels.count(split_level + 1) >= 2:
                split_level = split_level + 1

        chapters: list[dict] = []
        current: dict | None = None
        for level, text in paragraphs:
            if split_level and level == split_level:
                current = {"title": text, "paragraphs": []}
                chapters.append(current)
                continue
            if current is None:
                current = {"title": "", "paragraphs": []}
                chapters.append(current)
            current["paragraphs"].append(text)

        chapters = [chapter for chapter in chapters if chapter["paragraphs"] or chapter["title"]]
        if len(chapters) > 1 and not chapters[0]["paragraphs"]:
            lead = chapters.pop(0)
            if lead["title"]:
                chapters[0]["title"] = chapters[0]["title"] or lead["title"]
        for index, chapter in enumerate(chapters, 1):
            if not chapter["title"]:
                chapter["title"] = "Introducción" if index == 1 and len(chapters) > 1 else f"Capítulo {index}"

        return {"title": core_title, "language": "", "chapters": chapters, "warnings": warnings}
