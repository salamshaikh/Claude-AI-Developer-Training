"""Central configuration. Every script reads settings from here, never hardcodes them.

All values come from environment variables so the same code runs in class,
at home and in production. The API key is NEVER stored here: the Anthropic
SDK reads ANTHROPIC_API_KEY from the environment by itself.
"""
import os


def _load_dotenv() -> None:
    """Load KEY=VALUE lines from code/.env into os.environ (real env vars win)."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            value = value.strip().strip('"').strip("'")
            if value:
                os.environ.setdefault(key.strip(), value)


_load_dotenv()

# Model ID checked against Anthropic's model list on 16 Dec 2026.
# Model names change: confirm on https://platform.claude.com/docs/en/about-claude/models/overview
MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")

# Effort controls how much the model thinks: low | medium | high | xhigh | max.
# Claude Opus 5.5 defaults to "medium"; we use "low" in class for speed and cost.
EFFORT = os.environ.get("CLAUDE_EFFORT", "low")

MAX_TOKENS = int(os.environ.get("CLAUDE_MAX_TOKENS", "4000"))

# Server-side refusal fallback (beta). See common/claude.py.
USE_FALLBACKS = os.environ.get("CLAUDE_USE_FALLBACKS", "1") == "1"

OFFLINE_MODE = os.environ.get("OFFLINE_MODE", "0") == "1"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")

# ---- Day 3: documents, images and web apps
# App-level limits, deliberately stricter than the API's (128 MB request, 600 PDF pages).
MAX_UPLOAD_MB = float(os.environ.get("MAX_UPLOAD_MB", "20"))
MAX_PDF_PAGES = int(os.environ.get("MAX_PDF_PAGES", "100"))
SAMPLES_DIR = os.path.join(DATA_DIR, "samples")
# Web apps (Lab 3 chatbot, Knowledge Assistant web UI)
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get(
    "ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",") if o.strip()]
MAX_HISTORY_TURNS = int(os.environ.get("MAX_HISTORY_TURNS", "20"))
SESSION_TTL_MINUTES = int(os.environ.get("SESSION_TTL_MINUTES", "60"))

# ---- Day 4: RAG, agents and security
# Anthropic does NOT offer an embedding model (checked 18 Dec 2026 on
# platform.claude.com/docs/en/build-with-claude/embeddings). Claude generates; a separate
# provider embeds. We use Voyage AI (the provider Anthropic's docs describe) or an offline
# hashing embedder for class without a Voyage key.
#   EMBEDDING_PROVIDER = voyage | local | auto (auto = voyage if VOYAGE_API_KEY is set, else local)
EMBEDDING_PROVIDER = os.environ.get("EMBEDDING_PROVIDER", "auto")
VOYAGE_MODEL = os.environ.get("VOYAGE_MODEL", "voyage-4")          # 1024-dim default
VOYAGE_DIMENSION = int(os.environ.get("VOYAGE_DIMENSION", "1024"))  # 256 | 512 | 1024 | 2048
VOYAGE_RERANK_MODEL = os.environ.get("VOYAGE_RERANK_MODEL", "rerank-3")
CHROMA_DIR = os.environ.get("CHROMA_DIR", os.path.join(DATA_DIR, "chroma"))
KB_DOCS_DIR = os.path.join(DATA_DIR, "kb_docs")
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "800"))               # characters
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", "120"))
RAG_TOP_K = int(os.environ.get("RAG_TOP_K", "5"))
# Minimum similarity for a chunk to count as evidence. None = use the embedder's default
# (they differ: Voyage and the offline hashing embedder produce very different score ranges).
RAG_MIN_SCORE = float(os.environ["RAG_MIN_SCORE"]) if os.environ.get("RAG_MIN_SCORE") else None
RAG_MAX_CONTEXT_CHARS = int(os.environ.get("RAG_MAX_CONTEXT_CHARS", "12000"))

# Agent limits (Lesson 10 Section F). The application enforces these, not the model.
AGENT_MAX_ITERATIONS = int(os.environ.get("AGENT_MAX_ITERATIONS", "8"))
AGENT_MAX_TOOL_CALLS = int(os.environ.get("AGENT_MAX_TOOL_CALLS", "10"))
AGENT_MAX_TOTAL_TOKENS = int(os.environ.get("AGENT_MAX_TOTAL_TOKENS", "300000"))
AGENT_MAX_COST_USD = float(os.environ.get("AGENT_MAX_COST_USD", "0.50"))
AGENT_WALL_CLOCK_S = float(os.environ.get("AGENT_WALL_CLOCK_S", "120"))
TOOL_TIMEOUT_S = float(os.environ.get("TOOL_TIMEOUT_S", "10"))
TOOL_MAX_RETRIES = int(os.environ.get("TOOL_MAX_RETRIES", "2"))

# USD per million tokens (input, output). Copied from Anthropic's pricing table, cached
# 3 Nov 2026. Used ONLY for budget estimates. Verify on the pricing page before relying on it.
PRICES_PER_MTOK = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

# Security (Lesson 11)
LOG_DIR = os.environ.get("LOG_DIR", os.path.join(ROOT, "logs"))
# "key:role,key:role". Generate keys with:  python -c "import secrets; print(secrets.token_urlsafe(32))"
APP_API_KEYS = os.environ.get("APP_API_KEYS", "")
RATE_LIMIT_PER_MINUTE = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "30"))
