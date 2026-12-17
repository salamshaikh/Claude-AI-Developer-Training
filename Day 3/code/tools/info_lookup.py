"""Information lookup over a predefined, approved dataset (data/company_kb.json).

In production this would query a database, a search index or an internal API.
The tool returns STRUCTURED results (dicts), not prose, so Claude can quote
exact values and your app can log what was retrieved.
"""
from __future__ import annotations

import json
import os

from common.config import DATA_DIR

_KB_PATH = os.path.join(DATA_DIR, "company_kb.json")
VALID_COLLECTIONS = ("policies", "systems", "contacts")


class LookupError_(ValueError):
    """Bad input to the lookup tool (named with _ to avoid shadowing LookupError)."""


def _load() -> dict:
    with open(_KB_PATH, encoding="utf-8") as f:
        return json.load(f)


def lookup(collection: str, query: str, max_results: int = 3) -> dict:
    if collection not in VALID_COLLECTIONS:
        raise LookupError_(f"collection must be one of {VALID_COLLECTIONS}")
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 100:
        raise LookupError_("query must be 2-100 characters")
    if not isinstance(max_results, int) or not 1 <= max_results <= 5:
        raise LookupError_("max_results must be an integer from 1 to 5")

    words = [w for w in query.lower().split() if len(w) > 2]
    scored = []
    for item in _load()[collection]:
        haystack = json.dumps(item).lower()
        score = sum(haystack.count(w) for w in words)
        if score:
            scored.append((score, item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    results = [item for _, item in scored[:max_results]]
    return {"collection": collection, "query": query,
            "count": len(results), "results": results}


if __name__ == "__main__":
    print(json.dumps(lookup("policies", "hotel expenses limit"), indent=2))
