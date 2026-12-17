"""Demo 38 - Questions across multiple documents, insufficient information, and a grounding check.

Each answer is JSON with verbatim evidence quotes + page numbers. Python then checks every quote
really appears on that page of the extracted text. A quote that is not found = unsupported answer.

Run:  python -m demos.lesson7.d38_doc_qa_guardrails
"""
import re
from pathlib import Path

from pydantic import BaseModel, Field

from common import config
from common.claude import banner
from common.documents import extract_pdf_pages, load_file, pdf_block
from common.extraction import extract

FILES = ["contract_msa_brightwave.pdf", "invoice_INV-2026-0412.pdf", "wms_api_guide.pdf"]


class Evidence(BaseModel):
    document: str
    page: int
    quote: str = Field(description="Exact words copied from the page, max 25 words")


class GroundedAnswer(BaseModel):
    answer_found: bool
    answer: str
    evidence: list[Evidence]
    missing_information: list[str]


docs = {name: load_file(Path(config.SAMPLES_DIR, name)) for name in FILES}
pages = {name: extract_pdf_pages(d) for name, d in docs.items()}
blocks = [pdf_block(d, title=name, cache=(name == FILES[-1])) for name, d in docs.items()]  # cache the prefix
RULES = ("Answer ONLY from the documents. Every claim needs evidence: an exact quote and its page. "
         "If the documents do not contain the answer, set answer_found=false, say what is missing, "
         "and do not guess. Never use outside knowledge.")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


for q in ["What is the WMS rate limit and what should a client do when it is exceeded?",
          "Is the Northgate invoice total within BrightWave's monthly fee?",
          "What is BrightWave's company registration number?",            # not in any document
          "Which carrier will deliver the Northgate order?"]:                 # not in any document
    a, _ = extract(GroundedAnswer, blocks, f"{RULES}\n\nQuestion: {q}", max_tokens=1200)
    banner(q)
    print(("ANSWER: " if a.answer_found else "NOT FOUND: ") + a.answer)
    for e in a.evidence:
        page_text = pages.get(e.document, [""] * 99)
        ok = 0 < e.page <= len(page_text) and norm(e.quote) in norm(page_text[e.page - 1])
        print(f"  {'verified' if ok else 'UNVERIFIED'}  {e.document} p.{e.page}: \"{e.quote}\"")
    if a.missing_information:
        print("  missing:", "; ".join(a.missing_information))
