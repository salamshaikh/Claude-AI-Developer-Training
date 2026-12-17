"""Demo 23 - Summarise a PDF and identify its sections, as validated JSON.

Run:  python -m demos.lesson7.d23_summarize_and_sections [file.pdf]
"""
import sys
from pathlib import Path

from pydantic import BaseModel, Field

from common import config
from common.claude import banner
from common.documents import inspect_pdf, load_file, pdf_block
from common.extraction import extract, to_pretty_json


class Section(BaseModel):
    heading: str
    start_page: int
    summary: str = Field(description="One sentence")


class DocumentOutline(BaseModel):
    title: str
    document_type: str
    executive_summary: str = Field(description="At most 80 words, for a busy manager")
    sections: list[Section]
    key_numbers: list[str] = Field(description="Important amounts, dates, limits, as written")
    risks_or_actions: list[str]


path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(config.SAMPLES_DIR, "contract_msa_brightwave.pdf"))
data = load_file(path)
inspect_pdf(data)
banner(f"Outline of {path.name}")
outline, usage = extract(DocumentOutline, [pdf_block(data, title=path.name)],
                         "Produce the outline. Use the document's own headings and page numbers.")
print(to_pretty_json(outline))
print(f"\n{len(outline.sections)} sections | tokens in={usage.input_tokens} out={usage.output_tokens}")
