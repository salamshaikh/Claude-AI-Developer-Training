"""Retrieval evaluation (Lesson 9, Section D). Measure retrieval BEFORE blaming the model.

If the right chunk is not retrieved, no prompt can save the answer. These metrics need only a
list of questions with the document (and optionally page) that should answer them - no Claude
calls, so they are cheap to run after every change to chunking, embeddings or top-k.

  hit@k   share of questions where a correct source appears in the top k results
  MRR     mean reciprocal rank: 1 if the correct source is first, 1/2 if second, ... 0 if absent
  no-answer accuracy   for questions the KB cannot answer: share that retrieve NOTHING above
                       the threshold (so the app says "not found" instead of guessing)
"""
from __future__ import annotations

import json
from pathlib import Path

from common import config

EVAL_FILE = Path(config.DATA_DIR) / "rag_eval.json"


def load_cases(path: str | Path = EVAL_FILE) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["cases"]


def _matches(hit, case) -> bool:
    if hit.metadata.get("source") != case["source"]:
        return False
    return "page" not in case or hit.metadata.get("page") == case["page"]


def evaluate_retrieval(pipeline, cases: list[dict] | None = None, k: int = 5) -> dict:
    cases = cases or load_cases()
    answerable = [c for c in cases if c.get("source")]
    unanswerable = [c for c in cases if not c.get("source")]
    hits_at_k, rr, rows = 0, 0.0, []
    for c in answerable:
        hits = pipeline.retrieve(c["question"], top_k=k, min_score=-1.0)
        rank = next((i for i, h in enumerate(hits, 1) if _matches(h, c)), None)
        hits_at_k += rank is not None
        rr += 1 / rank if rank else 0
        rows.append({"id": c["id"], "rank": rank, "top": hits[0].citation if hits else None})
    correct_empty = sum(1 for c in unanswerable if not pipeline.retrieve(c["question"], top_k=k))
    return {
        "k": k, "cases": len(answerable),
        "hit_at_k": round(hits_at_k / len(answerable), 3) if answerable else None,
        "mrr": round(rr / len(answerable), 3) if answerable else None,
        "no_answer_accuracy": round(correct_empty / len(unanswerable), 3) if unanswerable else None,
        "rows": rows,
    }
