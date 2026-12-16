"""Tiny keyword retriever over kb/*.md. Day 3+ can swap in embeddings or a search service."""
from pathlib import Path

KB_DIR = Path(__file__).parent / "kb"


def load_docs() -> list[dict]:
    docs = []
    for p in sorted(KB_DIR.glob("*.md")):
        text = p.read_text(encoding="utf-8")
        docs.append({"file": p.name, "title": text.splitlines()[0].lstrip("# "), "text": text})
    return docs


def search(query: str, k: int = 2) -> list[dict]:
    words = {w.strip(".,?!").lower() for w in query.split() if len(w) > 2}
    scored = []
    for d in load_docs():
        body = d["text"].lower()
        score = sum(body.count(w) for w in words)
        if score:
            scored.append((score, d))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [d for _, d in scored[:k]]


def as_context(docs: list[dict]) -> str:
    if not docs:
        return "(no matching documents)"
    return "\n".join(f'<doc file="{d["file"]}">\n{d["text"]}\n</doc>' for d in docs)
