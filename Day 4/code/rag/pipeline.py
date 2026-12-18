"""The complete RAG lifecycle in one class (Lesson 9, Section E).

    INGESTION (offline, when documents change)          QUERY (online, per question)
    -----------------------------------------           ---------------------------------
    load -> clean -> chunk -> scan -> embed -> store    question -> validate -> embed query
                                                          -> vector search (top-k, filters)
                                                          -> score threshold -> (rerank)
                                                          -> context -> Claude -> citations

Used by the Lesson 9 demos, Lab 1, the agent's knowledge_search tool and the capstone.
"""
from __future__ import annotations

import logging
import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from common import config
from rag import generate
from rag.chunking import chunk_document
from rag.embeddings import Embedder, get_embedder, tokens
from rag.ingest import Document, load_bytes, load_document, load_folder
from rag.store import Hit, VectorStore
from security import injection

log = logging.getLogger("rag")

ACCESS_ORDER = ["public", "internal", "confidential"]   # each level can read the ones before it


@dataclass
class IngestReport:
    doc_id: str
    source: str
    status: str                 # indexed | unchanged | replaced | skipped
    chunks: int = 0
    quarantined: int = 0
    warnings: list[str] = field(default_factory=list)


class RAGPipeline:
    def __init__(self, embedder: Embedder | None = None, store: VectorStore | None = None,
                 chunk_size: int = config.CHUNK_SIZE, chunk_overlap: int = config.CHUNK_OVERLAP,
                 strategy: str = "recursive", collection: str = "kb"):
        self.embedder = embedder or get_embedder()
        self.store = store or VectorStore(self.embedder, collection=collection)
        self.chunk_size, self.chunk_overlap, self.strategy = chunk_size, chunk_overlap, strategy
        self.min_score = config.RAG_MIN_SCORE if config.RAG_MIN_SCORE is not None \
            else self.embedder.default_min_score

    # ================================================================ ingestion
    def ingest_document(self, doc: Document) -> IngestReport:
        if not doc.pages:
            return IngestReport(doc.doc_id, doc.source, "skipped", warnings=doc.warnings or ["empty document"])
        old_hash = self.store.document_hash(doc.doc_id)
        if old_hash == doc.metadata["content_hash"]:
            return IngestReport(doc.doc_id, doc.source, "unchanged", warnings=doc.warnings)
        removed = self.store.delete_document(doc.doc_id) if old_hash else 0   # UPDATE = delete + add

        chunks = chunk_document(doc, self.strategy, self.chunk_size, self.chunk_overlap, self.embedder)
        quarantined = 0
        for c in chunks:                       # indirect prompt injection check at ingestion time
            report = injection.scan(c.text)
            c.metadata["injection_score"] = report.score
            c.metadata["injection_signals"] = ",".join(report.signals)
            if report.risky:
                quarantined += 1
        self.store.add_chunks(chunks)
        status = "replaced" if removed else "indexed"
        log.info("ingest %s doc=%s chunks=%d quarantined=%d", status, doc.doc_id, len(chunks), quarantined)
        return IngestReport(doc.doc_id, doc.source, status, len(chunks), quarantined, doc.warnings)

    def ingest_path(self, path: str | Path, metadata: dict | None = None) -> IngestReport:
        return self.ingest_document(load_document(path, metadata))

    def ingest_bytes(self, data: bytes, filename: str, metadata: dict | None = None) -> IngestReport:
        return self.ingest_document(load_bytes(data, filename, metadata))

    def ingest_folder(self, folder: str | Path = config.KB_DOCS_DIR) -> list[IngestReport]:
        return [self.ingest_document(d) for d in load_folder(folder)]

    def delete(self, doc_id: str) -> int:
        return self.store.delete_document(doc_id)

    # ================================================================ retrieval
    @staticmethod
    def access_filter(access_level: str = "internal", department: str | None = None) -> dict:
        """Metadata filter enforcing who may read what. Applied INSIDE the vector search, so
        chunks a user may not see never reach the prompt (never rely on the model to hide them)."""
        allowed = ACCESS_ORDER[: ACCESS_ORDER.index(access_level) + 1]
        clauses = [{"access_level": {"$in": allowed}}]
        if department:
            clauses.append({"department": department})
        return clauses[0] if len(clauses) == 1 else {"$and": clauses}

    def retrieve(self, question: str, top_k: int = config.RAG_TOP_K, where: dict | None = None,
                 min_score: float | None = None, exclude_risky: bool = True,
                 hybrid: bool = False, rerank: bool = False) -> list[Hit]:
        min_score = self.min_score if min_score is None else min_score
        fetch = top_k * 3 if (hybrid or rerank) else top_k
        hits = self.store.search(question, fetch, where)
        if hybrid:
            hits = self._hybrid(question, hits, where, top_k * 3)
        hits = [h for h in hits if h.score >= min_score]                    # relevance threshold
        if exclude_risky:
            risky = [h for h in hits if int(h.metadata.get("injection_score", 0)) >= 3]
            for h in risky:
                log.warning("excluded risky chunk %s signals=%s", h.chunk_id, h.metadata.get("injection_signals"))
            hits = [h for h in hits if h not in risky]
        if rerank and hits:
            hits = self._rerank(question, hits)
        return hits[:top_k]

    def _hybrid(self, question: str, vector_hits: list[Hit], where: dict | None, k: int) -> list[Hit]:
        """Hybrid search: combine vector ranking with keyword (BM25) ranking using Reciprocal
        Rank Fusion. Keywords rescue exact terms embeddings blur: codes like 'TRN-204' or 'E429'."""
        corpus = self.store.all_chunks(where)
        if not corpus:
            return vector_hits
        docs = [tokens(h.text) for h in corpus]
        avg = sum(len(d) for d in docs) / len(docs)
        df = Counter(t for d in docs for t in set(d))
        q = tokens(question)
        def bm25(d: list[str], k1: float = 1.5, b: float = 0.75) -> float:
            tf = Counter(d)
            return sum(math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * (k1 + 1)
                       / (tf[t] + k1 * (1 - b + b * len(d) / avg)) for t in q if t in tf)
        keyword = sorted(zip(corpus, map(bm25, docs)), key=lambda x: x[1], reverse=True)[:k]
        rrf: dict[str, float] = {}
        by_id = {h.chunk_id: h for h in vector_hits}
        for rank, h in enumerate(vector_hits):
            rrf[h.chunk_id] = rrf.get(h.chunk_id, 0) + 1 / (60 + rank)
        for rank, (h, s) in enumerate(keyword):
            if s <= 0:
                continue
            rrf[h.chunk_id] = rrf.get(h.chunk_id, 0) + 1 / (60 + rank)
            by_id.setdefault(h.chunk_id, h)
        missing = [cid for cid in by_id if by_id[cid].score == 0.0]
        if missing:   # keyword-only hits: compute a real similarity so the threshold still applies
            qv = self.embedder.embed_query(question)
            from rag.embeddings import cosine
            for cid in missing:
                h = by_id[cid]
                h.score = round(cosine(qv, self.embedder.embed_documents([h.text])[0]), 4)
        return sorted(by_id.values(), key=lambda h: rrf.get(h.chunk_id, 0), reverse=True)

    def _rerank(self, question: str, hits: list[Hit]) -> list[Hit]:
        """Second-stage reranking with a cross-encoder (Voyage rerank). Needs VOYAGE_API_KEY;
        silently keeps the original order without one."""
        try:
            import os
            import voyageai
            if not os.environ.get("VOYAGE_API_KEY"):
                return hits
            res = voyageai.Client().rerank(question, [h.text for h in hits], model=config.VOYAGE_RERANK_MODEL)
            return [hits[r.index] for r in res.results]
        except Exception as exc:  # reranking is an optimisation: never fail the request over it
            log.warning("rerank skipped: %s", type(exc).__name__)
            return hits

    # ================================================================ generation
    def ask(self, question: str, top_k: int = config.RAG_TOP_K, where: dict | None = None,
            mode: str = "citations", history: list[dict] | None = None, **retrieve_kw) -> generate.GroundedAnswer:
        hits = self.retrieve(question, top_k, where, **retrieve_kw)
        if not hits:   # insufficient context: do not call Claude at all (saves cost, prevents guessing)
            return generate.GroundedAnswer(generate.NOT_FOUND_REPLY, False,
                                           notes=[f"no chunk scored >= {self.min_score}"])
        if mode == "json":
            return generate.answer_json(question, hits)
        return generate.answer_with_citations(question, hits, history)
