"""Demo 67 - Secure file upload validation.

Lesson 11, Section D. No Claude calls.
Run:  python -m demos.lesson11.d67_secure_uploads
"""
import pymupdf

from common.claude import banner
from security.uploads import UploadRejected, sanitise_filename, validate_upload

good = open("data/kb_docs/company_profile.pdf", "rb").read()
fake = open("data/security_samples/not_really_a.pdf", "rb").read()
enc = pymupdf.open()
enc.new_page().insert_text((72, 72), "secret")
encrypted = enc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="owner")

cases = [
    ("valid PDF", "company_profile.pdf", good),
    ("valid text", "notes.md", "# Notes\nAll good.".encode()),
    ("executable renamed .pdf", "invoice.pdf", fake),
    ("disallowed extension", "payload.exe", b"MZ..."),
    ("encrypted PDF", "locked.pdf", encrypted),
    ("empty file", "empty.txt", b""),
    ("too large (limit 1 KB here)", "big.txt", b"x" * 2048),
    ("binary posing as text", "data.txt", b"abc\x00def"),
]
banner("validate_upload() results")
for label, name, data in cases:
    try:
        v = validate_upload(name, data, max_bytes=1024 if "large" in label else 20 * 1024 * 1024)
        print(f"ACCEPT  {label:<28} stored as {v.storage_id[:10]}... ({v.pages} page(s))")
    except UploadRejected as exc:
        print(f"REJECT  {label:<28} {exc}")
banner("File names are never trusted")
for n in ["../../etc/passwd", "C:\\Windows\\system32\\evil.pdf", "report<script>.pdf", "  .pdf"]:
    print(f"{n!r:<36} -> {sanitise_filename(n)!r}")
