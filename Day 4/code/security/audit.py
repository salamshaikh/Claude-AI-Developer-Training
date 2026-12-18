"""Secure, structured audit logging (Lesson 11, Sections C and G).

Rules this module enforces:
  * JSON lines (one event per line): easy to ship to a SIEM / log platform and to query;
  * every string value is passed through redact() BEFORE it is written (no e-mails, phone
    numbers, API keys or card numbers in logs);
  * long values are truncated: log WHAT happened, not whole documents or prompts;
  * a correlation id (run_id / request_id) ties the user request, every tool call and the
    approval decision together - that is your audit trail.

Never log: API keys, full prompts containing personal data, full model outputs for sensitive
workloads, passwords, or authentication headers.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timezone

from common import config
from security.redaction import redact

_lock = threading.Lock()
_log = logging.getLogger("audit")
MAX_VALUE_CHARS = 300


def _clean(value):
    if isinstance(value, str):
        v = redact(value)
        return v if len(v) <= MAX_VALUE_CHARS else v[:MAX_VALUE_CHARS] + f"...(+{len(v) - MAX_VALUE_CHARS} chars)"
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if k.lower() in {"api_key", "authorization", "password", "secret", "token"}
                    else _clean(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value[:20]]
    return value


def audit(event: str, **fields) -> dict:
    record = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "event": event,
              **_clean(fields)}
    line = json.dumps(record, default=str)
    os.makedirs(config.LOG_DIR, exist_ok=True)
    with _lock, open(os.path.join(config.LOG_DIR, "audit.jsonl"), "a", encoding="utf-8") as f:
        f.write(line + "\n")
    _log.info(line)
    return record


def read_audit(limit: int = 50) -> list[dict]:
    path = os.path.join(config.LOG_DIR, "audit.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()[-limit:]
    return [json.loads(ln) for ln in lines if ln.strip()]
