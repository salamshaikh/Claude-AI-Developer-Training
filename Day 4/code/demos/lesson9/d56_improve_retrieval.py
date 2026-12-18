"""Demo 56 - Improving retrieval quality: top-k, threshold, hybrid search, reranking.

Lesson 9, Section D. Exact codes ("TRN-305", "E409") are where keyword search helps vectors.
Reranking with Voyage rerank-3 runs only when VOYAGE_API_KEY is set (otherwise it is skipped).

Run:  python -m demos.lesson9.d56_improve_retrieval
"""
from common.claude import banner
from rag.demo_kb import demo_pipeline
from rag.evaluate import evaluate_retrieval

kb = demo_pipeline()
q = "prerequisite for TRN-305"
for label, kw in [("vector only", {}), ("hybrid (vector + BM25, RRF)", {"hybrid": True}),
                  ("hybrid + rerank", {"hybrid": True, "rerank": True})]:
    banner(f"{label}: {q!r}")
    for h in kb.retrieve(q, top_k=3, min_score=-1, **kw):
        print(f"  {h.score:.3f}  {h.citation:<34} {h.text[:60]!r}")

banner("Effect of top-k on hit rate (evaluation set)")
for k in (1, 3, 5):
    r = evaluate_retrieval(kb, k=k)
    print(f"  k={k}: hit@k={r['hit_at_k']}  MRR={r['mrr']}")
print("\nMore k = higher recall but more tokens, cost and distraction for Claude. Pick k with data.")
