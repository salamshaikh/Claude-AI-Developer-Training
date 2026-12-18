"""Demo 20 - Approach 1: extract PDF text locally with PyMuPDF, then process it with Claude.

Step 1 runs WITHOUT the API: free, fast, private (nothing leaves your machine).
Step 2 shows the weakness: a scanned PDF has no text layer, so extraction returns nothing.
Step 3 sends the extracted text (with page tags) to Claude.

Run:  python -m demos.lesson7.d20_pdf_extract_text
Needs: pip install pymupdf   (import name: pymupdf; licence AGPL-3.0 or commercial)
"""
from pathlib import Path

from common import config
from common.claude import ask, banner
from common.documents import extract_pdf_pages, inspect_pdf, load_file, pages_as_xml

banner("Step 1 - extract text from a digital PDF (no API call)")
data = load_file(Path(config.SAMPLES_DIR, "wms_api_guide.pdf"))
info = inspect_pdf(data)
pages = extract_pdf_pages(data)
print(f"pages={info.pages}  characters={info.text_chars}  scanned={info.looks_scanned}")
print("First 400 characters of page 1:\n" + pages[0][:400])

banner("Step 2 - the same code on a scanned PDF")
scan = load_file(Path(config.SAMPLES_DIR, "scanned_delivery_note.pdf"))
scan_info = inspect_pdf(scan)
print(f"pages={scan_info.pages}  characters={scan_info.text_chars}  scanned={scan_info.looks_scanned}")
print("Extracted text:", repr(extract_pdf_pages(scan)[0]) or "''")
print("-> Text extraction cannot read scans. Options: send the PDF directly (Demo 21), or run OCR first.")

banner("Step 3 - process the extracted text with Claude")
doc_xml = pages_as_xml(pages, source="wms_api_guide.pdf")
print(ask(f"{doc_xml}\n\nList every HTTP error code with the action a developer should take, "
          "and give the page number for each, as a compact table."))
