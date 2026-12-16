"""Lab 1: ask Claude a question, show the answer, handle errors."""
import _path  # noqa: F401
import anthropic

from common import MODEL, get_client, show


def ask(client: anthropic.Anthropic, question: str) -> None:
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            messages=[{"role": "user", "content": question}],
        )
    # Order matters: put the narrow classes before the broad ones.
    except anthropic.AuthenticationError:
        print("Your API key was rejected. Check the .env file.")
    except anthropic.RateLimitError:
        print("Too many requests or spend limit reached. Wait and try again.")
    except anthropic.APITimeoutError:
        print("The request timed out. Try again.")
    except anthropic.APIConnectionError:
        print("Could not reach the API. Check your network.")
    except anthropic.APIStatusError as exc:
        print(f"API error {exc.status_code}: {exc.message} (request id {exc.request_id})")
    else:
        show(message)


def main() -> None:
    client = get_client()
    while True:
        question = input("\nYour question (Enter to quit): ").strip()
        if not question:
            break
        ask(client, question)


if __name__ == "__main__":
    main()
