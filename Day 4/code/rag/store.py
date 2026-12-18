"""Vector store on Chroma (Lesson 9, Sections B and D).

What a vector database stores per chunk:   id | vector | text | metadata
What it does at query time:                 nearest-neighbour search (approximate, via an HNSW
                                            index) + optional metadata filter

We compute embeddings OURSELVES (embedding_function=None) and hand Chroma the vectors. That keeps
the embedding provider explicit and swappable, and it means Chroma never silently downloads its
own default model.

Chroma returns a DISTANCE. With the cosine space, distance = 1 - cosine similarity, so we convert
it back to a similarity score (higher = more relevant) before anything else sees it.
"""
from __future__ import annotations

from dataclasses import dataclass

import chromadb

from common import config
from rag.chunking import Chunk


@dataclass
class Hit:
    chunk_id: str
    text: str
    metadata: dict
    score: float          # cosine similarity, roughly -1..1 (higher is better)

    @property
    def citation(self) -> str:
        return f"{self.metadata.get('source')} p.{self.metadata.get('page')}"


def _clean_meta(meta: dict) -> dict:
    """Chroma metadata values must be str, int, float or bool (no None, lists or dicts)."""
    return {k: v for k, v in meta.items() if isinstance(v, (str, int, float, bool))}


class VectorStore:
    """One Chroma collection per embedder (never mix embedding models in one collection)."""

    def __init__(self, embedder, path: str | None = None, collection: str = "kb",
                 client: chromadb.ClientAPI | None = None):
        self.embedder = embedder
        # PersistentClient writes to disk so the index survives restarts.
        # Production alternative: chromadb.HttpClient(host=..., port=...) against a Chroma server.
        self.client = client or chromadb.PersistentClient(path=path or config.CHROMA_DIR)
        name = f"{collection}_{embedder.name}".replace("/", "-")[:60]
        self.collection = self.client.get_or_create_collection(
            name=name, embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},   # similarity metric for the index
            metadata={"embedder": embedder.name, "dimension": embedder.dim},
        )

    # ------------------------------------------------------------------ write
    def add_chunks(self, chunks: list[Chunk]) -> int:
        if not chunks:
            return 0
        vectors = self.embedder.embed_documents([c.text for c in chunks])
        # upsert = insert or overwrite by id, so re-running ingestion is safe (idempotent)
        self.collection.upsert(ids=[c.chunk_id for c in chunks], embeddings=vectors,
                               documents=[c.text for c in chunks],
                               metadatas=[_clean_meta(c.metadata) for c in chunks])
        return len(chunks)

    def delete_document(self, doc_id: str) -> int:
        """Remove every chunk of one document (used for deletes AND before re-indexing)."""
        existing = self.collection.get(where={"doc_id": doc_id}, include=[])["ids"]
        if existing:
            self.collection.delete(ids=existing)
        return len(existing)

    def document_hash(self, doc_id: str) -> str | None:
        got = self.collection.get(where={"doc_id": doc_id}, limit=1, include=["metadatas"])
        return got["metadatas"][0].get("content_hash") if got["ids"] else None

    # ------------------------------------------------------------------ read
    def search(self, query: str, top_k: int = 5, where: dict | None = None) -> list[Hit]:
        """Embed the query and return the top_k most similar chunks (optionally filtered)."""
        if self.collection.count() == 0:
            return []
        qvec = self.embedder.embed_query(query)
        res = self.collection.query(query_embeddings=[qvec], n_results=top_k, where=where or None,
                                    include=["documents", "metadatas", "distances"])
        return [Hit(cid, doc, meta or {}, round(1.0 - dist, 4))
                for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0],
                                                res["metadatas"][0], res["distances"][0])]

    def list_documents(self) -> list[dict]:
        got = self.collection.get(include=["metadatas"])
        docs: dict[str, dict] = {}
        for meta in got["metadatas"]:
            d = docs.setdefault(meta["doc_id"], {
                "doc_id": meta["doc_id"], "source": meta.get("source"), "title": meta.get("title"),
                "department": meta.get("department"), "access_level": meta.get("access_level"),
                "chunks": 0})
            d["chunks"] += 1
        return sorted(docs.values(), key=lambda d: d["source"] or "")

    def all_chunks(self, where: dict | None = None) -> list[Hit]:
        got = self.collection.get(where=where or None, include=["documents", "metadatas"])
        return [Hit(i, d, m, 0.0) for i, d, m in zip(got["ids"], got["documents"], got["metadatas"])]

    def count(self) -> int:
        return self.collection.count()

    def reset(self) -> None:
        name = self.collection.name
        meta = self.collection.metadata
        self.client.delete_collection(name)
        self.collection = self.client.get_or_create_collection(
            name=name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}}, metadata=meta)
