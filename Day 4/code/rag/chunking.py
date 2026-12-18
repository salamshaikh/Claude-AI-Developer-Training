"""Chunking strategies (Lesson 9, Section C).

Why chunk at all?
  * embeddings work best on focused passages: one vector for a 40-page PDF averages
    everything together and matches nothing well;
  * we only want to send Claude the few passages that matter (cost, latency, focus).

Three strategies, same output type (list of Chunk):

  fixed_size_chunks     every N characters with O characters of overlap. Simple, predictable,
                        but cuts sentences and tables in half.
  recursive_chunks      try to split on paragraphs, then lines, then sentences, then words,
                        only falling back to a hard cut when nothing else fits. The usual default.
  semantic_chunks       split where the MEANING changes: embed each sentence and start a new chunk
                        when similarity to the previous sentence drops. Better boundaries, but it
                        costs one embedding per sentence at ingestion time.

Overlap repeats the end of one chunk at the start of the next, so a fact that straddles a
boundary still appears whole in at least one chunk. Typical starting point for prose:
500-1,000 characters with 10-20% overlap, then MEASURE (demos/lesson9/d51_chunking_compare.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rag.ingest import Document


@dataclass
class Chunk:
    chunk_id: str
    text: str
    metadata: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- strategies
def fixed_size_chunks(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    step = size - overlap
    return [text[i:i + size].strip() for i in range(0, max(len(text) - overlap, 1), step)
            if text[i:i + size].strip()]


SEPARATORS = ["\n\n", "\n", ". ", "; ", ", ", " ", ""]


def _split_keep(text: str, sep: str) -> list[str]:
    """Split on sep but keep it attached to the left piece, so no characters are lost."""
    if sep == "":
        return list(text)
    parts = text.split(sep)
    return [p + sep for p in parts[:-1]] + [parts[-1]]


def recursive_chunks(text: str, size: int = 800, overlap: int = 120,
                     separators: list[str] = SEPARATORS) -> list[str]:
    """Recursive character splitting (same idea as LangChain's RecursiveCharacterTextSplitter,
    implemented here in ~30 lines so you can see every step)."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")

    def split(piece: str, seps: list[str]) -> list[str]:
        if len(piece) <= size:
            return [piece]
        sep, rest = seps[0], seps[1:]
        if sep and sep not in piece:
            return split(piece, rest)
        out: list[str] = []
        for part in _split_keep(piece, sep):
            out.extend(split(part, rest) if len(part) > size and rest else [part])
        return out

    pieces = split(text, separators)
    # Greedily merge small pieces up to `size`, carrying `overlap` characters forward.
    chunks: list[str] = []
    current = ""
    for p in pieces:
        if len(current) + len(p) <= size:
            current += p
            continue
        if current.strip():
            chunks.append(current.strip())
        tail = current[-overlap:] if overlap else ""
        # start the overlap at a word boundary so chunks do not begin mid-word
        tail = tail[tail.find(" ") + 1:] if " " in tail else tail
        current = (tail + p) if len(tail) + len(p) <= size else p
    if current.strip():
        chunks.append(current.strip())
    return chunks


_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])|\n{2,}")


def semantic_chunks(text: str, embedder, threshold: float = 0.25, max_size: int = 1200) -> list[str]:
    """Start a new chunk where consecutive sentences stop being similar (concept demo)."""
    from rag.embeddings import cosine
    sentences = [s.strip() for s in _SENTENCE.split(text) if s and s.strip()]
    if len(sentences) < 2:
        return sentences
    vectors = embedder.embed_documents(sentences)
    chunks, current = [], [sentences[0]]
    for prev, vec, sent in zip(vectors, vectors[1:], sentences[1:]):
        too_long = sum(len(s) for s in current) + len(sent) > max_size
        if cosine(prev, vec) < threshold or too_long:
            chunks.append(" ".join(current))
            current = []
        current.append(sent)
    chunks.append(" ".join(current))
    return chunks


# --------------------------------------------------------------------------- documents
def chunk_document(doc: Document, strategy: str = "recursive", size: int = 800,
                   overlap: int = 120, embedder=None) -> list[Chunk]:
    """Chunk a Document page by page, copying the document metadata onto every chunk.

    Chunking within pages keeps an exact page number on every chunk (good for citations).
    The trade-off: a paragraph that runs over a page break is split. For long reports you can
    chunk the whole text and record the page range instead.
    """
    out: list[Chunk] = []
    for page in doc.pages:
        if strategy == "fixed":
            texts = fixed_size_chunks(page.text, size, overlap)
        elif strategy == "recursive":
            texts = recursive_chunks(page.text, size, overlap)
        elif strategy == "semantic":
            if embedder is None:
                raise ValueError("semantic chunking needs an embedder")
            texts = semantic_chunks(page.text, embedder, max_size=size)
        else:
            raise ValueError(f"unknown strategy {strategy!r}")
        for text in texts:
            n = len(out)
            out.append(Chunk(
                chunk_id=f"{doc.doc_id}:p{page.number}:c{n}",
                text=text,
                metadata={**doc.metadata, "doc_id": doc.doc_id, "source": doc.source,
                          "title": doc.title, "page": page.number, "chunk_index": n,
                          "chunk_strategy": strategy, "chunk_size": size, "chunk_overlap": overlap},
            ))
    return out
