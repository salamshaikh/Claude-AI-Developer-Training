"""Shared helpers used by every demo and lab."""
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

# Read the .env file that sits next to this file. A variable already set in
# Windows (for example with setx) wins over the value in .env.
ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

# Windows consoles may not use UTF-8, which breaks on some characters.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
FAST_MODEL = os.getenv("CLAUDE_FAST_MODEL", "claude-haiku-5-5")


def get_client(**kwargs) -> anthropic.Anthropic:
    """Create a client. The SDK reads ANTHROPIC_API_KEY by itself."""
    if "api_key" not in kwargs and not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
    return anthropic.Anthropic(**kwargs)


def text_of(message) -> str:
    """Join the text blocks. A reply can start with a 'thinking' block,
    so never assume that content[0] is the answer."""
    return "".join(b.text for b in message.content if b.type == "text")


def show(message) -> None:
    """Print the answer followed by the metadata developers should watch."""
    if message.stop_reason == "refusal":
        print("Claude declined this request. Details:", message.stop_details)
    else:
        print(text_of(message) or "(no text returned)")
    u = message.usage
    print(f"\n[model={message.model} stop_reason={message.stop_reason} "
          f"input_tokens={u.input_tokens} output_tokens={u.output_tokens}]")
    if message.stop_reason == "max_tokens":
        print("WARNING: the reply was cut off. Raise max_tokens.")
