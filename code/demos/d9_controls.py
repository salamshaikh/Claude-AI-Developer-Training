"""Lesson 3: generation controls, and what happened to temperature."""
import _path  # noqa: F401
from common import MODEL, get_client, show

client = get_client()
prompt = [{"role": "user", "content": "List five risks of a cloud migration, one per line, numbered."}]

print("=== 1. stop_sequences: stop before item 3 ===")
show(client.messages.create(model=MODEL, max_tokens=2048, messages=prompt,
                            stop_sequences=["3."]))

print("\n=== 2. low effort ===")
show(client.messages.create(model=MODEL, max_tokens=2048, messages=prompt,
                            output_config={"effort": "low"}))

print("\n=== 3. temperature with SDK 2.x ===")
try:
    client.messages.create(model=MODEL, max_tokens=2048, messages=prompt, temperature=0.2)
except TypeError as exc:
    # Python rejects it before anything is sent. API version 2026-10-21 removed
    # temperature, top_p and top_k; the server would answer 400.
    print("TypeError:", exc)
