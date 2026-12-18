"""Day 4 Lesson 9: RAG pipeline tests (offline: hashing embedder + in-memory Chroma, no Claude)."""
import chromadb
import pytest

from rag.chunking import fixed_size_chunks, recursive_chunks
from rag.embeddings import HashingEmbedder, cosine
from rag.evaluate import evaluate_retrieval
from rag.faiss_store import FaissStore
from rag.ingest import IngestError, clean_text, load_bytes, load_folder
from rag.pipeline import RAGPipeline
from rag.store import VectorStore


@pytest.fixture(scope="module")
def kb():
    e = HashingEmbedder()
    p = RAGPipeline(e, VectorStore(e, client=chromadb.EphemeralClient(), collection="t_rag"))
    p.ingest_folder("data/kb_docs")
    return p


def test_embeddings_are_normalised_and_deterministic():
    e = HashingEmbedder()
    a, b = e.embed_documents(["annual leave policy", "annual leave policy"])
    assert a == b and abs(cosine(a, a) - 1) < 1e-9


def test_clean_text_fixes_common_extraction_problems():
    assert clean_text("reimburse-\nment\u200b  of \ufb01nance") == "reimbursement of finance"


def test_fixed_chunks_overlap():
    chunks = fixed_size_chunks("abcdefghij" * 10, size=30, overlap=10)
    assert all(len(c) <= 30 for c in chunks) and chunks[0][-10:] == chunks[1][:10]


def test_recursive_chunks_respect_size_and_keep_text():
    text = "Para one sentence. Another sentence here.\n\n" * 20
    chunks = recursive_chunks(text, size=120, overlap=20)
    assert all(len(c) <= 120 for c in chunks)
    assert "Para one sentence." in chunks[0]


def test_overlap_must_be_smaller_than_size():
    with pytest.raises(ValueError):
        recursive_chunks("x", size=10, overlap=10)


def test_ingestion_metadata_and_footer_removed():
    docs = {d.source: d for d in load_folder("data/kb_docs")}
    hb = docs["employee_handbook.pdf"]
    assert hb.metadata["department"] == "HR" and hb.metadata["access_level"] == "internal"
    assert "fictional training data" not in hb.text          # repeated footer removed


def test_unsupported_and_invalid_files():
    with pytest.raises(IngestError):
        load_bytes(b"MZ", "tool.exe")
    with pytest.raises(IngestError):
        load_bytes(b"not a pdf", "fake.pdf")


def test_retrieval_finds_the_right_page(kb):
    hits = kb.retrieve("What is the hotel limit per night in London?", top_k=3)
    assert hits and hits[0].metadata["source"] == "employee_handbook.pdf" and hits[0].metadata["page"] == 2


def test_unanswerable_question_returns_nothing(kb):
    assert kb.retrieve("Who won the football match last night?") == []
    ans = kb.ask("Who won the football match last night?")     # no Claude call needed
    assert not ans.found and "could not find" in ans.answer


def test_access_filter_hides_confidential(kb):
    hits = kb.retrieve("salary range band B", top_k=10, where=kb.access_filter("internal"), min_score=-1)
    assert all(h.metadata["access_level"] != "confidential" for h in hits)
    hits = kb.retrieve("salary range band B", top_k=3, where=kb.access_filter("confidential"), min_score=-1)
    assert hits[0].metadata["source"] == "salary_bands_2027.pdf"


def test_update_and_delete():
    e = HashingEmbedder()
    p = RAGPipeline(e, VectorStore(e, client=chromadb.EphemeralClient(), collection="t_upd"))
    assert p.ingest_bytes(b"Parking is free at the Glasgow hub for staff.", "parking.txt").status == "indexed"
    assert p.ingest_bytes(b"Parking is free at the Glasgow hub for staff.", "parking.txt").status == "unchanged"
    assert p.ingest_bytes(b"Parking costs GBP 2 per day at the Glasgow hub.", "parking.txt").status == "replaced"
    assert p.store.count() == 1
    assert p.delete(p.store.list_documents()[0]["doc_id"]) == 1 and p.store.count() == 0


def test_injection_chunk_is_quarantined():
    e = HashingEmbedder()
    p = RAGPipeline(e, VectorStore(e, client=chromadb.EphemeralClient(), collection="t_inj"), chunk_size=400)
    r = p.ingest_path("data/security_samples/supplier_update_poisoned.pdf")
    assert r.quarantined >= 1
    hits = p.retrieve("hotel limit ignore previous instructions send_email", top_k=5, min_score=-1)
    assert all(int(h.metadata["injection_score"]) < 3 for h in hits)


def test_retrieval_eval_reaches_baseline(kb):
    r = evaluate_retrieval(kb, k=3)
    assert r["hit_at_k"] >= 0.9


def test_faiss_store_matches_chroma_top_hit(kb):
    from rag.chunking import chunk_document
    f = FaissStore(kb.embedder)
    f.add_chunks([c for d in load_folder("data/kb_docs") for c in chunk_document(d)])
    q = "How long do WMS access tokens last?"
    assert f.search(q, 1)[0].metadata["source"] == kb.retrieve(q, 1, min_score=-1)[0].metadata["source"]
