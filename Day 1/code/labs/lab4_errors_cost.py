"""Lab 4: provoke failures, handle them, and track cost.
Start tools/mock_api.py in another terminal before running scenarios 4 to 6."""
import _path  # noqa: F401
import csv
import time
from datetime import datetime, timezone

import anthropic

from common import FAST_MODEL, ROOT, get_client
from pricing import estimate_cost

MOCK_URL = "http://127.0.0.1:8765"
LOG = ROOT / "usage_log.csv"


def call(client, *, model=FAST_MODEL, max_tokens=1024, messages=None):
    """Send one request. Return the message, or None after explaining the failure."""
    messages = messages or [{"role": "user", "content": "Say hello in five words."}]
    try:
        message = client.messages.create(model=model, max_tokens=max_tokens, messages=messages)
    except anthropic.AuthenticationError as exc:
        print(f"401 bad key -> fix configuration, do not retry. {exc.message}")
    except anthropic.PermissionDeniedError as exc:
        print(f"403 not allowed -> check workspace and role. {exc.message}")
    except anthropic.NotFoundError as exc:
        print(f"404 not found -> check the model ID and URL. {exc.message}")
    except anthropic.BadRequestError as exc:
        print(f"400 invalid request -> fix the request. {exc.message}")
    except anthropic.ContentTooLargeError as exc:
        print(f"413 too large -> send less data. {exc.message}")
    except anthropic.RateLimitError as exc:
        wait = exc.response.headers.get("retry-after")
        print(f"429 rate limited -> retry-after={wait}. {exc.message}")
    except anthropic.APITimeoutError:
        print("Timeout -> retry, stream, or raise the timeout.")
    except anthropic.APIConnectionError as exc:
        print(f"Connection failed -> check network. {exc.__cause__}")
    except anthropic.APIStatusError as exc:
        print(f"{exc.status_code} server side -> retry later. request id {exc.request_id}")
    else:
        if message.stop_reason == "max_tokens":
            print("Success status, but the answer was cut off (stop_reason=max_tokens).")
        log_usage(message)
        return message
    return None


def log_usage(message) -> None:
    cost = estimate_cost(message.model, message.usage)
    new_file = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new_file:
            writer.writerow(["utc_time", "model", "input_tokens", "output_tokens", "usd"])
        writer.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         message.model, message.usage.input_tokens,
                         message.usage.output_tokens, f"{cost:.8f}"])
    print(f"OK  in={message.usage.input_tokens} out={message.usage.output_tokens} cost=${cost:.8f}")


def with_backoff(client, model, attempts=3):
    """Manual exponential backoff, shown for learning. The SDK already does this."""
    for attempt in range(1, attempts + 1):
        try:
            return client.messages.create(
                model=model, max_tokens=64,
                messages=[{"role": "user", "content": "hi"}])
        except (anthropic.RateLimitError, anthropic.InternalServerError,
                anthropic.OverloadedError) as exc:
            header = exc.response.headers.get("retry-after")
            delay = float(header) if header else 2 ** (attempt - 1)
            print(f"attempt {attempt} failed with {exc.status_code}")
            if attempt < attempts:
                print(f"  waiting {delay:.0f}s")
                time.sleep(delay)
    print("Gave up. In a real system: queue the job or tell the user.")


def main() -> None:
    real = get_client()
    mock = get_client(api_key="mock-key", base_url=MOCK_URL, max_retries=0)

    print("\n1) Invalid API key")
    call(get_client(api_key="sk-ant-this-is-wrong", max_retries=0))

    print("\n2) Invalid request: ending on an assistant turn (prefill) is rejected")
    call(real, messages=[{"role": "user", "content": "Name a colour."},
                         {"role": "assistant", "content": "The colour is"}])

    print("\n3) Connection error: nothing listens on port 9")
    call(get_client(api_key="mock-key", base_url="http://127.0.0.1:9", max_retries=0))

    print("\n4) Rate limit (mock)")
    call(mock, model="mock-429")

    print("\n5) Token limit errors (mock)")
    call(mock, model="mock-too-long")
    call(mock, model="mock-too-large")

    print("\n6) Retry with backoff (mock)")
    with_backoff(mock, "mock-529")

    print("\n7) Truncated output (real)")
    call(real, max_tokens=5,
         messages=[{"role": "user", "content": "Explain DNS in one paragraph."}])

    print("\n8) A successful call, logged")
    call(real)

    if LOG.exists():
        with LOG.open(encoding="utf-8") as handle:
            total = sum(float(r["usd"]) for r in csv.DictReader(handle))
        print(f"\nTotal estimated spend in {LOG.name}: ${total:.6f}")


if __name__ == "__main__":
    main()
