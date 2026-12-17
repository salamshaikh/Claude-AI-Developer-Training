"""Demo 21 - Approach 2: send the PDF itself to Claude as a document block.

The API converts each page to an image AND extracts its text, so Claude can use
tables, charts, layout and even scanned pages. You pay for both (text + image tokens).

Run:  python -m demos.lesson7.d21_pdf_direct [path/to/file.pdf]
"""
import json
import sys
import time
from pathlib import Path

from common import config
from common.claude import banner, check_stop, safe_call, text_of, usage_line
from common.documents import DocumentError, inspect_pdf, load_file, pdf_block, summarise_request

path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(config.SAMPLES_DIR, "scanned_delivery_note.pdf"))
try:
    data = load_file(path)
    info = inspect_pdf(data)                       # validate BEFORE sending
except DocumentError as err:
    sys.exit(f"Cannot send {path.name}: {err}")
print(f"{path.name}: {info.pages} page(s), {len(data) / 1024:.0f} KB, scanned={info.looks_scanned}")

content = [
    pdf_block(data, title=path.name),              # 1. the document first
    {"type": "text", "text": "What is this document? Extract every field you can read "
                             "as a bullet list. Say 'unreadable' for anything you cannot read."},
]

banner("The request we send (base64 shortened for display)")
print(json.dumps({"model": config.MODEL, "max_tokens": config.MAX_TOKENS,
                  "messages": [{"role": "user", "content": summarise_request(content)}]}, indent=2))

banner("The response")
t = time.time()
response = safe_call(messages=[{"role": "user", "content": content}])
check_stop(response)
print(text_of(response))
print(f"\n({usage_line(response, t)})")
print("Note the input tokens: each page costs its text tokens PLUS an image of the page.")
