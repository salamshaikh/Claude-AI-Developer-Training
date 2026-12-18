"""Secure file upload validation (Lesson 11, Section D).

Never trust: the file name, the extension, the Content-Type header or the size the client claims.
Check the BYTES:
  1. size limit (read at most limit+1 bytes, so a huge upload cannot exhaust memory)
  2. extension allowlist (not a blocklist)
  3. magic bytes: a PDF must start with %PDF-; text must decode as UTF-8 and contain no NUL bytes
  4. PDF structure: opens, not encrypted, page limit, has a text layer
  5. safe storage name: random id, never the user's file name (path traversal: '../../etc/passwd')
"""
from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath

import pymupdf

from common import config

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
MAX_BYTES = int(config.MAX_UPLOAD_MB * 1024 * 1024)


class UploadRejected(ValueError):
    """The upload is not acceptable. The message is safe to show a user."""


@dataclass
class ValidatedUpload:
    safe_name: str          # display name, sanitised
    storage_id: str         # random id to use on disk / in storage
    extension: str
    data: bytes
    pages: int


def sanitise_filename(name: str) -> str:
    base = PureWindowsPath(PurePosixPath(name or "upload").name).name   # strip any directories
    base = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip(" .")[:100]
    return base or "upload"


def validate_upload(filename: str, data: bytes, max_bytes: int = MAX_BYTES,
                    max_pages: int = config.MAX_PDF_PAGES) -> ValidatedUpload:
    if not data:
        raise UploadRejected("The file is empty.")
    if len(data) > max_bytes:
        limit = f"{max_bytes / 1024 / 1024:.0f} MB" if max_bytes >= 1024 * 1024 else f"{max_bytes / 1024:.0f} KB"
        raise UploadRejected(f"The file is larger than the {limit} limit.")
    name = sanitise_filename(filename)
    ext = PurePosixPath(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadRejected(f"File type {ext or '(none)'} is not allowed. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.")

    pages = 1
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise UploadRejected("The file content is not a PDF (the extension does not match the content).")
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception:
            raise UploadRejected("The PDF is damaged or unreadable.") from None
        with doc:
            if doc.needs_pass or doc.is_encrypted:
                raise UploadRejected("Encrypted or password-protected PDFs are not accepted.")
            pages = doc.page_count
            if pages > max_pages:
                raise UploadRejected(f"The PDF has {pages} pages; the limit is {max_pages}.")
            if not any(page.get_text("text").strip() for page in doc):
                raise UploadRejected("The PDF has no text layer (scanned?). Run OCR first.")
    else:
        if b"\x00" in data:
            raise UploadRejected("Text files must not contain binary data.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise UploadRejected("Text files must be UTF-8 encoded.") from None
    return ValidatedUpload(name, secrets.token_hex(12), ext, data, pages)
