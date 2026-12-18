"""Demo 37 - Document-grounded Q&A with citations and page references.

citations: {"enabled": true} on each document block. The answer comes back as several
text blocks; cited blocks carry page_location (PDF) or char_location (text) citations.
NOTE: citations cannot be combined with output_config.format (400 error), and scanned
PDFs without a text layer cannot be cited.

Run:  python -m demos.lesson7.d37_doc_qa_citations ["your question"]
"""
import sys
from pathlib import Path

from common import config
from common.claude import banner, check_stop, safe_call, text_with_citations
from common.documents import load_file, pdf_block

question = sys.argv[1] if len(sys.argv) > 1 else \
    "How much notice do we need to give to stop the contract renewing, and what happens if availability drops below target?"
data = load_file(Path(config.SAMPLES_DIR, "contract_msa_brightwave.pdf"))
r = safe_call(
    system="Answer only from the provided documents. If they do not contain the answer, say so.",
    messages=[{"role": "user", "content": [
        pdf_block(data, title="MSA-2026-031 BrightWave", citations=True),
        {"type": "text", "text": question}]}])
check_stop(r)
answer, refs = text_with_citations(r)
banner(f"Q: {question}")
print(answer)
banner("Sources")
for ref in refs:
    where = f"page {ref['pages']}" if "pages" in ref else f"chars {ref.get('chars')}"
    print(f"[{ref['n']}] {ref['document']}, {where}: \"{ref['cited_text'].strip()[:140]}\"")
print("\nRaw structure of the first cited block:")
first = next((b for b in r.content if b.type == "text" and getattr(b, "citations", None)), None)
print(first.model_dump_json(indent=2)[:700] if first else "(no citations returned)")
