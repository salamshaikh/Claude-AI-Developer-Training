"""Demo 19 - Providing documents and text to Claude (Lesson 7, Section A).

Two ways to send TEXT you already have (email, transcript, .txt, extracted PDF text):
  A. inline in the prompt, wrapped in XML tags (Day 2 technique)
  B. as a `document` content block with source type "text" (needed for citations)

Run:  python -m demos.lesson7.d19_documents_as_text
"""
import json
from pathlib import Path

from common import config
from common.claude import ask, banner, count_tokens, safe_call, text_of
from common.documents import summarise_request, text_document_block

email = Path(config.SAMPLES_DIR, "training_request_email.txt").read_text(encoding="utf-8")
question = "Who is asking for what, by when, and with what budget? Answer in 3 bullets."

banner("A. Inline text inside XML tags")
prompt_a = f"<email>\n{email}\n</email>\n\n{question}"
print(ask(prompt_a))

banner("B. The same text as a document content block")
content_b = [text_document_block(email, title="Training request email"),   # document FIRST
             {"type": "text", "text": question}]                          # question LAST
print("Request content (what the SDK sends):")
print(json.dumps(summarise_request(content_b), indent=2)[:900])
r = safe_call(messages=[{"role": "user", "content": content_b}])
print("\nAnswer:\n" + text_of(r))

banner("Token cost of each form (count_tokens is free)")
print("A inline  :", count_tokens([{"role": "user", "content": prompt_a}]), "input tokens")
print("B document:", count_tokens([{"role": "user", "content": content_b}]), "input tokens")
print("\nTakeaway: same information, similar cost. Use B when you want citations or several titled documents.")
