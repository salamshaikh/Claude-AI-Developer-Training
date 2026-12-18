"""Shared helper for the Lesson 9-11 demos: one knowledge base, built once, reused."""
from __future__ import annotations

from common import config
from rag.embeddings import get_embedder
from rag.pipeline import RAGPipeline


def demo_pipeline(quiet: bool = False, **kw) -> RAGPipeline:
    """Open (or build) the persistent demo knowledge base from data/kb_docs.

    Ingestion is idempotent: unchanged files are skipped, changed files are re-indexed.
    """
    pipeline = RAGPipeline(get_embedder(), **kw)
    reports = pipeline.ingest_folder(config.KB_DOCS_DIR)
    if not quiet:
        new = [r for r in reports if r.status != "unchanged"]
        print(f"Knowledge base: {pipeline.store.count()} chunks from {len(reports)} documents "
              f"(embedder={pipeline.embedder.name}, {len(new)} newly indexed, store={config.CHROMA_DIR})")
        if pipeline.embedder.name.startswith("hashing"):
            print("  NOTE: offline hashing embedder (no VOYAGE_API_KEY). It matches WORDS, not meaning.")
    return pipeline
