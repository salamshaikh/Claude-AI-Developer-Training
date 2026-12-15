"""Challenge 2: model solution."""
import _path  # noqa: F401
import anthropic

from common import FAST_MODEL, get_client, text_of
from pricing import estimate_cost

BUDGET_USD = 0.01
WARN_TOKENS = 2000


def main() -> None:
    client = get_client()
    history, spent = [], 0.0
    while True:
        question = input("\nYou (Enter to quit): ").strip()
        if not question:
            break
        if spent >= BUDGET_USD:
            print(f"Budget of ${BUDGET_USD} reached. Session closed.")
            break
        attempt = history + [{"role": "user", "content": question}]
        try:
            size = client.messages.count_tokens(model=FAST_MODEL, messages=attempt).input_tokens
            if size > WARN_TOKENS:
                print(f"Warning: this request is {size} input tokens.")
            reply = client.messages.create(model=FAST_MODEL, max_tokens=2048, messages=attempt)
        except anthropic.APIError as exc:
            print("Request failed:", exc.message)
            continue  # history is unchanged
        cost = estimate_cost(FAST_MODEL, reply.usage)
        spent += cost  # billed even if we do not keep the turn
        if reply.stop_reason == "refusal":
            print("Claude declined that request.")
            continue
        history = attempt + [{"role": "assistant", "content": reply.content}]
        print("Claude:", text_of(reply))
        print(f"[turn ${cost:.6f} | session ${spent:.6f} of ${BUDGET_USD}]")


if __name__ == "__main__":
    main()
