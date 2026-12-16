"""Demo 2: document understanding. Works with a .txt or .pdf file.
Usage: python demos/d2_summarise.py [path]"""
import _path  # noqa: F401
import base64
import sys
from pathlib import Path

from common import MODEL, ROOT, get_client, show

path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "leave_policy.pdf"

if path.suffix.lower() == ".pdf":
    # PDFs are sent as a base64 'document' content block.
    data = base64.standard_b64encode(path.read_bytes()).decode("utf-8")
    document = {"type": "document",
                "source": {"type": "base64", "media_type": "application/pdf", "data": data}}
else:
    document = {"type": "text",
                "text": f"<document>\n{path.read_text(encoding='utf-8')}\n</document>"}

task = ("Summarise this document in 5 bullet points for a new employee. "
        "Then answer: can someone on probation take 10 days of leave in month two? "
        "Use only the document. If it does not say, state that.")

message = get_client().messages.create(
    model=MODEL,
    max_tokens=4096,
    messages=[{"role": "user", "content": [document, {"type": "text", "text": task}]}],
)
show(message)
