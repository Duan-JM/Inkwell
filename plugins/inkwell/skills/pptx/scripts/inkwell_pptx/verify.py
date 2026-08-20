"""Verification for generated PPTX, HTML, PDF, and Marp artifacts."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re
from typing import Any

from .model import DeckSpec
from .pptxlib import require_pypdf, require_python_pptx


class VerificationError(AssertionError):
    """Raised when an artifact fails deterministic verification."""


def verify_artifact(path: Path, brief: DeckSpec | None = None) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix == ".pptx":
        return verify_pptx(path, brief)
    if suffix in {".html", ".htm"}:
        return verify_html(path, brief)
    if suffix == ".pdf":
        return verify_pdf(path, brief)
    if suffix in {".md", ".markdown"}:
        return verify_marp(path, brief)
    raise VerificationError(f"cannot infer artifact format from suffix: {path}")


def verify_pptx(path: Path, brief: DeckSpec | None = None) -> dict[str, Any]:
    if not path.is_file():
        raise VerificationError(f"PPTX artifact not found: {path}")
    pptx = require_python_pptx()
    presentation = pptx.Presentation(str(path))
    slide_count = len(presentation.slides)
    _expect_count(slide_count, brief, "PPTX")

    for index, slide in enumerate(presentation.slides, start=1):
        text = "\n".join(shape.text for shape in slide.shapes if getattr(shape, "has_text_frame", False))
        if not text.strip():
            raise VerificationError(f"PPTX slide {index} has no non-empty text")
        if brief is not None and brief.slides[index - 1].title not in text:
            raise VerificationError(
                f"PPTX slide {index} is missing expected title "
                f"{brief.slides[index - 1].title!r}"
            )
        for shape in slide.shapes:
            if not (
                getattr(shape, "has_text_frame", False)
                or getattr(shape, "has_chart", False)
            ):
                continue
            left = int(getattr(shape, "left", 0))
            top = int(getattr(shape, "top", 0))
            width = int(getattr(shape, "width", 0))
            height = int(getattr(shape, "height", 0))
            if left < -2 or top < -2:
                raise VerificationError(f"PPTX slide {index} has a shape outside the top/left bounds")
            if left + width > int(presentation.slide_width) + 2:
                raise VerificationError(f"PPTX slide {index} has a shape outside the right bound")
            if top + height > int(presentation.slide_height) + 2:
                raise VerificationError(f"PPTX slide {index} has a shape outside the bottom bound")
        for rel in slide.part.rels.values():
            if not rel.rId:
                raise VerificationError(f"PPTX slide {index} has an invalid relationship")

    return {"format": "pptx", "slides": slide_count, "ok": True}


def verify_html(path: Path, brief: DeckSpec | None = None) -> dict[str, Any]:
    if not path.is_file():
        raise VerificationError(f"HTML artifact not found: {path}")
    text = path.read_text(encoding="utf-8")
    parser = _DeckHTMLParser()
    parser.feed(text)
    if parser.script_count:
        raise VerificationError("HTML deck must not include runtime <script> tags")
    if parser.section_count == 0:
        raise VerificationError("HTML deck has no slide <section> elements")
    _expect_count(parser.section_count, brief, "HTML")
    if not parser.nonempty_sections:
        raise VerificationError("HTML deck sections contain no non-empty text")
    if brief is not None:
        for index, slide in enumerate(brief.slides):
            if slide.title not in parser.section_texts[index]:
                raise VerificationError(
                    f"HTML slide {index + 1} is missing expected title {slide.title!r}"
                )
    return {"format": "html", "slides": parser.section_count, "ok": True}


def verify_pdf(path: Path, brief: DeckSpec | None = None) -> dict[str, Any]:
    if not path.is_file():
        raise VerificationError(f"PDF artifact not found: {path}")
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise VerificationError("PDF artifact does not start with a PDF header")
    reader = require_pypdf().PdfReader(str(path))
    page_count = len(reader.pages)
    if page_count == 0:
        raise VerificationError("PDF artifact has no pages")
    _expect_count(page_count, brief, "PDF")
    return {"format": "pdf", "slides": page_count, "ok": True}


def verify_marp(path: Path, brief: DeckSpec | None = None) -> dict[str, Any]:
    if not path.is_file():
        raise VerificationError(f"Marp artifact not found: {path}")
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise VerificationError("Marp Markdown must start with frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise VerificationError("Marp Markdown frontmatter is not closed")
    frontmatter = text[4:end]
    theme_match = re.search(r"^theme:\s*([A-Za-z0-9_-]+)\s*$", frontmatter, re.MULTILINE)
    if not theme_match:
        raise VerificationError("Marp frontmatter must reference a theme")
    theme = theme_match.group(1)
    css_path = path.with_suffix(".css")
    if not css_path.is_file():
        raise VerificationError(f"Marp CSS sibling not found: {css_path}")
    css = css_path.read_text(encoding="utf-8")
    if f"@theme {theme}" not in css:
        raise VerificationError("Marp CSS sibling does not declare the frontmatter theme")
    body = text[end + len("\n---\n") :]
    slide_count = 1 + len(re.findall(r"\n---\n", body)) if body.strip() else 0
    _expect_count(slide_count, brief, "Marp")
    if "<script" in body.lower():
        raise VerificationError("Marp source must not include runtime script tags")
    return {"format": "marp", "slides": slide_count, "ok": True, "css": str(css_path)}


def _expect_count(actual: int, brief: DeckSpec | None, label: str) -> None:
    if brief is None:
        return
    expected = len(brief.slides)
    if actual != expected:
        raise VerificationError(f"{label} slide/page count {actual} != brief count {expected}")


class _DeckHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.section_count = 0
        self.script_count = 0
        self._in_section = False
        self._current_has_text = False
        self._current_text: list[str] = []
        self.nonempty_sections = 0
        self.section_texts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "script":
            self.script_count += 1
        if tag.lower() == "section":
            self.section_count += 1
            self._in_section = True
            self._current_has_text = False
            self._current_text = []

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "section" and self._in_section:
            if self._current_has_text:
                self.nonempty_sections += 1
            self.section_texts.append(" ".join(self._current_text))
            self._in_section = False

    def handle_data(self, data: str) -> None:
        if self._in_section and data.strip():
            self._current_has_text = True
            self._current_text.append(data.strip())
