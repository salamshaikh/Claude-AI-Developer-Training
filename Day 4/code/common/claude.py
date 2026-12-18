"""One place that talks to the Claude API.

Why a wrapper?
  * every demo gets the same model, effort, error handling and usage printout;
  * when Anthropic changes something, you fix it once, here.

create_message() takes exactly the same keyword arguments as
client.messages.create(): model, max_tokens, system, messages, tools,
output_config ... so everything you learn transfers directly.
"""
from __future__ import annotations

import sys
import time

import anthropic

from common import config

# The SDK reads ANTHROPIC_API_KEY (or an `ant auth login` profile) from the
# environment. max_retries=2 is the SDK default; it already retries 429/5xx.
client = anthropic.Anthropic(max_retries=2, timeout=120.0)

# Server-side fallback (beta, header value verified 16 Dec 2026): if the main
# model declines a request for safety reasons, the API re-runs it on a
# fallback model inside the same call. Turn off with CLAUDE_USE_FALLBACKS=0.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def create_message(**params):
    """Send one request to the Messages API and return the Message object."""
    params.setdefault("model", config.MODEL)
    params.setdefault("max_tokens", config.MAX_TOKENS)
    output_config = dict(params.pop("output_config", None) or {})
    output_config.setdefault("effort", config.EFFORT)
    params["output_config"] = output_config

    if config.USE_FALLBACKS:
        return client.beta.messages.create(
            betas=[FALLBACK_BETA], fallbacks="default", **params
        )
    return client.messages.create(**params)


def text_of(response) -> str:
    """Join the text blocks of a response.

    A response is a LIST of content blocks. With current models it can also
    contain 'thinking' blocks (empty by default) and 'tool_use' blocks, so
    never assume response.content[0] is text.
    """
    return "".join(b.text for b in response.content if b.type == "text").strip()


def check_stop(response) -> None:
    """Warn about stop reasons that mean the text may be incomplete."""
    if response.stop_reason == "max_tokens":
        print("[warning] Output was cut off at max_tokens. Raise CLAUDE_MAX_TOKENS.")
    elif response.stop_reason == "refusal":
        details = getattr(response, "stop_details", None)
        category = getattr(details, "category", None) if details else None
        print(f"[warning] The model declined this request (category: {category}).")


def usage_line(response, started: float | None = None) -> str:
    u = response.usage
    parts = [f"model={response.model}", f"stop_reason={response.stop_reason}",
             f"in={u.input_tokens}", f"out={u.output_tokens}"]
    if started is not None:
        parts.append(f"{time.time() - started:.1f}s")
    return " | ".join(parts)


def ask(prompt: str, system: str | None = None, **extra) -> str:
    """Convenience: single user prompt in, text out, with friendly errors."""
    params = {"messages": [{"role": "user", "content": prompt}], **extra}
    if system:
        params["system"] = system
    started = time.time()
    response = safe_call(**params)
    check_stop(response)
    print(f"  ({usage_line(response, started)})")
    return text_of(response)


class ClaudeServiceError(RuntimeError):
    """A Claude API failure with a message that is safe to show a user.

    Day 3 change: safe_call() used to sys.exit(); that is fine in a script but would kill a
    web server. It now RAISES this error. Scripts still print a friendly message and exit
    (see _friendly_exit below); web apps catch it and return an HTTP error instead.
    """

    def __init__(self, message: str, status_code: int = 502, retryable: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


def safe_call(**params):
    """create_message() with the Day 1 error-handling chain.

    Most specific exceptions first. The SDK has already retried
    rate-limit and server errors twice before we get here.
    """
    try:
        return create_message(**params)
    except anthropic.AuthenticationError:
        raise ClaudeServiceError("Authentication failed: is ANTHROPIC_API_KEY set and valid?", 500) from None
    except anthropic.PermissionDeniedError:
        raise ClaudeServiceError("Your key does not have access to this model or feature.", 500) from None
    except anthropic.NotFoundError:
        raise ClaudeServiceError(f"Model or endpoint not found. Check CLAUDE_MODEL={config.MODEL!r}.", 500) from None
    except anthropic.BadRequestError as e:
        raise ClaudeServiceError(f"Bad request (fix the code, do not retry): {e.message}", 400) from None
    except anthropic.RateLimitError:
        raise ClaudeServiceError("Still rate limited after retries. Wait a minute and try again.", 503, True) from None
    except anthropic.APIStatusError as e:
        raise ClaudeServiceError(f"API error {e.status_code}: {e.message}", 502, e.status_code >= 500) from None
    except anthropic.APIConnectionError:
        raise ClaudeServiceError("Network problem: cannot reach the Claude API.", 503, True) from None


def _friendly_exit(exc_type, exc, tb, _default=sys.excepthook):
    """In command-line scripts, show ClaudeServiceError as one clear line instead of a traceback."""
    if issubclass(exc_type, ClaudeServiceError):
        print(f"\n[Claude API] {exc}", file=sys.stderr)
        sys.exit(1)
    _default(exc_type, exc, tb)


sys.excepthook = _friendly_exit


def banner(title: str) -> None:
    print("\n" + "=" * 72 + f"\n{title}\n" + "=" * 72)


# ---------------------------------------------------------------- Day 3 additions
def count_tokens(messages: list, system: str | None = None) -> int:
    """Exact input-token count for a request BEFORE you send it (free endpoint).

    Use it to decide: send the whole PDF, split it, or extract text first.
    """
    params = {"model": config.MODEL, "messages": messages}
    if system:
        params["system"] = system
    return client.messages.count_tokens(**params).input_tokens


def text_with_citations(response) -> tuple[str, list[dict]]:
    """Join text blocks and collect their citations (Lesson 7, Section E).

    With citations enabled the answer arrives as SEVERAL text blocks; the
    cited ones carry a `citations` list. We number each citation [1], [2]...
    """
    parts, refs = [], []
    for block in response.content:
        if block.type != "text":
            continue
        parts.append(block.text)
        for c in getattr(block, "citations", None) or []:
            ref = {"n": len(refs) + 1, "type": c.type, "document": getattr(c, "document_title", None),
                   "cited_text": c.cited_text}
            if c.type == "page_location":           # PDFs: 1-indexed, end is exclusive
                ref["pages"] = f"{c.start_page_number}-{c.end_page_number - 1}" \
                    if c.end_page_number - c.start_page_number > 1 else str(c.start_page_number)
            elif c.type == "char_location":         # plain text: character offsets
                ref["chars"] = f"{c.start_char_index}-{c.end_char_index}"
            refs.append(ref)
            parts.append(f" [{ref['n']}]")
    return "".join(parts).strip(), refs
