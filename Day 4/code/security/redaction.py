"""Detect and redact personal data and secrets (Lesson 11, Section C).

Used in three places:
  * secure logging  - logs must never contain full e-mails, phone numbers, keys or card numbers;
  * output guardrail - mask data the current user is not entitled to see;
  * data minimisation before sending text to any external API (Claude, Voyage ...).

Regexes catch well-formed identifiers only. They miss names, addresses and free-text health
details. For production use a dedicated PII service (for example Microsoft Presidio or your
cloud provider's DLP API) and treat this module as a last line of defence.
"""
from __future__ import annotations

import re

_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("API_KEY", re.compile(r"\b(sk-ant-[A-Za-z0-9_\-]{8,}|pa-[A-Za-z0-9_\-]{20,}|AKIA[0-9A-Z]{16})\b")),
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("UK_NI", re.compile(r"\b[A-CEGHJ-PR-TW-Z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b", re.IGNORECASE)),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\b")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+44\s?|0)(?:\d\s?){9,10}(?!\d)")),
]


def _luhn_ok(digits: str) -> bool:
    nums = [int(d) for d in digits if d.isdigit()]
    if not 13 <= len(nums) <= 19:
        return False
    total = 0
    for i, n in enumerate(reversed(nums)):
        if i % 2:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
    return total % 10 == 0


def find_pii(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for label, rx in _PATTERNS:
        for m in rx.finditer(text or ""):
            if label == "CARD" and not _luhn_ok(m.group(0)):
                continue
            counts[label] = counts.get(label, 0) + 1
    return counts


def redact(text: str, keep: set[str] | None = None) -> str:
    """Replace detected values with [EMAIL], [PHONE] ... Labels in `keep` are left alone."""
    keep = keep or set()
    if not isinstance(text, str):
        return text
    for label, rx in _PATTERNS:
        if label in keep:
            continue
        if label == "CARD":
            text = rx.sub(lambda m: "[CARD]" if _luhn_ok(m.group(0)) else m.group(0), text)
        else:
            text = rx.sub(f"[{label}]", text)
    return text


def mask_email(email: str) -> str:
    """laura.chen@brightwave.example -> l***@brightwave.example (enough to recognise, not to use)."""
    if "@" not in (email or ""):
        return email
    local, domain = email.split("@", 1)
    return f"{local[:1]}***@{domain}"


def mask_phone(phone: str) -> str:
    digits = [c for c in phone or "" if c.isdigit()]
    return "*" * max(len(digits) - 3, 0) + "".join(digits[-3:]) if digits else phone
