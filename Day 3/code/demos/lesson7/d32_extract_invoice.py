"""Demo 32 - Extract customer and invoice details into validated JSON, from a PDF AND an image.

Same schema, two input types: the extraction layer does not care where the document came from.

Run:  python -m demos.lesson7.d32_extract_invoice
"""
from pathlib import Path

from common import config
from common.claude import banner
from common.documents import image_block, load_file, pdf_block
from common.extraction import ExtractionFailed, Invoice, check_invoice, extract, to_pretty_json

INSTRUCTIONS = ("Extract the invoice. 'supplier' is the company that issued it; 'customer' is the "
                "Bill to party. tax_rate_percent as a number, e.g. 20.")
sources = {
    "PDF": pdf_block(load_file(Path(config.SAMPLES_DIR, "invoice_INV-2026-0412.pdf"))),
    "image": image_block(load_file(Path(config.SAMPLES_DIR, "invoice_scan.png"))),
}
for label, block in sources.items():
    banner(f"Invoice from {label}")
    try:
        invoice, usage = extract(Invoice, [block], INSTRUCTIONS)
    except ExtractionFailed as err:
        print("Extraction failed validation -> send to manual review.\nRaw output:", err.raw[:500])
        continue
    print(to_pretty_json(invoice))
    problems = check_invoice(invoice)
    print("\nBusiness rules:", "PASSED" if not problems else "FAILED")
    for p in problems:
        print(" -", p)
    print(f"(tokens in={usage.input_tokens:,} out={usage.output_tokens:,})")
