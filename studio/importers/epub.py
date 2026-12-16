"""EPUB importer: reads the spine and table of contents with the standard library."""
from __future__ import annotations

import io
import posixpath
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

from .common import clean_text, has_letters, html_to_blocks

CONTAINER = "META-INF/container.xml"
NS = {
    "container": "urn:oasis:names:tc:opendocument:xmlns:container",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "ncx": "http://www.daisy.org/z3986/2005/ncx/",
    "xhtml": "http://www.w3.org/1999/xhtml",
    "epub": "http://www.idpf.org/2007/ops",
}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _read_text(zf: zipfile.ZipFile, name: str) -> str:
    try:
        raw = zf.read(name)
    except KeyError:
        return ""
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _find_opf(zf: zipfile.ZipFile) -> str:
    raw = _read_text(zf, CONTAINER)
    if raw:
        try:
            root = ET.fromstring(raw)
            for elem in root.iter():
                if _local(elem.tag) == "rootfile":
                    path = elem.attrib.get("full-path")
                    if path:
                        return path
        except ET.ParseError:
            pass
    for name in zf.namelist():
        if name.lower().endswith(".opf"):
            return name
    raise ValueError("El EPUB no tiene archivo OPF")


def _parse_opf(zf: zipfile.ZipFile, opf_path: str) -> dict:
    root = ET.fromstring(_read_text(zf, opf_path))
    opf_dir = posixpath.dirname(opf_path)
    title = ""
    language = ""
    manifest: dict[str, dict] = {}
    spine: list[str] = []
    toc_id = ""
    for elem in root.iter():
        name = _local(elem.tag)
        if name == "title" and not title:
            title = clean_text(elem.text or "")
        elif name == "language" and not language:
            language = clean_text(elem.text or "").split("-")[0].lower()
        elif name == "item":
            href = elem.attrib.get("href") or ""
            full = posixpath.normpath(posixpath.join(opf_dir, urllib.parse.unquote(href))) if href else ""
            manifest[elem.attrib.get("id") or ""] = {
                "href": full,
                "media-type": (elem.attrib.get("media-type") or "").lower(),
                "properties": (elem.attrib.get("properties") or "").lower(),
            }
        elif name == "spine":
            toc_id = elem.attrib.get("toc") or ""
        elif name == "itemref":
            idref = elem.attrib.get("idref") or ""
            if idref and elem.attrib.get("linear", "yes").lower() != "no":
                spine.append(idref)
    return {"title": title, "language": language, "manifest": manifest, "spine": spine, "toc_id": toc_id}


def _parse_nav(zf: zipfile.ZipFile, path: str, base_dir: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    raw = _read_text(zf, path)
    if not raw:
        return mapping
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return mapping
    for nav in root.iter():
        if _local(nav.tag) != "nav":
            continue
        nav_type = ""
        for key, value in nav.attrib.items():
            if _local(key) == "type":
                nav_type = value.lower()
        if nav_type and "toc" not in nav_type:
            continue
        for a in nav.iter():
            if _local(a.tag) != "a":
                continue
            href = a.attrib.get("href") or ""
            label = clean_text("".join(a.itertext()))
            if not href or not label:
                continue
            target = href.split("#", 1)[0]
            if not target:
                continue
            full = posixpath.normpath(posixpath.join(base_dir, urllib.parse.unquote(target)))
            mapping.setdefault(full, label)
        if mapping:
            break
    return mapping


def _parse_ncx(zf: zipfile.ZipFile, path: str, base_dir: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    raw = _read_text(zf, path)
    if not raw:
        return mapping
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return mapping
    for point in root.iter():
        if _local(point.tag) != "navpoint":
            continue
        label = ""
        src = ""
        for child in point.iter():
            tag = _local(child.tag)
            if tag == "text" and not label:
                label = clean_text(child.text or "")
            elif tag == "content":
                src = child.attrib.get("src") or ""
        if not label or not src:
            continue
        target = src.split("#", 1)[0]
        if not target:
            continue
        full = posixpath.normpath(posixpath.join(base_dir, urllib.parse.unquote(target)))
        mapping.setdefault(full, label)
    return mapping


def _looks_like_chapter_title(text: str) -> bool:
    value = clean_text(text)
    if len(value) > 90:
        return False
    return bool(re.match(r"^(cap[ií]tulo|chapter|parte|part|pr[oó]logo|prologue|ep[ií]logo|epilogue)\b", value, re.I))


def parse_epub(data: bytes) -> dict:
    """Parse EPUB bytes and return {title, language, chapters: [{title, paragraphs}], warnings}."""
    warnings: list[str] = []
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("El archivo no es un EPUB válido") from exc
    with zf:
        opf_path = _find_opf(zf)
        info = _parse_opf(zf, opf_path)
        opf_dir = posixpath.dirname(opf_path)
        manifest = info["manifest"]
        toc_map: dict[str, str] = {}
        for item in manifest.values():
            if "nav" in item["properties"].split():
                toc_map.update(_parse_nav(zf, item["href"], opf_dir))
        if not toc_map and info["toc_id"] and info["toc_id"] in manifest:
            toc_map.update(_parse_ncx(zf, manifest[info["toc_id"]]["href"], opf_dir))
        elif not toc_map:
            for item in manifest.values():
                if item["media-type"] == "application/x-dtbncx+xml":
                    toc_map.update(_parse_ncx(zf, item["href"], opf_dir))
                    break

        documents: list[dict] = []
        for idref in info["spine"]:
            item = manifest.get(idref)
            if not item or not item["href"]:
                continue
            if item["media-type"] and "html" not in item["media-type"] and "xml" not in item["media-type"]:
                continue
            raw = _read_text(zf, item["href"])
            if not raw:
                continue
            blocks = html_to_blocks(raw)
            if not blocks:
                continue
            documents.append({"href": item["href"], "blocks": blocks})

        if not documents:
            raise ValueError("El EPUB no tiene texto legible")

        headings_total = sum(1 for doc in documents for kind, _ in doc["blocks"] if kind == "heading")
        chapters: list[dict] = []
        if len(documents) == 1 and headings_total >= 2:
            current = None
            for kind, text in documents[0]["blocks"]:
                if kind == "heading" and (_looks_like_chapter_title(text) or headings_total >= 2):
                    current = {"title": text, "paragraphs": []}
                    chapters.append(current)
                else:
                    if current is None:
                        current = {"title": toc_map.get(documents[0]["href"]) or "Capítulo 1", "paragraphs": []}
                        chapters.append(current)
                    if kind == "p":
                        current["paragraphs"].append(text)
        else:
            for index, doc in enumerate(documents, 1):
                paragraphs = [text for kind, text in doc["blocks"] if kind == "p"]
                heading = next((text for kind, text in doc["blocks"] if kind == "heading" and len(text) <= 120), "")
                title = toc_map.get(doc["href"]) or heading
                if not title:
                    first = paragraphs[0] if paragraphs else ""
                    if _looks_like_chapter_title(first):
                        title = first
                        paragraphs = paragraphs[1:]
                if not paragraphs and not heading:
                    continue
                if not title:
                    title = f"Capítulo {len(chapters) + 1}"
                chapters.append({"title": title, "paragraphs": paragraphs})

        chapters = [chapter for chapter in chapters if chapter["paragraphs"]]
        if not chapters:
            raise ValueError("El EPUB no tiene párrafos de texto")
        for chapter in chapters:
            cleaned = [clean_text(p) for p in chapter["paragraphs"]]
            chapter["paragraphs"] = [p for p in cleaned if has_letters(p)]
        chapters = [chapter for chapter in chapters if chapter["paragraphs"]]
        if not chapters:
            raise ValueError("El EPUB no tiene texto legible")
        return {
            "title": info["title"] or "Libro importado",
            "language": info["language"] or "",
            "chapters": chapters,
            "warnings": warnings,
        }
