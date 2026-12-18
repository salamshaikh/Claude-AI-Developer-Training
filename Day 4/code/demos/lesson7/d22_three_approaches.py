"""Demo 22 - Which approach? Compare cost and capability BEFORE you build.

For each sample PDF we count input tokens (free endpoint) for:
  1. extracted text only      2. the PDF document block
and show whether text extraction even works (scanned files).

Run:  python -m demos.lesson7.d22_three_approaches
"""
from pathlib import Path

from common import config
from common.claude import banner, count_tokens
from common.documents import extract_pdf_pages, inspect_pdf, load_file, pages_as_xml, pdf_block

QUESTION = {"type": "text", "text": "Summarise this document."}
banner("Input tokens per approach (no answers generated, so no output cost)")
print(f"{'file':34} {'pages':>5} {'text tokens':>12} {'PDF tokens':>11}  advice")
for name in ["invoice_INV-2026-0412.pdf", "wms_api_guide.pdf", "contract_msa_brightwave.pdf",
             "scanned_delivery_note.pdf", "policy_handbook.pdf"]:
    data = load_file(Path(config.SAMPLES_DIR, name))
    info = inspect_pdf(data)
    text = pages_as_xml(extract_pdf_pages(data), name)
    t_text = count_tokens([{"role": "user", "content": [{"type": "text", "text": text}, QUESTION]}])
    t_pdf = count_tokens([{"role": "user", "content": [pdf_block(data), QUESTION]}])
    if info.looks_scanned:
        advice = "scan: send the PDF (or OCR first)"
    elif t_pdf > 2 * t_text:
        advice = "text-only questions: extracted text is cheaper"
    else:
        advice = "either; PDF if layout/tables matter"
    print(f"{name:34} {info.pages:>5} {t_text:>12,} {t_pdf:>11,}  {advice}")
print("\nRule of thumb: extract text for plain prose at scale; send the PDF when layout, tables,\n"
      "charts or scans matter; upload with the Files API when the same file is reused.")
