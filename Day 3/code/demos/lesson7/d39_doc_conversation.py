"""Demo 39 - A document-based conversation with prompt caching.

The PDF goes in the FIRST user message with cache_control. Every later question re-sends the
whole history (the API is stateless), but the cached prefix is read at a fraction of the price.
Watch cache_creation_input_tokens on turn 1 and cache_read_input_tokens after.
(The minimum cacheable prefix depends on the model; very small documents may not be cached.)

Run:  python -m demos.lesson7.d39_doc_conversation            (scripted)
      python -m demos.lesson7.d39_doc_conversation --chat     (type your own questions)
"""
import sys
from pathlib import Path

from common import config
from common.claude import banner, safe_call, text_of
from common.documents import load_file, pdf_block

data = load_file(Path(config.SAMPLES_DIR, "policy_handbook.pdf"))
history: list[dict] = []
SYSTEM = "You answer questions about the attached handbook only, citing section numbers. Be brief."


def ask_doc(question: str) -> str:
    if not history:   # first turn carries the document
        content = [pdf_block(data, title="Policy handbook", cache=True), {"type": "text", "text": question}]
    else:
        content = question
    history.append({"role": "user", "content": content})
    r = safe_call(system=SYSTEM, messages=history)
    history.append({"role": "assistant", "content": r.content})
    u = r.usage
    print(f"  (in={u.input_tokens:,}  cache_write={getattr(u, 'cache_creation_input_tokens', 0) or 0:,}  "
          f"cache_read={getattr(u, 'cache_read_input_tokens', 0) or 0:,}  out={u.output_tokens})")
    return text_of(r)


questions = ["What is the hotel limit outside London?", "And in London?",
             "Which section covers phishing, and how fast must it be reported?"]
if "--chat" in sys.argv:
    while (q := input("\nYou: ").strip()) not in ("", "/quit"):
        print("Claude:", ask_doc(q))
else:
    for q in questions:
        banner(q)
        print(ask_doc(q))
