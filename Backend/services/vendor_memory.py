from __future__ import annotations

import hashlib
import math
import re
from typing import Any

from database import add_vendor_memory, fetch_vendor_memory

_TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_]+")
_EMBEDDING_DIM = 24


def _tokenize(text: str) -> list[str]:
    return _TOKEN_PATTERN.findall((text or "").lower())


def _embed_text(text: str, dimension: int = _EMBEDDING_DIM) -> list[float]:
    vector = [0.0] * dimension
    tokens = _tokenize(text)
    if not tokens:
        return vector

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dimension
        magnitude = (digest[2] / 255.0) + 0.25
        vector[idx] += magnitude

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b:
        return 0.0

    shared_len = min(len(vec_a), len(vec_b))
    if shared_len == 0:
        return 0.0

    dot = sum(vec_a[idx] * vec_b[idx] for idx in range(shared_len))
    norm_a = math.sqrt(sum(value * value for value in vec_a[:shared_len]))
    norm_b = math.sqrt(sum(value * value for value in vec_b[:shared_len]))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _keyword_overlap(query: str, content: str) -> float:
    query_tokens = set(_tokenize(query))
    content_tokens = set(_tokenize(content))
    if not query_tokens or not content_tokens:
        return 0.0

    overlap = len(query_tokens.intersection(content_tokens))
    return overlap / max(len(query_tokens), 1)


def _tag_overlap(query_tags: list[str], candidate_tags: list[str]) -> float:
    query_set = {tag.lower() for tag in query_tags if tag}
    candidate_set = {tag.lower() for tag in candidate_tags if tag}
    if not query_set or not candidate_set:
        return 0.0

    overlap = len(query_set.intersection(candidate_set))
    return overlap / len(query_set)


def store_memory(
    memory_type: str,
    product_id: str | None,
    content: str,
    tags: list[str] | None = None,
) -> int:
    clean_tags = [tag.strip().lower() for tag in (tags or []) if tag and tag.strip()]
    embedding = _embed_text(content)
    return add_vendor_memory(
        memory_type=memory_type,
        product_id=product_id,
        content=content,
        tags=clean_tags,
        embedding=embedding,
    )


def hybrid_retrieve(
    query: str,
    product_id: str | None = None,
    tags: list[str] | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    query_embedding = _embed_text(query)
    query_tags = [tag.strip().lower() for tag in (tags or []) if tag and tag.strip()]

    candidates = fetch_vendor_memory(product_id=product_id, limit=300)
    scored_results: list[dict[str, Any]] = []

    for candidate in candidates:
        candidate_embedding = [float(value) for value in candidate.get("embedding", [])]
        semantic_score = _cosine_similarity(query_embedding, candidate_embedding)
        tag_score = _tag_overlap(query_tags, list(candidate.get("tags", [])))
        keyword_score = _keyword_overlap(query, str(candidate.get("content", "")))

        # Weighted hybrid retrieval score: embeddings + tags + lexical signal.
        score = (0.55 * semantic_score) + (0.35 * tag_score) + (0.10 * keyword_score)

        scored_results.append(
            {
                **candidate,
                "hybrid_score": round(float(score), 4),
            }
        )

    ranked = sorted(scored_results, key=lambda item: item.get("hybrid_score", 0), reverse=True)
    return ranked[: max(int(limit), 1)]
