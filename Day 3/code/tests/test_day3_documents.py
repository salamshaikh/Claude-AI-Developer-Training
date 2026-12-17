"""Offline unit tests for Day 3 document handling and validation (no API key, no network).

Run:  python -m pytest -q tests/test_day3_documents.py
"""
import base64
import io
from datetime import date
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from common.documents import (DocumentError, block_for_file, extract_pdf_pages, image_block, inspect_image,
                              inspect_pdf, pdf_block, shrink_image, sniff_media_type, split_pdf, summarise_request)
from common.extraction import ContractSummary, Invoice, LineItem, Party, check_invoice, strict_schema
from common.sessions import trim_history

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


def png(w, h) -> bytes:
    buf = io.BytesIO(); Image.new("RGB", (w, h), "white").save(buf, "PNG"); return buf.getvalue()


def test_sniff_by_content_not_name():
    assert sniff_media_type((SAMPLES / "invoice_INV-2026-0412.pdf").read_bytes()) == "application/pdf"
    assert sniff_media_type(png(60, 60)) == "image/png"
    assert sniff_media_type(b"MZ\x90\x00\xff\xfe") == "application/octet-stream"


def test_inspect_pdf_digital_and_scanned():
    assert not inspect_pdf((SAMPLES / "contract_msa_brightwave.pdf").read_bytes()).looks_scanned
    info = inspect_pdf((SAMPLES / "scanned_delivery_note.pdf").read_bytes())
    assert info.looks_scanned and info.text_chars == 0


def test_reject_non_pdf_and_encrypted():
    with pytest.raises(DocumentError):
        inspect_pdf(b"hello world, not a pdf")
    doc = pymupdf.open(); doc.new_page(); data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,
                                                            owner_pw="o", user_pw="u")
    with pytest.raises(DocumentError, match="password"):
        inspect_pdf(data)


def test_page_limit():
    with pytest.raises(DocumentError, match="pages"):
        inspect_pdf((SAMPLES / "policy_handbook.pdf").read_bytes(), max_pages=5)


def test_extract_and_split():
    data = (SAMPLES / "policy_handbook.pdf").read_bytes()
    pages = extract_pdf_pages(data)
    assert "Information Security" in pages[0]
    chunks = split_pdf(data, 5)
    assert [inspect_pdf(c).pages for c in chunks] == [5, 5, len(pages) - 10]


def test_pdf_block_shape():
    b = pdf_block(b"%PDF-1.7 x", title="t", citations=True, cache=True)
    assert b["type"] == "document" and b["source"]["media_type"] == "application/pdf"
    assert b["citations"] == {"enabled": True} and b["cache_control"] == {"type": "ephemeral"}
    assert "\n" not in b["source"]["data"] and base64.b64decode(b["source"]["data"]) == b"%PDF-1.7 x"


def test_image_validation_and_shrink():
    with pytest.raises(DocumentError):
        inspect_image(png(20, 20))                        # too small to read
    big = png(4000, 1000)
    small, mt = shrink_image(big)
    assert mt == "image/png" and max(Image.open(io.BytesIO(small)).size) == 2576
    assert image_block(small)["source"]["media_type"] == "image/png"


def test_block_for_file_rejects_binary():
    with pytest.raises(DocumentError, match="Unsupported"):
        block_for_file(b"PK\x03\x04 docx zip bytes \xff\xfe\x00")


def test_summarise_request_hides_data():
    out = summarise_request([pdf_block(b"%PDF-1.7 secret")])
    assert "secret" not in str(out) and "base64 chars" in out[0]["source"]["data"]


def test_strict_schema_rules():
    s = strict_schema(ContractSummary)
    assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
    assert "minimum" not in str(s) and "default" not in str(s)


def _invoice(**kw):
    base = dict(invoice_number="INV-1", invoice_date=date(2026, 11, 28), due_date=date(2026, 12, 28),
                purchase_order="PO-1", supplier=Party(name="S", contact_person=None, address=None, email=None, customer_id=None),
                customer=Party(name="C", contact_person=None, address=None, email=None, customer_id=None),
                currency="GBP", line_items=[LineItem(description="a", quantity=2, unit_price=10, amount=20)],
                subtotal=20, tax_rate_percent=20, tax_amount=4, total=24)
    base.update(kw)
    return Invoice(**base)


def test_invoice_rules():
    assert check_invoice(_invoice()) == []
    assert any("subtotal" in p for p in check_invoice(_invoice(subtotal=25, tax_amount=5, total=30)))
    assert any("Due date" in p for p in check_invoice(_invoice(due_date=date(2026, 1, 1))))
    assert any("PO" in p for p in check_invoice(_invoice(purchase_order=None)))


def test_trim_history_starts_with_user():
    msgs = [{"role": r, "content": str(i)} for i, r in enumerate(["user", "assistant"] * 30)]
    out = trim_history(msgs, max_turns=5)
    assert len(out) == 10 and out[0]["role"] == "user"
