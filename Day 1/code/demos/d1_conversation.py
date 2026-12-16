"""Demo 1 (and Messages API): a multi-turn chat. The API keeps no memory,
so this program sends the whole history every time."""
import _path  # noqa: F401
import anthropic
from common import MODEL, get_client, text_of

client = get_client()
history = []  # alternating user and assistant turns

print("Chat with Claude. Type 'quit' to stop.")
while True:
    question = input("\nYou: ").strip()
    if question.lower() in {"quit", "exit"}:
        break
    if not question:
        continue
    history.append({"role": "user", "content": question})
    try:
        reply = client.messages.create(model=MODEL, max_tokens=4096, messages=history)
    except anthropic.APIError as exc:
        history.pop()  # drop the unanswered turn so the history stays valid
        print("Request failed:", exc.message)
        continue
    if reply.stop_reason == "refusal":
        history.pop()
        print("Claude declined that request.")
        continue
    # Append the content blocks unchanged (this keeps any thinking blocks).
    history.append({"role": "assistant", "content": reply.content})
    print("Claude:", text_of(reply))
    print(f"   (input tokens this turn: {reply.usage.input_tokens})")
