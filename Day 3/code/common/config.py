"""Central configuration. Every script reads settings from here, never hardcodes them.

All values come from environment variables so the same code runs in class,
at home and in production. The API key is NEVER stored here: the Anthropic
SDK reads ANTHROPIC_API_KEY from the environment by itself.
"""
import os

# Load Day 3/code/.env (if present) so ANTHROPIC_API_KEY etc. work without
# setting them in the shell. Real environment variables take precedence.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except ImportError:  # python-dotenv not installed: fall back to shell variables
    pass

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
