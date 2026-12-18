"""Demo 48 - Embeddings: text -> vector, and cosine similarity.

Lesson 9, Section B.  Requires: nothing (offline) or VOYAGE_API_KEY for real semantic embeddings.
Claude (the Messages API) does NOT produce embeddings: this demo calls the EMBEDDING provider only.

Run:  python -m demos.lesson9.d48_embeddings_basics
      EMBEDDING_PROVIDER=voyage python -m demos.lesson9.d48_embeddings_basics
"""
from common.claude import banner
from rag.embeddings import cosine, get_embedder

emb = get_embedder()
banner(f"Embedder: {emb.name} (dimension {emb.dim})")

sentences = [
    "Employees receive 25 days of annual leave per year.",          # A
    "How much holiday do staff get?",                               # B: same meaning, different words
    "Staff are entitled to 25 days annual leave.",                  # C: same meaning, shared words
    "The WMS API returns HTTP 429 when the rate limit is exceeded.",  # D: unrelated
]
vectors = emb.embed_documents(sentences)
print(f"Each sentence became a list of {len(vectors[0])} numbers. First 6 of sentence A:")
print("  ", [round(v, 4) for v in vectors[0][:6]])

banner("Cosine similarity matrix (1.0 = same direction, ~0 = unrelated)")
labels = "ABCD"
print("      " + "      ".join(labels))
for i, vi in enumerate(vectors):
    print(labels[i] + "  " + "  ".join(f"{cosine(vi, vj):5.2f}" for vj in vectors))

banner("Query vs documents (query embedded with input_type='query')")
q = emb.embed_query("How many days off do I get?")
for s, v in sorted(zip(sentences, vectors), key=lambda x: -cosine(q, x[1])):
    print(f"  {cosine(q, v):5.2f}  {s}")
if emb.name.startswith("hashing"):
    print("\nOffline hashing embedder: B ('holiday') scores LOW against A ('annual leave') because they share no")
    print("words. Run again with VOYAGE_API_KEY set: a semantic model ranks B close to A. That is the point of embeddings.")
