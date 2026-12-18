"""Embedding providers (Lesson 9, Section B).

KEY FACT: the Anthropic Messages API generates text; it does NOT return embeddings, and
Anthropic does not offer its own embedding model (platform.claude.com/docs/en/build-with-claude/
embeddings, checked 18 Dec 2026). A RAG system therefore uses TWO models:

    embedding model (Voyage AI here)  -> turns text into vectors for search
    Claude                            -> reads the retrieved text and writes the answer

Two interchangeable embedders share one tiny interface:

    VoyageEmbedder   real semantic embeddings from Voyage AI (needs VOYAGE_API_KEY, internet,
                     and is billed per token by Voyage/MongoDB, separately from Claude).
    HashingEmbedder  OFFLINE stand-in for class and tests. It hashes words into a vector, so it
                     only matches SHARED WORDS: "holiday" will NOT match "annual leave".
                     That limitation is itself a teaching point: it is what a real embedding
                     model fixes.

Never mix embedders in one index: vectors from different models (or dimensions) live in
different spaces and their similarities are meaningless. The vector store names each
collection after the embedder for exactly this reason.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
from typing import Protocol

from common import config


class Embedder(Protocol):
    name: str                 # used in the collection name, e.g. "voyage-4-1024"
    dim: int
    default_min_score: float  # similarity below this is treated as "not relevant"

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class EmbeddingError(RuntimeError):
    """An embedding call failed. The message is safe to show a user."""


# ----------------------------------------------------------------------------- Voyage AI
class VoyageEmbedder:
    """Voyage AI embeddings through the official `voyageai` package.

    input_type matters: Voyage prepends a different instruction for documents and for queries,
    which improves retrieval. Always use "document" when indexing and "query" when searching.
    Voyage vectors are normalised to length 1, so cosine similarity == dot product.
    """

    BATCH = 64  # texts per request; well inside Voyage's per-request limits (verify for your tier)
    default_min_score = 0.30  # starting point only: tune it on your own evaluation set

    def __init__(self, model: str = config.VOYAGE_MODEL, dim: int = config.VOYAGE_DIMENSION):
        try:
            import voyageai
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise EmbeddingError("pip install voyageai  (see requirements.txt)") from exc
        if not os.environ.get("VOYAGE_API_KEY"):
            raise EmbeddingError("VOYAGE_API_KEY is not set. Set it, or use EMBEDDING_PROVIDER=local.")
        # The client reads VOYAGE_API_KEY from the environment. Never hardcode it.
        self._client = voyageai.Client(max_retries=3, timeout=60)
        self._voyageai = voyageai
        self.model, self.dim = model, dim
        self.name = f"{model}-{dim}"

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        out: list[list[float]] = []
        for start in range(0, len(texts), self.BATCH):
            batch = texts[start:start + self.BATCH]
            try:
                result = self._client.embed(batch, model=self.model, input_type=input_type,
                                            output_dimension=self.dim)
            except self._voyageai.error.AuthenticationError:
                raise EmbeddingError("Voyage AI rejected the API key (VOYAGE_API_KEY).") from None
            except self._voyageai.error.RateLimitError:
                raise EmbeddingError("Voyage AI rate limit reached. Wait and retry.") from None
            except Exception as exc:  # network errors, invalid requests ...
                raise EmbeddingError(f"Voyage AI embedding failed: {type(exc).__name__}") from None
            out.extend(result.embeddings)
        return out

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "document")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "query")[0]


# ----------------------------------------------------------------------------- offline
_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
_STOP = set("a an and are as at be by can do for from has have how i if in is it its may me my "
            "of on or our should that the their there this to was we what when where which who "
            "will with you your".split())


def _stem(word: str) -> str:
    """Very small suffix stripper so 'claims', 'claimed' and 'claim' share a feature."""
    for suffix in ("ingly", "ing", "edly", "ed", "ies", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return word


def tokens(text: str) -> list[str]:
    return [_stem(w) for w in _WORD.findall(text.lower()) if w not in _STOP]


class HashingEmbedder:
    """Deterministic, offline 'embeddings' by feature hashing (NOT a semantic model).

    Each stemmed word and word pair is hashed to one of `dim` positions with a +/- sign, and the
    vector is L2-normalised. Similar wording -> similar vectors. Different wording with the same
    meaning -> NOT similar. Good enough to run every demo without a key; never use in production.
    """

    default_min_score = 0.12

    def __init__(self, dim: int = 512):
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        toks = tokens(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
            vec[h % self.dim] += 1.0 if (h >> 63) else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


# ----------------------------------------------------------------------------- helpers
def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity = dot(a, b) / (|a| * |b|). 1 = same direction, 0 = unrelated."""
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def get_embedder(provider: str | None = None) -> Embedder:
    """Choose the embedder from EMBEDDING_PROVIDER (voyage | local | auto)."""
    provider = (provider or config.EMBEDDING_PROVIDER).lower()
    if provider == "auto":
        provider = "voyage" if os.environ.get("VOYAGE_API_KEY") else "local"
    if provider == "voyage":
        return VoyageEmbedder()
    if provider == "local":
        return HashingEmbedder()
    raise EmbeddingError(f"Unknown EMBEDDING_PROVIDER {provider!r}: use voyage, local or auto.")
