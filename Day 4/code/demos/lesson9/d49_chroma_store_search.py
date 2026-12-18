"""Demo 49 - Store embeddings in Chroma and run a similarity search (step by step, no helpers).

Lesson 9, Section B, demonstration steps 1-5:
  1 generate embeddings  2 store in Chroma  3 search  4 retrieve chunks  5 pass them to Claude

Run:  python -m demos.lesson9.d49_chroma_store_search
"""
import chromadb

from common.claude import banner, safe_call, text_of
from rag.embeddings import get_embedder

emb = get_embedder()
texts = [
    ("Hotel limits: GBP 160 per night in London and GBP 110 per night elsewhere in the UK.", "HR"),
    ("Mileage is paid at 45p per mile for the first 10,000 business miles in a tax year.", "HR"),
    ("Each WMS API client may send 600 requests per minute; above that it returns HTTP 429.", "IT"),
    ("Gold customers get a first response within 1 hour.", "Customer Service"),
]

banner("1-2. Embed and store (Chroma, in memory for this demo)")
client = chromadb.EphemeralClient()                    # PersistentClient(path=...) to keep it on disk
col = client.get_or_create_collection(f"demo49_{emb.name}", embedding_function=None,
                                      configuration={"hnsw": {"space": "cosine"}})
col.add(ids=[f"chunk-{i}" for i in range(len(texts))],
        embeddings=emb.embed_documents([t for t, _ in texts]),
        documents=[t for t, _ in texts],
        metadatas=[{"department": d, "source": "demo"} for _, d in texts])
print(f"Stored {col.count()} vectors of dimension {emb.dim}.")

banner("3-4. Similarity search: top 2 for a question")
question = "What is the hotel limit in London per night?"
res = col.query(query_embeddings=[emb.embed_query(question)], n_results=2,
                include=["documents", "metadatas", "distances"])
for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
    print(f"  similarity={1 - dist:.3f}  [{meta['department']}] {doc}")

banner("Same search with a METADATA FILTER (department = IT)")
res_it = col.query(query_embeddings=[emb.embed_query(question)], n_results=1, where={"department": "IT"})
print("  ", res_it["documents"][0])

banner("5. Pass the retrieved chunks to Claude")
context = "\n".join(f"- {d}" for d in res["documents"][0])
r = safe_call(system="Answer only from the context. If it is not there, say so.",
              messages=[{"role": "user", "content": f"<context>\n{context}\n</context>\n\nQuestion: {question}"}],
              max_tokens=300)
print(text_of(r))
