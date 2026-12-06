"""Bounded source-evidence cache; no learner history or generated answers."""
from __future__ import annotations

import copy
import threading
from time import monotonic
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from rahbar.retrieval.content_policy import supplied_content_eligible
from rahbar.retrieval.hybrid import tokens


class LessonEvidenceCache:
    """Prefetch stored vectors for a server-selected unit, then search locally.

    Ranking is hybrid RRF, not a confidence/answerability test. An LLM may ask for
    full-corpus evidence even on a cache hit. Empty/expired caches return no hits.
    """
    def __init__(self, index: Any, unit_id: str | tuple[str, ...], *, max_chunks: int = 128, ttl_seconds: float = 1800):
        if not unit_id or not 1 <= max_chunks <= 256 or not 0 < ttl_seconds <= 86400:
            raise ValueError('Invalid lesson cache bounds')
        self.index, self.unit_id = index, unit_id
        self.unit_ids = (unit_id,) if isinstance(unit_id, str) else unit_id
        self.collection, self.revision = index.collection, index.revision
        self.max_chunks, self.ttl_seconds = max_chunks, ttl_seconds
        self.lock = threading.Lock()
        self.rows: list[dict[str, Any]] = []
        self.vectors: np.ndarray | None = None
        self.lexical: BM25Okapi | None = None
        self.expires = 0.

    def warm(self) -> int:
        if self.index.collection != self.collection or self.index.revision != self.revision:
            raise ValueError('Lesson cache release mismatch')
        selected = {i: row for i, row in enumerate(self.index.records)
                    if set(self.unit_ids).intersection(row.get('unit_ids', [])) and supplied_content_eligible(row)}
        positions = list(selected)[:self.max_chunks]
        if not positions:
            self.clear()
            return 0
        # Reuse index vectors: no speculative embedding or LLM calls.
        with self.index.search_lock:
            points = self.index.client.retrieve(self.collection, ids=positions,
                                                with_vectors=True, with_payload=False)
        by_id = {int(point.id): point for point in points}
        rows, vectors = [], []
        dimension = None
        for position in positions:
            point = by_id.get(position)
            if point is None or not isinstance(point.vector, list):
                continue
            vector = np.asarray(point.vector, dtype=np.float32)
            if vector.ndim != 1 or not vector.size or not np.isfinite(vector).all():
                continue
            norm = float(np.linalg.norm(vector))
            if not norm or (dimension is not None and dimension != vector.size):
                continue
            dimension = vector.size
            rows.append(copy.deepcopy(selected[position]))
            vectors.append(vector / norm)
        with self.lock:
            self.rows = rows
            self.vectors = np.stack(vectors) if vectors else None
            self.lexical = BM25Okapi([tokens(row['canonical_text']) for row in rows]) if rows else None
            self.expires = monotonic() + self.ttl_seconds
        return len(rows)

    def clear(self) -> None:
        with self.lock:
            self.rows, self.vectors, self.lexical, self.expires = [], None, None, 0.

    def search(self, question: str, k: int = 10) -> list[dict[str, Any]]:
        if not 1 <= k <= 100:
            raise ValueError('Invalid cache result limit')
        if self.index.collection != self.collection or self.index.revision != self.revision:
            self.clear()
            raise ValueError('Lesson cache release mismatch')
        if not tokens(question):
            return []
        with self.lock:
            if monotonic() >= self.expires or self.vectors is None or self.lexical is None:
                return []
            # Serialize the shared encoder; remote retrieval is never called here.
            with self.index.search_lock:
                vector = np.asarray(self.index.encoder.encode(question, normalize_embeddings=True))
            if vector.shape != (self.vectors.shape[1],) or not np.isfinite(vector).all():
                raise ValueError('Invalid cache query embedding')
            dense = np.argsort(-(self.vectors @ vector), kind='stable')[:30]
            scores = self.lexical.get_scores(tokens(question))
            lexical = [int(i) for i in np.argsort(-scores, kind='stable') if scores[i] > 0][:30]
            fused: dict[int, float] = {}
            for ranking in (dense, lexical):
                for rank, position in enumerate(ranking, 1):
                    i = int(position)
                    fused[i] = fused.get(i, 0.) + 1 / (60 + rank)
            return [dict(copy.deepcopy(self.rows[i]), rrf_score=fused[i])
                    for i in sorted(fused, key=lambda i: (-fused[i], i))[:k]]
