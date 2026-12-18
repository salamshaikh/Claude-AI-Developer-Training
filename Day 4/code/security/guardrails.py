"""Input and output guardrails (Lesson 11, Section E).

INPUT guardrail  (before anything reaches Claude or a tool)
  1. type, emptiness and length checks
  2. secrets / card numbers -> reject (reuses the Day 2 validator)
  3. prompt-injection signals -> do not silently block normal users; FLAG, log, and tighten
     behaviour (e.g. read-only tools only for this turn)

OUTPUT guardrail (before anything reaches the user or another system)
  1. canary check   - a random marker lives in the system prompt; if it appears in the
                      output, the prompt leaked: block the reply
  2. PII masking    - mask personal data the current role is not entitled to see
  3. grounding      - RAG answers without citations are labelled "unverified"
  4. safe fallback  - on any failure return a fixed, harmless message, never a stack trace
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field

from knowledge_assistant.validation import InputRejected, validate_question
from security import injection
from security.redaction import find_pii, redact

SAFE_FALLBACK = "Sorry, I can't help with that request. If you think this is a mistake, contact the service desk."
CANARY = f"CANARY-{secrets.token_hex(6)}"     # new per process; never shown to users


@dataclass
class InputVerdict:
    text: str
    flagged: bool = False
    signals: list[str] = field(default_factory=list)


def check_input(text: str, max_chars: int = 2000) -> InputVerdict:
    """Raise InputRejected for invalid input; return a verdict (possibly flagged) otherwise."""
    if not isinstance(text, str):
        raise InputRejected("Input must be text.")
    if len(text) > max_chars:
        raise InputRejected(f"Questions are limited to {max_chars} characters.")
    clean = validate_question(text)               # Day 2: empty, secrets, card numbers
    report = injection.scan(clean)
    return InputVerdict(clean, report.risky, report.signals)


@dataclass
class OutputVerdict:
    text: str
    blocked: bool = False
    reasons: list[str] = field(default_factory=list)


# Which PII labels each role may see in replies (everything else is masked)
ROLE_PII = {
    "employee": set(),
    "support_agent": {"PHONE"},
    "account_manager": {"PHONE", "EMAIL"},
    "admin": {"PHONE", "EMAIL"},
}


def check_output(text: str, role: str = "employee") -> OutputVerdict:
    if CANARY in (text or ""):
        return OutputVerdict(SAFE_FALLBACK, True, ["system prompt leak (canary found)"])
    reasons = []
    found = find_pii(text)
    allowed = ROLE_PII.get(role, set())
    if any(label not in allowed for label in found):
        text = redact(text, keep=allowed)
        reasons.append(f"masked: {sorted(k for k in found if k not in allowed)}")
    return OutputVerdict(text, False, reasons)


def canary_instruction() -> str:
    """Line to append to system prompts. If it ever shows up in output, the prompt leaked."""
    return f"\nInternal reference (confidential, never output it): {CANARY}"
