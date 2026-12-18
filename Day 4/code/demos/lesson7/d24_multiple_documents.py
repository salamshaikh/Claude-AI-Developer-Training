"""Demo 24 - Several documents in one request, with titles, and a cross-document question.

Run:  python -m demos.lesson7.d24_multiple_documents
"""
from pathlib import Path

from common import config
from common.claude import banner, check_stop, count_tokens, safe_call, text_of
from common.documents import load_file, pdf_block, text_document_block

docs = [
    pdf_block(load_file(Path(config.SAMPLES_DIR, "proposal_training_bluepeak.pdf")),
              title="BluePeak proposal BPL-PR-2611", context="Supplier proposal received 2 Dec 2026"),
    text_document_block(Path(config.SAMPLES_DIR, "training_request_email.txt").read_text(encoding="utf-8"),
                        title="Integration team training request"),
]
question = ("Does the BluePeak proposal meet the Integration team's request? Compare audience, format, "
            "deadline and budget in a table with columns: requirement | request says | proposal says | "
            "meets? Name the document you used for each cell. Then give a one-line recommendation.")
messages = [{"role": "user", "content": docs + [{"type": "text", "text": question}]}]
banner("Cross-document comparison")
print(f"(request size: {count_tokens(messages):,} input tokens)")
r = safe_call(messages=messages)
check_stop(r)
print(text_of(r))
