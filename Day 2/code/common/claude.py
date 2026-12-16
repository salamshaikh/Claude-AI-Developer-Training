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


def safe_call(**params):
    """create_message() with the Day 1 error-handling chain.

    Most specific exceptions first. The SDK has already retried
    rate-limit and server errors twice before we get here.
    """
    try:
        return create_message(**params)
    except anthropic.AuthenticationError:
        sys.exit("Authentication failed: is ANTHROPIC_API_KEY set and valid?")
    except anthropic.PermissionDeniedError:
        sys.exit("Your key does not have access to this model or feature.")
    except anthropic.NotFoundError:
        sys.exit(f"Model or endpoint not found. Check CLAUDE_MODEL={config.MODEL!r}.")
    except anthropic.BadRequestError as e:
        sys.exit(f"Bad request (fix the code, do not retry): {e.message}")
    except anthropic.RateLimitError:
        sys.exit("Still rate limited after retries. Wait a minute and try again.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Network problem: cannot reach the Claude API.")


def banner(title: str) -> None:
    print("\n" + "=" * 72 + f"\n{title}\n" + "=" * 72)
