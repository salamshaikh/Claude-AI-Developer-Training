"""Demo 51 - How chunk size and overlap change retrieval quality.

Lesson 9, Section C. No Claude calls: we measure RETRIEVAL only (hit@3, MRR) on the 14 answerable
questions in data/rag_eval.json, for several chunking settings. Each setting gets its own
in-memory Chroma collection.

Run:  python -m demos.lesson9.d51_chunking_compare
"""
import chromadb

from common.claude import banner
from rag.chunking import fixed_size_chunks, recursive_chunks
from rag.embeddings import get_embedder
from rag.evaluate import evaluate_retrieval
from rag.pipeline import RAGPipeline
from rag.store import VectorStore

banner("1. Same text, three splitters")
text = open("data/policy_handbook.txt", encoding="utf-8").read()[:1400]
for name, chunks in [("fixed 300/0", fixed_size_chunks(text, 300, 0)),
                     ("fixed 300/60", fixed_size_chunks(text, 300, 60)),
                     ("recursive 300/60", recursive_chunks(text, 300, 60))]:
    print(f"{name:<18} {len(chunks)} chunks; chunk 2 starts: {chunks[1][:70]!r}")

banner("2. Retrieval quality per setting (higher is better)")
emb = get_embedder()
client = chromadb.EphemeralClient()
print(f"{'strategy':<10}{'size':>6}{'overlap':>9}{'chunks':>8}{'hit@3':>8}{'MRR':>7}{'no-answer':>11}")
for strategy, size, overlap in [("fixed", 200, 0), ("fixed", 400, 80), ("recursive", 300, 50),
                                ("recursive", 800, 120), ("recursive", 1500, 200)]:
    store = VectorStore(emb, client=client, collection=f"c{strategy}{size}{overlap}")
    p = RAGPipeline(emb, store, chunk_size=size, chunk_overlap=overlap, strategy=strategy)
    p.ingest_folder()
    r = evaluate_retrieval(p, k=3)
    print(f"{strategy:<10}{size:>6}{overlap:>9}{store.count():>8}{r['hit_at_k']:>8}{r['mrr']:>7}"
          f"{r['no_answer_accuracy']:>11}")
print("\nRead it like this: tiny chunks find the exact line but lose context; huge chunks dilute the")
print("vector and push the right passage down the ranking. Measure on YOUR documents and questions.")
