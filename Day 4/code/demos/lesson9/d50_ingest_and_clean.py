"""Demo 50 - Document ingestion: extract, clean, attach metadata.

Lesson 9, Section C. Shows the raw PyMuPDF text next to the cleaned text, the repeated footer
being removed, and the metadata every chunk will inherit.

Run:  python -m demos.lesson9.d50_ingest_and_clean
"""
import pymupdf

from common.claude import banner
from rag.ingest import clean_text, load_document

PATH = "data/kb_docs/employee_handbook.pdf"

banner("1. Raw text straight from the PDF (page 2)")
with pymupdf.open(PATH) as doc:
    raw = doc[1].get_text("text")
print(raw)

banner("2. After load_document(): cleaned, footer removed, metadata attached")
d = load_document(PATH)
print(f"doc_id={d.doc_id}  title={d.title!r}  pages={len(d.pages)}")
print("metadata:", d.metadata)
print("-" * 40)
print(d.pages[1].text)

banner("3. What clean_text() fixes")
messy = "Re\u00adimburse-\nment of \ufb01nance costs\u200b is   capped.\r\n\r\n\r\n\r\nNext   para"
print("before:", repr(messy))
print("after: ", repr(clean_text(messy)))
