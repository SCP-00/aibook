"""Shared helpers for the book importers (EPUB and DOCX)."""
from __future__ import annotations

import re
from html.parser import HTMLParser

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCK_TAGS = {"p", "div", "section", "article", "li", "blockquote", "tr", "br", "pre"} | HEADING_TAGS
SKIP_TAGS = {"script", "style", "head", "title", "svg", "noscript"}


def clean_text(text: str) -> str:
    value = str(text or "")
    value = value.replace("\u00a0", " ").replace("\u00ad", "").replace("\u200b", "")
    value = re.sub(r"[ \t\r\f\v]+", " ", value)
    return value.strip()


def has_letters(text: str) -> bool:
    return bool(re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2}", str(text or "")))


class _BlockParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str]] = []
        self._buffer: list[str] = []
        self._heading = False
        self._skip = 0

    def _flush(self) -> None:
        text = clean_text("".join(self._buffer))
        self._buffer = []
        if text and has_letters(text):
            self.blocks.append(("heading" if self._heading else "p", text))
        self._heading = False

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag in BLOCK_TAGS:
            self._flush()
            if tag in HEADING_TAGS:
                self._heading = True
        elif tag == "hr":
            self._flush()

    def handle_startendtag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag == "br" and not self._skip:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._buffer.append(data)


def html_to_blocks(html: str) -> list[tuple[str, str]]:
    """Return a list of ('heading' | 'p', text) blocks from an HTML/XHTML string."""
    parser = _BlockParser()
    try:
        parser.feed(str(html or ""))
        parser.close()
    except Exception:
        pass
    parser._flush()
    return parser.blocks


def word_count(text: str) -> int:
    return len(re.findall(r"\S+", str(text or "")))
