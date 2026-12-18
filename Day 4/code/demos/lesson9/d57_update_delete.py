"""Demo 57 - Updating and deleting indexed documents.

Lesson 9, Section C. Re-ingesting a file with the same name REPLACES its chunks (no stale
duplicates); unchanged files are skipped by content hash; deleting removes every chunk.

Run:  python -m demos.lesson9.d57_update_delete
"""
import chromadb

from common.claude import banner
from rag.embeddings import get_embedder
from rag.pipeline import RAGPipeline
from rag.store import VectorStore

emb = get_embedder()
kb = RAGPipeline(emb, VectorStore(emb, client=chromadb.EphemeralClient()))
v1 = b"Parking policy v1: staff parking at the Glasgow hub is free for all employees."
v2 = b"Parking policy v2: staff parking at the Glasgow hub costs GBP 2 per day from March 2027."

banner("1. Ingest v1, then the SAME bytes again")
print(kb.ingest_bytes(v1, "parking_policy.txt", {"department": "Facilities"}))
print(kb.ingest_bytes(v1, "parking_policy.txt", {"department": "Facilities"}))

banner("2. Ingest v2 under the same file name -> replaced")
print(kb.ingest_bytes(v2, "parking_policy.txt", {"department": "Facilities"}))
print([h.text for h in kb.retrieve("Glasgow hub parking cost", min_score=-1)])

banner("3. Delete the document")
doc_id = kb.store.list_documents()[0]["doc_id"]
print(f"deleted {kb.delete(doc_id)} chunks; remaining={kb.store.count()}")
