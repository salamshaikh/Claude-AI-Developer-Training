"""Day 3: server-side conversation sessions for web apps (Lab 3 chatbot, Knowledge Assistant web).

HTTP is stateless and so is the Claude API: every request must carry the whole conversation.
The browser keeps only a random session_id; the history lives here, on the server, so users
cannot tamper with it (for example, by injecting fake assistant turns).

This store is in-memory: fine for one process in class. In production use Redis or a database,
because memory is lost on restart and is not shared between several server processes.
"""
from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field

from common import config


@dataclass
class Session:
    id: str
    created: float = field(default_factory=time.time)
    last_used: float = field(default_factory=time.time)
    messages: list[dict] = field(default_factory=list)     # Messages API format, alternating roles
    data: dict = field(default_factory=dict)               # app-specific state (uploaded docs, mode ...)


class SessionStore:
    def __init__(self, ttl_minutes: int = config.SESSION_TTL_MINUTES, max_sessions: int = 500):
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()                      # FastAPI runs sync endpoints in threads
        self.ttl = ttl_minutes * 60
        self.max_sessions = max_sessions

    def create(self) -> Session:
        with self._lock:
            self._expire()
            if len(self._sessions) >= self.max_sessions:
                oldest = min(self._sessions.values(), key=lambda s: s.last_used)
                del self._sessions[oldest.id]
            s = Session(id=secrets.token_urlsafe(16))      # unguessable; never use 1, 2, 3...
            self._sessions[s.id] = s
            return s

    def get(self, session_id: str) -> Session | None:
        with self._lock:
            self._expire()
            s = self._sessions.get(session_id)
            if s:
                s.last_used = time.time()
            return s

    def delete(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def _expire(self) -> None:
        now = time.time()
        for sid in [k for k, s in self._sessions.items() if now - s.last_used > self.ttl]:
            del self._sessions[sid]


def trim_history(messages: list[dict], max_turns: int = config.MAX_HISTORY_TURNS) -> list[dict]:
    """Keep the most recent turns; always start on a user message so roles alternate."""
    keep = messages[-max_turns * 2:]
    while keep and keep[0]["role"] != "user":
        keep = keep[1:]
    return keep
