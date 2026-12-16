"""Lab 2: one question, three system prompts."""
import _path  # noqa: F401
import anthropic

from common import MODEL, get_client, text_of

PERSONAS = {
    "Python programming assistant": (
        "You are a senior Python developer helping a colleague. Answer with a short "
        "explanation, then working, type-hinted code, then one edge case to test."),
    "Business analyst": (
        "You are a business analyst writing for a non-technical sponsor. Cover the "
        "business goal, stakeholders, assumptions, risks and success measures. No code."),
    "Technical documentation writer": (
        "You are a technical writer. Produce a reference page with the headings "
        "Purpose, Prerequisites, Steps and Troubleshooting. Use imperative voice."),
}
DEFAULT = "We need to import customer records from a CSV file into our CRM every night."


def main() -> None:
    client = get_client()
    question = input(f"Scenario (Enter for default):\n{DEFAULT}\n> ").strip() or DEFAULT
    for name, system_prompt in PERSONAS.items():
        print(f"\n{'=' * 20} {name} {'=' * 20}")
        try:
            message = client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=system_prompt,  # top-level field, not a chat turn
                messages=[{"role": "user", "content": question}],
            )
        except anthropic.APIError as exc:
            print("Request failed:", exc.message)
            continue
        print(text_of(message))
        print(f"[stop_reason={message.stop_reason} output_tokens={message.usage.output_tokens}]")


if __name__ == "__main__":
    main()
