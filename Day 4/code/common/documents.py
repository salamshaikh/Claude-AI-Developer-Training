"""Day 3: turn files into Messages API content blocks, safely.

Three ways to give a document to Claude (Lesson 7, Section A):

  1. Extract the text yourself (PyMuPDF) and send it as text.        -> extract_pdf_pages()
  2. Send the PDF itself as a `document` block; Claude sees each
     page's text AND an image of the page (charts, tables, layout).  -> pdf_block()
  3. Upload it once with the Files API and reference the file_id.    -> file_document_block()

Images go in an `image` block                                         -> image_block()

Every function here validates BEFORE anything is sent: wrong type, too big,
encrypted, too many pages, no text layer. Fail early, with a message a user
can act on, instead of letting the API return a 400 later.

Limits below were checked on 17 Dec 2026 against
  https://platform.claude.com/docs/en/build-with-claude/pdf-support
  https://platform.claude.com/docs/en/build-with-claude/vision
They change. Re-check them the week you teach.
"""
from __future__ import annotations

import base64
import io
import math
from dataclasses import dataclass, field
from pathlib import Path

from common import config

# ------------------------------------------------------------------ API limits (documented)
API_MAX_REQUEST_MB = 128          # whole request payload, first-party Claude API
API_MAX_PDF_PAGES = 600           # per request (100 for models with a context window under 1M)
API_MAX_IMAGE_MB = 10             # per image, base64-encoded, Claude API (5 MB on Amazon Bedrock)
API_MAX_IMAGE_PX = 8000           # per side; 3000 if a request has more than 20 images
HIGH_RES_LONG_EDGE = 2576         # Claude 4.7 and later: larger images are downscaled by the API
IMAGE_MEDIA_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}

# ------------------------------------------------------------------ OUR app's limits (stricter)
# An application should be stricter than the API: smaller uploads, fewer pages,
# cheaper requests, clearer errors. These come from config so ops can tune them.
MAX_UPLOAD_MB = config.MAX_UPLOAD_MB
MAX_PDF_PAGES = config.MAX_PDF_PAGES


class DocumentError(ValueError):
    """A file we refuse to send. The message is safe to show to the end user."""


# ------------------------------------------------------------------ detection
def sniff_media_type(data: bytes) -> str:
    """Decide the type from the file's first bytes (magic numbers), never from its name.

    A file called invoice.pdf can be anything; the extension is user input.
    """
    if data[:5] == b"%PDF-":
        return "application/pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    try:
        data[:4096].decode("utf-8")
        return "text/plain"
    except UnicodeDecodeError:
        return "application/octet-stream"


def b64(data: bytes) -> str:
    """Standard base64, one line, no newlines (the API rejects wrapped base64)."""
    return base64.standard_b64encode(data).decode("ascii")


def _check_size(data: bytes, limit_mb: float, what: str) -> None:
    if not data:
        raise DocumentError(f"The {what} is empty.")
    size_mb = len(data) / (1024 * 1024)
    if size_mb > limit_mb:
        raise DocumentError(f"The {what} is {size_mb:.1f} MB; the limit is {limit_mb} MB.")


# ------------------------------------------------------------------ PDFs
@dataclass
class PdfInfo:
    pages: int
    text_chars: int
    pages_without_text: list[int] = field(default_factory=list)
    title: str = ""

    @property
    def looks_scanned(self) -> bool:
        """No text layer on most pages: a scan or photo. Claude can still READ it
        (it sees page images) but citations and text extraction will not work."""
        return self.pages > 0 and len(self.pages_without_text) >= max(1, math.ceil(self.pages / 2))


def inspect_pdf(data: bytes, max_pages: int | None = None) -> PdfInfo:
    """Validate a PDF and report what is inside. Raises DocumentError if we should not send it."""
    import pymupdf  # imported here so modules that never touch PDFs do not need PyMuPDF

    _check_size(data, MAX_UPLOAD_MB, "PDF")
    if sniff_media_type(data) != "application/pdf":
        raise DocumentError("This file is not a PDF (its content does not start with %PDF-).")
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # corrupt or truncated file
        raise DocumentError(f"The PDF could not be opened: {exc}") from None
    with doc:
        if doc.needs_pass or doc.is_encrypted:
            raise DocumentError("The PDF is password-protected or encrypted. The Claude API "
                                "accepts standard PDFs only: remove the password and upload again.")
        limit = max_pages or MAX_PDF_PAGES
        if doc.page_count == 0:
            raise DocumentError("The PDF has no pages.")
        if doc.page_count > limit:
            raise DocumentError(f"The PDF has {doc.page_count} pages; this app accepts up to {limit}. "
                                "Split it (see split_pdf) or summarise it in chunks.")
        chars, empty = 0, []
        for i, page in enumerate(doc, 1):
            n = len(page.get_text().strip())
            chars += n
            if n < 20:
                empty.append(i)
        return PdfInfo(pages=doc.page_count, text_chars=chars, pages_without_text=empty,
                       title=(doc.metadata or {}).get("title") or "")


def extract_pdf_pages(data: bytes) -> list[str]:
    """Approach 1: text only, one string per page. Free, fast, local; loses layout and images."""
    import pymupdf

    with pymupdf.open(stream=data, filetype="pdf") as doc:
        return [page.get_text().strip() for page in doc]


def pages_as_xml(pages: list[str], source: str) -> str:
    """Wrap extracted pages in XML tags (Day 2 technique) so Claude can cite page numbers."""
    body = "\n".join(f'<page number="{i}">\n{text}\n</page>' for i, text in enumerate(pages, 1))
    return f'<document source="{source}">\n{body}\n</document>'


def split_pdf(data: bytes, pages_per_chunk: int) -> list[bytes]:
    """Split a large PDF into smaller PDFs (for map-reduce summaries or page limits)."""
    import pymupdf

    chunks = []
    with pymupdf.open(stream=data, filetype="pdf") as src:
        for start in range(0, src.page_count, pages_per_chunk):
            part = pymupdf.open()
            part.insert_pdf(src, from_page=start, to_page=min(start + pages_per_chunk, src.page_count) - 1)
            chunks.append(part.tobytes())
            part.close()
    return chunks


def pdf_block(data: bytes, *, title: str | None = None, context: str | None = None,
              citations: bool = False, cache: bool = False) -> dict:
    """Approach 2: the PDF itself, base64-encoded, as a `document` content block.

    title/context are passed to Claude but are never cited. cache=True marks the
    block for prompt caching, so follow-up questions about the same PDF are cheaper.
    """
    block: dict = {"type": "document",
                   "source": {"type": "base64", "media_type": "application/pdf", "data": b64(data)}}
    if title:
        block["title"] = title
    if context:
        block["context"] = context
    if citations:
        block["citations"] = {"enabled": True}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return block


def text_document_block(text: str, *, title: str | None = None, citations: bool = False,
                        cache: bool = False) -> dict:
    """Plain text as a `document` block: needed when you want citations on text."""
    block: dict = {"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": text}}
    if title:
        block["title"] = title
    if citations:
        block["citations"] = {"enabled": True}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return block


def file_document_block(file_id: str, *, title: str | None = None, citations: bool = False) -> dict:
    """Approach 3: a PDF or text file uploaded once with the Files API (client.files.upload)."""
    block: dict = {"type": "document", "source": {"type": "file", "file_id": file_id}}
    if title:
        block["title"] = title
    if citations:
        block["citations"] = {"enabled": True}
    return block


# ------------------------------------------------------------------ images
@dataclass
class ImageInfo:
    media_type: str
    width: int
    height: int

    @property
    def estimated_tokens(self) -> int:
        """Documented estimate: ceil(w/28) * ceil(h/28) visual tokens, after any API downscale."""
        w, h = self.width, self.height
        scale = min(1.0, HIGH_RES_LONG_EDGE / max(w, h))
        w, h = int(w * scale), int(h * scale)
        return math.ceil(w / 28) * math.ceil(h / 28)


def inspect_image(data: bytes) -> ImageInfo:
    """Validate an image: real type, size, dimensions. Raises DocumentError."""
    from PIL import Image

    _check_size(data, min(MAX_UPLOAD_MB, API_MAX_IMAGE_MB * 0.75), "image")  # base64 adds ~33%
    media_type = sniff_media_type(data)
    if media_type not in IMAGE_MEDIA_TYPES:
        raise DocumentError("Unsupported image type. Use JPEG, PNG, GIF or WebP.")
    try:
        with Image.open(io.BytesIO(data)) as im:
            width, height = im.size
    except Exception as exc:
        raise DocumentError(f"The image could not be read: {exc}") from None
    if max(width, height) > API_MAX_IMAGE_PX:
        raise DocumentError(f"The image is {width}x{height}px; the API limit is {API_MAX_IMAGE_PX}px per side.")
    if min(width, height) < 50:
        raise DocumentError("The image is too small to read reliably (under 50px).")
    return ImageInfo(media_type, width, height)


def shrink_image(data: bytes, long_edge: int = HIGH_RES_LONG_EDGE) -> tuple[bytes, str]:
    """Downscale big images BEFORE upload: smaller request, lower latency, same result,
    because the API would downscale them anyway. Returns (bytes, media_type)."""
    from PIL import Image

    info = inspect_image(data)
    if max(info.width, info.height) <= long_edge:
        return data, info.media_type
    with Image.open(io.BytesIO(data)) as im:
        im.thumbnail((long_edge, long_edge))
        out = io.BytesIO()
        fmt = "PNG" if info.media_type in ("image/png", "image/gif") else "JPEG"
        (im.convert("RGB") if fmt == "JPEG" else im).save(out, format=fmt, quality=90)
    return out.getvalue(), "image/png" if fmt == "PNG" else "image/jpeg"


def image_block(data: bytes, media_type: str | None = None) -> dict:
    """An `image` content block with base64 data. Put images BEFORE the question text."""
    media_type = media_type or inspect_image(data).media_type
    return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": b64(data)}}


def image_url_block(url: str) -> dict:
    """An image Claude fetches by URL (the URL must be public; admins can disable URL sources)."""
    return {"type": "image", "source": {"type": "url", "url": url}}


# ------------------------------------------------------------------ convenience
def load_file(path: str | Path) -> bytes:
    p = Path(path)
    if not p.is_file():
        raise DocumentError(f"File not found: {p}")
    return p.read_bytes()


def block_for_file(data: bytes, name: str = "document", *, citations: bool = False) -> dict:
    """Pick the right block for any supported upload (PDF, image or UTF-8 text)."""
    kind = sniff_media_type(data)
    if kind == "application/pdf":
        inspect_pdf(data)
        return pdf_block(data, title=name, citations=citations)
    if kind in IMAGE_MEDIA_TYPES:
        small, media_type = shrink_image(data)
        return image_block(small, media_type)
    if kind == "text/plain":
        _check_size(data, MAX_UPLOAD_MB, "text file")
        return text_document_block(data.decode("utf-8"), title=name, citations=citations)
    raise DocumentError("Unsupported file. Upload a PDF, an image (JPEG/PNG/GIF/WebP) or a UTF-8 text file. "
                        "Convert .docx/.xlsx to PDF or text first.")


def summarise_request(content: list[dict]) -> list[dict]:
    """A loggable copy of a content list with base64 data replaced by its length.
    Never log raw document bytes: they may contain personal data."""
    safe = []
    for block in content:
        b = dict(block)
        src = b.get("source")
        if isinstance(src, dict) and src.get("type") == "base64":
            b["source"] = {**src, "data": f"<{len(src['data'])} base64 chars>"}
        if b.get("type") == "text" and len(b.get("text", "")) > 200:
            b["text"] = b["text"][:200] + "..."
        safe.append(b)
    return safe
