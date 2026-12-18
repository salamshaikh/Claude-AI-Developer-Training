"""The same store on FAISS, for comparison (Lesson 9, Section B).

FAISS (Meta) is a LIBRARY for fast vector search, not a database:
  * it stores vectors and integer ids only - no text, no metadata, no filtering;
  * you keep text/metadata yourself (here: a list + JSON file) and filter in Python;
  * deletes and updates need care (IndexIDMap + remove_ids, or rebuild the index);
  * it is extremely fast and scales to very large collections, with GPU options.

Chroma = batteries-included database (metadata, filters, persistence, client/server).
FAISS  = raw speed and control; you build the database features around it.

IndexFlatIP computes exact inner products. Because we L2-normalise every vector, inner product
equals cosine similarity. For millions of vectors you would switch to an approximate index
(IndexHNSWFlat or IndexIVFFlat), trading a little recall for a lot of speed.
"""
from __future__ import annotations

import json
from pathlib import Path

import faiss
import numpy as np

from rag.chunking import Chunk
from rag.store import Hit


def _normalise(vectors: list[list[float]]) -> np.ndarray:
    arr = np.asarray(vectors, dtype="float32")
    faiss.normalize_L2(arr)
    return arr


class FaissStore:
    def __init__(self, embedder):
        self.embedder = embedder
        self.index = faiss.IndexIDMap(faiss.IndexFlatIP(embedder.dim))
        self.records: dict[int, dict] = {}     # faiss int id -> {chunk_id, text, metadata}
        self._next = 0

    def add_chunks(self, chunks: list[Chunk]) -> int:
        if not chunks:
            return 0
        vectors = _normalise(self.embedder.embed_documents([c.text for c in chunks]))
        ids = np.arange(self._next, self._next + len(chunks), dtype="int64")
        self.index.add_with_ids(vectors, ids)
        for i, c in zip(ids.tolist(), chunks):
            self.records[i] = {"chunk_id": c.chunk_id, "text": c.text, "metadata": c.metadata}
        self._next += len(chunks)
        return len(chunks)

    def delete_document(self, doc_id: str) -> int:
        ids = [i for i, r in self.records.items() if r["metadata"].get("doc_id") == doc_id]
        if ids:
            self.index.remove_ids(np.asarray(ids, dtype="int64"))
            for i in ids:
                del self.records[i]
        return len(ids)

    def search(self, query: str, top_k: int = 5, where: dict | None = None) -> list[Hit]:
        if self.index.ntotal == 0:
            return []
        q = _normalise([self.embedder.embed_query(query)])
        # FAISS cannot filter: over-fetch, then filter metadata in Python
        k = min(self.index.ntotal, top_k * (4 if where else 1))
        scores, ids = self.index.search(q, k)
        hits = []
        for score, i in zip(scores[0].tolist(), ids[0].tolist()):
            if i == -1:
                continue
            r = self.records[i]
            if where and any(r["metadata"].get(key) != val for key, val in where.items()):
                continue
            hits.append(Hit(r["chunk_id"], r["text"], r["metadata"], round(float(score), 4)))
        return hits[:top_k]

    def save(self, folder: str | Path) -> None:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(folder / "index.faiss"))
        (folder / "records.json").write_text(json.dumps({"next": self._next, "records": self.records}))

    def load(self, folder: str | Path) -> None:
        folder = Path(folder)
        self.index = faiss.read_index(str(folder / "index.faiss"))
        data = json.loads((folder / "records.json").read_text())
        self._next = data["next"]
        self.records = {int(k): v for k, v in data["records"].items()}
