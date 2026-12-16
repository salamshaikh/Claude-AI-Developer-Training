"""Lesson 3: the smallest useful request, with every response field explained."""
import _path  # noqa: F401
from common import MODEL, get_client

client = get_client()                      # reads the API key
message = client.messages.create(          # POST /v1/messages
    model=MODEL,                           # which model
    # max_tokens=2048,                       # hard cap on generated tokens
    messages=[{"role": "user", "content": "What is an API? Two sentences."}],
)
print("id         :", message.id)          # unique message id
print("request id :", message._request_id)  # quote this to support
print("role       :", message.role)        # always 'assistant'
print("model      :", message.model)
print("stop_reason:", message.stop_reason)
print("usage      :", message.usage.input_tokens, "in /", message.usage.output_tokens, "out")
for index, block in enumerate(message.content):
    print(f"block {index} type={block.type}")
    if block.type == "text":
        print(block.text)
