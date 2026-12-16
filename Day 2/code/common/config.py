"""Central configuration. Every script reads settings from here, never hardcodes them.

All values come from environment variables so the same code runs in class,
at home and in production. The API key is NEVER stored here: the Anthropic
SDK reads ANTHROPIC_API_KEY from the environment by itself.
"""
import os


def _load_dotenv() -> None:
    """Load code/.env into os.environ (real environment variables win).

    Tiny stand-in for python-dotenv so there is no extra dependency. It must run
    before the Anthropic client is created, which reads ANTHROPIC_API_KEY.
    """
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8-sig") as f:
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
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")

# Effort controls how much the model thinks: low | medium | high | xhigh | max.
# Claude Opus 5.5 defaults to "medium"; we use "low" in class for speed and cost.
EFFORT = os.environ.get("CLAUDE_EFFORT", "low")

MAX_TOKENS = int(os.environ.get("CLAUDE_MAX_TOKENS", "4000"))

# Server-side refusal fallback (beta). See common/claude.py.
USE_FALLBACKS = os.environ.get("CLAUDE_USE_FALLBACKS", "1") == "1"

OFFLINE_MODE = os.environ.get("OFFLINE_MODE", "0") == "1"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
