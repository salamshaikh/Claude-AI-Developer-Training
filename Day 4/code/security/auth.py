"""Authentication, role-based access control and rate limiting for FastAPI (Lesson 11, Section D).

Authentication = WHO are you?          (here: an API key in the X-API-Key header)
Authorization  = WHAT may you do?      (here: a role -> permissions table, checked per endpoint)

Keys are configured in APP_API_KEYS as "key:role,key:role". We store only SHA-256 hashes in memory
and compare with hmac.compare_digest (constant time). In production use your identity provider
(OIDC / OAuth 2.0, e.g. Entra ID, Okta, Auth0) and short-lived tokens instead of static keys.
"""
from __future__ import annotations

import hashlib
import hmac
import threading
import time
from collections import deque
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException

from common import config

ROLES = {
    # role:            (permissions,                                         document access level)
    "employee":        ({"ask", "agent"}, "internal"),
    "support_agent":   ({"ask", "agent", "customers"}, "internal"),
    "account_manager": ({"ask", "agent", "customers", "approve"}, "internal"),
    "admin":           ({"ask", "agent", "customers", "approve", "ingest", "delete", "audit"}, "confidential"),
}


@dataclass(frozen=True)
class Principal:
    key_id: str          # first 8 hex chars of the key hash: safe to log, useless to an attacker
    role: str

    @property
    def permissions(self) -> set[str]:
        return ROLES[self.role][0]

    @property
    def access_level(self) -> str:
        return ROLES[self.role][1]


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def load_keys(spec: str | None = None) -> dict[str, str]:
    """'k1:employee,k2:admin' -> {sha256(k1): 'employee', ...}. Unknown roles are rejected."""
    out = {}
    for item in filter(None, (s.strip() for s in (spec if spec is not None else config.APP_API_KEYS).split(","))):
        key, _, role = item.rpartition(":")
        if role not in ROLES or len(key) < 16:
            raise ValueError(f"APP_API_KEYS entry for role {role!r} is invalid (unknown role or key under 16 chars)")
        out[_hash(key)] = role
    return out


class Authenticator:
    def __init__(self, spec: str | None = None):
        self.keys = load_keys(spec)

    def __call__(self, x_api_key: str | None = Header(default=None)) -> Principal:
        if not x_api_key:
            raise HTTPException(401, "Missing X-API-Key header.", headers={"WWW-Authenticate": "ApiKey"})
        h = _hash(x_api_key)
        for stored, role in self.keys.items():
            if hmac.compare_digest(stored, h):
                return Principal(h[:8], role)
        raise HTTPException(401, "Invalid API key.", headers={"WWW-Authenticate": "ApiKey"})


def require(permission: str, authenticate: Authenticator):
    """FastAPI dependency factory: Depends(require('ingest', auth))."""
    def checker(principal: Principal = Depends(authenticate)) -> Principal:
        if permission not in principal.permissions:
            raise HTTPException(403, f"Your role ({principal.role}) may not perform '{permission}'.")
        return principal
    return checker


class RateLimiter:
    """Sliding-window limiter per principal, in memory (single process). Use Redis in production."""

    def __init__(self, per_minute: int = config.RATE_LIMIT_PER_MINUTE):
        self.per_minute = per_minute
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                retry = int(60 - (now - q[0])) + 1
                raise HTTPException(429, "Too many requests. Slow down.", headers={"Retry-After": str(retry)})
            q.append(now)
