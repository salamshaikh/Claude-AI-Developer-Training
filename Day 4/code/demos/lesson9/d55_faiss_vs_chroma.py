"""Demo 55 - The same chunks in FAISS and in Chroma.

Lesson 9, Section B. Same embeddings, same question: compare results, and see what FAISS leaves to
you (metadata, filtering, persistence format).

Run:  python -m demos.lesson9.d55_faiss_vs_chroma
"""
import time

import chromadb

from common.claude import banner
from rag.chunking import chunk_document
from rag.embeddings import get_embedder
from rag.faiss_store import FaissStore
from rag.ingest import load_folder
from rag.store import VectorStore

emb = get_embedder()
chunks = [c for d in load_folder("data/kb_docs") for c in chunk_document(d, size=500, overlap=80)]
chroma = VectorStore(emb, client=chromadb.EphemeralClient(), collection="cmp")
faiss_store = FaissStore(emb)
for name, store in [("Chroma", chroma), ("FAISS", faiss_store)]:
    t = time.perf_counter()
    store.add_chunks(chunks)
    print(f"{name:<7} indexed {len(chunks)} chunks in {1000 * (time.perf_counter() - t):.0f} ms")

q = "How long do WMS access tokens last?"
for name, store in [("Chroma", chroma), ("FAISS", faiss_store)]:
    banner(f"{name}: {q}")
    for h in store.search(q, 3):
        print(f"  {h.score:.3f} {h.citation}")
    print("  with filter department=IT:", [h.citation for h in store.search(q, 2, where={"department": "IT"})])

faiss_store.save("data/faiss_demo")
print("\nFAISS saved to data/faiss_demo/ (index.faiss + records.json that WE had to write).")
