"""Day 3 enhancements 1-6: document upload, processing, image understanding, summarisation,
structured extraction and document-based question answering.

A DocumentLibrary belongs to ONE user session (documents are never shared between users).
It reuses the Day 3 building blocks in common/documents.py and common/extraction.py and the
Day 2 ideas (XML organisation, structured outputs, validation, grounding).
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

from common.claude import check_stop, safe_call, text_of, text_with_citations
from common.documents import (DocumentError, IMAGE_MEDIA_TYPES, image_block, inspect_image, inspect_pdf,
                              pdf_block, shrink_image, sniff_media_type, text_document_block)
from common.extraction import (ContractSummary, DocumentClassification, EmployeeRecord, Invoice,
                               TrainingRequirements, check_invoice, extract)
from knowledge_assistant import prompts

MAX_DOCS_PER_SESSION = 10


@dataclass
class DocRecord:
    id: str
    name: str
    kind: Literal["pdf", "image", "text"]
    size_bytes: int
    data: bytes = field(repr=False)
    media_type: str = ""
    pages: int | None = None
    scanned: bool = False
    summary: str | None = None
    category: str | None = None

    def public(self) -> dict:
        """What the API returns: never the raw bytes."""
        return {"id": self.id, "name": self.name, "kind": self.kind, "size_kb": round(self.size_bytes / 1024),
                "pages": self.pages, "scanned": self.scanned, "summary": self.summary, "category": self.category}

    def block(self, citations: bool = False) -> dict:
        if self.kind == "pdf":
            return pdf_block(self.data, title=self.name, citations=citations and not self.scanned, cache=True)
        if self.kind == "image":
            return image_block(self.data, self.media_type)
        return text_document_block(self.data.decode("utf-8"), title=self.name, citations=citations, cache=True)


class GenericFacts(BaseModel):
    title: str
    key_facts: list[str] = Field(description="Up to 10 facts with numbers/dates/IDs as written")
    action_items: list[str]




class DocumentLibrary:
    def __init__(self):
        self.docs: dict[str, DocRecord] = {}

    # -------------------------------------------------------------- 1-2 upload + processing
    def add(self, data: bytes, name: str) -> DocRecord:
        if len(self.docs) >= MAX_DOCS_PER_SESSION:
            raise DocumentError(f"This session already has {MAX_DOCS_PER_SESSION} documents. Remove one first.")
        name = (name or "upload").replace("/", "_").replace("\\", "_")[:120]   # never trust file names
        kind_type = sniff_media_type(data)
        doc_id = secrets.token_hex(4)
        if kind_type == "application/pdf":
            info = inspect_pdf(data)
            rec = DocRecord(doc_id, name, "pdf", len(data), data, kind_type, info.pages, info.looks_scanned)
        elif kind_type in IMAGE_MEDIA_TYPES:
            inspect_image(data)
            small, media_type = shrink_image(data)
            rec = DocRecord(doc_id, name, "image", len(data), small, media_type)
        elif kind_type == "text/plain":
            rec = DocRecord(doc_id, name, "text", len(data), data, kind_type)
        else:
            raise DocumentError("Unsupported file. Upload PDF, JPEG/PNG/GIF/WebP images or UTF-8 text.")
        self.docs[doc_id] = rec
        return rec

    def get(self, doc_id: str) -> DocRecord:
        if doc_id not in self.docs:
            raise KeyError(doc_id)
        return self.docs[doc_id]

    def remove(self, doc_id: str) -> None:
        self.docs.pop(doc_id, None)

    # -------------------------------------------------------------- 4 summarisation
    def summarise(self, doc_id: str, audience: str = "a busy manager") -> str:
        doc = self.get(doc_id)
        if doc.summary:
            return doc.summary                                  # cached: do not pay twice
        r = safe_call(system=prompts.SYSTEM, max_tokens=800, messages=[{"role": "user", "content": [
            doc.block(), {"type": "text", "text": prompts.DOC_SUMMARY.render(audience=audience, max_words=120)}]}])
        check_stop(r)
        doc.summary = text_of(r)
        return doc.summary

    # -------------------------------------------------------------- 3 + 5 image understanding + extraction
    def extract(self, doc_id: str) -> dict:
        """Classify, then run the extractor for that category, then validate in Python."""
        doc = self.get(doc_id)
        cls, _ = extract(DocumentClassification, [doc.block()], "Classify this document.", max_tokens=500)
        doc.category = cls.category
        schema, instructions = {
            "invoice": (Invoice, "Extract the invoice. supplier = issuer, customer = bill-to party."),
            "receipt": (Invoice, "Extract the receipt as an invoice: merchant = supplier, guest/company = customer."),
            "contract": (ContractSummary, "Extract the contract summary and all key dates (stated or calculated)."),
            "proposal": (TrainingRequirements, "Extract the client's requirements stated in this proposal."),
            "email": (TrainingRequirements, "Extract the requirements in this request."),
            "hr_form": (EmployeeRecord, "Extract the employee's details."),
        }.get(cls.category, (GenericFacts, "Extract the key facts and action items."))
        data, _ = extract(schema, [doc.block()], instructions)
        result = {"document": doc.public(), "classification": cls.model_dump(mode="json"),
                  "schema": schema.__name__, "data": data.model_dump(mode="json"), "validation": []}
        if isinstance(data, Invoice):
            result["validation"] = check_invoice(data) or ["All invoice checks passed"]
        if cls.contains_personal_data:
            result["validation"].append("Contains personal data: handle under the data-protection policy")
        return result

    # -------------------------------------------------------------- 6 document question answering
    def ask(self, question: str, doc_ids: list[str] | None = None, history_text: str = "") -> dict:
        docs = [self.get(d) for d in (doc_ids or list(self.docs))]
        if not docs:
            return {"answer": "Upload a document first, then ask about it.", "sources": [], "grounded": False}
        # Citations need text: off if any selected PDF is a scan (a request cannot mix cited/uncited documents).
        use_citations = not any(d.scanned for d in docs)
        content = [d.block(citations=use_citations) for d in docs]
        follow_up = f"<conversation_so_far>\n{history_text}\n</conversation_so_far>\n" if history_text else ""
        content.append({"type": "text", "text": prompts.DOC_QA.render(question=question, history=follow_up or "(none)")})
        r = safe_call(system=prompts.SYSTEM, max_tokens=1200, messages=[{"role": "user", "content": content}])
        check_stop(r)
        if use_citations:
            answer, refs = text_with_citations(r)
            sources = [f"[{x['n']}] {x['document']} " + (f"p.{x['pages']}" if x.get("pages") else "")
                       + f": \"{x['cited_text'].strip()[:100]}\"" for x in refs]
            return {"answer": answer, "sources": sources, "grounded": bool(refs)}
        return {"answer": text_of(r), "sources": [d.name for d in docs], "grounded": False}
