"""Document ingestion: load -> extract -> clean -> attach metadata (Lesson 9, Section C).

    file on disk / upload
        |  load_document()        PDF (PyMuPDF, page by page) or .txt / .md
        v
    raw text per page
        |  clean_text()           Unicode normalise, join hyphenated words, drop repeated
        v                          headers/footers, collapse whitespace, strip control chars
    Document(doc_id, title, source, pages[], metadata{department, doc_type, access_level ...})

Text extraction happens HERE, in your application, not in Claude. Day 3 showed Claude reading
PDFs directly; for RAG we need the text ourselves so we can chunk and embed it.
Scanned PDFs have no text layer: they come back with empty pages and a warning (use OCR, or
Claude's PDF/vision support from Day 3, to produce text first).
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pymupdf  # PyMuPDF (AGPL-3.0 or commercial). pypdf (BSD) is an alternative for plain text.

SUPPORTED = {".pdf", ".txt", ".md"}
METADATA_FILE = "metadata.json"   # optional sidecar: {"file.pdf": {"department": "HR", ...}}


class IngestError(ValueError):
    """The file cannot be ingested. The message is safe to show a user."""


@dataclass
class Page:
    number: int      # 1-based page number, kept for source attribution
    text: str


@dataclass
class Document:
    doc_id: str
    title: str
    source: str                       # file name shown to users as the source
    pages: list[Page]
    metadata: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)


# --------------------------------------------------------------------------- cleaning
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")          # "reimburse-\nment" -> "reimbursement"
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\U000e0000-\U000e007f]")
_SPACES = re.compile(r"[ \t]+")
_MANY_NEWLINES = re.compile(r"\n{3,}")


def clean_text(text: str) -> str:
    """Normalise extracted text without changing its meaning."""
    text = unicodedata.normalize("NFKC", text)      # ligatures (fi), full-width chars, etc.
    text = _INVISIBLE.sub("", text)                 # zero-width & Unicode 'tag' characters:
                                                    # invisible to people, readable by models
                                                    # (a known prompt-injection trick)
    text = _CONTROL.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    lines = [_SPACES.sub(" ", ln).strip() for ln in text.split("\n")]
    text = "\n".join(lines)
    return _MANY_NEWLINES.sub("\n\n", text).strip()


def remove_repeated_lines(pages: list[str], min_share: float = 0.6) -> list[str]:
    """Drop header/footer lines that appear on most pages (e.g. 'Company - Confidential').

    Page-number footers differ on every page ("page 3 of 9"), so digits are masked first.
    """
    if len(pages) < 2:
        return pages
    def key(line: str) -> str:
        return re.sub(r"\d+", "#", line.strip().lower())
    counts = Counter(k for p in pages for k in {key(ln) for ln in p.split("\n") if ln.strip()})
    repeated = {k for k, c in counts.items() if c / len(pages) >= min_share}
    return ["\n".join(ln for ln in p.split("\n") if key(ln) not in repeated) for p in pages]


# --------------------------------------------------------------------------- loading
def make_doc_id(source: str) -> str:
    """Stable id from the file name, so re-ingesting the same file REPLACES its chunks."""
    slug = re.sub(r"[^a-z0-9]+", "-", Path(source).stem.lower()).strip("-")[:40] or "doc"
    return f"{slug}-{hashlib.sha1(source.lower().encode()).hexdigest()[:6]}"


def _pdf_pages(data: bytes) -> tuple[list[str], str | None]:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise IngestError("The file is not a readable PDF.") from None
    with doc:
        if doc.needs_pass or doc.is_encrypted:
            raise IngestError("Encrypted or password-protected PDFs are not supported.")
        title = (doc.metadata or {}).get("title") or None
        return [page.get_text("text") for page in doc], title


def load_bytes(data: bytes, source: str, extra_metadata: dict | None = None) -> Document:
    """Turn raw bytes (from disk or an upload) into a cleaned Document."""
    suffix = Path(source).suffix.lower()
    if suffix not in SUPPORTED:
        raise IngestError(f"Unsupported file type {suffix!r}. Supported: {', '.join(sorted(SUPPORTED))}")
    if suffix == ".pdf":
        raw_pages, title = _pdf_pages(data)
    else:
        try:
            raw_pages, title = [data.decode("utf-8")], None
        except UnicodeDecodeError:
            raise IngestError("Text files must be UTF-8.") from None

    cleaned = remove_repeated_lines([clean_text(p) for p in raw_pages])
    pages = [Page(i, t) for i, t in enumerate(cleaned, 1)]
    warnings = []
    empty = [p.number for p in pages if len(p.text) < 20]
    if len(empty) == len(pages):
        warnings.append("No text layer found (scanned document?). OCR it before indexing.")
    elif empty:
        warnings.append(f"Pages with little or no text: {empty}")

    first_line = next((ln for p in pages for ln in p.text.split("\n") if ln.strip()), "")
    meta = {
        "department": "General", "doc_type": "document", "access_level": "internal",
        "content_hash": hashlib.sha256(data).hexdigest()[:16],
        "ingested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **(extra_metadata or {}),
    }
    return Document(doc_id=make_doc_id(source), title=(title or first_line or source)[:120],
                    source=Path(source).name, pages=[p for p in pages if p.text], metadata=meta,
                    warnings=warnings)


def load_document(path: str | Path, extra_metadata: dict | None = None) -> Document:
    path = Path(path)
    if not path.is_file():
        raise IngestError(f"File not found: {path}")
    meta = dict(_sidecar_metadata(path.parent).get(path.name, {}))
    meta.update(extra_metadata or {})
    return load_bytes(path.read_bytes(), path.name, meta)


def _sidecar_metadata(folder: Path) -> dict:
    f = folder / METADATA_FILE
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


def load_folder(folder: str | Path) -> list[Document]:
    """Load every supported file in a folder (not recursive), sorted by name."""
    folder = Path(folder)
    return [load_document(p) for p in sorted(folder.iterdir())
            if p.suffix.lower() in SUPPORTED and p.name != METADATA_FILE]
